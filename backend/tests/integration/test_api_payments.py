"""Integration tests for VNPay payment endpoints: create-url, IPN/return, RBAC."""

import asyncio
import urllib.parse
import uuid
from collections.abc import AsyncIterator
from datetime import time as datetime_time
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.order import Order, OrderStatus, PaymentMethod, PaymentStatus, PaymentTransaction
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.services.payment_service import PaymentService

ALL_DAY_WINDOW = {"pickup_start_time": "00:00:00", "pickup_end_time": "23:59:00"}


def _set_vnp_hash_secret() -> patch:
    return patch.object(settings, "VNP_HASH_SECRET", "test_secret")


async def _create_menu_item(client: AsyncClient, store_partner: dict) -> str:
    response = await client.post(
        f"/api/v1/stores/{store_partner['store'].id}/menu-items",
        json={
            "name": "Banh mi trung",
            "category": "BAKERY",
            "original_price": "40000",
            "image_url": "https://cdn.ecobite.vn/banh-mi-trung.jpg",
            "standard_ingredients": ["bread", "egg"],
            "base_allergens": ["gluten", "egg"],
        },
        headers=store_partner["headers"],
    )
    assert response.status_code == 201
    return response.json()["id"]


async def _create_rescue_dish(client: AsyncClient, store_partner: dict) -> str:
    menu_item_id = await _create_menu_item(client, store_partner)
    response = await client.post(
        "/api/v1/dishes",
        json={
            "menu_item_id": menu_item_id,
            "total_quantity": 4,
            "override_discounted_price": "15000",
            **ALL_DAY_WINDOW,
        },
        headers=store_partner["headers"],
    )
    assert response.status_code == 201
    return response.json()["id"]


async def _place_vnpay_order(client: AsyncClient, headers: dict, dish_id: str, quantity: int = 1):
    return await client.post(
        "/api/v1/orders",
        json={"dish_id": dish_id, "quantity": quantity, "payment_method": "VNPAY"},
        headers=headers,
    )


# ==============================================================================
# 1. POST /api/v1/payments/vnpay/create-url
# ==============================================================================


async def test_create_vnpay_payment_url_consumer_success(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
) -> None:
    """200: consumer nhận URL thanh toán bắt đầu bằng settings.VNP_URL, có chữ ký."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id)
        assert order_resp.status_code == 201
        order = order_resp.json()
        assert order["payment_method"] == PaymentMethod.VNPAY
        assert order["payment_status"] == PaymentStatus.PENDING

        response = await client.post(
            f"/api/v1/payments/vnpay/create-url?order_id={order['id']}",
            headers=consumer["headers"],
        )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["txn_ref"] == order["order_code"]
    assert body["payment_url"].startswith(settings.VNP_URL + "?")
    assert "vnp_SecureHash=" in body["payment_url"]
    assert "vnp_CreateDate=" in body["payment_url"]
    assert "vnp_TmnCode=" in body["payment_url"]
    assert "vnp_Amount=" in body["payment_url"]


async def test_create_vnpay_payment_url_client_ip_from_x_forwarded_for(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
) -> None:
    """client_ip lấy từ header X-ForwardedFor và nằm trong vnp_IpAddr của URL."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id)
        order = order_resp.json()

        client_ip = "203.0.113.5"
        response = await client.post(
            f"/api/v1/payments/vnpay/create-url?order_id={order['id']}",
            headers={**consumer["headers"], "X-Forwarded-For": client_ip},
        )

    assert response.status_code == 200, response.text
    assert f"vnp_IpAddr={client_ip}" in response.json()["payment_url"]


async def test_create_vnpay_payment_url_store_partner_forbidden(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
) -> None:
    """403: store partner không được tạo URL thanh toán (RBAC CONSUMER)."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id)
        order = order_resp.json()

        response = await client.post(
            f"/api/v1/payments/vnpay/create-url?order_id={order['id']}",
            headers=store_partner["headers"],
        )

    assert response.status_code == 403


async def test_create_vnpay_payment_url_unauthorized_returns_401(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
) -> None:
    """401: không kèm token JWT."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id)
        order = order_resp.json()

        response = await client.post(
            f"/api/v1/payments/vnpay/create-url?order_id={order['id']}",
        )

    assert response.status_code == 401


async def test_create_vnpay_payment_url_order_not_found_returns_404(
    client: AsyncClient,
    consumer: dict,
) -> None:
    """404: order_id không tồn tại."""
    with _set_vnp_hash_secret():
        response = await client.post(
            f"/api/v1/payments/vnpay/create-url?order_id={uuid.uuid4()}",
            headers=consumer["headers"],
        )

    assert response.status_code == 404


# ==============================================================================
# 2. GET /api/v1/payments/vnpay/return (chỉ xác thực chữ ký, không xử lý đơn)
# ==============================================================================


