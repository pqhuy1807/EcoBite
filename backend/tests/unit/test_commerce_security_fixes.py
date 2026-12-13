"""Comprehensive regression tests for all 13 Critical & High Backend Commerce fixes."""

from __future__ import annotations

import hashlib
import urllib.parse
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.allergens import EUAllergen
from app.core.config import settings
from app.core.security import create_access_token
from app.core.time import VIETNAM_TZ
from app.db.seed import STORE_SEEDS_DATA
from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.order import Order, OrderStatus, PaymentMethod, PaymentStatus, QRToken
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.repositories import dish_repo, store_repo
from app.repositories.gamification_repo import GamificationRepository
from app.repositories.order_repo import OrderRepository
from app.repositories.payment_repo import PaymentTransactionRepository
from app.schemas.dish import DishBatchItem
from app.schemas.order import OrderCreate
from app.schemas.store import StoreOnboardRequest
from app.services import dish_service, gamification_service, order_service
from app.services.dish_service import DishService
from app.services.menu_service import MenuService
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService
from app.services.qr_service import QRService
from app.services.store_service import StoreService


async def _seed_partner_and_store(
    db: AsyncSession,
    *,
    kyc_status: KycStatus = KycStatus.APPROVED,
) -> tuple[User, Store]:
    suffix = uuid.uuid4().hex[:8]
    partner = User(
        email=f"partner-{suffix}@ecobite.vn",
        hashed_password="not-used",
        full_name="Partner",
        role=UserRole.STORE_PARTNER,
    )
    db.add(partner)
    await db.flush()
    store = Store(
        owner_id=partner.id,
        name=f"Store {suffix}",
        address="123 Nguyễn Huệ, Quận 1, TP.HCM",
        location=store_repo.format_point_wkt(106.700806, 10.776889),
        kyc_status=kyc_status,
    )
    db.add(store)
    await db.commit()
    await db.refresh(store)
    return partner, store


async def _seed_consumer(db: AsyncSession, *, points: int = 0) -> User:
    consumer = User(
        email=f"consumer-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used",
        full_name="Consumer",
        role=UserRole.CONSUMER,
        green_points_balance=points,
    )
    db.add(consumer)
    await db.commit()
    await db.refresh(consumer)
    return consumer


async def _seed_menu_and_dish(
    db: AsyncSession,
    store: Store,
    *,
    base_allergens: list[str] | None = None,
    dish_status: DishStatus = DishStatus.ACTIVE,
    total_quantity: int = 5,
    remaining_quantity: int = 4,
    created_at: datetime | None = None,
) -> tuple[MenuItem, Dish]:
    menu_item = MenuItem(
        store_id=store.id,
        name="Bún thịt nướng đặc biệt",
        category=ItemCategory.NOODLES,
        original_price=Decimal("50000.00"),
        image_url="https://cdn.ecobite.vn/bun.jpg",
        standard_ingredients=["Bún", "Thịt nướng"],
        base_allergens=list(base_allergens or []),
        dietary_type=DietaryType.NON_VEGAN,
    )
    db.add(menu_item)
    await db.flush()
    dish = Dish(
        store_id=store.id,
        menu_item_id=menu_item.id,
        name=menu_item.name,
        category=menu_item.category,
        image_url=menu_item.image_url,
        original_price=menu_item.original_price,
        rescue_price=Decimal("25000.00"),
        rule_discount_price=Decimal("15000.00"),
        pickup_start_time=time(0, 0),
        pickup_end_time=time(23, 59),
        total_quantity=total_quantity,
        remaining_quantity=remaining_quantity,
        status=dish_status,
    )
    if created_at is not None:
        dish.created_at = created_at
    db.add(dish)
    await db.commit()
    await db.refresh(dish)
    return menu_item, dish


# ==============================================================================
# [C1] Seed EWKT SRID=4326 check
# ==============================================================================


def test_seed_stores_all_use_srid_4326_ewkt() -> None:
    """[C1] Tất cả 23 cửa hàng trong seed.py phải có định dạng SRID=4326;POINT(...)."""
    assert len(STORE_SEEDS_DATA) == 23
    for store_seed in STORE_SEEDS_DATA:
        loc = str(store_seed["location"])
        assert loc.startswith("SRID=4326;POINT("), f"Invalid seed location: {loc}"


