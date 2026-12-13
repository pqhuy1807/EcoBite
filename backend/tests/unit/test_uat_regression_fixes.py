"""Regression tests for bugs uncovered during live UAT on PostgreSQL 18.3 + Chrome."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.allergens import (
    normalize_allergens,
    normalize_allergens_preserve_unknown,
)
from app.models.dish import Dish, DishStatus
from app.models.interaction import Review
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.order import Order, OrderStatus, PaymentMethod, PaymentStatus
from app.models.store import KycStatus, Store
from app.models.user import DietaryPreference, User, UserPreference, UserRole
from app.repositories.order_repo import OrderRepository
from app.repositories.store_repo import format_point_wkt
from app.schemas.order import OrderResponse
from app.services.recommendation_service import RecommendationService
from app.services.store_service import StoreService


def test_uat_c1_parenthetical_bilingual_allergen_normalization() -> None:
    """Legacy labels like 'Milk (Sữa)' and 'Hải sản' must normalize to canonical EU codes."""
    assert normalize_allergens(["Milk (Sữa)"]) == ["MILK"]
    assert normalize_allergens(["Hải sản", "Milk (Sữa)"]) == [
        "CRUSTACEANS",
        "MOLLUSCS",
        "FISH",
        "MILK",
    ]
    assert normalize_allergens(["Fish (Nước mắm)", "Peanuts (Đậu phộng)"]) == [
        "FISH",
        "PEANUTS",
    ]


def test_uat_c1_fail_closed_preserves_unknown_custom_allergens() -> None:
    """Unknown preference labels must be preserved verbatim for SQL filtering, never dropped."""
    assert normalize_allergens_preserve_unknown(["Milk (Sữa)", "Hải sản", "Custom Spice X"]) == [
        "MILK",
        "CRUSTACEANS",
        "MOLLUSCS",
        "FISH",
        "Custom Spice X",
    ]


@pytest.mark.asyncio
async def test_uat_c1_legacy_milk_label_never_leaks_in_personalized_recs(
    db_session: AsyncSession,
) -> None:
    """Reproduce consumer.bich UAT bug: 'Milk (Sữa)' must exclude dairy mousse 100%."""
    owner = User(
        id=uuid.uuid4(),
        email=f"uat_owner_{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="x",
        full_name="UAT Store Owner",
        role=UserRole.STORE_PARTNER,
        is_active=True,
    )
    consumer = User(
        id=uuid.uuid4(),
        email=f"uat_bich_{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="x",
        full_name="Le Thi Bich",
        role=UserRole.CONSUMER,
        is_active=True,
    )
    db_session.add_all([owner, consumer])
    await db_session.flush()

    pref = UserPreference(
        user_id=consumer.id,
        preferred_categories=["BAKERY", "VEGETARIAN"],
        dietary_preference=DietaryPreference.VEGETARIAN,
        excluded_allergens=["Hải sản", "Milk (Sữa)"],
        max_budget=Decimal("35000.00"),
    )
    store = Store(
        id=uuid.uuid4(),
        owner_id=owner.id,
        name="The Coffee House UAT",
        address="141 Pasteur, Q3",
        location=format_point_wkt(longitude=106.6961, latitude=10.7845),
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add_all([pref, store])
    await db_session.flush()

    mi_mousse = MenuItem(
        id=uuid.uuid4(),
        store_id=store.id,
        name="Bánh Mousse Phúc Bồn Tử",
        category=ItemCategory.BAKERY,
        original_price=Decimal("45000"),
        image_url="https://example.com/mousse.jpg",
        base_allergens=["Milk (Sữa)", "Eggs (Trứng)"],
        dietary_type=DietaryType.VEGETARIAN,
        is_active=True,
    )
    mi_safe_veg = MenuItem(
        id=uuid.uuid4(),
        store_id=store.id,
        name="Cơm Chay Hạt Sen",
        category=ItemCategory.VEGETARIAN,
        original_price=Decimal("40000"),
        image_url="https://example.com/veg.jpg",
        base_allergens=[],
        dietary_type=DietaryType.VEGAN,
        is_active=True,
    )
    db_session.add_all([mi_mousse, mi_safe_veg])
    await db_session.flush()

    d_mousse = Dish(
        id=uuid.uuid4(),
        store_id=store.id,
        menu_item_id=mi_mousse.id,
        name="Bánh Mousse Phúc Bồn Tử (Cuối Ngày)",
        category=ItemCategory.BAKERY,
        image_url="https://example.com/mousse.jpg",
        original_price=Decimal("45000"),
        rescue_price=Decimal("23000"),
        pickup_start_time=time(0, 0),
        pickup_end_time=time(23, 59),
        total_quantity=5,
        remaining_quantity=4,
        status=DishStatus.ACTIVE,
        dietary_type=DietaryType.VEGETARIAN,
        allergens=[{"allergen": "Milk (Sữa)", "source": "EXPLICIT", "risk_level": "HIGH"}],
    )
    d_safe = Dish(
        id=uuid.uuid4(),
        store_id=store.id,
        menu_item_id=mi_safe_veg.id,
        name="Cơm Chay Hạt Sen",
        category=ItemCategory.VEGETARIAN,
        image_url="https://example.com/veg.jpg",
        original_price=Decimal("40000"),
        rescue_price=Decimal("20000"),
        pickup_start_time=time(0, 0),
        pickup_end_time=time(23, 59),
        total_quantity=5,
        remaining_quantity=4,
        status=DishStatus.ACTIVE,
        dietary_type=DietaryType.VEGAN,
        allergens=[],
    )
    db_session.add_all([d_mousse, d_safe])
    await db_session.commit()

    result = await RecommendationService(db_session, gemini_client=None).get_personalized(
        user_id=str(consumer.id),
        lat=10.7769,
        lng=106.7009,
        radius_km=5.0,
        top_k=3,
    )
    names = [item["name"] for item in result["items"]]
    assert names == ["Cơm Chay Hạt Sen"]
    assert "ăn cứu vặt" not in result["items"][0]["ai_justification"]
    assert "giải cứu món ăn" in result["items"][0]["ai_justification"]


@pytest.mark.asyncio
async def test_uat_m3_order_has_reviewed_populated_on_list_and_detail(
    db_session: AsyncSession,
) -> None:
    """Orders with a verified review must expose has_reviewed=True in OrderResponse."""
    owner = User(
        id=uuid.uuid4(),
        email=f"rev_owner_{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="x",
        full_name="Owner",
        role=UserRole.STORE_PARTNER,
        is_active=True,
    )
    consumer = User(
        id=uuid.uuid4(),
        email=f"rev_consumer_{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="x",
        full_name="Consumer",
        role=UserRole.CONSUMER,
        is_active=True,
    )
    db_session.add_all([owner, consumer])
    await db_session.flush()

    store = Store(
        id=uuid.uuid4(),
        owner_id=owner.id,
        name="Quan Review",
        address="Q1",
        location=format_point_wkt(longitude=106.70, latitude=10.77),
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(store)
    await db_session.flush()

    dish = Dish(
        id=uuid.uuid4(),
        store_id=store.id,
        name="Com Chay",
        category=ItemCategory.VEGETARIAN,
        image_url="https://example.com/a.jpg",
        original_price=Decimal("40000"),
        rescue_price=Decimal("20000"),
        pickup_start_time=time(0, 0),
        pickup_end_time=time(23, 59),
        total_quantity=5,
        remaining_quantity=3,
        status=DishStatus.ACTIVE,
    )
    db_session.add(dish)
    await db_session.flush()

    now = datetime.now(UTC)
    reviewed_order = Order(
        id=uuid.uuid4(),
        order_code=f"EB-REV-{uuid.uuid4().hex[:6]}",
        consumer_id=consumer.id,
        store_id=store.id,
        dish_id=dish.id,
        quantity=1,
        unit_price=Decimal("20000"),
        total_amount=Decimal("20000"),
        payment_method=PaymentMethod.COD,
        payment_status=PaymentStatus.PAID,
        status=OrderStatus.COMPLETED,
        pickup_deadline=now + timedelta(hours=1),
    )
    unreviewed_order = Order(
        id=uuid.uuid4(),
        order_code=f"EB-NOREV-{uuid.uuid4().hex[:6]}",
        consumer_id=consumer.id,
        store_id=store.id,
        dish_id=dish.id,
        quantity=1,
        unit_price=Decimal("20000"),
        total_amount=Decimal("20000"),
        payment_method=PaymentMethod.COD,
        payment_status=PaymentStatus.PAID,
        status=OrderStatus.COMPLETED,
        pickup_deadline=now + timedelta(hours=1),
    )
    db_session.add_all([reviewed_order, unreviewed_order])
    await db_session.flush()

    review = Review(
        order_id=reviewed_order.id,
        consumer_id=consumer.id,
        store_id=store.id,
        dish_id=dish.id,
        rating=5,
        comment="Ngon!",
    )
    db_session.add(review)
    await db_session.commit()

    repo = OrderRepository(db_session)
    orders = await repo.list_by_consumer(consumer.id)
    by_id = {o.id: OrderResponse.model_validate(o) for o in orders}

    assert by_id[reviewed_order.id].has_reviewed is True
    assert by_id[unreviewed_order.id].has_reviewed is False


@pytest.mark.asyncio
async def test_phase2_rejected_store_resubmit_updates_in_place_without_duplicate_row(
    db_session: AsyncSession,
) -> None:
    """Resubmitting onboarding after REJECTED must update the same Store row in-place."""
    partner = User(
        id=uuid.uuid4(),
        email=f"resubmit_{uuid.uuid4().hex[:8]}@ecobite.vn",
        hashed_password="x",
        full_name="Resubmit Partner",
        role=UserRole.STORE_PARTNER,
        is_active=True,
    )
    db_session.add(partner)
    await db_session.commit()

    svc = StoreService(db_session)
    first = await svc.onboard_store(
        partner.id,
        {
            "name": "Quan Resubmit V1",
            "address": "10 Le Loi, Q1",
            "latitude": 10.777,
            "longitude": 106.701,
            "kyc_license_url": "https://ecobite.vn/kyc/v1.pdf",
        },
    )
    await svc.review_store_kyc(
        uuid.UUID(first["id"]),
        "REJECTED",
        reject_reason="Thiếu dấu mộc đỏ",
    )

    second = await svc.onboard_store(
        partner.id,
        {
            "name": "Quan Resubmit V2",
            "address": "12 Le Loi, Q1",
            "latitude": 10.778,
            "longitude": 106.702,
            "kyc_license_url": "https://ecobite.vn/kyc/v2.pdf",
        },
    )

    assert second["id"] == first["id"]
    assert second["name"] == "Quan Resubmit V2"
    assert second["kyc_status"] == KycStatus.PENDING.value

    rows = (
        (await db_session.execute(select(Store).where(Store.owner_id == partner.id)))
        .scalars()
        .all()
    )
    assert len(rows) == 1
    assert rows[0].kyc_reject_reason is None
    assert rows[0].kyc_license_url == "https://ecobite.vn/kyc/v2.pdf"


def test_phase2_justification_prompt_has_clean_vietnamese_spelling() -> None:
    """Prompt must not contain garbled typos that degrade lightweight Gemini copy quality."""
    prompt = RecommendationService._build_justification_prompt(user_pref=None, candidates=[])
    assert "lãng thực thực" not in prompt
    assert "Khiév" not in prompt
    assert "giảm lãng phí" in prompt
    assert "UTF-8" in prompt
