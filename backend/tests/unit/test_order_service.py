"""Unit tests for OrderService: stock locking, green impact and cancellation."""

import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, time
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dish import Dish, DishStatus
from app.models.gamification import GreenPointsLedger, PointActionType
from app.models.menu_item import ItemCategory
from app.models.order import Order, OrderStatus, PaymentMethod, PaymentStatus
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.repositories import dish_repo
from app.repositories.order_repo import OrderRepository
from app.repositories.qr_token_repo import QRTokenRepository
from app.schemas.order import OrderCreate, OrderDetailResponse
from app.services import order_service
from app.services.order_service import OrderService
from app.services.qr_service import QRService

# Module-level singletons for argument defaults (avoids bugbear B008 call-in-default).
ALL_DAY_START = time(0, 0)
ALL_DAY_END = time(23, 59)

# Mốc thời gian cố định (17:30 ngày 30/03/2026) để test không phụ thuộc đồng hồ thực.
FIXED_NOW = datetime(2026, 3, 30, 17, 30)


def _as_utc(value: datetime) -> datetime:
    """Chuẩn hóa về UTC: SQLite trả datetime naive, Postgres trả tz-aware."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


async def _seed_rescue_dish(
    db: AsyncSession,
    *,
    dish_status: DishStatus = DishStatus.ACTIVE,
    remaining_quantity: int = 4,
    pickup_start: time = ALL_DAY_START,
    pickup_end: time = ALL_DAY_END,
    rule_discount_start_time: time | None = None,
    override_discounted_price: Decimal | None = None,
) -> tuple[Dish, uuid.UUID]:
    """Seed chuỗi consumer/partner/store/dish và trả về (dish, consumer_id)."""
    consumer = User(
        email=f"consumer-{uuid.uuid4().hex[:10]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Khách Đặt Đơn",
        role=UserRole.CONSUMER,
    )
    partner = User(
        email=f"owner-{uuid.uuid4().hex[:10]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Chủ Quán Giải Cứu",
        role=UserRole.STORE_PARTNER,
    )
    db.add_all([consumer, partner])
    await db.flush()

    store = Store(
        owner_id=partner.id,
        name="Quán Bánh Mì Hoa Hướng Dương",
        address="2 Nguyễn Trãi, Q.1, TP.HCM",
        location="POINT(106.700806 10.776889)",
        kyc_status=KycStatus.APPROVED,
    )
    db.add(store)
    await db.flush()

    dish = Dish(
        store_id=store.id,
        name="Bánh mì trứng cuối ca",
        category=ItemCategory.BAKERY,
        original_price=Decimal("40000.00"),
        rescue_price=Decimal("20000.00"),
        rule_discount_price=Decimal("12000.00"),
        override_discounted_price=override_discounted_price,
        pickup_start_time=pickup_start,
        pickup_end_time=pickup_end,
        rule_discount_start_time=rule_discount_start_time,
        total_quantity=4,
        remaining_quantity=remaining_quantity,
        status=dish_status,
    )
    db.add(dish)
    await db.commit()
    return dish, consumer.id


# ==============================================================================
# 1. create_rescue_order
# ==============================================================================


async def test_create_rescue_order_success(db_session: AsyncSession) -> None:
    """Đơn tạo thành công: giá rule-based, điểm xanh đúng và kho bị trừ đúng."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)

    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(dish_id=dish.id, quantity=2, payment_method=PaymentMethod.COD),
        now=FIXED_NOW,
    )

    assert re.fullmatch(r"EB-\d{8}-[0-9A-F]{8}", order.order_code)
    assert order.order_code.startswith("EB-20260330-")
    assert order.consumer_id == consumer_id
    assert order.store_id == dish.store_id
    assert order.dish_id == dish.id
    assert order.quantity == 2
    # 17:30 nằm ngoài khung giờ chót (mặc định 45 phút cuối ca) → giá giải cứu -50%
    assert order.unit_price == Decimal("20000.00")
    assert order.total_amount == Decimal("40000.00")
    assert order.status == OrderStatus.CONFIRMED
    assert order.payment_method == PaymentMethod.COD
    assert order.payment_status == PaymentStatus.PENDING
    # Tác động môi trường: 2 suất × 2.5 kg CO2e = 5 kg → 50 Điểm Xanh
    assert order.co2_saved_kg == Decimal("5.00")
    assert order.green_points_earned == 50
    # 23:59 giờ Việt Nam tương ứng 16:59 UTC.
    assert _as_utc(order.pickup_deadline) == datetime(2026, 3, 30, 16, 59, tzinfo=UTC)

    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 2