# ==============================================================================
# [C3-Dish] Base allergen inheritance & deduplication
# ==============================================================================


async def test_dish_build_inherits_and_deduplicates_menu_base_allergens(
    db_session: AsyncSession,
) -> None:
    """[C3-Dish] _build_dish phải kế thừa base_allergens từ MenuItem và không trùng lặp."""
    _, store = await _seed_partner_and_store(db_session)
    menu_item = MenuItem(
        store_id=store.id,
        name="Hủ tiếu hải sản đậu phộng",
        category=ItemCategory.NOODLES,
        original_price=Decimal("60000.00"),
        image_url="https://cdn.ecobite.vn/hutieu.jpg",
        standard_ingredients=["Hủ tiếu", "Tôm", "Đậu phộng"],
        base_allergens=["đậu phộng", "Hải sản", "CustomSeedAllergen"],
        dietary_type=DietaryType.NON_VEGAN,
    )
    db_session.add(menu_item)
    await db_session.commit()

    created = await DishService(db_session).create_surplus_dish(
        menu_item.id,
        {
            "total_quantity": 3,
            "pickup_start_time": time(10, 0),
            "pickup_end_time": time(22, 0),
            "allergens": [
                {
                    "allergen": EUAllergen.PEANUTS.value,
                    "risk_level": "MEDIUM",
                    "source": "INFERRED",
                    "reason": "Merchant override note",
                }
            ],
        },
    )

    allergen_map = {item["allergen"]: item for item in created["allergens"]}
    # Existing dish_data entry takes precedence (keeps MEDIUM / INFERRED)
    assert allergen_map[EUAllergen.PEANUTS.value]["source"] == "INFERRED"
    assert allergen_map[EUAllergen.PEANUTS.value]["risk_level"] == "MEDIUM"
    # Composite "Hải sản" expands into Crustaceans, Molluscs, Fish; custom label preserved
    assert EUAllergen.CRUSTACEANS.value in allergen_map
    assert EUAllergen.MOLLUSCS.value in allergen_map
    assert EUAllergen.FISH.value in allergen_map
    assert "CustomSeedAllergen" in allergen_map
    assert allergen_map[EUAllergen.CRUSTACEANS.value]["source"] == "EXPLICIT"
    assert menu_item.name in allergen_map[EUAllergen.CRUSTACEANS.value]["reason"]
    # No duplicate Peanuts entry
    peanut_entries = [
        item for item in created["allergens"] if item["allergen"] == EUAllergen.PEANUTS.value
    ]
    assert len(peanut_entries) == 1


# ==============================================================================
# [C5] Prevent Store Partner / Admin QR forgery & hide QR on unpaid VNPay
# ==============================================================================


async def test_get_order_detail_hides_qr_from_partner_admin_and_unpaid_vnpay(
    db_session: AsyncSession,
) -> None:
    """[C5] GET /orders/{id} chỉ trả qr_token cho CONSUMER chủ đơn hợp lệ & đã trả VNPay."""
    partner, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session)
    admin = User(
        email=f"admin-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used",
        full_name="Admin",
        role=UserRole.ADMIN,
    )
    db_session.add(admin)
    await db_session.commit()

    _, dish = await _seed_menu_and_dish(db_session, store)
    now_local = datetime.now(VIETNAM_TZ).replace(tzinfo=None)
    service = OrderService(db_session)

    # 1. COD order with valid QR token
    cod_order = await service.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=now_local,
    )
    cod_order.pickup_deadline = datetime.now(UTC) + timedelta(hours=2)
    await db_session.commit()
    await QRService(db_session).generate_order_qr_token(
        cod_order.id, consumer.id, cod_order.pickup_deadline
    )

    consumer_detail = await service.get_order_detail(cod_order.id, consumer)
    partner_detail = await service.get_order_detail(cod_order.id, partner)
    admin_detail = await service.get_order_detail(cod_order.id, admin)

    assert consumer_detail.qr_token is not None
    assert partner_detail.qr_token is None
    assert admin_detail.qr_token is None

    # 2. Unpaid VNPAY order with a QR row still hides qr_token even from owning consumer
    vnpay_order = await service.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.VNPAY),
        now=now_local,
    )
    vnpay_order.pickup_deadline = datetime.now(UTC) + timedelta(hours=2)
    await db_session.commit()
    await QRService(db_session).generate_order_qr_token(
        vnpay_order.id, consumer.id, vnpay_order.pickup_deadline
    )

    unpaid_detail = await service.get_order_detail(vnpay_order.id, consumer)
    assert unpaid_detail.qr_token is None

    vnpay_order.payment_status = PaymentStatus.PAID
    await db_session.commit()
    paid_detail = await service.get_order_detail(vnpay_order.id, consumer)
    assert paid_detail.qr_token is not None


