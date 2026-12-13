"""Integration tests for GET/PUT /api/v1/users/me/preferences.

Verifies:
  * Default read-only response (no DB mutation when no profile exists)
  * Persisted profile round-trip
  * Vietnamese/English/composite "Hải sản" normalization
  * Invalid allergen → 422 (strict=True)
  * Invalid category → 422
  * Negative max_budget → 422
  * 401 unauthenticated
  * 403 for STORE_PARTNER / ADMIN
"""

import pytest
from httpx import AsyncClient

from app.repositories import preference_repo


@pytest.mark.asyncio
async def test_get_preferences_returns_defaults_without_mutation(
    client: AsyncClient, consumer: dict[str, object], db_session
) -> None:
    """GET returns defaults when no profile is set, without creating a row."""
    response = await client.get("/api/v1/users/me/preferences", headers=consumer["headers"])
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == str(consumer["user"].id)
    assert body["excluded_allergens"] == []
    assert body["dietary_preference"] == "NONE"
    assert body["preferred_categories"] == []
    assert body["max_budget"] is None
    assert body["id"] is None
    assert body["updated_at"] is None

    # No preference row should have been created.
    pref = await preference_repo.get_by_user_id(db_session, consumer["user"].id)
    assert pref is None


@pytest.mark.asyncio
async def test_put_and_get_preferences_normalizes_allergens(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """PUT normalizes Vietnamese/English/composite allergens and persists."""
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={
            "excluded_allergens": ["đậu phộng", "Hải sản", "PEANUTS"],
            "dietary_preference": "VEGAN",
            "preferred_categories": ["rice", "NOODLES"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    # Canonical EUAllergen keys, composite expanded, deduplicated.
    assert sorted(body["excluded_allergens"]) == [
        "CRUSTACEANS",
        "FISH",
        "MOLLUSCS",
        "PEANUTS",
    ]
    assert body["dietary_preference"] == "VEGAN"
    assert sorted(body["preferred_categories"]) == ["NOODLES", "RICE"]

    # GET reflects the persisted profile.
    get_resp = await client.get("/api/v1/users/me/preferences", headers=consumer["headers"])
    assert get_resp.status_code == 200
    assert get_resp.json()["excluded_allergens"] == body["excluded_allergens"]


@pytest.mark.asyncio
async def test_put_preferences_partial_update_preserves_unset(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """Partial update preserves fields that are not sent."""
    await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={
            "excluded_allergens": ["sữa"],
            "dietary_preference": "NONE",
            "preferred_categories": ["RICE"],
        },
    )
    # Update only dietary_preference.
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"dietary_preference": "VEGETARIAN"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["dietary_preference"] == "VEGETARIAN"
    assert body["preferred_categories"] == ["RICE"]  # preserved
    assert body["excluded_allergens"] == ["MILK"]  # preserved


@pytest.mark.asyncio
async def test_put_preferences_invalid_allergen_422(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """PUT with an unrecognized allergen returns 422 (strict=True)."""
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"excluded_allergens": ["không tồn tại"]},
    )
    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_put_preferences_invalid_category_422(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """PUT with an invalid category returns 422."""
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"preferred_categories": ["NOT_A_CATEGORY"]},
    )
    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_put_preferences_negative_max_budget_422(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """PUT with negative max_budget returns 422."""
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"max_budget": -1000},
    )
    assert response.status_code == 422, response.text


@pytest.mark.asyncio
async def test_preferences_unauthenticated(client: AsyncClient) -> None:
    """Missing bearer token returns 401."""
    response = await client.get("/api/v1/users/me/preferences")
    assert response.status_code == 401

    response = await client.put("/api/v1/users/me/preferences")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_preferences_store_partner_forbidden(
    client: AsyncClient, store_partner: dict[str, object]
) -> None:
    """STORE_PARTNER cannot access consumer preference endpoints (403)."""
    response = await client.get("/api/v1/users/me/preferences", headers=store_partner["headers"])
    assert response.status_code == 403

    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=store_partner["headers"],
        json={"excluded_allergens": ["sữa"]},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_preferences_max_budget_serialization(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """max_budget is returned as a float."""
    response = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"max_budget": 75000},
    )
    assert response.status_code == 200, response.text
    assert response.json()["max_budget"] == 75000.0


@pytest.mark.asyncio
async def test_put_preferences_preserves_and_clears_max_budget_to_null(
    client: AsyncClient, consumer: dict[str, object]
) -> None:
    """Setting max_budget=50000, partial update preserving it, then clearing with null."""
    set_resp = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"max_budget": 50000, "preferred_categories": ["RICE"]},
    )
    assert set_resp.status_code == 200, set_resp.text
    assert set_resp.json()["max_budget"] == 50000.0

    # Partial update omitting max_budget must preserve 50000.0
    partial_resp = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"dietary_preference": "VEGETARIAN"},
    )
    assert partial_resp.status_code == 200, partial_resp.text
    assert partial_resp.json()["max_budget"] == 50000.0
    assert partial_resp.json()["dietary_preference"] == "VEGETARIAN"

    # Explicit max_budget: null must clear it to None
    clear_resp = await client.put(
        "/api/v1/users/me/preferences",
        headers=consumer["headers"],
        json={"max_budget": None},
    )
    assert clear_resp.status_code == 200, clear_resp.text
    assert clear_resp.json()["max_budget"] is None
    assert clear_resp.json()["dietary_preference"] == "VEGETARIAN"
    assert clear_resp.json()["preferred_categories"] == ["RICE"]

    get_resp = await client.get("/api/v1/users/me/preferences", headers=consumer["headers"])
    assert get_resp.status_code == 200
    assert get_resp.json()["max_budget"] is None