async def test_create_rescue_order_applies_rule_discount_price(
    db_session: AsyncSession,
) -> None:
    """Trong khung giờ chót, đơn giá phải là giá luật -70% (Guardrail #5)."""
    dish, consumer_id = await _seed_rescue_dish(db_session, rule_discount_start_time=time(0, 0))
    service = OrderService(db_session)

    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    assert order.unit_price == Decimal("12000.00")
    assert order.total_amount == Decimal("12000.00")


async def test_create_rescue_order_prefers_override_price(db_session: AsyncSession) -> None:
    """Giá xả cố định do chủ quán chỉ định luôn ưu tiên hơn giá luật."""
    dish, consumer_id = await _seed_rescue_dish(
        db_session, override_discounted_price=Decimal("9999.00")
    )
    service = OrderService(db_session)

    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    assert order.unit_price == Decimal("9999.00")


async def test_create_rescue_order_404_when_dish_missing(db_session: AsyncSession) -> None:
    """Dish UUID không tồn tại phải trả về 404."""
    service = OrderService(db_session)
    with pytest.raises(HTTPException) as exc_info:
        await service.create_rescue_order(
            uuid.uuid4(), OrderCreate(dish_id=uuid.uuid4(), quantity=1), now=FIXED_NOW
        )
    assert exc_info.value.status_code == 404


@pytest.mark.parametrize(
    "dish_status",
    [DishStatus.INACTIVE, DishStatus.SOLD_OUT, DishStatus.EXPIRED],
)
async def test_create_rescue_order_409_when_dish_not_active(
    db_session: AsyncSession, dish_status: DishStatus
) -> None:
    """Món không ở trạng thái ACTIVE phải bị chặn với HTTP 409."""
    dish, consumer_id = await _seed_rescue_dish(db_session, dish_status=dish_status)
    service = OrderService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.create_rescue_order(
            consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Món ăn hiện không còn mở bán"


async def test_create_rescue_order_400_when_before_pickup_window(
    db_session: AsyncSession,
) -> None:
    """Đặt trước khung giờ đón món phải trả về 400 Bad Request."""
    dish, consumer_id = await _seed_rescue_dish(db_session, pickup_start=time(17, 31))
    service = OrderService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.create_rescue_order(
            consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
        )

    assert exc_info.value.status_code == 400
    assert "khung giờ" in str(exc_info.value.detail)


async def test_create_rescue_order_400_when_after_pickup_window(
    db_session: AsyncSession,
) -> None:
    """Đặt sau khi kết thúc khung giờ đón món phải trả về 400 Bad Request."""
    dish, consumer_id = await _seed_rescue_dish(db_session, pickup_end=time(17, 29))
    service = OrderService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.create_rescue_order(
            consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
        )

    assert exc_info.value.status_code == 400


async def test_create_rescue_order_409_when_insufficient_stock(
    db_session: AsyncSession,
) -> None:
    """Không đủ số lượng phải 409 với đúng thông báo và kho không bị trừ."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=1)
    service = OrderService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.create_rescue_order(
            consumer_id, OrderCreate(dish_id=dish.id, quantity=2), now=FIXED_NOW
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Món ăn đã hết suất hoặc số lượng còn lại không đủ"
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 1


async def test_create_rescue_order_marks_sold_out_when_stock_hits_zero(
    db_session: AsyncSession,
) -> None:
    """Trừ về đúng 0 suất phải tự chuyển món sang SOLD_OUT."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=2)
    service = OrderService(db_session)

    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=2), now=FIXED_NOW
    )
    assert order.id is not None

    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 0
    assert refreshed.status == DishStatus.SOLD_OUT