async def test_vnpay_return_valid_signature(client: AsyncClient) -> None:
    """200 + is_valid=True khi chữ ký HMAC-SHA512 hợp lệ."""
    with _set_vnp_hash_secret():
        params = {
            "vnp_TxnRef": "EB-INTEGRATION-001",
            "vnp_Amount": "1000000",
            "vnp_ResponseCode": "00",
            "vnp_TmnCode": "TESTTMNCODE",
            "vnp_TransactionNo": "987654321",
        }
        params["vnp_SecureHash"] = PaymentService._generate_vnpay_hash(params)

        query = urllib.parse.urlencode(params)
        response = await client.get(f"/api/v1/payments/vnpay/return?{query}")

    assert response.status_code == 200
    body = response.json()
    assert body["is_valid"] is True
    assert body["txn_ref"] == "EB-INTEGRATION-001"
    assert "verified" in body["message"].lower()


async def test_vnpay_return_invalid_signature(client: AsyncClient) -> None:
    """200 + is_valid=False khi chữ ký sai."""
    with _set_vnp_hash_secret():
        params = {
            "vnp_TxnRef": "EB-INTEGRATION-002",
            "vnp_Amount": "1000000",
            "vnp_ResponseCode": "00",
            "vnp_SecureHash": "invalid_signature",
        }

        query = urllib.parse.urlencode(params)
        response = await client.get(f"/api/v1/payments/vnpay/return?{query}")

    assert response.status_code == 200
    body = response.json()
    assert body["is_valid"] is False
    assert body["txn_ref"] == "EB-INTEGRATION-002"


async def test_vnpay_return_missing_txn_ref(client: AsyncClient) -> None:
    """200 + is_valid=False khi thiếu vnp_TxnRef."""
    with _set_vnp_hash_secret():
        params = {
            "vnp_Amount": "1000000",
            "vnp_ResponseCode": "00",
            "vnp_SecureHash": PaymentService._generate_vnpay_hash(
                {"vnp_Amount": "1000000", "vnp_ResponseCode": "00"}
            ),
        }

        query = urllib.parse.urlencode(params)
        response = await client.get(f"/api/v1/payments/vnpay/return?{query}")

    assert response.status_code == 200
    assert response.json()["is_valid"] is False
    assert response.json()["txn_ref"] == ""


# ==============================================================================
# 3. GET /api/v1/payments/vnpay/ipn (signature, amount, concurrency, failed stock)
# ==============================================================================


def _build_ipn_params(
    *,
    txn_ref: str,
    amount_vnd: Decimal,
    response_code: str = "00",
    transaction_no: str = "14123456",
    bank_code: str = "NCB",
    override_hash: str | None = None,
) -> dict[str, str]:
    """Construct signed VNPay IPN query parameters."""
    params: dict[str, str] = {
        "vnp_TxnRef": txn_ref,
        "vnp_Amount": str(int(amount_vnd * Decimal(100))),
        "vnp_ResponseCode": response_code,
        "vnp_TransactionNo": transaction_no,
        "vnp_BankCode": bank_code,
        "vnp_TmnCode": settings.VNP_TMN_CODE,
        "vnp_PayDate": "20261201215000",
    }
    params["vnp_SecureHash"] = override_hash or PaymentService._generate_vnpay_hash(params)
    return params


async def test_vnpay_ipn_valid_updates_order_and_records_verified_transaction(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
    db_session: AsyncSession,
) -> None:
    """Valid IPN (00) verifies HMAC, marks order PAID, and records verified transaction."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id, quantity=1)
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        order_id = uuid.UUID(order_data["id"])

        params = _build_ipn_params(
            txn_ref=order_data["order_code"],
            amount_vnd=Decimal(str(order_data["total_amount"])),
            response_code="00",
            transaction_no="14998877",
            bank_code="NCB",
        )
        ipn_resp = await client.get(f"/api/v1/payments/vnpay/ipn?{urllib.parse.urlencode(params)}")

    assert ipn_resp.status_code == 200, ipn_resp.text
    assert ipn_resp.json() == {"RspCode": "00", "Message": "Success"}

    db_session.expire_all()
    db_order = await db_session.get(Order, order_id)
    assert db_order is not None
    assert db_order.payment_status == PaymentStatus.PAID
    assert db_order.vnpay_transaction_no == "14998877"
    assert db_order.vnpay_bank_code == "NCB"
    assert db_order.vnpay_pay_date is not None

    tx_result = await db_session.execute(
        select(PaymentTransaction).where(PaymentTransaction.order_id == order_id)
    )
    txs = list(tx_result.scalars().all())
    assert len(txs) == 1
    assert txs[0].is_verified is True
    assert txs[0].vnp_response_code == "00"
    assert txs[0].amount == Decimal("15000.00")


async def test_vnpay_ipn_invalid_signature_returns_97_and_leaves_order_pending(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
    db_session: AsyncSession,
) -> None:
    """Invalid HMAC-SHA512 signature returns RspCode 97 and does not mutate DB."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id, quantity=1)
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        order_id = uuid.UUID(order_data["id"])

        params = _build_ipn_params(
            txn_ref=order_data["order_code"],
            amount_vnd=Decimal(str(order_data["total_amount"])),
            override_hash="deadbeef_tampered_signature",
        )
        ipn_resp = await client.get(f"/api/v1/payments/vnpay/ipn?{urllib.parse.urlencode(params)}")

    assert ipn_resp.status_code == 200
    assert ipn_resp.json()["RspCode"] == "97"

    db_session.expire_all()
    db_order = await db_session.get(Order, order_id)
    assert db_order is not None
    assert db_order.payment_status == PaymentStatus.PENDING

    tx_count = await db_session.scalar(
        select(func.count(PaymentTransaction.id)).where(PaymentTransaction.order_id == order_id)
    )
    assert tx_count == 0


