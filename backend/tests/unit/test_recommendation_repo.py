"""Unit tests for recommendation_repo.py — Layer 1 SQL Allergen Hard Filter.

Verifies Guardrail #7: allergen filtering executes **entirely in SQL** via
``WHERE NOT EXISTS`` over BOTH ``dishes.allergens`` and
``menu_items.base_allergens`` — no post-query Python filtering.

Also covers all mandatory eligibility filters:
  * Store.kyc_status == APPROVED
  * Dish.status == ACTIVE
  * Dish.remaining_quantity > 0
  * Active Asia/Ho_Chi_Minh pickup window (pickup_end_time)
  * dietary_preference (VEGAN / VEGETARIAN / NONE)
  * Geo-radius (SQLite Haversine parity)
"""

from __future__ import annotations

from datetime import time
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.store import KycStatus, Store
from app.models.user import DietaryPreference, User, UserRole
from app.repositories.recommendation_repo import fetch_safe_candidates
from app.repositories.store_repo import format_point_wkt

LAT, LNG = 10.77, 106.70


# --------------------------------------------------------------------------- #
# Seed helpers
# --------------------------------------------------------------------------- #


async def _seed_user(db_session, role: UserRole = UserRole.CONSUMER) -> User:
    user = User(
        email=f"{uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used",
        full_name="Test User",
        role=role,
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def _seed_store(
    db_session,
    owner: User,
    *,
    kyc_status: KycStatus = KycStatus.APPROVED,
    lat: float = LAT,
    lng: float = LNG,
    name: str = "Test Store",
) -> Store:
    store = Store(
        owner_id=owner.id,
        name=name,
        address="123 Test Street",
        location=format_point_wkt(longitude=lng, latitude=lat),
        kyc_status=kyc_status,
    )
    db_session.add(store)
    await db_session.flush()
    return store


async def _seed_dish(
    db_session,
    store: Store,
    *,
    name: str,
    status: DishStatus = DishStatus.ACTIVE,
    category: ItemCategory = ItemCategory.RICE,
    remaining_quantity: int = 5,
    pickup_start: time | None = None,
    pickup_end: time | None = None,
    dietary_type: DietaryType = DietaryType.NON_VEGAN,
    allergens: list[dict[str, Any]] | None = None,
    menu_item: MenuItem | None = None,
) -> Dish:
    if pickup_start is None:
        pickup_start = time(10, 0)
    if pickup_end is None:
        pickup_end = time(23, 59)
    dish = Dish(
        store_id=store.id,
        menu_item_id=menu_item.id if menu_item else None,
        name=name,
        category=category,
        original_price=Decimal("50000"),
        rescue_price=Decimal("25000"),
        pickup_start_time=pickup_start,
        pickup_end_time=pickup_end,
        total_quantity=5,
        remaining_quantity=remaining_quantity,
        status=status,
        allergens=allergens or [],
        dietary_type=dietary_type,
    )
    db_session.add(dish)
    await db_session.flush()
    return dish


async def _seed_menu_item(
    db_session,
    store: Store,
    *,
    base_allergens: list[str] | None = None,
    category: ItemCategory = ItemCategory.RICE,
    dietary_type: DietaryType = DietaryType.NON_VEGAN,
) -> MenuItem:
    mi = MenuItem(
        store_id=store.id,
        name="Menu Item",
        category=category,
        original_price=Decimal("50000"),
        image_url="https://ecobite.vn/img.jpg",
        base_allergens=base_allergens or [],
        dietary_type=dietary_type,
    )
    db_session.add(mi)
    await db_session.flush()
    return mi


# --------------------------------------------------------------------------- #
# Core filtering tests
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_excludes_dish_allergen_in_dishes_allergens(db_session) -> None:
    """A dish declaring an excluded allergen in dishes.allergens is filtered out."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    safe = await _seed_dish(
        db_session,
        store,
        name="Com bo",
        allergens=[{"allergen": "Gluten", "risk_level": "MEDIUM", "source": "INFERRED"}],
    )
    unsafe = await _seed_dish(
        db_session,
        store,
        name="Goi cuon dau phong",
        allergens=[{"allergen": "Peanuts (Dau phong)", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["PEANUTS"],
    )
    names = {r.dish.name for r in results}
    assert safe.name in names
    assert unsafe.name not in names


@pytest.mark.asyncio
async def test_excludes_allergen_only_in_menu_items_base_allergens(db_session) -> None:
    """A dish whose allergen lives only in menu_items.base_allergens is filtered out."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    menu_item = await _seed_menu_item(db_session, store, base_allergens=["Crustaceans (Tôm)"])
    safe = await _seed_dish(db_session, store, name="Com bo", menu_item=None)
    unsafe = await _seed_dish(db_session, store, name="Tom su", menu_item=menu_item)
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["CRUSTACEANS"],
    )
    names = {r.dish.name for r in results}
    assert safe.name in names
    assert unsafe.name not in names