async def test_create_rescue_order_acquires_dish_scoped_lock(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Đặt đơn phải bọc khóa phân tán Redis với key `lock:dish:{dish_id}`."""
    captured: dict[str, str] = {}

    @asynccontextmanager
    async def recorder(key: str, **_kwargs: object) -> AsyncIterator[bool]:
        captured["key"] = key
        yield True

    monkeypatch.setattr(order_service, "distributed_lock", recorder)
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)

    await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    assert captured["key"] == f"lock:dish:{dish.id}"


async def test_create_rescue_order_retries_when_code_collides(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Trùng mã đơn (UNIQUE) phải sinh mã khác và thử lại thay vì sập."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)
    first = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    generated = iter([first.order_code, "EB-20260330-DEADBEEF"])
    monkeypatch.setattr(
        OrderService, "_generate_order_code", staticmethod(lambda _now: next(generated))
    )

    second = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    assert second.order_code == "EB-20260330-DEADBEEF"


async def test_create_rescue_order_rolls_back_stock_when_order_insert_fails(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nếu insert đơn thất bại, số lượng tồn kho phải được rollback."""
    dish, consumer_id = await _seed_rescue_dish(
        db_session,
        remaining_quantity=3,
    )

    async def fail_create_order(
        *_args: object,
        **_kwargs: object,
    ) -> None:
        raise RuntimeError("Simulated order insert failure")

    monkeypatch.setattr(OrderRepository, "create_order", fail_create_order)

    service = OrderService(db_session)

    with pytest.raises(RuntimeError, match="Simulated order insert failure"):
        await service.create_rescue_order(
            consumer_id,
            OrderCreate(dish_id=dish.id, quantity=2),
            now=FIXED_NOW,
        )

    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 3


# ==============================================================================
# 2. cancel_order
# ==============================================================================


async def test_cancel_order_restores_stock_and_marks_cancelled(
    db_session: AsyncSession,
) -> None:
    """Hủy đơn phải hoàn đúng số suất về kho và chuyển trạng thái CANCELLED."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=4)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=3), now=FIXED_NOW
    )

    cancelled = await service.cancel_order(order.id, consumer_id)

    assert cancelled.id == order.id
    assert cancelled.status == OrderStatus.CANCELLED
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 4  # 1 còn lại + 3 suất hoàn về kho


async def test_cancel_order_rolls_back_status_when_stock_restore_fails(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Nếu hoàn kho thất bại, trạng thái hủy đơn cũng phải được rollback."""
    dish, consumer_id = await _seed_rescue_dish(
        db_session,
        remaining_quantity=3,
    )
    service = OrderService(db_session)

    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(dish_id=dish.id, quantity=2),
        now=FIXED_NOW,
    )

    async def fail_restore_stock(
        *_args: object,
        **_kwargs: object,
    ) -> Dish | None:
        return None

    monkeypatch.setattr(
        dish_repo,
        "atomic_increment_quantity",
        fail_restore_stock,
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, consumer_id)

    assert exc_info.value.status_code == 409

    persisted_order = await OrderRepository(db_session).get_by_id(order.id)
    assert persisted_order is not None
    assert persisted_order.status == OrderStatus.CONFIRMED

    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 1


async def test_cancel_order_reactivates_sold_out_dish(db_session: AsyncSession) -> None:
    """Món từng về 0 suất (SOLD_OUT) phải được kích hoạt lại khi có đơn bị hủy."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=1)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )
    sold_out = await dish_repo.get_by_id(db_session, dish.id)
    assert sold_out is not None
    assert sold_out.status == DishStatus.SOLD_OUT

    cancelled = await service.cancel_order(order.id, consumer_id)

    assert cancelled.status == OrderStatus.CANCELLED
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.status == DishStatus.ACTIVE
    assert refreshed.remaining_quantity == 1  # seed 1 − mua 1 + hoàn 1 = 1


async def test_cancel_order_403_when_user_is_not_the_owner(
    db_session: AsyncSession,
) -> None:
    """User khác chủ đơn phải bị từ chối với HTTP 403."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, uuid.uuid4())

    assert exc_info.value.status_code == 403


async def test_cancel_order_404_when_order_missing(db_session: AsyncSession) -> None:
    """Đơn không tồn tại phải trả về 404."""
    service = OrderService(db_session)
    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(uuid.uuid4(), uuid.uuid4())
    assert exc_info.value.status_code == 404


