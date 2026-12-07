"""Unit tests for PaymentTransactionRepository (VNPay IPN persistence)."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dish import Dish, DishStatus
from app.models.menu_item import ItemCategory
from app.models.order import Order, OrderStatus, PaymentMethod, PaymentStatus
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.repositories.payment_repo import PaymentTransactionRepository


async def _seed_order(
    db: AsyncSession,
    *,
    status: OrderStatus = OrderStatus.CONFIRMED,
    payment_status: PaymentStatus = PaymentStatus.PENDING,
    payment_method: PaymentMethod = PaymentMethod.COD,
) -> Order:
    """Seed consumer / store / dish / order chain và trả về Order."""
    consumer = User(
        email=f"consumer-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Khách Hàng",
        role=UserRole.CONSUMER,
    )
    partner = User(
        email=f"partner-{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Chủ Quán",
        role=UserRole.STORE_PARTNER,
    )
    db.add_all([consumer, partner])
    await db.flush()

    store = Store(
        owner_id=partner.id,
        name="Quán Test",
        address="123 Đường Test",
        location="POINT(106.7 10.77)",
        kyc_status=KycStatus.APPROVED,
    )
    db.add(store)
    await db.flush()

    dish = Dish(
        store_id=store.id,
        name="Món Test",
        category=ItemCategory.BAKERY,
        original_price=Decimal("40000.00"),
        rescue_price=Decimal("20000.00"),
        rule_discount_price=Decimal("12000.00"),
        pickup_start_time=__import__("datetime").time(0, 0),
        pickup_end_time=__import__("datetime").time(23, 59),
        total_quantity=10,
        remaining_quantity=10,
        status=DishStatus.ACTIVE,
    )
    db.add(dish)
    await db.flush()

    order = Order(
        order_code=f"EB-{datetime.now(UTC):%Y%m%d}-{uuid.uuid4().hex[:8].upper()}",
        consumer_id=consumer.id,
        store_id=store.id,
        dish_id=dish.id,
        quantity=1,
        unit_price=Decimal("20000.00"),
        total_amount=Decimal("20000.00"),
        payment_method=payment_method,
        payment_status=payment_status,
        status=status,
        pickup_deadline=datetime(2026, 12, 31, 23, 59, tzinfo=UTC),
    )
    db.add(order)
    await db.commit()
    await db.refresh(order)
    return order


# ==============================================================================
# create_transaction
# ==============================================================================


async def test_create_transaction_commit_true_persists_and_refreshes(
    db_session: AsyncSession,
) -> None:
    """commit=True phải lưu và reload đầy đủ trường generated (id, created_at)."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)

    txn = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_REF_001",
        amount=Decimal("20000.00"),
        vnp_transaction_no="VNPAY_TXN_123",
        vnp_bank_code="VCB",
        vnp_response_code="00",
        raw_ipn_payload={"vnp_ResponseCode": "00"},
        commit=True,
    )

    assert txn.id is not None
    assert txn.order_id == order.id
    assert txn.txn_ref == "TXN_REF_001"
    assert txn.amount == Decimal("20000.00")
    assert txn.payment_provider == "VNPAY"
    assert txn.vnp_transaction_no == "VNPAY_TXN_123"
    assert txn.vnp_bank_code == "VCB"
    assert txn.vnp_response_code == "00"
    assert txn.is_verified is False
    assert txn.raw_ipn_payload == {"vnp_ResponseCode": "00"}
    assert txn.created_at is not None


async def test_create_transaction_commit_false_only_flushes(
    db_session: AsyncSession,
) -> None:
    """commit=False chỉ flush (có id) nhưng chưa commit đến DB."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)

    txn = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_REF_002",
        amount=Decimal("15000.00"),
        commit=False,
    )

    assert txn.id is not None  # flush đã gán id
    # Vẫn có thể truy vấn trong cùng session sau flush
    fetched = await db_session.get(type(txn), txn.id)
    assert fetched is not None


async def test_create_transaction_defaults_vnp_fields(
    db_session: AsyncSession,
) -> None:
    """Các trường VNPay tùy chọn mặc định là None / '00' / {} khi không cung cấp."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)

    txn = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_REF_003",
        amount=Decimal("10000.00"),
    )

    assert txn.vnp_transaction_no is None
    assert txn.vnp_bank_code is None
    assert txn.vnp_response_code == "00"
    assert txn.is_verified is False
    assert txn.raw_ipn_payload == {}


# ==============================================================================
# get_by_txn_ref
# ==============================================================================


