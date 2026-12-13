"""Unit tests for DishRepository (surplus dish persistence & atomic inventory)."""

from datetime import time
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dish import Dish, DishStatus
from app.models.menu_item import ItemCategory
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.repositories import dish_repo


async def _seed_dish(
    db: AsyncSession,
    *,
    store_id=None,
    status: DishStatus = DishStatus.ACTIVE,
    remaining_quantity: int = 4,
    total_quantity: int = 4,
) -> Dish:
    """Seed partner / store / dish và trả về Dish."""
    partner = User(
        email=f"partner-{__import__('uuid').uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Chủ Quán",
        role=UserRole.STORE_PARTNER,
    )
    db.add(partner)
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

    target_store_id = store_id if store_id is not None else store.id

    dish = Dish(
        store_id=target_store_id,
        name="Món Test",
        category=ItemCategory.BAKERY,
        original_price=Decimal("40000.00"),
        rescue_price=Decimal("20000.00"),
        rule_discount_price=Decimal("12000.00"),
        pickup_start_time=time(0, 0),
        pickup_end_time=time(23, 59),
        total_quantity=total_quantity,
        remaining_quantity=remaining_quantity,
        status=status,
    )
    db.add(dish)
    await db.commit()
    await db.refresh(dish)
    return dish


# ==============================================================================
# create / create_batch
# ==============================================================================


async def test_create_persists_single_dish(db_session: AsyncSession) -> None:
    """create() phải lưu một dish và refresh đầy đủ trường generated."""
    dish = await _seed_dish(db_session)

    assert dish.id is not None
    assert dish.store_id is not None
    assert dish.name == "Món Test"
    assert dish.remaining_quantity == 4
    assert dish.status == DishStatus.ACTIVE
    assert dish.created_at is not None


async def test_create_batch_persists_multiple_dishes_in_one_transaction(
    db_session: AsyncSession,
) -> None:
    """create_batch() phải lưu nhiều dish cùng lúc và refresh từng cái."""
    dish1 = await _seed_dish(db_session)

    from app.repositories.dish_repo import create_batch

    new_dishes = await create_batch(
        db_session,
        [
            Dish(
                store_id=dish1.store_id,
                name="Món A",
                category=ItemCategory.BAKERY,
                original_price=Decimal("30000.00"),
                rescue_price=Decimal("15000.00"),
                pickup_start_time=time(0, 0),
                pickup_end_time=time(23, 59),
                total_quantity=2,
                remaining_quantity=2,
                status=DishStatus.ACTIVE,
            ),
            Dish(
                store_id=dish1.store_id,
                name="Món B",
                category=ItemCategory.BAKERY,
                original_price=Decimal("50000.00"),
                rescue_price=Decimal("25000.00"),
                pickup_start_time=time(0, 0),
                pickup_end_time=time(23, 59),
                total_quantity=3,
                remaining_quantity=3,
                status=DishStatus.ACTIVE,
            ),
        ],
    )

    assert len(new_dishes) == 2
    assert {d.name for d in new_dishes} == {"Món A", "Món B"}
    for d in new_dishes:
        assert d.id is not None
        assert d.created_at is not None


# ==============================================================================
# get_by_id
# ==============================================================================


async def test_get_by_id_found(db_session: AsyncSession) -> None:
    """get_by_id() trả về dish khi tồn tại."""
    dish = await _seed_dish(db_session)

    fetched = await dish_repo.get_by_id(db_session, dish.id)

    assert fetched is not None
    assert fetched.id == dish.id
    assert fetched.name == dish.name


async def test_get_by_id_not_found(db_session: AsyncSession) -> None:
    """get_by_id() trả về None khi dish không tồn tại."""
    assert await dish_repo.get_by_id(db_session, __import__("uuid").uuid4()) is None


# ==============================================================================
# list_active_by_store
# ==============================================================================


async def test_list_active_by_store_returns_only_active_with_stock(
    db_session: AsyncSession,
) -> None:
    """Chỉ liệt kê dish ACTIVE và remaining_quantity > 0, mới nhất trước."""
    dish_active = await _seed_dish(db_session, remaining_quantity=3)
    await _seed_dish(
        db_session,
        store_id=dish_active.store_id,
        remaining_quantity=0,
        status=DishStatus.SOLD_OUT,
    )
    await _seed_dish(
        db_session,
        store_id=dish_active.store_id,
        status=DishStatus.INACTIVE,
        remaining_quantity=5,
    )

    results = await dish_repo.list_active_by_store(db_session, dish_active.store_id)

    assert len(results) == 1
    assert results[0].id == dish_active.id


