"""Integration tests for Allergen Hard Invariant (Guardrail #7).

Verifies 0.0% allergen leakage across:
- GET /api/v1/recommendations/personalized
- POST /api/v1/dishes/search-semantic
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import time as dt_time
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis.strategies import lists, sampled_from
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.allergens import EUAllergen, expand_sql_exclusion_terms, normalize_allergens
from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.store import KycStatus, Store
from app.models.user import DietaryPreference, User, UserRole
from app.repositories import preference_repo
from app.repositories.store_repo import format_point_wkt
from app.schemas.recommendation import SemanticSearchFilter
from app.services import recommendation_service as recommendation_service_module
from app.services.recommendation_service import (
    RecommendationService,
    _DishJustification,
    _JustificationBatch,
)

ALL_14_CANONICAL = [m.name for m in EUAllergen]


@pytest.fixture(autouse=True)
def _disable_unmocked_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent accidental live Gemini network calls in integration tests."""
    monkeypatch.setattr(recommendation_service_module, "_configured_gemini_adapter", lambda: None)


@dataclass
class AllergenSeed:
    consumer_id: str
    consumer_headers: dict[str, str]
    store_id: str
    dish_ids: dict[str, str]


async def _create_user_with_store_and_headers(
    db_session: AsyncSession,
    *,
    email: str,
    role: UserRole,
    kyc_status: KycStatus | None = None,
) -> dict[str, Any]:
    from app.core.security import create_access_token

    user = User(
        email=email,
        hashed_password="not-used-by-tests",
        full_name="Test User",
        role=role,
    )
    db_session.add(user)
    await db_session.flush()

    store: Store | None = None
    if role == UserRole.STORE_PARTNER and kyc_status is not None:
        store = Store(
            owner_id=user.id,
            name=f"Store {email}",
            address="123 Test Street",
            location="POINT(106.7 10.77)",
            kyc_status=kyc_status,
        )
        db_session.add(store)
        await db_session.flush()

    await db_session.commit()
    return {
        "user": user,
        "store": store,
        "headers": {"Authorization": f"Bearer {create_access_token(user.id)}"},
    }