# ==============================================================================
# [C6] Block cancel PAID + VNPay IPN state machine + multi-row PaymentRepo
# ==============================================================================


async def test_cancel_paid_order_is_blocked_at_service_and_repo(
    db_session: AsyncSession,
) -> None:
    """[C6] Đơn đã PAID bị chặn hủy 409 ở cả service và atomic repo cancel_if_allowed."""
    _, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session)
    _, dish = await _seed_menu_and_dish(db_session, store, total_quantity=5, remaining_quantity=5)

    service = OrderService(db_session)
    now_local = datetime.now(VIETNAM_TZ).replace(tzinfo=None)
    order = await service.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=2, payment_method=PaymentMethod.VNPAY),
        now=now_local,
    )
    order.payment_status = PaymentStatus.PAID
    await db_session.commit()

    # Repo-level atomic guard
    repo_result = await OrderRepository(db_session).cancel_if_allowed(
        order.id, (OrderStatus.CONFIRMED, OrderStatus.READY_FOR_PICKUP)
    )
    assert repo_result is None

    # Service-level guard
    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, consumer.id, now=now_local)
    assert exc_info.value.status_code == 409
    assert "đã thanh toán" in str(exc_info.value.detail).lower()

    refreshed_dish = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed_dish is not None
    assert refreshed_dish.remaining_quantity == 3


async def test_vnpay_ipn_rejects_cancelled_or_cod_orders_and_repo_handles_multiple_txs(
    db_session: AsyncSession,
) -> None:
    """[C6] IPN thành công cho đơn CANCELLED hoặc COD trả '02', không đổi PAID; repo không crash."""
    _, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session)
    _, dish = await _seed_menu_and_dish(db_session, store)
    now_local = datetime.now(VIETNAM_TZ).replace(tzinfo=None)
    order_svc = OrderService(db_session)

    cancelled_order = await order_svc.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.VNPAY),
        now=now_local,
    )
    await order_svc.cancel_order(cancelled_order.id, consumer.id, now=now_local)

    cod_order = await order_svc.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=now_local,
    )

    payment_svc = PaymentService(db_session)
    with patch.object(settings, "VNP_HASH_SECRET", "test_secret"):
        for target_order in (cancelled_order, cod_order):
            params = {
                "vnp_TxnRef": target_order.order_code,
                "vnp_Amount": str(int(target_order.total_amount * 100)),
                "vnp_ResponseCode": "00",
                "vnp_TransactionStatus": "00",
                "vnp_TransactionNo": "99887766",
            }
            params["vnp_SecureHash"] = PaymentService._generate_vnpay_hash(params)
            res = await payment_svc.process_vnpay_ipn(params)
            assert res["RspCode"] == "02"
            refreshed = await db_session.get(Order, target_order.id)
            assert refreshed is not None
            assert refreshed.payment_status == PaymentStatus.PENDING

    # Multiple transactions for the same txn_ref must not raise MultipleResultsFound
    pay_repo = PaymentTransactionRepository(db_session)
    tx1 = await pay_repo.create_transaction(
        cancelled_order.id,
        cancelled_order.order_code,
        cancelled_order.total_amount,
        vnp_response_code="24",
    )
    tx2 = await pay_repo.create_transaction(
        cancelled_order.id,
        cancelled_order.order_code,
        cancelled_order.total_amount,
        vnp_response_code="00",
    )
    await pay_repo.verify_transaction(tx1.id)
    await pay_repo.verify_transaction(tx2.id)

    latest = await pay_repo.get_by_txn_ref(cancelled_order.order_code)
    latest_verified = await pay_repo.get_verified_by_txn_ref(cancelled_order.order_code)
    assert latest is not None
    assert latest_verified is not None