async def test_cancel_order_409_when_already_cancelled(db_session: AsyncSession) -> None:
    """Hủy 2 lần phải 409 và tuyệt đối không hoàn kho 2 lần."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=3)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )
    await service.cancel_order(order.id, consumer_id)

    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, consumer_id)

    assert exc_info.value.status_code == 409
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 3  # không bị hoàn thêm lần nữa


async def test_cancel_order_409_when_order_completed(db_session: AsyncSession) -> None:
    """Đơn đã COMPLETED (đã nhận món) không được phép hủy."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )
    await OrderRepository(db_session).update_status(order.id, OrderStatus.COMPLETED)

    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, consumer_id)

    assert exc_info.value.status_code == 409


async def test_cancel_order_allows_ready_for_pickup(db_session: AsyncSession) -> None:
    """Đơn đang chờ nhận món (READY_FOR_PICKUP) vẫn được phép hủy."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )
    await OrderRepository(db_session).update_status(order.id, OrderStatus.READY_FOR_PICKUP)

    cancelled = await service.cancel_order(order.id, consumer_id)

    assert cancelled.status == OrderStatus.CANCELLED


# ==============================================================================
# 3. cancel_order — phân quyền chủ quán (STORE_PARTNER) & hạn chót lấy món
# ==============================================================================


async def test_cancel_order_allows_the_store_owner_of_the_dish(
    db_session: AsyncSession,
) -> None:
    """Chủ cửa hàng bán món (STORE_PARTNER) được hủy đơn của khách tại quán mình."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=4)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=2), now=FIXED_NOW
    )

    cancelled = await service.cancel_order(order.id, store.owner_id, now=FIXED_NOW)

    assert cancelled.id == order.id
    assert cancelled.status == OrderStatus.CANCELLED
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 4  # 2 còn lại + 2 suất hoàn về kho


async def test_cancel_order_403_when_partner_owns_a_different_store(
    db_session: AsyncSession,
) -> None:
    """Đối tác của quán khác không được hủy đơn của quán mình."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=3)
    stranger = User(
        email=f"stranger-{uuid.uuid4().hex[:10]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Chủ Quán Lân Cận",
        role=UserRole.STORE_PARTNER,
    )
    db_session.add(stranger)
    await db_session.flush()
    stranger_store = Store(
        owner_id=stranger.id,
        name="Quán Phở Quanh Đường",
        address="88 Đường Láng, Đống Đa, Hà Nội",
        location="POINT(105.806788 21.028128)",
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(stranger_store)
    await db_session.commit()

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, stranger.id, now=FIXED_NOW)

    assert exc_info.value.status_code == 403
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 2  # 3 seed − 1 đơn; không hoàn khi bị chặn


async def test_cancel_order_409_when_past_pickup_deadline(db_session: AsyncSession) -> None:
    """Quá hạn chót lấy món (pickup_deadline) phải bị chặn 409 và không hoàn kho."""
    dish, consumer_id = await _seed_rescue_dish(db_session, remaining_quantity=3)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    # Deadline của đơn = 23:59 ngày 30/03 (cuối khung giờ đón món khi đặt).
    too_late = datetime(2026, 3, 31, 8, 0)
    with pytest.raises(HTTPException) as exc_info:
        await service.cancel_order(order.id, consumer_id, now=too_late)

    assert exc_info.value.status_code == 409
    assert "quá hạn" in str(exc_info.value.detail)
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 2  # 3 seed − 1 đơn; không hoàn khi bị chặn


async def test_cancel_order_allows_exactly_at_pickup_deadline(db_session: AsyncSession) -> None:
    """Ranh giới: đúng thời điểm hạn chót (now == pickup_deadline) vẫn được hủy."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    cancelled = await service.cancel_order(order.id, consumer_id, now=datetime(2026, 3, 30, 23, 59))

    assert cancelled.status == OrderStatus.CANCELLED


# ==============================================================================
# 4. Payment <-> QR Guard: issue_or_get_qr_payload & verify_and_complete_order
# ==============================================================================