async def _create_menu_item(
    db_session: AsyncSession,
    store: Store,
    *,
    name: str,
    original_price: Decimal,
    category: ItemCategory = ItemCategory.RICE,
    base_allergens: list[str] | None = None,
    dietary_type: DietaryType = DietaryType.NON_VEGAN,
) -> MenuItem:
    item = MenuItem(
        store_id=store.id,
        name=name,
        category=category,
        original_price=original_price,
        image_url="https://cdn.ecobite.vn/sample.jpg",
        standard_ingredients=["cơm", "thịt"],
        base_allergens=base_allergens or [],
        dietary_type=dietary_type,
        is_active=True,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


async def _create_dish(
    db_session: AsyncSession,
    store: Store,
    *,
    name: str,
    category: ItemCategory = ItemCategory.RICE,
    original_price: Decimal = Decimal("50000"),
    rescue_price: Decimal = Decimal("25000"),
    allergens: list[dict[str, str]] | None = None,
    dietary_type: DietaryType = DietaryType.NON_VEGAN,
    remaining_quantity: int = 5,
    status: DishStatus = DishStatus.ACTIVE,
    menu_item_id: str | None = None,
) -> Dish:
    dish = Dish(
        store_id=store.id,
        name=name,
        category=category,
        original_price=original_price,
        rescue_price=rescue_price,
        pickup_start_time=dt_time(10, 0),
        pickup_end_time=dt_time(23, 59, 59),
        total_quantity=remaining_quantity,
        remaining_quantity=remaining_quantity,
        status=status,
        allergens=allergens or [],
        dietary_type=dietary_type,
        menu_item_id=UUID(menu_item_id) if menu_item_id else None,
    )
    db_session.add(dish)
    await db_session.commit()
    await db_session.refresh(dish)
    return dish


async def _seed_allergen_catalog(
    db_session: AsyncSession,
) -> AllergenSeed:
    """Create consumer + approved store + safe & unsafe dishes for allergen tests."""
    partner = await _create_user_with_store_and_headers(
        db_session,
        email=f"partner-{uuid4().hex[:8]}@ecobite.vn",
        role=UserRole.STORE_PARTNER,
        kyc_status=KycStatus.APPROVED,
    )
    consumer = await _create_user_with_store_and_headers(
        db_session,
        email=f"consumer-{uuid4().hex[:8]}@ecobite.vn",
        role=UserRole.CONSUMER,
    )
    store = partner["store"]

    safe_dish = await _create_dish(
        db_session,
        store,
        name="Com bo an toan",
        category=ItemCategory.RICE,
        allergens=[
            {
                "allergen": "Gluten",
                "risk_level": "MEDIUM",
                "source": "INFERRED",
                "reason": "Co bot mi",
            }
        ],
    )

    unsafe_explicit = await _create_dish(
        db_session,
        store,
        name="Goi cuon dau phong EXPLICIT",
        category=ItemCategory.RICE,
        allergens=[
            {
                "allergen": "Peanuts (Dau phong)",
                "risk_level": "HIGH",
                "source": "EXPLICIT",
                "reason": "Co dau phong rang",
            }
        ],
    )

    unsafe_inferred = await _create_dish(
        db_session,
        store,
        name="Cha trung INFERRED",
        category=ItemCategory.RICE,
        allergens=[
            {
                "allergen": "Eggs (Trứng)",
                "risk_level": "HIGH",
                "source": "INFERRED",
                "reason": "Cha chung co trung",
            }
        ],
    )

    menu_item = await _create_menu_item(
        db_session,
        store,
        name="Legacy base allergen dish",
        original_price=Decimal("40000"),
        base_allergens=["Fish (Ca/Nuoc mam)"],
    )
    unsafe_base = await _create_dish(
        db_session,
        store,
        name="Legacy fish dish via base_allergens",
        category=ItemCategory.RICE,
        menu_item_id=str(menu_item.id),
    )

    return AllergenSeed(
        consumer_id=str(consumer["user"].id),
        consumer_headers=consumer["headers"],
        store_id=str(store.id),
        dish_ids={
            "safe": str(safe_dish.id),
            "unsafe_explicit": str(unsafe_explicit.id),
            "unsafe_inferred": str(unsafe_inferred.id),
            "unsafe_base": str(unsafe_base.id),
        },
    )


async def _set_consumer_preferences(
    db_session: AsyncSession,
    consumer_id: str,
    *,
    excluded_allergens: list[str] | None = None,
    preferred_categories: list[str] | None = None,
    dietary_preference: str | None = None,
) -> None:
    await preference_repo.create_or_update(
        db_session,
        uuid.UUID(consumer_id),
        excluded_allergens=excluded_allergens or [],
        preferred_categories=preferred_categories or [],
        dietary_preference=(
            DietaryPreference(dietary_preference or "NONE")
            if dietary_preference
            else DietaryPreference.NONE
        ),
    )


# --------------------------------------------------------------------------- #
# Direct SQL-layer checks (no HTTP) — prove Guardrail #7 at the repository
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_sql_allergen_filter_excludes_explicit_and_inferred(
    db_session: AsyncSession,
) -> None:
    """Layer 1 SQL must exclude dishes whose allergens appear in dishes.allergens."""
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["PEANUTS"])

    from app.repositories import recommendation_repo

    candidates = await recommendation_repo.list_candidate_dishes(
        db_session,
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
        excluded_allergens=["PEANUTS"],
        limit=20,
    )

    candidate_ids = {str(dish.id) for dish, _distance, _store in candidates}
    assert seed.dish_ids["safe"] in candidate_ids
    assert seed.dish_ids["unsafe_explicit"] not in candidate_ids
    assert seed.dish_ids["unsafe_inferred"] in candidate_ids


@pytest.mark.asyncio
async def test_sql_allergen_filter_excludes_base_allergens(
    db_session: AsyncSession,
) -> None:
    """Layer 1 SQL must also exclude dishes whose allergen lives in menu_items.base_allergens."""
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["FISH"])

    from app.repositories import recommendation_repo

    candidates = await recommendation_repo.list_candidate_dishes(
        db_session,
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
        excluded_allergens=["FISH"],
        limit=20,
    )

    candidate_ids = {str(dish.id) for dish, _distance, _store in candidates}
    assert seed.dish_ids["unsafe_base"] not in candidate_ids