# ==============================================================================
# [C7] Blocking locks + Atomic Green Points & Store CO2
# ==============================================================================


async def test_blocking_lock_kwargs_and_atomic_points_and_co2(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """[C7] distributed_lock nhận blocking_timeout=2.0; atomic_add_points & atomic_add_co2."""
    captured_timeouts: list[tuple[str, float]] = []

    @asynccontextmanager
    async def spy_lock(key: str, **kwargs: object) -> AsyncIterator[bool]:
        captured_timeouts.append((key, float(kwargs.get("blocking_timeout_seconds", 0.0))))
        yield True

    monkeypatch.setattr(order_service, "distributed_lock", spy_lock)
    monkeypatch.setattr(dish_service, "distributed_lock", spy_lock)
    monkeypatch.setattr(gamification_service, "distributed_lock", spy_lock)

    partner, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session, points=10)
    _, dish = await _seed_menu_and_dish(db_session, store, total_quantity=5, remaining_quantity=5)

    # Dish quantity update uses blocking lock
    await DishService(db_session).update_dish_quantity(dish.id, 4)
    assert any(k == f"lock:dish:{dish.id}" and t == 2.0 for k, t in captured_timeouts)

    # Atomic points & CO2 helpers
    gam_repo = GamificationRepository(db_session)
    assert await gam_repo.atomic_add_points(consumer.id, 0, commit=True) == 10
    assert await gam_repo.atomic_add_points(consumer.id, 25, commit=True) == 35
    assert await gam_repo.atomic_add_points(consumer.id, -5, commit=True) is None

    await store_repo.atomic_add_co2(db_session, store.id, Decimal("3.50"), commit=True)
    refreshed_store = await store_repo.get_store_by_id(db_session, store.id)
    assert refreshed_store is not None
    assert refreshed_store.total_co2_saved_kg == Decimal("3.50")

    # Full order placement -> QR verify uses blocking lock & atomic updates
    now_local = datetime.now(VIETNAM_TZ).replace(tzinfo=None)
    o_svc = OrderService(db_session)
    order = await o_svc.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=now_local,
    )
    qr_resp = await o_svc.issue_or_get_qr_payload(order.id, consumer, now=now_local)
    await o_svc.verify_and_complete_order(qr_resp.qr_payload, partner, now=now_local)

    assert any(k == f"lock:order:redeem:{order.id}" and t == 2.0 for k, t in captured_timeouts)
    refreshed_consumer = await gam_repo.get_user_by_id(consumer.id)
    assert refreshed_consumer is not None
    assert refreshed_consumer.green_points_balance == 35 + order.green_points_earned


# ==============================================================================
# [H1 + H8] Vietnam TZ & Midnight wrap-around
# ==============================================================================


def test_time_shift_discount_midnight_wrap_and_utc_conversion() -> None:
    """[H1+H8] Khung giờ qua nửa đêm không wrap về 23:45 và tz-aware UTC tự quy đổi giờ VN."""
    # Pickup window 00:00 - 00:30 (< 45 min after midnight): entire window is final rush
    curr, rush, active = DishService.calculate_time_shifted_discount(
        original_price=Decimal("100000"),
        pickup_start_time=time(0, 0),
        pickup_end_time=time(0, 30),
        current_time=time(0, 15),
    )
    assert active is True
    assert curr == Decimal("30000.00")
    assert rush == Decimal("30000.00")

    # 08:30 UTC == 15:30 Vietnam (inside final 45 min of 14:00 - 16:00)
    utc_dt = datetime(2026, 12, 12, 8, 30, tzinfo=UTC)
    curr_utc, _, active_utc = DishService.calculate_time_shifted_discount(
        original_price=Decimal("50000"),
        pickup_start_time=time(14, 0),
        pickup_end_time=time(16, 0),
        current_time=utc_dt,
    )
    assert active_utc is True
    assert curr_utc == Decimal("15000.00")

    # Countdown with tz-aware UTC (08:00 UTC == 15:00 VN -> 15 min before 15:15 rush)
    countdown = DishService.get_countdown_to_final_rush(
        pickup_end_time=time(16, 0),
        current_time=datetime(2026, 12, 12, 8, 0, tzinfo=UTC),
        rush_window_minutes=45,
    )
    assert countdown == 15 * 60