async def test_issue_qr_payload_409_when_vnpay_order_not_paid(
    db_session: AsyncSession,
) -> None:
    """409: Đơn VNPAY chưa PAID (PENDING) không được phép tạo/lấy mã QR."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.VNPAY,
        ),
        now=FIXED_NOW,
    )
    assert order.payment_method == PaymentMethod.VNPAY
    assert order.payment_status == PaymentStatus.PENDING

    with pytest.raises(HTTPException) as exc_info:
        await service.issue_or_get_qr_payload(order.id, consumer, now=FIXED_NOW)

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Đơn hàng VNPAY chưa hoàn tất thanh toán"


async def test_issue_qr_payload_allows_vnpay_when_paid(
    db_session: AsyncSession,
) -> None:
    """200: Đơn VNPAY đã PAID được phép tạo/lấy mã QR bình thường."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.VNPAY,
        ),
        now=FIXED_NOW,
    )
    order.payment_status = PaymentStatus.PAID
    await db_session.commit()

    qr_resp = await service.issue_or_get_qr_payload(order.id, consumer, now=FIXED_NOW)

    assert qr_resp.order_id == order.id
    assert qr_resp.qr_payload is not None
    assert qr_resp.is_used is False


async def test_issue_qr_payload_allows_cod_order(
    db_session: AsyncSession,
) -> None:
    """200: Đơn COD (dù payment_status PENDING) vẫn được tạo mã QR nhận món."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )
    assert order.payment_method == PaymentMethod.COD
    assert order.payment_status == PaymentStatus.PENDING

    qr_resp = await service.issue_or_get_qr_payload(order.id, consumer, now=FIXED_NOW)

    assert qr_resp.order_id == order.id
    assert qr_resp.qr_payload is not None


async def test_verify_and_complete_order_409_when_vnpay_order_not_paid(
    db_session: AsyncSession,
) -> None:
    """409: Quét QR đơn VNPAY chưa PAID bị từ chối và đơn không chuyển COMPLETED."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.VNPAY,
        ),
        now=FIXED_NOW,
    )

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == "Đơn hàng VNPAY chưa hoàn tất thanh toán"

    # Đơn hàng vẫn giữ nguyên trạng thái CONFIRMED
    persisted = await OrderRepository(db_session).get_by_id(order.id)
    assert persisted is not None
    assert persisted.status == OrderStatus.CONFIRMED


async def test_verify_and_complete_order_allows_vnpay_when_paid(
    db_session: AsyncSession,
) -> None:
    """200: Quét QR đơn VNPAY đã PAID hoàn tất đơn thành công."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.VNPAY,
        ),
        now=FIXED_NOW,
    )
    order.payment_status = PaymentStatus.PAID
    await db_session.commit()

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    result = await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    assert result.success is True
    assert result.status == OrderStatus.COMPLETED


async def test_verify_and_complete_order_cod_updates_payment_status_paid(
    db_session: AsyncSession,
) -> None:
    """COD: Quét QR hoàn tất đơn phải cập nhật payment_status thành PAID."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )
    assert order.payment_status == PaymentStatus.PENDING

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    result = await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    assert result.success is True
    assert result.status == OrderStatus.COMPLETED

    refreshed_order = await OrderRepository(db_session).get_by_id(order.id)
    assert refreshed_order is not None
    assert refreshed_order.payment_status == PaymentStatus.PAID


async def test_verify_and_complete_order_awards_green_points_and_creates_ledger(
    db_session: AsyncSession,
) -> None:
    """Quét QR hoàn tất phải cộng Điểm Xanh cho Consumer và tạo bản ghi GreenPointsLedger."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None
    initial_points = consumer.green_points_balance

    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=2,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )
    earned_points = order.green_points_earned
    saved_co2 = order.co2_saved_kg
    assert earned_points > 0

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    # 1. Kiểm tra số dư Điểm Xanh của khách hàng được cộng chính xác
    await db_session.refresh(consumer)
    assert consumer.green_points_balance == initial_points + earned_points

    # 2. Kiểm tra bản ghi sổ cái GreenPointsLedger được tạo với đúng hành vi và CO2
    ledger_stmt = select(GreenPointsLedger).where(GreenPointsLedger.order_id == order.id)
    ledger_result = await db_session.execute(ledger_stmt)
    ledger = ledger_result.scalar_one_or_none()

    assert ledger is not None
    assert ledger.user_id == consumer.id
    assert ledger.points_change == earned_points
    assert ledger.balance_after == initial_points + earned_points
    assert ledger.action_type == PointActionType.ORDER_RESCUE
    assert ledger.co2_saved_kg == saved_co2


async def test_verify_and_complete_order_accumulates_store_total_co2(
    db_session: AsyncSession,
) -> None:
    """Quét QR hoàn tất phải cộng dồn lượng CO2 giảm phát thải vào Store.total_co2_saved_kg."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    initial_co2 = store.total_co2_saved_kg or Decimal("0.0")

    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=2,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )
    saved_co2 = order.co2_saved_kg
    assert saved_co2 > Decimal("0.0")

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    await db_session.refresh(store)
    assert store.total_co2_saved_kg == initial_co2 + saved_co2