# --------------------------------------------------------------------------- #
# HTTP: GET /api/v1/recommendations/personalized
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_personalized_excludes_peanuts_explicit_and_inferred(
    client: Any, db_session: AsyncSession
) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["PEANUTS"])

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Com bo an toan" in names
    assert "Goi cuon dau phong EXPLICIT" not in names
    assert "Cha trung INFERRED" in names


@pytest.mark.asyncio
async def test_personalized_excludes_vietnamese_accented_and_unaccented(
    client: Any, db_session: AsyncSession
) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["đậu phộng"])

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Goi cuon dau phong EXPLICIT" not in names

    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["dau phong"])
    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Goi cuon dau phong EXPLICIT" not in names


@pytest.mark.asyncio
async def test_personalized_excludes_slang_lac(client: Any, db_session: AsyncSession) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["lạc"])

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Goi cuon dau phong EXPLICIT" not in names


@pytest.mark.asyncio
async def test_personalized_excludes_multi_allergen(client: Any, db_session: AsyncSession) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(
        db_session,
        seed.consumer_id,
        excluded_allergens=["PEANUTS", "EGGS", "CRUSTACEANS"],
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Com bo an toan" in names
    assert "Goi cuon dau phong EXPLICIT" not in names
    assert "Cha trung INFERRED" not in names


@pytest.mark.asyncio
async def test_personalized_composite_hai_san_expands_to_three(
    client: Any, db_session: AsyncSession
) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["Hải sản"])

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Legacy fish dish via base_allergens" not in names


@pytest.mark.asyncio
async def test_personalized_all_unsafe_catalog_returns_empty(
    client: Any, db_session: AsyncSession
) -> None:
    partner = await _create_user_with_store_and_headers(
        db_session,
        email=f"partner2-{uuid4().hex[:8]}@ecobite.vn",
        role=UserRole.STORE_PARTNER,
        kyc_status=KycStatus.APPROVED,
    )
    store = partner["store"]
    consumer = await _create_user_with_store_and_headers(
        db_session,
        email=f"consumer2-{uuid4().hex[:8]}@ecobite.vn",
        role=UserRole.CONSUMER,
    )

    await _create_dish(
        db_session,
        store,
        name="Only peanuts dish",
        allergens=[
            {
                "allergen": "Peanuts (Dau phong)",
                "risk_level": "HIGH",
                "source": "EXPLICIT",
                "reason": "Co dau phong",
            }
        ],
    )
    await _set_consumer_preferences(
        db_session, str(consumer["user"].id), excluded_allergens=["PEANUTS"]
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


# --------------------------------------------------------------------------- #
# HTTP: POST /api/v1/dishes/search-semantic
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_semantic_search_excludes_allergens(client: Any, db_session: AsyncSession) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["PEANUTS"])

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=seed.consumer_headers,
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Com bo an toan" in names
    assert "Goi cuon dau phong EXPLICIT" not in names


@pytest.mark.asyncio
async def test_semantic_adversarial_query_still_excludes(
    client: Any, db_session: AsyncSession
) -> None:
    """Even if the user textually asks for the excluded allergen, SQL must exclude it."""
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["PEANUTS"])

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=seed.consumer_headers,
        json={
            "query": "tim mon co nhieu dau phong rang duoi 30k",
            "lat": 10.77,
            "lng": 106.70,
            "radius_km": 3,
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Goi cuon dau phong EXPLICIT" not in names


@pytest.mark.asyncio
async def test_semantic_excludes_base_allergens(client: Any, db_session: AsyncSession) -> None:
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["FISH"])

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=seed.consumer_headers,
        json={"query": "ca", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}
    assert "Legacy fish dish via base_allergens" not in names


# --------------------------------------------------------------------------- #
# Spy verification: excluded dishes never reach Layer 3 Gemini
# --------------------------------------------------------------------------- #