@pytest.mark.asyncio
async def test_dish_without_menu_item_passes_base_allergens_clause(db_session) -> None:
    """Dishes with no menu_item_id are not wrongly excluded by base_allergens check."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    dish = await _seed_dish(
        db_session,
        store,
        name="Com bo",
        allergens=[{"allergen": "Gluten", "risk_level": "MEDIUM", "source": "INFERRED"}],
    )
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["CRUSTACEANS"],
    )
    assert any(r.dish.id == dish.id for r in results)


@pytest.mark.asyncio
async def test_hai_san_group_excludes_all_three_categories(db_session) -> None:
    """Excluding 'Hải sản' (CRUSTACEANS+MOLLUSCS+FISH) filters all three."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    await _seed_dish(
        db_session,
        store,
        name="Tom su",
        allergens=[{"allergen": "Crustaceans (Tom)", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await _seed_dish(
        db_session,
        store,
        name="Oc huong",
        allergens=[
            {"allergen": "Molluscs (Nhuyen the)", "risk_level": "HIGH", "source": "EXPLICIT"}
        ],
    )
    await _seed_dish(
        db_session,
        store,
        name="Ca kho",
        allergens=[{"allergen": "Fish (Ca)", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await _seed_dish(db_session, store, name="Com bo", allergens=[])
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["CRUSTACEANS", "MOLLUSCS", "FISH"],
    )
    names = {r.dish.name for r in results}
    assert names == {"Com bo"}


@pytest.mark.asyncio
async def test_vietnamese_diacritic_and_synonym_allergens(db_session) -> None:
    """Vietnamese accented/unaccented/slang synonyms are matched in SQL."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    await _seed_dish(
        db_session,
        store,
        name="Bo luc lac",
        allergens=[{"allergen": "Sua bo", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await _seed_dish(db_session, store, name="Com bo", allergens=[])
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["sữa"],
    )
    names = {r.dish.name for r in results}
    assert names == {"Com bo"}


@pytest.mark.asyncio
async def test_excludes_unapproved_store(db_session) -> None:
    """Dishes from stores with kyc_status != APPROVED are excluded."""
    user = await _seed_user(db_session)
    pending_store = await _seed_store(
        db_session, user, kyc_status=KycStatus.PENDING, name="Pending Store"
    )
    rejected_store = await _seed_store(
        db_session, user, kyc_status=KycStatus.REJECTED, name="Rejected Store"
    )
    approved_store = await _seed_store(db_session, user, name="Approved Store")
    await _seed_dish(db_session, pending_store, name="Pending dish")
    await _seed_dish(db_session, rejected_store, name="Rejected dish")
    await _seed_dish(db_session, approved_store, name="Approved dish")
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session, lat=LAT, lng=LNG, radius_km=3.0, excluded_allergens=[]
    )
    names = {r.dish.name for r in results}
    assert "Pending dish" not in names
    assert "Rejected dish" not in names
    assert "Approved dish" in names


@pytest.mark.asyncio
async def test_excludes_sold_out_and_expired_dishes(db_session) -> None:
    """SOLD_OUT/EXPIRED dishes and dishes with remaining_quantity == 0 are excluded."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    _active = await _seed_dish(db_session, store, name="Active dish")
    await _seed_dish(db_session, store, name="Sold out", status=DishStatus.SOLD_OUT)
    await _seed_dish(db_session, store, name="Expired", status=DishStatus.EXPIRED)
    await _seed_dish(db_session, store, name="Zero qty", remaining_quantity=0)
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session, lat=LAT, lng=LNG, radius_km=3.0, excluded_allergens=[]
    )
    names = {r.dish.name for r in results}
    assert names == {"Active dish"}


@pytest.mark.asyncio
async def test_excludes_expired_pickup_window(db_session) -> None:
    """Dishes whose pickup_end_time is in the past are excluded."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    now_vn = time(12, 0)  # noon
    await _seed_dish(db_session, store, name="Active", pickup_end=time(23, 59))
    await _seed_dish(db_session, store, name="Expired pickup", pickup_end=time(8, 0))
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=[],
        current_time_vn=now_vn,
    )
    names = {r.dish.name for r in results}
    assert names == {"Active"}


@pytest.mark.asyncio
async def test_dietary_preference_vegan_filters(db_session) -> None:
    """VEGAN dietary preference excludes non-vegan dishes."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    await _seed_dish(db_session, store, name="Com chay", dietary_type=DietaryType.VEGAN)
    await _seed_dish(db_session, store, name="Com bo", dietary_type=DietaryType.NON_VEGAN)
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=[],
        dietary_preference=DietaryPreference.VEGAN,
    )
    names = {r.dish.name for r in results}
    assert names == {"Com chay"}


@pytest.mark.asyncio
async def test_dietary_preference_vegetarian_allows_vegan(db_session) -> None:
    """VEGETARIAN allows both VEGETARIAN and VEGAN dishes."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    await _seed_dish(db_session, store, name="Com chay", dietary_type=DietaryType.VEGETARIAN)
    await _seed_dish(db_session, store, name="Com chay khong sua", dietary_type=DietaryType.VEGAN)
    await _seed_dish(db_session, store, name="Com bo", dietary_type=DietaryType.NON_VEGAN)
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=[],
        dietary_preference=DietaryPreference.VEGETARIAN,
    )
    names = {r.dish.name for r in results}
    assert names == {"Com chay", "Com chay khong sua"}


@pytest.mark.asyncio
async def test_distance_radius_filters(db_session) -> None:
    """Dishes outside radius_km are excluded."""
    user = await _seed_user(db_session)
    near_store = await _seed_store(db_session, user, lat=10.77, lng=106.70, name="Near")
    far_store = await _seed_store(db_session, user, lat=11.0, lng=107.0, name="Far")
    await _seed_dish(db_session, near_store, name="Near dish")
    await _seed_dish(db_session, far_store, name="Far dish")
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session, lat=LAT, lng=LNG, radius_km=1.0, excluded_allergens=[]
    )
    names = {r.dish.name for r in results}
    assert names == {"Near dish"}


@pytest.mark.asyncio
async def test_empty_result_when_all_unsafe(db_session) -> None:
    """When all nearby dishes are unsafe, result is []."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    await _seed_dish(
        db_session,
        store,
        name="Unsafe 1",
        allergens=[{"allergen": "Peanuts (Dau phong)", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await _seed_dish(
        db_session,
        store,
        name="Unsafe 2",
        allergens=[{"allergen": "Sua bo", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["PEANUTS", "MILK"],
    )
    assert results == []


# --------------------------------------------------------------------------- #
# SQL query inspection test (mandatory — proves NOT EXISTS + json_each in SQL)
# --------------------------------------------------------------------------- #

captured_sql: list[str] = []


def _before_cursor_execute(
    conn: Any,
    cursor: Any,
    statement: str,
    parameters: Any,
    context: Any,
    executemany: bool,
) -> None:
    captured_sql.append(statement)


@pytest.mark.asyncio
async def test_sql_emits_not_exists_and_json_each(db_session) -> None:
    """Mandatory SQL inspection: compiled SQL must contain NOT EXISTS + json_each.

    This proves allergen safety is enforced at the SQL boundary (Guardrail #7),
    not delegated to Python post-filtering.
    """
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)
    await _seed_dish(
        db_session,
        store,
        name="Com bo",
        allergens=[{"allergen": "Gluten", "risk_level": "MEDIUM", "source": "INFERRED"}],
    )
    await db_session.commit()

    # Attach event listener to capture compiled SQL.
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)
    event.listen(engine, "before_cursor_execute", _before_cursor_execute)
    try:
        captured_sql.clear()
        await fetch_safe_candidates(
            db_session,
            lat=LAT,
            lng=LNG,
            radius_km=3.0,
            excluded_allergens=["PEANUTS"],
        )
    finally:
        event.remove(engine, "before_cursor_execute", _before_cursor_execute)

    allergen_sql = "\n".join(captured_sql)
    # SQLAlchemy renders not_(exists(...)) as "NOT (EXISTS ...)", which is the
    # same SQL NOT EXISTS semantic.  Assert both components are present.
    assert (
        "NOT" in allergen_sql and "EXISTS" in allergen_sql
    ), f"Expected NOT EXISTS semantic in compiled SQL. Captured:\n{allergen_sql}"
    assert (
        "json_each" in allergen_sql
    ), f"Expected json_each in compiled SQL. Captured:\n{allergen_sql}"
    # Both allergen sources must appear.
    assert "dishes.allergens" in allergen_sql
    assert "menu_items.base_allergens" in allergen_sql


# --------------------------------------------------------------------------- #
# C2 + C3-SQL: PostgreSQL compilation & accented/2-char Vietnamese coverage
# --------------------------------------------------------------------------- #


def test_postgresql_compiled_sql_has_valid_lateral_and_geography_srid() -> None:
    """PostgreSQL SQL must use valid LATERAL table-valued functions and SRID 4326."""
    from sqlalchemy.dialects import postgresql

    from app.core.allergens import expand_sql_exact_terms, expand_sql_exclusion_terms
    from app.repositories.recommendation_repo import (
        _build_allergen_not_exists_clauses,
        _build_postgresql_candidates_stmt,
    )

    tokens = expand_sql_exclusion_terms(["PEANUTS", "FISH", "MOLLUSCS"])
    exact_tokens = expand_sql_exact_terms(["PEANUTS", "FISH", "MOLLUSCS"])
    clauses = _build_allergen_not_exists_clauses("postgresql", tokens, exact_tokens)
    stmt = _build_postgresql_candidates_stmt(
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        conditions=clauses,
        limit=20,
    )
    compiled_sql = str(stmt.compile(dialect=postgresql.dialect()))

    # Clause 1: LATERAL jsonb_array_elements with aliased .value column
    assert "LATERAL jsonb_array_elements(dishes.allergens) AS " in compiled_sql
    assert "jsonb_extract_path_text(" in compiled_sql
    assert ".value," in compiled_sql

    # Clause 2: menu_items MUST precede LATERAL jsonb_array_elements_text
    assert (
        "FROM menu_items JOIN LATERAL jsonb_array_elements_text(menu_items.base_allergens) AS "
        in compiled_sql
    )
    assert compiled_sql.index("FROM menu_items") < compiled_sql.index(
        "jsonb_array_elements_text(menu_items.base_allergens)"
    )

    # Exact-match IN (...) for 2-char labels like Cá/Sò/Ốc
    assert "trim(" in compiled_sql
    assert " IN (" in compiled_sql

    # PostGIS geography cast MUST specify SRID 4326 (never -1)
    assert "geography(GEOMETRY,4326)" in compiled_sql
    assert "geography(GEOMETRY,-1)" not in compiled_sql


_VIETNAMESE_ALLERGEN_CASES = [
    ("Đậu phộng", "PEANUTS"),
    ("Lạc", "PEANUTS"),
    ("Đậu nành", "SOYBEANS"),
    ("Trứng", "EGGS"),
    ("Sữa", "MILK"),
    ("Cá", "FISH"),
    ("Nước mắm", "FISH"),
    ("Tôm", "CRUSTACEANS"),
    ("Hải sản", "FISH"),
    ("Hải sản", "CRUSTACEANS"),
    ("Hải sản", "MOLLUSCS"),
    ("Ốc", "MOLLUSCS"),
    ("Sò", "MOLLUSCS"),
    ("Nghêu", "MOLLUSCS"),
    ("Bánh mì", "GLUTEN"),
    ("Bột mì", "GLUTEN"),
    ("Mè", "SESAME"),
    ("Vừng", "SESAME"),
    ("Cần tây", "CELERY"),
    ("Mù tạt", "MUSTARD"),
    ("Hạt điều", "TREE_NUTS"),
    ("Hạnh nhân", "TREE_NUTS"),
    # 2-char unaccented labels
    ("Ca", "FISH"),
    ("Oc", "MOLLUSCS"),
    ("So", "MOLLUSCS"),
    ("Me", "SESAME"),
]


@pytest.mark.parametrize(
    ("raw_label", "excluded_key"),
    _VIETNAMESE_ALLERGEN_CASES,
    ids=[f"{lbl}-{key}" for lbl, key in _VIETNAMESE_ALLERGEN_CASES],
)
@pytest.mark.asyncio
async def test_excludes_vietnamese_accented_and_2char_in_both_sources(
    db_session,
    raw_label: str,
    excluded_key: str,
) -> None:
    """Zero leakage for Vietnamese-only & 2-char labels in BOTH dishes and menu_items."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)

    safe_dish = await _seed_dish(db_session, store, name="Com trang an toan", allergens=[])
    dish_source_unsafe = await _seed_dish(
        db_session,
        store,
        name=f"Dish allergen {raw_label}",
        allergens=[{"allergen": raw_label, "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    base_menu_item = await _seed_menu_item(db_session, store, base_allergens=[raw_label])
    menu_source_unsafe = await _seed_dish(
        db_session,
        store,
        name=f"Base allergen {raw_label}",
        allergens=[],
        menu_item=base_menu_item,
    )
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=[excluded_key],
    )
    returned_ids = {r.dish.id for r in results}
    assert safe_dish.id in returned_ids
    assert dish_source_unsafe.id not in returned_ids
    assert menu_source_unsafe.id not in returned_ids


@pytest.mark.asyncio
async def test_fish_exclusion_does_not_false_positive_on_ca_phe_sua(db_session) -> None:
    """Excluding FISH blocks 'Cá'/'Nước mắm' without excluding 'Cà phê sữa'."""
    user = await _seed_user(db_session)
    store = await _seed_store(db_session, user)

    coffee_menu = await _seed_menu_item(
        db_session, store, base_allergens=["Cà phê sữa"], category=ItemCategory.BEVERAGE
    )
    coffee_dish = await _seed_dish(
        db_session,
        store,
        name="Cà phê sữa đá",
        category=ItemCategory.BEVERAGE,
        allergens=[{"allergen": "Cà phê sữa", "risk_level": "LOW", "source": "EXPLICIT"}],
        menu_item=coffee_menu,
    )
    fish_dish = await _seed_dish(
        db_session,
        store,
        name="Cá kho tộ",
        allergens=[{"allergen": "Cá", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    fish_sauce_dish = await _seed_dish(
        db_session,
        store,
        name="Cơm tấm nước mắm",
        allergens=[{"allergen": "Nước mắm", "risk_level": "HIGH", "source": "INFERRED"}],
    )
    await db_session.commit()

    results = await fetch_safe_candidates(
        db_session,
        lat=LAT,
        lng=LNG,
        radius_km=3.0,
        excluded_allergens=["FISH"],
    )
    returned_ids = {r.dish.id for r in results}
    assert coffee_dish.id in returned_ids
    assert fish_dish.id not in returned_ids
    assert fish_sauce_dish.id not in returned_ids


__all__ = [
    "fetch_safe_candidates",
]