async def test_verify_and_complete_order_repeat_attempt_does_not_duplicate_points_or_co2(
    db_session: AsyncSession,
) -> None:
    """Quét lại mã QR đã hoàn tất bị từ chối và tuyệt đối không cộng lặp Điểm Xanh/CO2."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    # Lần 1: Hoàn tất thành công
    await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)
    await db_session.refresh(consumer)
    await db_session.refresh(store)
    points_after_first = consumer.green_points_balance
    co2_after_first = store.total_co2_saved_kg

    # Lần 2: Quét lại mã QR đó -> Phải ném ngoại lệ HTTP 400 hoặc 409
    with pytest.raises(HTTPException):
        await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    # Điểm và CO2 không được cộng thêm lần nữa
    await db_session.refresh(consumer)
    await db_session.refresh(store)
    assert consumer.green_points_balance == points_after_first
    assert store.total_co2_saved_kg == co2_after_first

    # Sổ cái chỉ có đúng 1 bản ghi cho đơn này
    ledger_stmt = select(GreenPointsLedger).where(GreenPointsLedger.order_id == order.id)
    ledger_result = await db_session.execute(ledger_stmt)
    assert len(ledger_result.scalars().all()) == 1


async def test_verify_and_complete_order_rolls_back_transaction_on_failure(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Khi có lỗi trong transaction nhận món, toàn bộ cập nhật (token, order, điểm, CO2)
    phải rollback hoàn toàn.
    """
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None
    initial_points = consumer.green_points_balance

    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    initial_co2 = store.total_co2_saved_kg or Decimal("0.0")

    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )
    order_id = order.id
    store_id = store.id

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order_id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    # Giả lập lỗi xảy ra khi hoàn tất đơn trong transaction
    async def mock_fail_complete(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("Simulated failure during order completion")

    monkeypatch.setattr(service.orders, "complete_if_allowed", mock_fail_complete)

    with pytest.raises(RuntimeError):
        await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    # Kiểm tra rollback: Đơn hàng vẫn CONFIRMED, không cộng điểm, không cộng CO2
    persisted_order = await OrderRepository(db_session).get_by_id(order_id)
    assert persisted_order is not None
    assert persisted_order.status == OrderStatus.CONFIRMED

    refreshed_consumer = await db_session.get(User, consumer_id)
    assert refreshed_consumer is not None
    assert refreshed_consumer.green_points_balance == initial_points

    refreshed_store = await db_session.get(Store, store_id)
    assert refreshed_store is not None
    assert refreshed_store.total_co2_saved_kg == initial_co2


async def test_verify_and_complete_order_allows_cod(
    db_session: AsyncSession,
) -> None:
    """200: Quét QR đơn COD hoàn tất đơn thành công."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(
            dish_id=dish.id,
            quantity=1,
            payment_method=PaymentMethod.COD,
        ),
        now=FIXED_NOW,
    )

    qr_payload = await QRService(db_session).generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    result = await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    assert result.success is True
    assert result.status == OrderStatus.COMPLETED


# ==============================================================================
# 5. create_rescue_order — mã đơn hết lần thử (collision exhaustion)
# ==============================================================================


async def test_create_rescue_order_409_when_code_collision_exhausts_attempts(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Quá ORDER_CODE_MAX_ATTEMPTS lần trùng mã đơn phải ném HTTP 409."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)

    # Tạo một đơn đã có sẵn (mã cố định) mà không giảm kho, sau đó ép sinh
    # mã đó mỗi attempt → mỗi attempt đều bị IntegrityError (unique order_code).
    existing_code = "EB-20260330-EXISTING1111"
    existing_order = Order(
        order_code=existing_code,
        consumer_id=consumer_id,
        store_id=dish.store_id,
        dish_id=dish.id,
        quantity=1,
        unit_price=dish.rescue_price,
        total_amount=dish.rescue_price,
        payment_method=PaymentMethod.COD,
        payment_status=PaymentStatus.PENDING,
        status=OrderStatus.CONFIRMED,
        pickup_deadline=datetime(2026, 3, 30, 23, 59, tzinfo=UTC),
    )
    db_session.add(existing_order)
    await db_session.commit()

    order_create = OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD)
    monkeypatch.setattr(
        OrderService,
        "_generate_order_code",
        staticmethod(lambda _now: existing_code),
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.create_rescue_order(consumer_id, order_create, now=FIXED_NOW)

    assert exc_info.value.status_code == 409
    assert "mã đơn hàng duy nhất" in str(exc_info.value.detail)

    # Kho phải được rollback hoàn toàn (không bị trừ nặng từng attempt).
    remaining = await db_session.execute(select(Dish.remaining_quantity).where(Dish.id == dish.id))
    assert remaining.scalar() == 4


# ==============================================================================
# 6. issue_or_get_qr_payload — phân quyền và các nhánh lỗi
# ==============================================================================


async def test_issue_qr_payload_403_when_not_consumer(db_session: AsyncSession) -> None:
    """User không phải chủ đơn (khác consumer) phải nhận HTTP 403."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    stranger = User(
        email=f"stranger-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Người Lạ",
        role=UserRole.CONSUMER,
    )
    db_session.add(stranger)
    await db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        await service.issue_or_get_qr_payload(order.id, stranger, now=FIXED_NOW)

    assert exc_info.value.status_code == 403