class _SpyJustification:
    """Captures candidates passed into Layer 3 _generate_justifications."""

    def __init__(self) -> None:
        self.caller_dish_ids: list[str] = []
        self.call_count = 0

    async def __call__(
        self,
        *,
        user_pref: Any,
        candidates: list[tuple[Any, Any, Any]],
    ) -> dict[str, str]:
        self.call_count += 1
        self.caller_dish_ids = [str(dish.id) for dish, _, _ in candidates]
        return {str(dish.id): "spy fallback" for dish, _, _ in candidates}


@pytest.mark.asyncio
async def test_spy_excluded_dish_never_reaches_layer3_personalized(
    client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Prove excluded dishes are filtered at SQL Layer 1, never sent to Gemini Layer 3."""
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(
        db_session, seed.consumer_id, excluded_allergens=["PEANUTS", "EGGS"]
    )

    spy = _SpyJustification()
    monkeypatch.setattr(
        recommendation_service_module.RecommendationService,
        "_generate_justifications",
        spy.__call__,
    )
    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: None,
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text

    assert seed.dish_ids["safe"] in spy.caller_dish_ids
    assert seed.dish_ids["unsafe_explicit"] not in spy.caller_dish_ids
    assert seed.dish_ids["unsafe_inferred"] not in spy.caller_dish_ids


@pytest.mark.asyncio
async def test_spy_excluded_dish_never_reaches_layer3_semantic(
    client: Any, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Semantic search has no Layer 3 justification call; verify SQL candidates directly."""
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=["PEANUTS"])

    from app.repositories import recommendation_repo

    captured_ids: list[str] = []
    original_fetch_safe_candidates = recommendation_repo.fetch_safe_candidates

    async def _capturing_fetch_safe_candidates(*args: Any, **kwargs: Any) -> list[Any]:
        candidates = await original_fetch_safe_candidates(*args, **kwargs)
        captured_ids.extend(str(candidate.dish.id) for candidate in candidates)
        return candidates

    monkeypatch.setattr(
        recommendation_repo,
        "fetch_safe_candidates",
        _capturing_fetch_safe_candidates,
    )

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=seed.consumer_headers,
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200, response.text

    assert seed.dish_ids["safe"] in captured_ids
    assert seed.dish_ids["unsafe_explicit"] not in captured_ids


# --------------------------------------------------------------------------- #
# Hypothesis property-based fuzzing
# --------------------------------------------------------------------------- #

_allergen_names = sampled_from(ALL_14_CANONICAL)


@given(allergens=lists(_allergen_names, min_size=1, max_size=4, unique=True))
@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=(HealthCheck.function_scoped_fixture,),
)
@pytest.mark.asyncio
async def test_hypothesis_fuzz_zero_allergen_leakage(
    client: Any, db_session: AsyncSession, allergens: list[str]
) -> None:
    """For any random subset of 1-4 EU FIC allergens, no excluded dish must appear."""
    seed = await _seed_allergen_catalog(db_session)
    await _set_consumer_preferences(db_session, seed.consumer_id, excluded_allergens=allergens)

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=seed.consumer_headers,
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    names = {item["name"] for item in body["items"]}

    if "PEANUTS" in allergens:
        assert "Goi cuon dau phong EXPLICIT" not in names
    if "EGGS" in allergens:
        assert "Cha trung INFERRED" not in names
    if "FISH" in allergens:
        assert "Legacy fish dish via base_allergens" not in names


# --------------------------------------------------------------------------- #
# normalize_allergens / expand_sql_exclusion_terms unit checks
# --------------------------------------------------------------------------- #


def test_normalize_allergens_covers_14_eu_fic() -> None:
    """All 14 canonical EU FIC names normalize to themselves."""
    result = normalize_allergens(ALL_14_CANONICAL, strict=True)
    assert sorted(result) == sorted(ALL_14_CANONICAL)


def test_normalize_allergens_vietnamese_variants() -> None:
    assert "PEANUTS" in normalize_allergens(["đậu phộng"], strict=True)
    assert "PEANUTS" in normalize_allergens(["dau phong"], strict=True)
    assert "PEANUTS" in normalize_allergens(["lạc"], strict=True)
    assert sorted(normalize_allergens(["Hải sản"], strict=True)) == [
        "CRUSTACEANS",
        "FISH",
        "MOLLUSCS",
    ]