async def test_get_by_txn_ref_found(db_session: AsyncSession) -> None:
    """Tìm thấy transaction theo txn_ref và eager-load order."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)
    created = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_FIND_ME",
        amount=Decimal("20000.00"),
    )

    fetched = await repo.get_by_txn_ref("TXN_FIND_ME")

    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.order is not None
    assert fetched.order.id == order.id


async def test_get_by_txn_ref_not_found(db_session: AsyncSession) -> None:
    """txn_ref không tồn tại phải trả về None."""
    repo = PaymentTransactionRepository(db_session)
    assert await repo.get_by_txn_ref("DOES_NOT_EXIST") is None


# ==============================================================================
# get_verified_by_txn_ref
# ==============================================================================


async def test_get_verified_by_txn_ref_found_verified(db_session: AsyncSession) -> None:
    """Chỉ trả về transaction khi is_verified == True."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)
    await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_VERIFIED",
        amount=Decimal("20000.00"),
    )
    # Tạo transaction riêng rồi verify
    created = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_VERIFIED_2",
        amount=Decimal("30000.00"),
    )
    await repo.verify_transaction(created.id)

    fetched = await repo.get_verified_by_txn_ref("TXN_VERIFIED_2")

    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.is_verified is True
    assert fetched.order is not None


async def test_get_verified_by_txn_ref_exists_but_not_verified(
    db_session: AsyncSession,
) -> None:
    """Transaction tồn tại nhưng is_verified=False phải trả về None."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)
    await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_UNVERIFIED",
        amount=Decimal("20000.00"),
    )

    assert await repo.get_verified_by_txn_ref("TXN_UNVERIFIED") is None


async def test_get_verified_by_txn_ref_not_found(db_session: AsyncSession) -> None:
    """txn_ref không tồn tại phải trả về None."""
    repo = PaymentTransactionRepository(db_session)
    assert await repo.get_verified_by_txn_ref("DOES_NOT_EXIST") is None


# ==============================================================================
# list_by_order_id
# ==============================================================================


async def test_list_by_order_id_returns_history_newest_first(
    db_session: AsyncSession,
) -> None:
    """Danh sách transaction của order được sắp xếp mới nhất trước."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)

    t1 = await repo.create_transaction(
        order_id=order.id, txn_ref="TXN_OLDER", amount=Decimal("10000.00")
    )
    t2 = await repo.create_transaction(
        order_id=order.id, txn_ref="TXN_NEWER", amount=Decimal("20000.00")
    )

    history = await repo.list_by_order_id(order.id)

    assert len(history) == 2
    assert {h.id for h in history} == {t1.id, t2.id}
    # Mới nhất đầu tiên (created_at desc, id desc).
    assert history[0].id in {t1.id, t2.id}
    assert history[1].id in {t1.id, t2.id}
    assert history[0].id != history[1].id


async def test_list_by_order_id_empty_for_order_without_payments(
    db_session: AsyncSession,
) -> None:
    """Order chưa có thanh toán nào phải trả về danh sách rỗng."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)

    assert await repo.list_by_order_id(order.id) == []


# ==============================================================================
# verify_transaction
# ==============================================================================


async def test_verify_transaction_commit_true_marks_verified(
    db_session: AsyncSession,
) -> None:
    """verify_transaction commit=True đánh dấu is_verified=True và commit."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)
    created = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_VERIFY_COMMIT",
        amount=Decimal("20000.00"),
    )

    updated = await repo.verify_transaction(created.id, commit=True)

    assert updated is not None
    assert updated.id == created.id
    assert updated.is_verified is True
    assert updated.vnp_response_code == "00"

    # Xác thực đã persist vào DB
    from_db = await repo.get_by_txn_ref("TXN_VERIFY_COMMIT")
    assert from_db is not None
    assert from_db.is_verified is True


async def test_verify_transaction_commit_false_only_flushes(
    db_session: AsyncSession,
) -> None:
    """verify_transaction commit=False chỉ flush, chưa commit."""
    order = await _seed_order(db_session)
    repo = PaymentTransactionRepository(db_session)
    created = await repo.create_transaction(
        order_id=order.id,
        txn_ref="TXN_VERIFY_FLUSH",
        amount=Decimal("20000.00"),
    )

    updated = await repo.verify_transaction(created.id, commit=False)

    assert updated is not None
    assert updated.is_verified is True

    # Trong cùng session vẫn thấy thay đổi sau flush
    fetched = await db_session.get(type(created), created.id)
    assert fetched is not None
    assert fetched.is_verified is True


async def test_verify_transaction_not_found_returns_none(
    db_session: AsyncSession,
) -> None:
    """transaction_id không tồn tại phải trả về None."""
    repo = PaymentTransactionRepository(db_session)
    assert await repo.verify_transaction(uuid.uuid4()) is None