# ==============================================================================
# [H2] KYC enforcement across Order, Menu update/delete, Dish update, Reject deactivates dishes
# ==============================================================================


async def test_kyc_enforcement_across_commerce_flows(db_session: AsyncSession) -> None:
    """[H2] Quán chưa APPROVED bị chặn ở Order/Menu/Dish; REJECTED tự vô hiệu hóa ACTIVE dishes."""
    _, store = await _seed_partner_and_store(db_session, kyc_status=KycStatus.APPROVED)
    consumer = await _seed_consumer(db_session)
    menu_item, dish = await _seed_menu_and_dish(db_session, store)

    # Admin rejects store -> active dish must become INACTIVE
    review_res = await StoreService(db_session).review_store_kyc(
        store.id, decision="REJECTED", reject_reason="Vi phạm ATVSTP"
    )
    assert review_res["kyc_status"] == "REJECTED"

    refreshed_dish = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed_dish is not None
    assert refreshed_dish.status == DishStatus.INACTIVE

    # Re-create an ACTIVE dish on the REJECTED store directly to verify defense in depth
    _, rogue_dish = await _seed_menu_and_dish(db_session, store, dish_status=DishStatus.ACTIVE)

    with pytest.raises(HTTPException) as order_exc:
        await OrderService(db_session).create_rescue_order(
            consumer.id,
            OrderCreate(dish_id=rogue_dish.id, quantity=1, payment_method=PaymentMethod.COD),
            now=datetime.now(VIETNAM_TZ).replace(tzinfo=None),
        )
    assert order_exc.value.status_code == 403

    with pytest.raises(HTTPException) as menu_upd_exc:
        await MenuService(db_session).update_menu_item(menu_item.id, {"name": "Blocked"})
    assert menu_upd_exc.value.status_code == 403

    with pytest.raises(HTTPException) as menu_del_exc:
        await MenuService(db_session).delete_menu_item(menu_item.id)
    assert menu_del_exc.value.status_code == 403

    with pytest.raises(HTTPException) as dish_qty_exc:
        await DishService(db_session).update_dish_quantity(rogue_dish.id, 1)
    assert dish_qty_exc.value.status_code == 403


# ==============================================================================
# [H3] VNPay v2.1.0 Signature & Protocol Hardening
# ==============================================================================