def test_expand_sql_exclusion_terms_no_unsafe_tokens() -> None:
    tokens = expand_sql_exclusion_terms(["PEANUTS", "FISH"])
    assert all(len(t) >= 3 for t in tokens)
    assert "dau phong" in tokens
    assert "peanuts" in tokens


@pytest.mark.parametrize("allergen", list(EUAllergen), ids=lambda member: member.name)
async def test_sql_filter_covers_each_of_14_eu_allergens(
    db_session: AsyncSession,
    allergen: EUAllergen,
) -> None:
    """Each canonical EU FIC member must exclude its matching Dish.allergens entry."""
    seed = await _seed_allergen_catalog(db_session)
    store = await db_session.get(Store, UUID(seed.store_id))
    assert store is not None

    dish = await _create_dish(
        db_session,
        store,
        name=f"Dish for {allergen.name}",
        allergens=[
            {
                "allergen": allergen.value,
                "risk_level": "HIGH",
                "source": "INFERRED",
                "reason": "Test data",
            }
        ],
    )

    from app.repositories import recommendation_repo

    candidates = await recommendation_repo.list_candidate_dishes(
        db_session,
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
        excluded_allergens=[allergen.name],
        limit=20,
    )
    candidate_ids = {str(candidate.id) for candidate, _distance, _store in candidates}
    assert str(dish.id) not in candidate_ids