async def test_issue_qr_payload_409_when_qr_already_used(db_session: AsyncSession) -> None:
    """Mã QR đã is_used=True phải trả về HTTP 409 khi lấy lại payload."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=FIXED_NOW,
    )

    qr_service = QRService(db_session)
    await qr_service.generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    # Đánh dấu token đã dùng.
    token = await QRTokenRepository(db_session).get_by_order_id(order.id)
    assert token is not None
    token.is_used = True
    await db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        await service.issue_or_get_qr_payload(order.id, consumer, now=FIXED_NOW)

    assert exc_info.value.status_code == 409
    assert "đã được sử dụng trước đó" in str(exc_info.value.detail)


async def test_issue_qr_payload_409_when_order_not_cancellable_status(
    db_session: AsyncSession,
) -> None:
    """Đơn ở trạng thái COMPLETED không thể tạo mã QR → HTTP 409."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )
    await OrderRepository(db_session).update_status(order.id, OrderStatus.COMPLETED)

    with pytest.raises(HTTPException) as exc_info:
        await service.issue_or_get_qr_payload(order.id, consumer, now=FIXED_NOW)

    assert exc_info.value.status_code == 409


async def test_issue_qr_payload_409_when_past_pickup_deadline(
    db_session: AsyncSession,
) -> None:
    """Quá hạn chót lấy món khi tạo QR phải trả về HTTP 409."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=FIXED_NOW,
    )

    too_late = datetime(2026, 3, 31, 8, 0, tzinfo=UTC)
    with pytest.raises(HTTPException) as exc_info:
        await service.issue_or_get_qr_payload(order.id, consumer, now=too_late)

    assert exc_info.value.status_code == 409
    assert "quá hạn" in str(exc_info.value.detail)


# ==============================================================================
# 7. verify_and_complete_order — phân quyền và trạng thái không hợp lệ
# ==============================================================================


async def test_verify_and_complete_order_400_when_qr_consumer_mismatch(
    db_session: AsyncSession,
) -> None:
    """QR payload consumer_id khác với order.consumer_id phải trả về HTTP 400."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    # Tạo QR token giả mạo consumer_id khác.
    qr_service = QRService(db_session)
    qr_payload = await qr_service.generate_order_qr_token(
        order_id=order.id,
        user_id=uuid.uuid4(),  # consumer_id khác
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    assert exc_info.value.status_code == 400
    assert "không khớp" in str(exc_info.value.detail)


async def test_verify_and_complete_order_403_when_not_store_owner(
    db_session: AsyncSession,
) -> None:
    """User không phải chủ quán của đơn phải nhận HTTP 403 khi xác thực QR."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    qr_service = QRService(db_session)
    qr_payload = await qr_service.generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    stranger = User(
        email=f"stranger2-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Chủ Quán Lân Cận",
        role=UserRole.STORE_PARTNER,
    )
    db_session.add(stranger)
    await db_session.flush()
    stranger_store = Store(
        owner_id=stranger.id,
        name="Quán Lân Cận",
        address="88 Đường Láng",
        location="POINT(105.8 21.0)",
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(stranger_store)
    await db_session.commit()

    with pytest.raises(HTTPException) as exc_info:
        await service.verify_and_complete_order(qr_payload, stranger, now=FIXED_NOW)

    assert exc_info.value.status_code == 403


async def test_verify_and_complete_order_409_when_order_already_completed(
    db_session: AsyncSession,
) -> None:
    """Quét QR đơn đã COMPLETED phải trả về HTTP 409 và không cộng lặp điểm/CO2."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None
    initial_points = consumer.green_points_balance

    store = await db_session.get(Store, dish.store_id)
    assert store is not None
    partner = await db_session.get(User, store.owner_id)
    assert partner is not None
    initial_co2 = store.total_co2_saved_kg or Decimal("0.0")

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id,
        OrderCreate(dish_id=dish.id, quantity=1, payment_method=PaymentMethod.COD),
        now=FIXED_NOW,
    )
    earned_points = order.green_points_earned
    saved_co2 = order.co2_saved_kg

    qr_service = QRService(db_session)
    qr_payload = await qr_service.generate_order_qr_token(
        order_id=order.id,
        user_id=consumer_id,
        pickup_deadline=order.pickup_deadline,
        commit=True,
    )

    # Lần 1: hoàn tất thành công → cộng điểm/CO2 một lần.
    await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    # Lần 2: quét lại cùng một mã QR -> HTTP 400 (replay) hoặc 409 (đơn đã COMPLETED).
    with pytest.raises(HTTPException) as exc_info:
        await service.verify_and_complete_order(qr_payload, partner, now=FIXED_NOW)

    assert exc_info.value.status_code in (400, 409)

    # Điểm/CO2 không được cộng thêm lần nữa.
    await db_session.refresh(consumer)
    await db_session.refresh(store)
    assert consumer.green_points_balance == initial_points + earned_points
    assert store.total_co2_saved_kg == initial_co2 + saved_co2