async def test_vnpay_v21_protocol_and_signature_hardening(db_session: AsyncSession) -> None:
    """[H3] Không gửi vnp_BankCode rỗng, 503 khi thiếu secret, verify case-insensitive & TmnCode."""
    _, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session)
    _, dish = await _seed_menu_and_dish(db_session, store)
    now_local = datetime.now(VIETNAM_TZ).replace(tzinfo=None)
    order = await OrderService(db_session).create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.VNPAY),
        now=now_local,
    )
    payment_svc = PaymentService(db_session)

    # Missing secret -> 503 instead of raw ValueError
    with patch.object(settings, "VNP_HASH_SECRET", ""):
        with pytest.raises(HTTPException) as exc_503:
            await payment_svc.create_vnpay_payment_url(
                order_id=str(order.id),
                consumer_id=str(consumer.id),
                client_ip="127.0.0.1",
            )
        assert exc_503.value.status_code == 503

    # Empty bank_code omitted; generated URL hash verifies with non-vnp_ extras & uppercase hex
    with patch.object(settings, "VNP_HASH_SECRET", "test_secret"):
        res = await payment_svc.create_vnpay_payment_url(
            order_id=str(order.id),
            consumer_id=str(consumer.id),
            client_ip="127.0.0.1",
            bank_code="",
        )
        assert "vnp_BankCode" not in res["payment_url"]
        raw_qs = urllib.parse.parse_qs(urllib.parse.urlparse(res["payment_url"]).query)
        parsed_qs = {k: v[0] for k, v in raw_qs.items()}
        parsed_qs["utm_source"] = "ignored_non_vnp_param"
        parsed_qs["vnp_SecureHash"] = parsed_qs["vnp_SecureHash"].upper()
        assert PaymentService._verify_vnpay_ipn_signature(parsed_qs) is True

        # Non-numeric vnp_Amount -> RspCode 04 (no crash)
        bad_amt_params = {
            "vnp_TxnRef": order.order_code,
            "vnp_Amount": "NOT_A_NUMBER",
            "vnp_ResponseCode": "00",
        }
        bad_amt_params["vnp_SecureHash"] = PaymentService._generate_vnpay_hash(bad_amt_params)
        bad_amt_res = await payment_svc.process_vnpay_ipn(bad_amt_params)
        assert bad_amt_res["RspCode"] == "04"

        # Mismatched vnp_TmnCode when settings.VNP_TMN_CODE is set -> RspCode 97
        with patch.object(settings, "VNP_TMN_CODE", "REAL_TMN"):
            bad_tmn_params = {
                "vnp_TxnRef": order.order_code,
                "vnp_TmnCode": "WRONG_TMN",
                "vnp_Amount": str(int(order.total_amount * 100)),
                "vnp_ResponseCode": "00",
            }
            bad_tmn_params["vnp_SecureHash"] = PaymentService._generate_vnpay_hash(bad_tmn_params)
            bad_tmn_res = await payment_svc.process_vnpay_ipn(bad_tmn_params)
            assert bad_tmn_res["RspCode"] == "97"

        # vnp_ResponseCode=00 & vnp_TransactionStatus=02 -> failed payment & cancels order
        mismatch_status_params = {
            "vnp_TxnRef": order.order_code,
            "vnp_Amount": str(int(order.total_amount * 100)),
            "vnp_ResponseCode": "00",
            "vnp_TransactionStatus": "02",
        }
        mismatch_status_params["vnp_SecureHash"] = PaymentService._generate_vnpay_hash(
            mismatch_status_params
        )
        failed_res = await payment_svc.process_vnpay_ipn(mismatch_status_params)
        assert failed_res["RspCode"] == "00"
        assert "failed" in failed_res["Message"].lower()
        refreshed = await db_session.get(Order, order.id)
        assert refreshed is not None
        assert refreshed.payment_status == PaymentStatus.FAILED
        assert refreshed.status == OrderStatus.CANCELLED


# ==============================================================================
# [H4] Same-day dish expiry & expired order VNPay URL guard
# ==============================================================================


async def test_previous_day_dish_rejected_and_expired_order_vnpay_returns_410(
    db_session: AsyncSession,
) -> None:
    """[H4] Món từ ngày trước bị chặn 409 khi đặt; đơn quá hạn bị chặn 410 khi tạo VNPay URL."""
    _, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session)
    yesterday_utc = datetime.now(UTC) - timedelta(days=2)
    _, stale_dish = await _seed_menu_and_dish(db_session, store, created_at=yesterday_utc)

    with pytest.raises(HTTPException) as stale_exc:
        await OrderService(db_session).create_rescue_order(
            consumer.id,
            OrderCreate(dish_id=stale_dish.id, quantity=1, payment_method=PaymentMethod.COD),
            now=datetime.now(VIETNAM_TZ).replace(tzinfo=None),
        )
    assert stale_exc.value.status_code == 409
    assert "ngày trước" in str(stale_exc.value.detail).lower()

    # Expired order rejected with 410 when creating VNPay URL
    _, fresh_dish = await _seed_menu_and_dish(db_session, store)
    order = await OrderService(db_session).create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=fresh_dish.id, quantity=1, payment_method=PaymentMethod.VNPAY),
        now=datetime.now(VIETNAM_TZ).replace(tzinfo=None),
    )
    order.pickup_deadline = datetime.now(UTC) - timedelta(minutes=5)
    await db_session.commit()

    with patch.object(settings, "VNP_HASH_SECRET", "test_secret"):
        with pytest.raises(HTTPException) as expired_exc:
            await PaymentService(db_session).create_vnpay_payment_url(
                order_id=str(order.id),
                consumer_id=str(consumer.id),
                client_ip="127.0.0.1",
            )
        assert expired_exc.value.status_code == 410


