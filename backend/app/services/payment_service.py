"""Business logic for VNPay payment processing: URL generation, IPN handling, return verification.

Complies strictly with:
- Guardrail #3: HMAC-SHA512 signature verification for IPN, idempotent processing.
- Guardrail #4: Redis distributed lock for idempotent IPN processing.
"""

import hashlib
import hmac
import logging
import urllib.parse
import uuid
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.redis import distributed_lock, is_redis_degraded
from app.core.time import VIETNAM_TZ
from app.models.order import Order, OrderStatus, PaymentMethod, PaymentStatus
from app.repositories import dish_repo, order_repo, payment_repo

logger = logging.getLogger(__name__)

# Real datetime class preserved even when unit tests patch `payment_service.datetime`.
_DATETIME_TYPE = datetime


def _ensure_utc(value: datetime) -> datetime:
    """Treat naive database datetimes as UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


# VNPay API v2.1.0 endpoint. Override via settings.VNP_URL (sandbox by default).


class PaymentService:
    """Coordinate VNPay payment flows: generate payment URL, process IPN, verify return."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.orders = order_repo.OrderRepository(db)
        self.payments = payment_repo.PaymentTransactionRepository(db)

    async def create_vnpay_payment_url(
        self,
        order_id: str,
        consumer_id: str,
        client_ip: str,
        bank_code: str | None = None,
    ) -> dict[str, Any]:
        """Generate a VNPay payment URL for the order.

        Args:
            order_id: Order ID (string format to match VNPay expectation)
            consumer_id: Consumer ID (string format to match VNPay expectation)
            client_ip: Client IP address for VNPay audit
            bank_code: Optional bank code (e.g., "VNPAYQR", "NCB")

        Returns:
            dict with 'payment_url' and 'txn_ref' for redirection

        Raises:
            HTTPException 404: Order not found
            HTTPException 403: Order not owned by consumer
            HTTPException 409: Invalid payment method or status
            HTTPException 410: Order expired or cancelled
        """
        # 1. Retrieve order and validate ownership
        order = await self.orders.get_by_id(uuid.UUID(order_id))

        if order is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Order not found",
            )

        if str(order.consumer_id) != consumer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền thanh toán đơn hàng này",
            )

        # 2. Validate payment method
        if order.payment_method != PaymentMethod.VNPAY:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Chỉ đơn hàng thanh toán VNPay mới có thể tạo URL thanh toán",
            )

        # 3. Validate payment status
        if order.payment_status != PaymentStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Đơn hàng đã được thanh toán hoặc có giao dịch thanh toán trước đó",
            )

        # 4. Check order lifecycle status and pickup deadline
        if order.status in (
            OrderStatus.CANCELLED,
            OrderStatus.EXPIRED,
            OrderStatus.COMPLETED,
        ):
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Đơn hàng không còn hiệu lực để thanh toán",
            )

        if isinstance(order.pickup_deadline, _DATETIME_TYPE):
            if datetime.now(UTC) > _ensure_utc(order.pickup_deadline):
                raise HTTPException(
                    status_code=status.HTTP_410_GONE,
                    detail="Đơn hàng đã quá hạn thanh toán",
                )

        if not settings.VNP_HASH_SECRET:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Cổng thanh toán VNPay chưa được cấu hình",
            )

        # 5. Build VNPay payment request parameters (Asia/Ho_Chi_Minh, UTC+7)
        now_vietnam = datetime.now(VIETNAM_TZ)
        txn_ref = order.order_code

        # Amount in VND cents
        vnp_amount = int(order.total_amount * 100)

        # VNPay requires date/time in format: YYYYMMDDHHMMSS (Hà Nội, UTC+7)
        vnp_create_date = now_vietnam.strftime("%Y%m%d%H%M%S")

        # Build parameter dict (omit vnp_BankCode when empty so URL and HMAC input match)
        vnp_params: dict[str, Any] = {
            "vnp_Version": "2.1.0",
            "vnp_Command": "pay",
            "vnp_TmnCode": settings.VNP_TMN_CODE,
            "vnp_TxnRef": txn_ref,
            "vnp_OrderInfo": f"Thanh toan don hang {txn_ref}",
            "vnp_OrderType": "food_rescue",
            "vnp_Amount": str(vnp_amount),
            "vnp_CreateDate": vnp_create_date,
            "vnp_CurrCode": "VND",
            "vnp_IpAddr": client_ip,
            "vnp_Locale": "vn",
            "vnp_ReturnUrl": settings.VNP_RETURN_URL,
        }
        cleaned_bank_code = bank_code.strip() if bank_code else ""
        if cleaned_bank_code:
            vnp_params["vnp_BankCode"] = cleaned_bank_code

        # 6. Generate HMAC-SHA512 signature
        vnp_secure_hash = self._generate_vnpay_hash(vnp_params)

        sorted_query_params = dict(sorted(vnp_params.items()))
        sorted_query_params["vnp_SecureHash"] = vnp_secure_hash

        # 7. Build final payment URL
        payment_url = f"{settings.VNP_URL}?{urllib.parse.urlencode(sorted_query_params)}"

        return {
            "payment_url": payment_url,
            "txn_ref": txn_ref,
            "vnp_amount": vnp_amount,
        }

    @staticmethod
    def _generate_vnpay_hash(params: dict[str, Any]) -> str:
        """Generate HMAC-SHA512 signature for VNPay request/response.

        Only non-empty ``vnp_*`` keys (excluding ``vnp_SecureHash`` and
        ``vnp_SecureHashType``) are sorted and URL-encoded before signing.
        """
        filtered_params = {
            key: value
            for key, value in params.items()
            if key.startswith("vnp_")
            and key not in ("vnp_SecureHash", "vnp_SecureHashType")
            and value is not None
            and str(value) != ""
        }
        sorted_params = dict(sorted(filtered_params.items()))

        hash_data = "&".join(
            f"{key}={urllib.parse.quote_plus(str(value))}" for key, value in sorted_params.items()
        )

        secret_key = settings.VNP_HASH_SECRET
        if not secret_key:
            raise ValueError("VNP_HASH_SECRET is not configured")

        hmac_hash = hmac.new(
            secret_key.encode("utf-8"),
            hash_data.encode("utf-8"),
            hashlib.sha512,
        )

        return hmac_hash.hexdigest()

    async def process_vnpay_ipn(
        self,
        query_params: dict[str, Any],
    ) -> dict[str, Any]:
        """Process Instant Payment Notification (IPN) from VNPay.

        This endpoint must be idempotent - processing the same IPN multiple times
        must not create duplicate transactions or cause double payment.

        Args:
            query_params: Full VNPay IPN payload (dict from request query string)

        Returns:
            dict with 'RspCode' and 'Message' for VNPay IPN response

        VNPay RspCode meanings:
            "00": Success - transaction verified and processed
            "01": Order not found / Missing vnp_TxnRef
            "02": Duplicate transaction (already processed)
            "04": Amount mismatch
            "15": Invalid IP address
            "24": User cancelled
            "51": Insufficient funds
            "77": Invalid card information
            "97": Invalid signature (HMAC-SHA512 verification failed)
            "99": Other errors / transaction in progress (retry)
        """
        # 1. Check required vnp_TxnRef
        txn_ref = query_params.get("vnp_TxnRef")
        if not txn_ref:
            logger.warning("IPN missing required vnp_TxnRef")
            return {"RspCode": "01", "Message": "Missing transaction reference"}

        # 2. Verify HMAC-SHA512 signature
        if not self._verify_vnpay_ipn_signature(query_params):
            logger.warning("IPN signature verification failed for txn_ref=%s", txn_ref)
            return {"RspCode": "97", "Message": "Invalid signature"}

        # 2b. Verify merchant terminal code when configured & provided
        expected_tmn_code = settings.VNP_TMN_CODE
        if (
            expected_tmn_code
            and "vnp_TmnCode" in query_params
            and query_params.get("vnp_TmnCode") != expected_tmn_code
        ):
            logger.warning(
                "IPN TmnCode mismatch for txn_ref=%s: expected %s, got %s",
                txn_ref,
                expected_tmn_code,
                query_params.get("vnp_TmnCode"),
            )
            return {"RspCode": "97", "Message": "Invalid terminal code"}

        # 3. Extract and safely parse key fields from IPN payload
        vnp_amount = query_params.get("vnp_Amount")
        vnp_response_code = str(query_params.get("vnp_ResponseCode") or "")
        vnp_transaction_status = query_params.get("vnp_TransactionStatus")
        vnp_transaction_no = query_params.get("vnp_TransactionNo", "")
        vnp_bank_code = query_params.get("vnp_BankCode", "")

        if vnp_amount is None or str(vnp_amount).strip() == "":
            logger.error("IPN missing vnp_Amount for txn_ref=%s", txn_ref)
            return {"RspCode": "04", "Message": "Invalid amount"}

        try:
            raw_amount = Decimal(str(vnp_amount))
            if not raw_amount.is_finite() or raw_amount <= 0:
                raise InvalidOperation("Amount must be finite and positive")
            amount_vnd = raw_amount / Decimal(100)
        except (InvalidOperation, ValueError):
            logger.error("IPN invalid vnp_Amount=%r for txn_ref=%s", vnp_amount, txn_ref)
            return {"RspCode": "04", "Message": "Invalid amount"}

        # 4. Retrieve order by txn_ref (order_code)
        order = await self.orders.get_by_order_code(txn_ref)

        if order is None:
            logger.warning("IPN for non-existent order txn_ref=%s", txn_ref)
            return {"RspCode": "01", "Message": "Order not found"}

        # 4b. Idempotency shortcut: if a verified transaction already exists,
        # do not re-process even if the IPN is re-sent.  Use get_verified_by_txn_ref
        # (with .limit(1) hardening) to avoid MultipleResultsFound on multi-attempt orders.
        already_verified = await self.payments.get_verified_by_txn_ref(txn_ref)
        if already_verified and already_verified.is_verified:
            logger.info("IPN already verified for txn_ref=%s", txn_ref)
            return {"RspCode": "02", "Message": "Transaction already processed"}

        # 4c. State-machine guard: only PENDING VNPay orders can be (re)settled.
        # A PAID/CANCELLED/EXPIRED/COMPLETED order must not transition again.
        if order.payment_status != PaymentStatus.PENDING:
            logger.warning(
                "IPN ignored for non-PENDING order txn_ref=%s (payment_status=%s)",
                txn_ref,
                order.payment_status,
            )
            return {"RspCode": "02", "Message": "Transaction already processed"}

        # 5. Check amount matches
        if order.total_amount != amount_vnd:
            logger.error(
                "IPN amount mismatch for txn_ref=%s: expected %s, got %s",
                txn_ref,
                order.total_amount,
                amount_vnd,
            )
            return {"RspCode": "04", "Message": "Amount mismatch"}

        # 6. Use Redis distributed lock for idempotent processing
        lock_key = f"lock:payment:ipn:{txn_ref}"

        async with distributed_lock(lock_key, timeout_seconds=30) as acquired:
            if not acquired and not is_redis_degraded():
                # Lock acquisition failed because another worker holds it in Redis.
                logger.info("IPN processing locked for txn_ref=%s", txn_ref)
                existing = await self.payments.get_verified_by_txn_ref(txn_ref)
                if existing and existing.is_verified:
                    logger.info("IPN already processed for txn_ref=%s", txn_ref)
                    return {"RspCode": "02", "Message": "Transaction already processed"}
                logger.info("IPN still being processed for txn_ref=%s; asking retry", txn_ref)
                return {
                    "RspCode": "99",
                    "Message": "Transaction is being processed, please retry",
                }

            # 7. Check for duplicate processing — any existing transaction
            # (verified or not) blocks re-processing to guarantee exactly-once
            # inventory restore and idempotent IPN handling.
            existing_transaction = await self.payments.get_by_txn_ref(txn_ref)

            if existing_transaction:
                logger.info("Duplicate IPN for txn_ref=%s", txn_ref)
                return {"RspCode": "02", "Message": "Transaction already processed"}

            # 8. Process based on VNPay response code AND transaction status
            is_payment_success = vnp_response_code == "00" and vnp_transaction_status in (
                None,
                "",
                "00",
            )
            if is_payment_success:
                return await self._process_successful_payment(
                    order=order,
                    txn_ref=txn_ref,
                    amount_vnd=amount_vnd,
                    vnp_transaction_no=vnp_transaction_no,
                    vnp_bank_code=vnp_bank_code,
                    raw_ipn_payload=dict(query_params),
                )
            else:
                failed_code = (
                    str(vnp_transaction_status)
                    if vnp_response_code == "00" and vnp_transaction_status
                    else vnp_response_code
                )
                return await self._process_failed_payment(
                    order=order,
                    txn_ref=txn_ref,
                    vnp_response_code=failed_code,
                    amount_vnd=amount_vnd,
                    raw_ipn_payload=dict(query_params),
                )

    async def _process_successful_payment(
        self,
        order: Order,
        txn_ref: str,
        amount_vnd: Decimal,
        vnp_transaction_no: str,
        vnp_bank_code: str,
        raw_ipn_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Process successful VNPay payment - mark order as paid and record transaction."""
        order_id = order.id

        # Idempotency: do not create a duplicate PaymentTransaction for already-paid orders.
        if order.payment_status == PaymentStatus.PAID:
            logger.info(
                "Payment already processed for order_id=%s, txn_ref=%s",
                order_id,
                txn_ref,
            )
            return {"RspCode": "02", "Message": "Transaction already processed"}

        # State-machine guard: never mark COD, CANCELLED, EXPIRED, or COMPLETED orders PAID.
        if order.payment_method != PaymentMethod.VNPAY or order.status not in (
            OrderStatus.CONFIRMED,
            OrderStatus.READY_FOR_PICKUP,
        ):
            logger.error(
                "VNPay reconciliation alert: successful IPN received for ineligible order_id=%s, "
                "txn_ref=%s (payment_method=%s, status=%s, payment_status=%s)",
                order_id,
                txn_ref,
                order.payment_method,
                order.status,
                order.payment_status,
            )
            return {
                "RspCode": "02",
                "Message": "Order already cancelled or invalid for VNPay payment",
            }

        # Atomic DB guard against concurrent IPNs (especially in Redis-degraded mode)
        updated_order = await self.orders.mark_paid_if_pending(
            order_id,
            vnpay_transaction_no=vnp_transaction_no,
            vnpay_bank_code=vnp_bank_code,
            vnpay_pay_date=datetime.now(UTC),
            commit=False,
        )
        if updated_order is None:
            await self.db.rollback()
            logger.info(
                "Concurrent IPN lost race or order ineligible for order_id=%s, txn_ref=%s",
                order_id,
                txn_ref,
            )
            return {"RspCode": "02", "Message": "Transaction already processed"}

        # Create verified payment transaction only for the winning IPN worker
        transaction = await self.payments.create_transaction(
            order_id=order_id,
            txn_ref=txn_ref,
            amount=amount_vnd,
            vnp_transaction_no=vnp_transaction_no,
            vnp_bank_code=vnp_bank_code,
            vnp_response_code="00",
            raw_ipn_payload=raw_ipn_payload,
            commit=False,
        )
        transaction.is_verified = True

        await self.db.commit()
        await self.db.refresh(transaction)
        await self.db.refresh(updated_order)

        logger.info(
            "Payment successful for order_id=%s, txn_ref=%s, amount=%s",
            order_id,
            txn_ref,
            amount_vnd,
        )

        return {"RspCode": "00", "Message": "Success"}

    async def _process_failed_payment(
        self,
        order: Order,
        txn_ref: str,
        vnp_response_code: str,
        amount_vnd: Decimal,
        raw_ipn_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Process failed VNPay payment - mark order as failed and restore inventory."""
        # Status-transition integrity: only fail/cancel VNPay orders that are still
        # pending payment. A completed or already-cancelled order must not be
        # transitioned again, and its stock must not be restored twice.
        if (
            order.payment_method != PaymentMethod.VNPAY
            or order.payment_status != PaymentStatus.PENDING
            or order.status
            not in (
                OrderStatus.CONFIRMED,
                OrderStatus.READY_FOR_PICKUP,
            )
        ):
            logger.warning(
                "Failed IPN ignored for ineligible order_id=%s, txn_ref=%s "
                "(payment_method=%s, status=%s, payment_status=%s)",
                order.id,
                txn_ref,
                order.payment_method,
                order.status,
                order.payment_status,
            )
            return {"RspCode": "02", "Message": "Transaction already processed"}

        order_id = order.id

        # Atomic DB transition: only one worker may transition PENDING -> FAILED/CANCELLED
        updated_order = await self.orders.mark_failed_and_cancel_if_pending(
            order_id,
            commit=False,
        )
        if updated_order is None:
            await self.db.rollback()
            logger.info(
                "Failed IPN lost race for order_id=%s, txn_ref=%s",
                order_id,
                txn_ref,
            )
            return {"RspCode": "02", "Message": "Transaction already processed"}

        # Create unverified payment transaction for audit
        transaction = await self.payments.create_transaction(
            order_id=order_id,
            txn_ref=txn_ref,
            amount=amount_vnd,
            vnp_response_code=vnp_response_code,
            raw_ipn_payload=raw_ipn_payload,
            commit=False,
        )

        # Restore inventory atomically using dish_repo
        restored = await dish_repo.atomic_increment_quantity(
            self.db,
            order.dish_id,
            order.quantity,
            commit=False,
        )

        if restored is None:
            await self.db.rollback()
            logger.error(
                "Failed to restore inventory for failed payment txn_ref=%s, order_id=%s",
                txn_ref,
                order_id,
            )
            return {"RspCode": "09", "Message": "Failed to restore inventory"}

        await self.db.commit()
        await self.db.refresh(transaction)
        await self.db.refresh(updated_order)

        logger.warning(
            "Payment failed for order_id=%s, txn_ref=%s, RspCode=%s",
            order_id,
            txn_ref,
            vnp_response_code,
        )

        return {"RspCode": "00", "Message": "Payment failed"}

    @staticmethod
    def verify_vnpay_return(
        query_params: dict[str, Any],
    ) -> tuple[bool, str, str]:
        """Verify HMAC-SHA512 signature for VNPay return URL (client-side redirect).

        This endpoint supports debugging and manual verification when IPN
        is not publicly accessible. It does NOT process the payment.

        Args:
            query_params: Full VNPay return URL query parameters

        Returns:
            Tuple of (is_valid, message, txn_ref)

        Note: This only verifies the signature. It does NOT update any order status.
        """
        # 1. Check required vnp_TxnRef
        txn_ref = query_params.get("vnp_TxnRef")
        if not txn_ref:
            return (False, "Missing transaction reference", "")

        # 2. Verify HMAC-SHA512 signature
        is_valid = PaymentService._verify_vnpay_ipn_signature(query_params)

        if not is_valid:
            logger.warning("Return URL signature verification failed for txn_ref=%s", txn_ref)
            return (False, "Invalid signature", txn_ref)

        return (True, "Signature verified", txn_ref)

    @staticmethod
    def _verify_vnpay_ipn_signature(params: dict[str, Any]) -> bool:
        """Verify HMAC-SHA512 signature for VNPay IPN/return (case-insensitive hex)."""
        provided_hash = params.get("vnp_SecureHash")
        if not provided_hash:
            logger.warning("Missing vnp_SecureHash in parameters")
            return False

        if not settings.VNP_HASH_SECRET:
            logger.error("VNP_HASH_SECRET is not configured; cannot verify VNPay signature")
            return False

        params_without_hash = {
            k: v
            for k, v in params.items()
            if k.startswith("vnp_")
            and k not in ("vnp_SecureHash", "vnp_SecureHashType")
            and v is not None
            and str(v) != ""
        }

        expected_hash = PaymentService._generate_vnpay_hash(params_without_hash)

        return hmac.compare_digest(expected_hash.lower(), str(provided_hash).lower())