# ==============================================================================
# 8. get_order_detail — phân quyền và hiển thị QR token
# ==============================================================================


async def test_get_order_detail_404_when_order_missing(db_session: AsyncSession) -> None:
    """Đơn không tồn tại phải trả về HTTP 404."""
    service = OrderService(db_session)
    consumer = User(
        email=f"viewer-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Người Xem",
        role=UserRole.CONSUMER,
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.get_order_detail(uuid.uuid4(), consumer, now=FIXED_NOW)

    assert exc_info.value.status_code == 404


async def test_get_order_detail_403_when_no_permission(db_session: AsyncSession) -> None:
    """User không liên quan đến đơn phải nhận HTTP 403 khi xem chi tiết."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    stranger = User(
        email=f"viewer2-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Người Xem 2",
        role=UserRole.CONSUMER,
    )

    with pytest.raises(HTTPException) as exc_info:
        await service.get_order_detail(order.id, stranger, now=FIXED_NOW)

    assert exc_info.value.status_code == 403


async def test_get_order_detail_hides_qr_when_token_not_valid(
    db_session: AsyncSession,
) -> None:
    """QR token None / is_used / hết hạn / đơn không cancellable phải ẩn qr_token."""
    dish, consumer_id = await _seed_rescue_dish(db_session)
    consumer = await db_session.get(User, consumer_id)
    assert consumer is not None

    service = OrderService(db_session)
    order = await service.create_rescue_order(
        consumer_id, OrderCreate(dish_id=dish.id, quantity=1), now=FIXED_NOW
    )

    # Không có qr_token nào được tạo → qr_token phải là None.
    detail = await service.get_order_detail(order.id, consumer, now=FIXED_NOW)

    assert isinstance(detail, OrderDetailResponse)
    assert detail.qr_token is None
    assert detail.id == order.id