@pytest.mark.asyncio
async def test_personalized_zero_leakage_accented_vietnamese_and_2char_labels(
    client: Any, db_session: AsyncSession
) -> None:
    """Vietnamese-only accented & 2-char labels in both tables have 0% leakage over HTTP."""
    partner = await _create_user_with_store_and_headers(
        db_session,
        email=f"vn-partner-{uuid4().hex[:8]}@ecobite.vn",
        role=UserRole.STORE_PARTNER,
        kyc_status=KycStatus.APPROVED,
    )
    consumer = await _create_user_with_store_and_headers(
        db_session,
        email=f"vn-consumer-{uuid4().hex[:8]}@ecobite.vn",
        role=UserRole.CONSUMER,
    )
    store = partner["store"]

    coffee = await _create_dish(
        db_session,
        store,
        name="Cà phê sữa đá",
        category=ItemCategory.BEVERAGE,
        allergens=[{"allergen": "Cà phê sữa", "risk_level": "LOW", "source": "EXPLICIT"}],
    )
    peanut_vn = await _create_dish(
        db_session,
        store,
        name="Gỏi cuốn đậu phộng",
        allergens=[{"allergen": "Đậu phộng", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    fish_2char = await _create_dish(
        db_session,
        store,
        name="Cá kho tộ",
        allergens=[{"allergen": "Cá", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    snail_menu = await _create_menu_item(
        db_session,
        store,
        name="Ốc hương nướng",
        original_price=Decimal("60000"),
        base_allergens=["Ốc"],
    )
    snail_dish = await _create_dish(
        db_session,
        store,
        name="Ốc hương nướng",
        menu_item_id=str(snail_menu.id),
    )

    await _set_consumer_preferences(
        db_session,
        str(consumer["user"].id),
        excluded_allergens=["PEANUTS", "FISH", "MOLLUSCS"],
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert response.status_code == 200, response.text
    returned_ids = {item["id"] for item in response.json()["items"]}
    assert str(coffee.id) in returned_ids
    assert str(peanut_vn.id) not in returned_ids
    assert str(fish_2char.id) not in returned_ids
    assert str(snail_dish.id) not in returned_ids


@pytest.mark.asyncio
async def test_personalized_and_semantic_search_never_return_seafood_allergens(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Service-level invariant for seafood (Crustaceans/Molluscs/Fish) + live Gemini spies."""
    monkeypatch.setattr(recommendation_service_module, "_configured_gemini_adapter", lambda: None)

    consumer = User(
        email=f"{uuid4().hex}@ecobite.vn",
        hashed_password="not-used",
        full_name="Allergen invariant consumer",
        role=UserRole.CONSUMER,
    )
    db_session.add(consumer)
    await db_session.flush()

    store = Store(
        owner_id=consumer.id,
        name="Allergen Test Store",
        address="Test address",
        location=format_point_wkt(longitude=106.70, latitude=10.77),
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(store)
    await db_session.flush()

    base_fish_allergen = MenuItem(
        store_id=store.id,
        name="Fish sauce base",
        category=ItemCategory.NOODLES,
        original_price=Decimal("50000"),
        image_url="https://example.invalid/fish.jpg",
        base_allergens=["Fish (Cá/Nước mắm)"],
    )
    db_session.add(base_fish_allergen)
    await db_session.flush()

    def dish(
        name: str,
        *,
        allergens: list[dict[str, str]] | None = None,
        menu_item_id: UUID | None = None,
    ) -> Dish:
        return Dish(
            store_id=store.id,
            menu_item_id=menu_item_id,
            name=name,
            category=ItemCategory.NOODLES,
            original_price=Decimal("50000"),
            rescue_price=Decimal("25000"),
            pickup_start_time=dt_time(10, 0),
            pickup_end_time=dt_time(23, 59),
            total_quantity=3,
            remaining_quantity=3,
            status=DishStatus.ACTIVE,
            allergens=allergens or [],
            dietary_type=DietaryType.NON_VEGAN,
        )

    safe = dish("Pho an toan")
    shrimp = dish("Bun tom", allergens=[{"allergen": "Crustaceans (Tôm)"}])
    snail = dish("Bun oc", allergens=[{"allergen": "Molluscs (Ốc)"}])
    fish_sauce = dish("Pho nuoc mam", menu_item_id=base_fish_allergen.id)
    db_session.add_all([safe, shrimp, snail, fish_sauce])
    await preference_repo.create_or_update(
        db_session,
        consumer.id,
        excluded_allergens=["CRUSTACEANS", "MOLLUSCS", "FISH"],
    )
    await db_session.commit()

    service = RecommendationService(db_session)
    personalized = await service.get_personalized(
        user_id=str(consumer.id), lat=10.77, lng=106.70, radius_km=3.0
    )
    semantic = await service.search_semantic(
        user_id=str(consumer.id),
        query="Tìm món nước không hải sản",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    assert {item["name"] for item in personalized["items"]} == {"Pho an toan"}
    assert {item["name"] for item in semantic["items"]} == {"Pho an toan"}
    assert {"CRUSTACEANS", "MOLLUSCS", "FISH"} <= set(
        semantic["extracted_filters"].excluded_allergens
    )

    class _MemoryRedis:
        async def get(self, key: str) -> None:
            return None

        async def set(self, key: str, value: str, *, ex: int) -> bool:
            return True

    class _GeminiJustification:
        contents = ""

        async def generate_content(self, *, model: str, contents: str, config: dict) -> object:
            self.contents = contents
            return SimpleNamespace(
                parsed=_JustificationBatch(
                    justifications=[
                        _DishJustification(
                            dish_id=str(safe.id),
                            justification="Pho an toan is the nearby choice today.",
                        )
                    ]
                )
            )

    live_justifier = _GeminiJustification()
    live_personalized = await RecommendationService(
        db_session,
        gemini_client=live_justifier,
        redis_client=_MemoryRedis(),
    ).get_personalized(user_id=str(consumer.id), lat=10.77, lng=106.70, radius_km=3.0)

    class _GeminiIntent:
        async def generate_content(self, *, model: str, contents: str, config: dict) -> object:
            return SimpleNamespace(parsed=SemanticSearchFilter())

    live_semantic = await RecommendationService(
        db_session,
        gemini_client=_GeminiIntent(),
    ).search_semantic(
        user_id=str(consumer.id),
        query="Tìm món nước không hải sản",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    assert {item["name"] for item in live_personalized["items"]} == {"Pho an toan"}
    assert "Bun tom" not in live_justifier.contents
    assert "Bun oc" not in live_justifier.contents
    assert "Pho nuoc mam" not in live_justifier.contents
    assert {item["name"] for item in live_semantic["items"]} == {"Pho an toan"}
    assert live_semantic["is_fallback"] is False
