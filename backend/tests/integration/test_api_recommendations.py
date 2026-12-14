"""Integration tests for AI Feature 2 recommendation endpoints."""

import time as _time
from datetime import time, timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.security import create_access_token, create_refresh_token
from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.repositories import preference_repo
from app.repositories.store_repo import format_point_wkt
from app.services import recommendation_service as recommendation_service_module


@pytest.fixture(autouse=True)
def _disable_unmocked_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recommendation_service_module, "_configured_gemini_adapter", lambda: None)


async def _seed_consumer_with_dishes(
    db_session: Any,
    *,
    excluded_allergens: list[str] | None = None,
) -> dict[str, Any]:
    """Create a consumer, an approved store and two dishes (one unsafe allergen)."""
    from app.models.user import User

    consumer = User(
        email=f"{uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used",
        full_name="Consumer",
        role=UserRole.CONSUMER,
    )
    db_session.add(consumer)
    await db_session.flush()

    store = Store(
        owner_id=consumer.id,
        name="Test Store",
        address="123 Test Street",
        location=format_point_wkt(longitude=106.70, latitude=10.77),
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(store)
    await db_session.flush()

    safe = Dish(
        store_id=store.id,
        name="Com bo an toan",
        category=ItemCategory.RICE,
        original_price=Decimal("50000"),
        rescue_price=Decimal("25000"),
        pickup_start_time=time(10, 0),
        pickup_end_time=time(23, 59),
        total_quantity=5,
        remaining_quantity=5,
        status=DishStatus.ACTIVE,
        allergens=[
            {
                "allergen": "Gluten",
                "risk_level": "MEDIUM",
                "source": "INFERRED",
                "reason": "Co bot mi",
            }
        ],
        dietary_type=DietaryType.NON_VEGAN,
    )
    unsafe = Dish(
        store_id=store.id,
        name="Goi cuon dau phong",
        category=ItemCategory.RICE,
        original_price=Decimal("40000"),
        rescue_price=Decimal("20000"),
        pickup_start_time=time(10, 0),
        pickup_end_time=time(23, 59),
        total_quantity=5,
        remaining_quantity=5,
        status=DishStatus.ACTIVE,
        allergens=[
            {
                "allergen": "Peanuts (Dau phong)",
                "risk_level": "HIGH",
                "source": "EXPLICIT",
                "reason": "Co dau phong",
            }
        ],
        dietary_type=DietaryType.NON_VEGAN,
    )
    db_session.add_all([safe, unsafe])
    await db_session.commit()

    return {
        "consumer_id": str(consumer.id),
        "store_id": str(store.id),
        "safe_name": safe.name,
        "unsafe_name": unsafe.name,
    }


# --------------------------------------------------------------------------- #
# Preference CRUD
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_get_preferences_returns_defaults_when_none(
    client: AsyncClient, consumer: dict[str, object], db_session: Any
) -> None:
    response = await client.get("/api/v1/users/me/preferences", headers=consumer["headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == str(consumer["user"].id)
    assert body["excluded_allergens"] == []
    assert body["dietary_preference"] == "NONE"


@pytest.mark.asyncio
async def test_put_and_get_preferences_normalizes_allergens(
    client: AsyncClient, consumer: dict[str, object], db_session: Any
) -> None:
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={
            "excluded_allergens": ["dau phong", "PEANUTS", "Hai san"],
            "dietary_preference": "VEGAN",
            "preferred_categories": ["RICE"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    # Canonical EUAllergen keys, composite "Hai san" expanded, duplicates removed.
    assert sorted(body["excluded_allergens"]) == [
        "CRUSTACEANS",
        "FISH",
        "MOLLUSCS",
        "PEANUTS",
    ]
    assert body["dietary_preference"] == "VEGAN"
    assert body["preferred_categories"] == ["RICE"]

    get_resp = await client.get("/api/v1/users/me/preferences", headers=consumer["headers"])
    assert get_resp.status_code == 200
    assert sorted(get_resp.json()["excluded_allergens"]) == [
        "CRUSTACEANS",
        "FISH",
        "MOLLUSCS",
        "PEANUTS",
    ]


# --------------------------------------------------------------------------- #
# Personalized recommendations
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_personalized_excludes_allergens_and_ranks(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
) -> None:
    seeded = await _seed_consumer_with_dishes(db_session)
    # Set preference for the *requesting* consumer (fixture user), not the
    # seed-created user — the endpoint resolves preferences from the JWT sub.
    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_fallback"] is True
    names = {item["name"] for item in body["items"]}
    assert seeded["safe_name"] in names
    assert seeded["unsafe_name"] not in names
    for item in body["items"]:
        assert "ai_justification" in item and item["ai_justification"]
        assert "breakdown" in item


@pytest.mark.asyncio
async def test_personalized_store_partner_forbidden(
    client: AsyncClient, store_partner: dict[str, object]
) -> None:
    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=store_partner["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_personalized_unauthorized(client: AsyncClient) -> None:
    response = await client.get(
        "/api/v1/recommendations/personalized",
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 401


# --------------------------------------------------------------------------- #
# Semantic dish search
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_semantic_search_excludes_allergens(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
) -> None:
    seeded = await _seed_consumer_with_dishes(db_session)
    # Set preference for the *requesting* consumer (fixture user).
    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=consumer["headers"],
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["is_fallback"] is True
    names = {item["name"] for item in body["items"]}
    assert seeded["safe_name"] in names
    assert seeded["unsafe_name"] not in names
    assert "extracted_filters" in body
    assert body["is_fallback"] is True
    assert {"items", "total", "extracted_filters", "is_fallback"} <= set(body)
    assert {
        "id",
        "store_id",
        "name",
        "current_price",
        "score",
        "breakdown",
        "ai_justification",
    } <= set(body["items"][0])


@pytest.mark.asyncio
async def test_semantic_search_anonymous_returns_200(
    client: AsyncClient,
    db_session: Any,
) -> None:
    """Anonymous semantic search without Authorization header returns 200 (guest mode)."""
    await _seed_consumer_with_dishes(db_session)
    response = await client.post(
        "/api/v1/dishes/search-semantic",
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200
    body = response.json()
    assert "items" in body
    assert "total" in body
    assert "extracted_filters" in body
    assert "is_fallback" in body


@pytest.mark.asyncio
async def test_semantic_search_invalid_or_expired_token_returns_401_fail_closed(
    client: AsyncClient,
    consumer: dict[str, Any],
    db_session: Any,
) -> None:
    """Fail-closed auth (R-02): bad/expired/refresh/unknown tokens must raise 401, never guest."""
    await _seed_consumer_with_dishes(db_session)
    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )
    payload = {"query": "goi cuon", "lat": 10.77, "lng": 106.70, "radius_km": 3}

    expired_token = create_access_token(consumer["user"].id, expires_delta=timedelta(seconds=-10))
    refresh_token = create_refresh_token(consumer["user"].id)
    unknown_user_token = create_access_token(uuid4())

    invalid_headers = [
        {"Authorization": "Bearer bad-token"},
        {"Authorization": f"Bearer {expired_token}"},
        {"Authorization": f"Bearer {refresh_token}"},
        {"Authorization": f"Bearer {unknown_user_token}"},
        {"Authorization": "Basic dXNlcjpwYXNz"},
        {"Authorization": "Bearer "},
    ]
    for headers in invalid_headers:
        response = await client.post(
            "/api/v1/dishes/search-semantic",
            headers=headers,
            json=payload,
        )
        assert (
            response.status_code == 401
        ), f"Expected 401 for {headers}, got {response.status_code}"
        assert response.headers.get("www-authenticate") == "Bearer"


@pytest.mark.asyncio
async def test_semantic_search_inactive_user_returns_403_fail_closed(
    client: AsyncClient,
    db_session: Any,
) -> None:
    """Fail-closed auth (R-02): deactivated user token must return 403 Inactive user."""
    inactive_user = User(
        email=f"inactive-{uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used",
        full_name="Inactive Consumer",
        role=UserRole.CONSUMER,
        is_active=False,
    )
    db_session.add(inactive_user)
    await db_session.commit()

    token = create_access_token(inactive_user.id)
    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers={"Authorization": f"Bearer {token}"},
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Inactive user"


# --------------------------------------------------------------------------- #
# Resilience / Fault-Injection: missing key, timeout, 429, network, schema
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_personalized_missing_gemini_key_falls_back_200(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing Gemini key must degrade to deterministic 200 fallback, never 500."""
    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: None,
    )

    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    started = _time.perf_counter()
    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 3},
    )
    elapsed_ms = (_time.perf_counter() - started) * 1000

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body["items"]) >= 0
    for item in body["items"]:
        assert "ai_justification" in item and item["ai_justification"]
    assert elapsed_ms < 300, f"Fallback took {elapsed_ms:.1f}ms, expected < 300ms"


@pytest.mark.asyncio
async def test_personalized_gemini_timeout_falls_back_200(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gemini timeout must degrade to deterministic 200 fallback, never 500."""

    class SlowGemini:
        async def generate_content(self, *, model, contents, config):
            raise TimeoutError("gemini timeout")

    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: SlowGemini(),
    )

    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    started = _time.perf_counter()
    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 3},
    )
    elapsed_ms = (_time.perf_counter() - started) * 1000

    assert response.status_code == 200, response.text
    body = response.json()
    for item in body["items"]:
        assert "ai_justification" in item and item["ai_justification"]
    assert elapsed_ms < 300, f"Fallback took {elapsed_ms:.1f}ms, expected < 300ms"


@pytest.mark.asyncio
async def test_personalized_gemini_malformed_schema_falls_back_200(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gemini returning invalid JSON/schema must degrade to 200 fallback."""

    class BadSchemaGemini:
        async def generate_content(self, *, model, contents, config):
            class FakeResp:
                parsed = None
                text = "{not valid json"

            return FakeResp()

    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: BadSchemaGemini(),
    )

    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    for item in body["items"]:
        assert "ai_justification" in item and item["ai_justification"]


@pytest.mark.asyncio
async def test_personalized_gemini_429_falls_back_200(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class RateLimitedGemini:
        async def generate_content(self, *, model, contents, config):
            raise RuntimeError("429 rate limit exceeded")

    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: RateLimitedGemini(),
    )
    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    response = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 3},
    )

    assert response.status_code == 200, response.text


@pytest.mark.asyncio
async def test_semantic_search_missing_gemini_falls_back_200(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Anonymous semantic search with no Gemini key must return 200 fallback."""
    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: None,
    )

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=consumer["headers"],
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "extracted_filters" in body
    assert body["is_fallback"] is True


@pytest.mark.asyncio
async def test_semantic_search_gemini_error_falls_back_200(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Gemini error during semantic extraction must fall back to 200."""

    class ErrorGemini:
        async def generate_content(self, *, model, contents, config):
            raise ConnectionError("network down")

    monkeypatch.setattr(
        recommendation_service_module,
        "_configured_gemini_adapter",
        lambda: ErrorGemini(),
    )

    response = await client.post(
        "/api/v1/dishes/search-semantic",
        headers=consumer["headers"],
        json={"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "extracted_filters" in body
    assert body["is_fallback"] is True


@pytest.mark.asyncio
async def test_no_500_under_any_ai_fault(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
) -> None:
    """Meta-test: every AI fault path must return 200 or 4xx/503, never 500."""
    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        excluded_allergens=["PEANUTS"],
    )

    endpoints = [
        ("GET", "/api/v1/recommendations/personalized", None),
        (
            "POST",
            "/api/v1/dishes/search-semantic",
            {"query": "com bo", "lat": 10.77, "lng": 106.70, "radius_km": 3},
        ),
    ]

    for method, path, json_body in endpoints:
        if method == "GET":
            resp = await client.get(
                path,
                headers=consumer["headers"],
                params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 3},
            )
        else:
            resp = await client.post(path, headers=consumer["headers"], json=json_body)

        assert resp.status_code != 500, f"{method} {path} returned 500: {resp.text}"
        assert resp.status_code in (
            200,
            401,
            403,
            422,
        ), f"{method} {path} unexpected {resp.status_code}"


@pytest.mark.asyncio
async def test_personalized_respects_dietary_preference_and_max_budget(
    client: AsyncClient,
    consumer: dict[str, object],
    db_session: Any,
) -> None:
    """GET /recommendations/personalized enforces dietary_preference in SQL and max_budget."""
    from app.models.user import DietaryPreference, User

    owner = User(
        email=f"owner-{uuid4().hex[:8]}@ecobite.vn",
        hashed_password="not-used",
        full_name="Owner",
        role=UserRole.STORE_PARTNER,
    )
    db_session.add(owner)
    await db_session.flush()
    store = Store(
        owner_id=owner.id,
        name="Chay Store",
        address="123 Nguyen Hue",
        location=format_point_wkt(longitude=106.70, latitude=10.77),
        kyc_status=KycStatus.APPROVED,
    )
    db_session.add(store)
    await db_session.flush()

    dishes = [
        Dish(
            store_id=store.id,
            name="Com chay hop tui tien",
            category=ItemCategory.RICE,
            original_price=Decimal("40000"),
            rescue_price=Decimal("20000"),
            override_discounted_price=Decimal("20000"),
            pickup_start_time=time(10, 0),
            pickup_end_time=time(23, 59),
            total_quantity=5,
            remaining_quantity=5,
            status=DishStatus.ACTIVE,
            allergens=[],
            dietary_type=DietaryType.VEGAN,
        ),
        Dish(
            store_id=store.id,
            name="Com chay vuot ngan sach",
            category=ItemCategory.RICE,
            original_price=Decimal("90000"),
            rescue_price=Decimal("45000"),
            override_discounted_price=Decimal("60000"),
            pickup_start_time=time(10, 0),
            pickup_end_time=time(23, 59),
            total_quantity=5,
            remaining_quantity=5,
            status=DishStatus.ACTIVE,
            allergens=[],
            dietary_type=DietaryType.VEGAN,
        ),
        Dish(
            store_id=store.id,
            name="Com suon man re",
            category=ItemCategory.RICE,
            original_price=Decimal("30000"),
            rescue_price=Decimal("15000"),
            override_discounted_price=Decimal("15000"),
            pickup_start_time=time(10, 0),
            pickup_end_time=time(23, 59),
            total_quantity=5,
            remaining_quantity=5,
            status=DishStatus.ACTIVE,
            allergens=[],
            dietary_type=DietaryType.NON_VEGAN,
        ),
    ]
    db_session.add_all(dishes)
    await db_session.commit()

    await preference_repo.create_or_update(
        db_session,
        consumer["user"].id,
        dietary_preference=DietaryPreference.VEGAN,
        max_budget=Decimal("30000"),
    )

    resp = await client.get(
        "/api/v1/recommendations/personalized",
        headers=consumer["headers"],
        params={"lat": 10.77, "lng": 106.70, "radius_km": 3, "top_k": 10},
    )
    assert resp.status_code == 200, resp.text
    names = [item["name"] for item in resp.json()["items"]]
    assert names == ["Com chay hop tui tien"]