async def test_list_active_by_store_empty_for_store_without_dishes(
    db_session: AsyncSession,
) -> None:
    """Quán không có dish nào phải trả về danh sách rỗng."""
    partner = User(
        email=f"partner-empty-{__import__('uuid').uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used-by-tests",
        full_name="Chủ Quán Rỗng",
        role=UserRole.STORE_PARTNER,
    )
    db_session.add(partner)
    await db_session.flush()
    store = Store(
        owner_id=partner.id,
        name="Quán Rỗng",
        address="999 Đường Rỗng",
        location="POINT(106.8 10.8)",
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(store)
    await db_session.commit()

    results = await dish_repo.list_active_by_store(db_session, store.id)

    assert results == []


# ==============================================================================
# update_quantity
# ==============================================================================


async def test_update_quantity_to_zero_marks_sold_out(db_session: AsyncSession) -> None:
    """remaining_quantity = 0 phải chuyển status sang SOLD_OUT."""
    dish = await _seed_dish(db_session, remaining_quantity=5)

    updated = await dish_repo.update_quantity(db_session, dish, new_quantity=0)

    assert updated is not None
    assert updated.remaining_quantity == 0
    assert updated.status == DishStatus.SOLD_OUT


async def test_update_quantity_from_sold_out_reactivates(db_session: AsyncSession) -> None:
    """remaining_quantity > 0 từ SOLD_OUT phải kích hoạt lại sang ACTIVE."""
    dish = await _seed_dish(db_session, remaining_quantity=0, status=DishStatus.SOLD_OUT)

    updated = await dish_repo.update_quantity(db_session, dish, new_quantity=3)

    assert updated is not None
    assert updated.remaining_quantity == 3
    assert updated.status == DishStatus.ACTIVE


async def test_update_quantity_intermediate_keeps_active(db_session: AsyncSession) -> None:
    """remaining_quantity giữa (0 < qty < total) giữ nguyên ACTIVE."""
    dish = await _seed_dish(db_session, remaining_quantity=4, total_quantity=4)

    updated = await dish_repo.update_quantity(db_session, dish, new_quantity=2)

    assert updated is not None
    assert updated.remaining_quantity == 2
    assert updated.status == DishStatus.ACTIVE


# ==============================================================================
# atomic_decrement_quantity
# ==============================================================================


async def test_atomic_decrement_quantity_sufficient_stock(
    db_session: AsyncSession,
) -> None:
    """Đủ tồn kho: trừ thành công, status vẫn ACTIVE nếu còn dư."""
    dish = await _seed_dish(db_session, remaining_quantity=4)

    updated = await dish_repo.atomic_decrement_quantity(db_session, dish.id, quantity=2)

    assert updated is not None
    assert updated.remaining_quantity == 2
    assert updated.status == DishStatus.ACTIVE


async def test_atomic_decrement_quantity_exactly_zero_marks_sold_out(
    db_session: AsyncSession,
) -> None:
    """Trừ về đúng 0: remaining_quantity = 0 và status = SOLD_OUT."""
    dish = await _seed_dish(db_session, remaining_quantity=2)

    updated = await dish_repo.atomic_decrement_quantity(db_session, dish.id, quantity=2)

    assert updated is not None
    assert updated.remaining_quantity == 0
    assert updated.status == DishStatus.SOLD_OUT


async def test_atomic_decrement_quantity_insufficient_stock_returns_none(
    db_session: AsyncSession,
) -> None:
    """Không đủ tồn kho: trả về None và kho không bị thay đổi."""
    dish = await _seed_dish(db_session, remaining_quantity=1)

    updated = await dish_repo.atomic_decrement_quantity(db_session, dish.id, quantity=2)

    assert updated is None
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 1


async def test_atomic_decrement_quantity_dish_not_found_returns_none(
    db_session: AsyncSession,
) -> None:
    """dish_id không tồn tại: trả về None."""
    assert (
        await dish_repo.atomic_decrement_quantity(
            db_session, __import__("uuid").uuid4(), quantity=1
        )
        is None
    )


async def test_atomic_decrement_quantity_quantity_zero_returns_none(
    db_session: AsyncSession,
) -> None:
    """quantity <= 0: trả về None mà không tác động DB."""
    dish = await _seed_dish(db_session, remaining_quantity=4)

    updated = await dish_repo.atomic_decrement_quantity(db_session, dish.id, quantity=0)

    assert updated is None
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 4


async def test_atomic_decrement_quantity_commit_false_only_flushes(
    db_session: AsyncSession,
) -> None:
    """commit=False: thay đổi chỉ flush, chưa commit đến DB (rollback được)."""
    dish = await _seed_dish(db_session, remaining_quantity=4)

    updated = await dish_repo.atomic_decrement_quantity(
        db_session, dish.id, quantity=1, commit=False
    )

    assert updated is not None
    assert updated.remaining_quantity == 3
    # commit=False chỉ flush (có thay đổi in-memory) chứ chưa commit.
    # Rollback để hoàn nguyên DB; mỗi test dùng session riêng nên không ảnh hưởng test khác.
    await db_session.rollback()


async def test_atomic_decrement_quantity_concurrent_like_second_wins_none(
    db_session: AsyncSession,
) -> None:
    """Mô phỏng tranh chấp: lần sau khi kho đã cạn => None."""
    dish = await _seed_dish(db_session, remaining_quantity=1)

    first = await dish_repo.atomic_decrement_quantity(db_session, dish.id, quantity=1)
    assert first is not None
    assert first.remaining_quantity == 0
    assert first.status == DishStatus.SOLD_OUT

    second = await dish_repo.atomic_decrement_quantity(db_session, dish.id, quantity=1)
    assert second is None


# ==============================================================================
# atomic_increment_quantity
# ==============================================================================


async def test_atomic_increment_quantity_restores_stock(db_session: AsyncSession) -> None:
    """Hoàn kho: remaining_quantity tăng, SOLD_OUT kích hoạt lại ACTIVE."""
    dish = await _seed_dish(db_session, remaining_quantity=0, status=DishStatus.SOLD_OUT)

    updated = await dish_repo.atomic_increment_quantity(db_session, dish.id, quantity=2)

    assert updated is not None
    assert updated.remaining_quantity == 2
    assert updated.status == DishStatus.ACTIVE


async def test_atomic_increment_quantity_preserves_other_statuses(
    db_session: AsyncSession,
) -> None:
    """EXPIRED / INACTIVE được tăng số lượng nhưng giữ nguyên status."""
    dish = await _seed_dish(db_session, remaining_quantity=0, status=DishStatus.EXPIRED)

    updated = await dish_repo.atomic_increment_quantity(db_session, dish.id, quantity=1)

    assert updated is not None
    assert updated.remaining_quantity == 1
    assert updated.status == DishStatus.EXPIRED


async def test_atomic_increment_quantity_dish_not_found_returns_none(
    db_session: AsyncSession,
) -> None:
    """dish_id không tồn tại: trả về None."""
    assert (
        await dish_repo.atomic_increment_quantity(
            db_session, __import__("uuid").uuid4(), quantity=1
        )
        is None
    )


async def test_atomic_increment_quantity_quantity_zero_returns_none(
    db_session: AsyncSession,
) -> None:
    """quantity <= 0: trả về None mà không tác động DB."""
    dish = await _seed_dish(db_session, remaining_quantity=4)

    updated = await dish_repo.atomic_increment_quantity(db_session, dish.id, quantity=0)

    assert updated is None
    refreshed = await dish_repo.get_by_id(db_session, dish.id)
    assert refreshed is not None
    assert refreshed.remaining_quantity == 4


async def test_atomic_increment_quantity_commit_false_only_flushes(
    db_session: AsyncSession,
) -> None:
    """commit=False: thay đổi chỉ flush, rollback được."""
    dish = await _seed_dish(db_session, remaining_quantity=0, status=DishStatus.SOLD_OUT)

    updated = await dish_repo.atomic_increment_quantity(
        db_session, dish.id, quantity=2, commit=False
    )

    assert updated is not None
    assert updated.remaining_quantity == 2
    # commit=False chỉ flush (có thay đổi in-memory) chứ chưa commit.
    await db_session.rollback()