async def test_vnpay_ipn_unknown_order_returns_01(client: AsyncClient) -> None:
    """R-11: Valid signed IPN for unknown vnp_TxnRef returns VNPay official RspCode '01'."""
    with _set_vnp_hash_secret():
        params = _build_ipn_params(
            txn_ref="EB-NONEXISTENT-999999",
            amount_vnd=Decimal("15000"),
            response_code="00",
        )
        ipn_resp = await client.get(f"/api/v1/payments/vnpay/ipn?{urllib.parse.urlencode(params)}")

    assert ipn_resp.status_code == 200
    assert ipn_resp.json() == {"RspCode": "01", "Message": "Order not found"}


async def test_vnpay_ipn_amount_mismatch_returns_04_and_leaves_order_pending(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
    db_session: AsyncSession,
) -> None:
    """Valid signature with wrong vnp_Amount returns RspCode 04 and leaves order PENDING."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id, quantity=1)
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        order_id = uuid.UUID(order_data["id"])

        wrong_amount = Decimal("99000")
        params = _build_ipn_params(
            txn_ref=order_data["order_code"],
            amount_vnd=wrong_amount,
        )
        ipn_resp = await client.get(f"/api/v1/payments/vnpay/ipn?{urllib.parse.urlencode(params)}")

    assert ipn_resp.status_code == 200
    assert ipn_resp.json()["RspCode"] == "04"

    db_session.expire_all()
    db_order = await db_session.get(Order, order_id)
    assert db_order is not None
    assert db_order.payment_status == PaymentStatus.PENDING

    tx_count = await db_session.scalar(
        select(func.count(PaymentTransaction.id)).where(PaymentTransaction.order_id == order_id)
    )
    assert tx_count == 0


async def test_vnpay_ipn_concurrent_requests_idempotent(tmp_path: Path) -> None:
    """Two truly concurrent IPNs for the same txn_ref must not create duplicate payments."""
    db_file = tmp_path / "ipn_concurrency.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        poolclass=NullPool,
        connect_args={"check_same_thread": False, "timeout": 30},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as setup_db:
        merchant = User(
            email="merchant_ipn@ecobite.vn",
            hashed_password="not-used",
            full_name="Merchant IPN",
            role=UserRole.STORE_PARTNER,
        )
        consumer_user = User(
            email="consumer_ipn@ecobite.vn",
            hashed_password="not-used",
            full_name="Consumer IPN",
            role=UserRole.CONSUMER,
        )
        setup_db.add_all([merchant, consumer_user])
        await setup_db.flush()

        store = Store(
            owner_id=merchant.id,
            name="Store IPN Concurrency",
            address="123 Le Loi",
            location="POINT(106.7 10.77)",
            kyc_status=KycStatus.APPROVED,
        )
        setup_db.add(store)
        await setup_db.flush()

        menu_item = MenuItem(
            store_id=store.id,
            name="Banh mi IPN",
            image_url="https://cdn.ecobite.vn/banh-mi.jpg",
            original_price=Decimal("40000.00"),
            category=ItemCategory.BAKERY,
            dietary_type=DietaryType.NON_VEGAN,
        )
        setup_db.add(menu_item)
        await setup_db.flush()

        dish = Dish(
            store_id=store.id,
            menu_item_id=menu_item.id,
            name="Banh mi IPN",
            category=ItemCategory.BAKERY,
            image_url="https://cdn.ecobite.vn/banh-mi.jpg",
            original_price=Decimal("40000.00"),
            rescue_price=Decimal("15000.00"),
            override_discounted_price=Decimal("15000.00"),
            pickup_start_time=datetime_time(0, 0),
            pickup_end_time=datetime_time(23, 59),
            total_quantity=4,
            remaining_quantity=3,
            status=DishStatus.ACTIVE,
            estimated_co2_kg_per_dish=Decimal("2.50"),
        )
        setup_db.add(dish)
        await setup_db.flush()

        from datetime import UTC, datetime, timedelta

        order = Order(
            order_code=f"EB-IPN-{uuid.uuid4().hex[:8].upper()}",
            consumer_id=consumer_user.id,
            store_id=store.id,
            dish_id=dish.id,
            quantity=1,
            unit_price=Decimal("15000.00"),
            total_amount=Decimal("15000.00"),
            payment_method=PaymentMethod.VNPAY,
            payment_status=PaymentStatus.PENDING,
            status=OrderStatus.CONFIRMED,
            co2_saved_kg=Decimal("2.50"),
            green_points_earned=25,
            pickup_deadline=datetime.now(UTC) + timedelta(hours=2),
        )
        setup_db.add(order)
        await setup_db.commit()
        order_id = order.id
        order_code = order.order_code
        total_amount = order.total_amount

    async def _concurrent_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    orig_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _concurrent_get_db

    try:
        with _set_vnp_hash_secret():
            params = _build_ipn_params(
                txn_ref=order_code,
                amount_vnd=total_amount,
                response_code="00",
                transaction_no="14889900",
            )
            query = urllib.parse.urlencode(params)
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as async_client:
                resp1, resp2 = await asyncio.gather(
                    async_client.get(f"/api/v1/payments/vnpay/ipn?{query}"),
                    async_client.get(f"/api/v1/payments/vnpay/ipn?{query}"),
                )

        assert resp1.status_code == 200
        assert resp2.status_code == 200
        rsp_codes = {resp1.json()["RspCode"], resp2.json()["RspCode"]}
        assert "00" in rsp_codes
        assert rsp_codes <= {"00", "02"}

        async with session_factory() as verify_db:
            db_order = await verify_db.get(Order, order_id)
            assert db_order is not None
            assert db_order.payment_status == PaymentStatus.PAID

            tx_count = await verify_db.scalar(
                select(func.count(PaymentTransaction.id)).where(
                    PaymentTransaction.order_id == order_id
                )
            )
            assert tx_count == 1, f"Expected exactly 1 PaymentTransaction, found {tx_count}"
    finally:
        if orig_override is not None:
            app.dependency_overrides[get_db] = orig_override
        else:
            app.dependency_overrides.pop(get_db, None)
        await engine.dispose()


async def test_vnpay_ipn_failed_payment_restores_inventory_once_and_ignores_retry(
    client: AsyncClient,
    store_partner: dict,
    consumer: dict,
    db_session: AsyncSession,
) -> None:
    """Failed IPN (e.g. 24) cancels order and restores stock ONCE; retry does not double-restore."""
    with _set_vnp_hash_secret():
        dish_id = await _create_rescue_dish(client, store_partner)
        dish_uuid = uuid.UUID(dish_id)

        order_resp = await _place_vnpay_order(client, consumer["headers"], dish_id, quantity=2)
        assert order_resp.status_code == 201
        order_data = order_resp.json()
        order_id = uuid.UUID(order_data["id"])

        db_session.expire_all()
        dish_after_order = await db_session.get(Dish, dish_uuid)
        assert dish_after_order is not None
        assert dish_after_order.remaining_quantity == 2

        failed_params = _build_ipn_params(
            txn_ref=order_data["order_code"],
            amount_vnd=Decimal(str(order_data["total_amount"])),
            response_code="24",
            transaction_no="14000024",
        )
        query = urllib.parse.urlencode(failed_params)

        first_ipn = await client.get(f"/api/v1/payments/vnpay/ipn?{query}")
        assert first_ipn.status_code == 200
        assert first_ipn.json()["RspCode"] == "00"

        db_session.expire_all()
        db_order = await db_session.get(Order, order_id)
        db_dish = await db_session.get(Dish, dish_uuid)
        assert db_order is not None
        assert db_order.payment_status == PaymentStatus.FAILED
        assert db_order.status == OrderStatus.CANCELLED
        assert db_dish is not None
        assert db_dish.remaining_quantity == 4

        # Retry the same failed IPN -> must return 02 and NOT restore stock a second time
        retry_ipn = await client.get(f"/api/v1/payments/vnpay/ipn?{query}")
        assert retry_ipn.status_code == 200
        assert retry_ipn.json()["RspCode"] == "02"

        db_session.expire_all()
        db_dish_after_retry = await db_session.get(Dish, dish_uuid)
        assert db_dish_after_retry is not None
        assert db_dish_after_retry.remaining_quantity == 4