# ==============================================================================
# [H6 + H14-Backend] Strict onboarding validation & XSS URL scheme blocking
# ==============================================================================


async def test_store_onboard_strict_coords_and_url_scheme_validation(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """[H6+H14] Chặn onboard thiếu GPS, tọa độ lỗi và URL javascript:/data: XSS."""
    partner, _ = await _seed_partner_and_store(db_session)
    headers = {"Authorization": f"Bearer {create_access_token(partner.id)}"}

    # Missing coordinates at HTTP endpoint -> 422
    no_coords = await client.post(
        "/api/v1/stores/onboard",
        json={"name": "Quán Thiếu GPS", "address": "123 Nguyễn Huệ, Q.1"},
        headers=headers,
    )
    assert no_coords.status_code == 422

    # javascript: XSS URL rejected by schema & HTTP endpoint -> 422
    xss_resp = await client.post(
        "/api/v1/stores/onboard",
        json={
            "name": "Quán XSS",
            "address": "123 Nguyễn Huệ, Q.1",
            "latitude": 10.77,
            "longitude": 106.70,
            "kyc_license_url": "javascript:alert(1)",
        },
        headers=headers,
    )
    assert xss_resp.status_code == 422

    with pytest.raises(ValidationError):
        StoreOnboardRequest(
            name="Quán Bad Avatar",
            address="123 Nguyễn Huệ, Q.1",
            latitude=10.77,
            longitude=106.70,
            avatar_url="data:text/html,<script>alert(1)</script>",
        )

    # Service-level checks: missing coords -> 422, non-numeric -> 400, bad URL -> 422
    svc = StoreService(db_session)
    with pytest.raises(HTTPException) as missing_exc:
        await svc.onboard_store(partner.id, {"name": "Quán A", "address": "123 Lê Lợi, Q.1"})
    assert missing_exc.value.status_code == 422

    with pytest.raises(HTTPException) as bad_num_exc:
        await svc.onboard_store(
            partner.id,
            {"name": "Quán A", "address": "123 Lê Lợi, Q.1", "latitude": "abc", "longitude": 106.7},
        )
    assert bad_num_exc.value.status_code == 400

    with pytest.raises(HTTPException) as bad_url_exc:
        await svc.onboard_store(
            partner.id,
            {
                "name": "Quán A",
                "address": "123 Lê Lợi, Q.1",
                "latitude": 10.77,
                "longitude": 106.70,
                "kyc_license_url": "javascript:alert(1)",
            },
        )
    assert bad_url_exc.value.status_code == 422


# ==============================================================================
# [H7] Inventory races: no resurrecting EXPIRED/INACTIVE, capped increment, batch validation
# ==============================================================================


async def test_inventory_guards_no_resurrection_capped_restore_and_batch_validation(
    db_session: AsyncSession,
) -> None:
    """[H7] Không hồi sinh EXPIRED/INACTIVE, hoàn kho chặn trần total_quantity, chặn batch vượt."""
    _, store = await _seed_partner_and_store(db_session)
    menu_item, expired_dish = await _seed_menu_and_dish(
        db_session, store, dish_status=DishStatus.EXPIRED, total_quantity=5, remaining_quantity=0
    )
    _, inactive_dish = await _seed_menu_and_dish(
        db_session, store, dish_status=DishStatus.INACTIVE, total_quantity=5, remaining_quantity=0
    )

    svc = DishService(db_session)
    for blocked in (expired_dish, inactive_dish):
        with pytest.raises(HTTPException) as exc_info:
            await svc.update_dish_quantity(blocked.id, 3)
        assert exc_info.value.status_code == 409

    # atomic_increment_quantity caps at total_quantity
    _, active_dish = await _seed_menu_and_dish(
        db_session, store, total_quantity=5, remaining_quantity=4
    )
    restored = await dish_repo.atomic_increment_quantity(db_session, active_dish.id, 10)
    assert restored is not None
    assert restored.remaining_quantity == 5

    # DishBatchItem rejects remaining_quantity > quantity
    with pytest.raises(ValidationError):
        DishBatchItem(menu_item_id=menu_item.id, quantity=3, remaining_quantity=5)

    # DishService._build_dish rejects remaining_quantity > total_quantity
    with pytest.raises(HTTPException) as build_exc:
        DishService._build_dish(
            menu_item,
            {"total_quantity": 3, "remaining_quantity": 5},
            time(10, 0),
            time(12, 0),
            None,
        )
    assert build_exc.value.status_code == 422


# ==============================================================================
# [H9-QR] Enforce QR_TOKEN_VALIDITY_MINUTES TTL, rotation, and concurrent 409 idempotency
# ==============================================================================


async def test_qr_ttl_cap_rotation_and_concurrent_409_idempotency(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """[H9-QR] Giới hạn TTL theo QR_TOKEN_VALIDITY_MINUTES, xoay khi hết hạn & idempotent 409."""
    _, store = await _seed_partner_and_store(db_session)
    consumer = await _seed_consumer(db_session)
    _, dish = await _seed_menu_and_dish(db_session, store)
    now_local = datetime.now(VIETNAM_TZ).replace(tzinfo=None)
    o_svc = OrderService(db_session)

    order = await o_svc.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=now_local,
    )
    now_utc = datetime(2026, 12, 12, 10, 0, 0, tzinfo=UTC)
    order.pickup_deadline = now_utc + timedelta(hours=5)
    await db_session.commit()

    # 1. TTL capped at QR_TOKEN_VALIDITY_MINUTES (e.g. 30 min < 5 hours pickup_deadline)
    monkeypatch.setattr(settings, "QR_TOKEN_VALIDITY_MINUTES", 30)
    qr1 = await o_svc.issue_or_get_qr_payload(order.id, consumer, now=now_utc)
    assert qr1.expires_at == now_utc + timedelta(minutes=30)

    # 2. After 31 minutes (QR expired, but pickup_deadline still 4h+ away) -> rotates fresh nonce
    later_utc = now_utc + timedelta(minutes=31)
    qr2 = await o_svc.issue_or_get_qr_payload(order.id, consumer, now=later_utc)
    assert qr2.nonce != qr1.nonce
    assert qr2.expires_at == later_utc + timedelta(minutes=30)
    assert qr2.qr_payload != qr1.qr_payload

    # Verified payload works and old hash is replaced
    stored = await QRService(db_session).get_qr_token_by_order_id(order.id)
    assert stored is not None
    raw_sig2 = urllib.parse.parse_qs(urllib.parse.urlparse(qr2.qr_payload).query)["sig"][0]
    assert stored.token_hash == hashlib.sha256(raw_sig2.encode("utf-8")).hexdigest()

    # 3. Concurrent first-time generation race: simulate generate_order_qr_token raising 409
    order_b = await o_svc.create_rescue_order(
        consumer.id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=now_local,
    )
    order_b.pickup_deadline = now_utc + timedelta(hours=5)
    await db_session.commit()

    # Winner creates the token behind the scenes while loser's initial lookup returned None
    winner_payload = await QRService(db_session).generate_order_qr_token(
        order_b.id, consumer.id, now_utc + timedelta(minutes=30)
    )
    existing_winner = await QRService(db_session).get_qr_token_by_order_id(order_b.id)
    assert isinstance(existing_winner, QRToken)

    calls = 0
    real_get_by_order_id = o_svc.qr_tokens.get_by_order_id

    async def raced_get_by_order_id(oid: uuid.UUID) -> QRToken | None:
        nonlocal calls
        calls += 1
        if calls == 1:
            return None  # Simulate race before winner committed
        return await real_get_by_order_id(oid)

    monkeypatch.setattr(o_svc.qr_tokens, "get_by_order_id", raced_get_by_order_id)
    monkeypatch.setattr(
        QRService,
        "generate_order_qr_token",
        AsyncMock(side_effect=HTTPException(status_code=409, detail="Duplicate")),
    )

    loser_qr = await o_svc.issue_or_get_qr_payload(order_b.id, consumer, now=now_utc)
    assert loser_qr.qr_payload == winner_payload
    assert loser_qr.nonce == existing_winner.nonce
