"""Unit tests for RecommendationService (AI Feature 2 baseline)."""

import asyncio
from datetime import time
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory
from app.models.store import KycStatus, Store
from app.models.user import DietaryPreference, User, UserPreference, UserRole
from app.repositories import preference_repo
from app.schemas.recommendation import SemanticSearchFilter
from app.services import recommendation_service as recommendation_service_module
from app.services.recommendation_service import (
    GoogleGenAIRecommendationAdapter,
    RecommendationService,
    _DishJustification,
    _JustificationBatch,
)


class _FakeGeminiResponse:
    """Stand-in for a google-genai response carrying a parsed Pydantic model."""

    def __init__(self, parsed: object) -> None:
        self.parsed = parsed
        self.text = None


class _FakeGeminiClient:
    """Duck-typed Gemini client for unit tests."""

    def __init__(
        self,
        *,
        parsed: object | None = None,
        exc: Exception | None = None,
    ) -> None:
        self._parsed = parsed
        self._exc = exc
        self.calls = 0
        self.last_model: str | None = None
        self.last_contents: str | None = None

    async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:  # noqa: ANN401
        self.calls += 1
        self.last_model = model
        self.last_contents = contents
        if self._exc is not None:
            raise self._exc
        return _FakeGeminiResponse(self._parsed)


class _FakeRedis:
    """Minimal async Redis stand-in for recommendation cache tests."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.set_calls = 0
        self.ttls: list[int] = []

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def set(self, key: str, value: str, *, ex: int) -> bool:
        self.set_calls += 1
        self.ttls.append(ex)
        self.values[key] = value
        return True


@pytest.fixture(autouse=True)
def _disable_unmocked_gemini(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recommendation_service_module, "_configured_gemini_adapter", lambda: None)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


async def _create_user(db: AsyncSession, *, email: str, role: UserRole = UserRole.CONSUMER) -> User:
    user = User(
        email=email,
        hashed_password="not-used",
        full_name="Test User",
        role=role,
    )
    db.add(user)
    await db.flush()
    return user


async def _create_store(db: AsyncSession, *, owner: User, lat: float, lng: float) -> Store:
    from app.repositories.store_repo import format_point_wkt

    store = Store(
        owner_id=owner.id,
        name="Test Store",
        address="123 Test Street",
        location=format_point_wkt(longitude=lng, latitude=lat),
        kyc_status=KycStatus.APPROVED,
    )
    db.add(store)
    await db.flush()
    return store


async def _create_dish(
    db: AsyncSession,
    *,
    store: Store,
    name: str,
    category: ItemCategory = ItemCategory.RICE,
    original_price: Decimal = Decimal("50000"),
    remaining_quantity: int = 5,
    status: DishStatus = DishStatus.ACTIVE,
    allergens: list[dict] | None = None,
    pickup_end: time | None = None,
    rescue_price: Decimal | None = None,
    rule_discount_price: Decimal | None = None,
    override_discounted_price: Decimal | None = None,
    dietary_type: DietaryType = DietaryType.NON_VEGAN,
) -> Dish:
    pickup_end = pickup_end or time(23, 59)
    dish = Dish(
        store_id=store.id,
        name=name,
        category=category,
        original_price=original_price,
        rescue_price=rescue_price or original_price * Decimal("0.5"),
        rule_discount_price=rule_discount_price,
        override_discounted_price=override_discounted_price,
        pickup_start_time=time(10, 0),
        pickup_end_time=pickup_end,
        total_quantity=remaining_quantity,
        remaining_quantity=remaining_quantity,
        status=status,
        allergens=allergens or [],
        dietary_type=dietary_type,
    )
    db.add(dish)
    await db.flush()
    return dish


async def _set_preference(
    db: AsyncSession,
    *,
    user: User,
    excluded_allergens: list[str] | None = None,
    preferred_categories: list[str] | None = None,
    dietary_preference: DietaryPreference = DietaryPreference.NONE,
) -> UserPreference:
    return await preference_repo.create_or_update(
        db,
        user.id,
        excluded_allergens=excluded_allergens,
        preferred_categories=preferred_categories,
        dietary_preference=dietary_preference,
    )


# --------------------------------------------------------------------------- #
# Tests
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_get_personalized_excludes_allergens(db_session: AsyncSession) -> None:
    """0 % of dishes whose allergens intersect excluded_allergens may appear."""
    user = await _create_user(db_session, email="allergen-test@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _set_preference(db_session, user=user, excluded_allergens=["PEANUTS"])

    safe = await _create_dish(
        db_session,
        store=store,
        name="Com bo",
        category=ItemCategory.RICE,
        allergens=[{"allergen": "Gluten", "risk_level": "MEDIUM", "source": "INFERRED"}],
    )
    unsafe = await _create_dish(
        db_session,
        store=store,
        name="Goi cuon dau phong",
        category=ItemCategory.RICE,
        allergens=[{"allergen": "Peanuts (Dau phong)", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )

    service = RecommendationService(db_session)
    result = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=3
    )

    kept_names = {item["name"] for item in result["items"]}
    assert safe.name in kept_names
    assert unsafe.name not in kept_names
    assert result["total"] == 1


@pytest.mark.asyncio
async def test_get_personalized_scoring_and_top_k(db_session: AsyncSession) -> None:
    """Heuristic score is computed and Top-K ranking is respected."""
    user = await _create_user(db_session, email="score-test@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _set_preference(db_session, user=user, preferred_categories=[ItemCategory.RICE.value])

    await _create_dish(
        db_session,
        store=store,
        name="Com near",
        category=ItemCategory.RICE,
        override_discounted_price=Decimal("10000"),
    )
    # Farther away (different store, still within 3 km) -> lower proximity score.
    far_store = await _create_store(db_session, owner=user, lat=10.78, lng=106.71)
    await _create_dish(
        db_session,
        store=far_store,
        name="Com far",
        category=ItemCategory.RICE,
        original_price=Decimal("50000"),
    )

    service = RecommendationService(db_session)
    result = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=2
    )

    assert len(result["items"]) == 2
    # nearest/highest discount first.
    assert result["items"][0]["name"] == "Com near"
    assert result["items"][1]["name"] == "Com far"
    # Every item carries a breakdown and a non-empty justification.
    for item in result["items"]:
        assert set(item["breakdown"]) == {
            "proximity",
            "discount_urgency",
            "taste_match",
            "rush_active",
        }
        assert item["ai_justification"]


@pytest.mark.asyncio
async def test_get_personalized_gemini_fallback_on_error(db_session: AsyncSession) -> None:
    """Gemini error/timeout must not crash the endpoint; template fallback used."""
    user = await _create_user(db_session, email="fallback-test@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _set_preference(db_session, user=user)

    await _create_dish(db_session, store=store, name="Com fallback")

    # Gemini client that raises a timeout.
    service = RecommendationService(
        db_session,
        gemini_client=_FakeGeminiClient(exc=TimeoutError("Gemini timed out")),
    )
    result = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=3
    )

    assert len(result["items"]) == 1
    assert result["is_fallback"] is True
    assert result["items"][0]["name"] == "Com fallback"
    assert result["items"][0]["ai_justification"]
    assert "Com fallback" in result["items"][0]["ai_justification"]


@pytest.mark.asyncio
async def test_get_personalized_gemini_invalid_schema_fallback(db_session: AsyncSession) -> None:
    """Gemini returning a non-JustificationBatch payload falls back safely."""
    user = await _create_user(db_session, email="schema-test@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _set_preference(db_session, user=user)

    await _create_dish(db_session, store=store, name="Com schema")

    # Return a valid-shaped but wrong-type parsed object.
    service = RecommendationService(
        db_session,
        gemini_client=_FakeGeminiClient(parsed={"not": "a batch"}),
    )
    result = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=3
    )

    assert len(result["items"]) == 1
    assert result["is_fallback"] is True
    assert result["items"][0]["ai_justification"]


@pytest.mark.asyncio
async def test_normalize_excluded_allergens_canonical_keys() -> None:
    """Raw allergen inputs normalize to EUAllergen canonical keys."""
    from app.repositories.preference_repo import normalize_excluded_allergens

    assert normalize_excluded_allergens(["Dau phong", "PEANUTS", "Peanuts (Dau phong)"]) == [
        "PEANUTS"
    ]
    assert normalize_excluded_allergens(["Hai san", "CRUSTACEANS"]) == [
        "CRUSTACEANS",
        "MOLLUSCS",
        "FISH",
    ]
    assert normalize_excluded_allergens([]) == []
    assert normalize_excluded_allergens(["Unknown allergen"]) == []


@pytest.mark.asyncio
async def test_personalized_gemini_success_and_redis_cache_hit(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await _create_user(db_session, email="gemini-cache@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    dish = await _create_dish(db_session, store=store, name="Pho ga")
    redis = _FakeRedis()
    monkeypatch.setattr(recommendation_service_module, "get_redis", lambda: redis, raising=False)
    response = _JustificationBatch(
        justifications=[
            _DishJustification(dish_id=str(dish.id), justification="Toi nay pho ga dang giam gia.")
        ]
    )
    gemini = _FakeGeminiClient(parsed=response)

    first = await RecommendationService(db_session, gemini_client=gemini).get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0
    )
    second = await RecommendationService(db_session, gemini_client=gemini).get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0
    )

    assert first["is_fallback"] is False
    assert second["is_fallback"] is False
    assert first["items"][0]["ai_justification"] == "Toi nay pho ga dang giam gia."
    assert second["items"][0]["ai_justification"] == first["items"][0]["ai_justification"]
    assert redis.set_calls == 1
    assert redis.ttls == [300]
    assert gemini.calls == 1
    assert gemini.last_model == recommendation_service_module.settings.GEMINI_MODEL
    assert gemini.last_contents is not None
    assert store.name in gemini.last_contents
    assert "25000" in gemini.last_contents


@pytest.mark.asyncio
async def test_personalized_gemini_timeout_uses_fallback(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await _create_user(db_session, email="gemini-timeout@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _create_dish(db_session, store=store, name="Pho timeout")
    timed_out = False
    monkeypatch.setattr(
        recommendation_service_module.settings, "GEMINI_RECOMMENDATION_TIMEOUT_SECONDS", 0.001
    )

    class _SlowGeminiClient:
        async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
            nonlocal timed_out
            await asyncio.sleep(0.02)
            timed_out = True

    result = await RecommendationService(
        db_session, gemini_client=_SlowGeminiClient()
    ).get_personalized(user_id=str(user.id), lat=10.77, lng=106.70)

    assert timed_out is False
    assert result["is_fallback"] is True
    assert "Pho timeout" in result["items"][0]["ai_justification"]


@pytest.mark.asyncio
async def test_personalized_cache_errors_do_not_fail_gemini_response(
    db_session: AsyncSession,
) -> None:
    user = await _create_user(db_session, email="gemini-cache-error@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    dish = await _create_dish(db_session, store=store, name="Pho cache error")

    class _UnavailableRedis:
        async def get(self, key: str) -> None:
            raise RedisError("cache unavailable")

        async def set(self, key: str, value: str, *, ex: int) -> None:
            raise RedisError("cache unavailable")

    gemini = _FakeGeminiClient(
        parsed=_JustificationBatch(
            justifications=[
                _DishJustification(
                    dish_id=str(dish.id),
                    justification="Pho cache error is a locally available choice.",
                )
            ]
        )
    )
    result = await RecommendationService(
        db_session,
        gemini_client=gemini,
        redis_client=_UnavailableRedis(),
    ).get_personalized(user_id=str(user.id), lat=10.77, lng=106.70)

    assert (
        result["items"][0]["ai_justification"] == "Pho cache error is a locally available choice."
    )
    assert gemini.calls == 1


@pytest.mark.asyncio
async def test_semantic_search_uses_gemini_structured_filters(db_session: AsyncSession) -> None:
    user = await _create_user(db_session, email="semantic-live@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _create_dish(
        db_session,
        store=store,
        name="Pho ga",
        category=ItemCategory.NOODLES,
        rescue_price=Decimal("25000"),
    )
    service = RecommendationService(
        db_session,
        gemini_client=_FakeGeminiClient(
            parsed=SemanticSearchFilter(
                max_price=Decimal("30000"),
                categories=[ItemCategory.NOODLES],
                keywords=["pho"],
            )
        ),
    )

    result = await service.search_semantic(
        user_id=str(user.id),
        query="Tìm món nước nóng dưới 30k",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    assert result["is_fallback"] is False
    assert result["total"] == 1
    assert result["items"][0]["name"] == "Pho ga"
    assert result["extracted_filters"].max_price == Decimal("30000")


@pytest.mark.parametrize("failure", ["provider", "timeout"])
@pytest.mark.asyncio
async def test_semantic_search_provider_failure_uses_regex_fallback(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    if failure == "provider":
        client = _FakeGeminiClient(exc=RuntimeError("provider unavailable"))
    else:
        monkeypatch.setattr(
            recommendation_service_module.settings,
            "GEMINI_RECOMMENDATION_TIMEOUT_SECONDS",
            0.001,
        )

        class _SlowGeminiClient:
            async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
                await asyncio.sleep(0.02)

        client = _SlowGeminiClient()

    result = await RecommendationService(db_session, gemini_client=client).search_semantic(
        user_id=None,
        query="Tìm phở dưới 30k",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    assert result["is_fallback"] is True
    assert result["extracted_filters"].max_price == Decimal("30000")


@pytest.mark.asyncio
async def test_semantic_search_regex_fallback_extracts_vietnamese_filters(
    db_session: AsyncSession,
) -> None:
    user = await _create_user(db_session, email="semantic-fallback@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _create_dish(
        db_session,
        store=store,
        name="Pho chay",
        category=ItemCategory.NOODLES,
        rescue_price=Decimal("25000"),
        dietary_type=DietaryType.VEGAN,
    )

    result = await RecommendationService(db_session).search_semantic(
        user_id=str(user.id),
        query="Tìm món nước nóng chay dưới 30k không hải sản",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )

    filters = result["extracted_filters"]
    assert result["is_fallback"] is True
    assert filters.max_price == Decimal("30000")
    assert ItemCategory.NOODLES in filters.categories
    assert filters.dietary == DietaryPreference.VEGETARIAN
    assert "pho" in filters.keywords
    assert set(filters.excluded_allergens) == {"CRUSTACEANS", "MOLLUSCS", "FISH"}
    assert result["total"] == 1


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("món dưới 30k", Decimal("30000")),
        ("tầm 25 cành", Decimal("25000")),
        ("dưới 40 nghìn", Decimal("40000")),
        ("35.000đ", Decimal("35000")),
    ],
)
def test_vietnamese_regex_budget_formats(query: str, expected: Decimal) -> None:
    from app.services.recommendation_service import _fallback_semantic_filters

    assert _fallback_semantic_filters(query).max_price == expected


@pytest.mark.asyncio
async def test_google_genai_adapter_uses_async_sdk(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import google.genai

    class _Models:
        async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
            self.model = model
            self.contents = contents
            self.config = config
            self.call_count = getattr(self, "call_count", 0) + 1
            return _FakeGeminiResponse(parsed=None)

    class _Aio:
        def __init__(self) -> None:
            self.models = _Models()

    class _Client:
        def __init__(self, *, api_key: str) -> None:
            self.api_key = api_key
            self.aio = _Aio()

    monkeypatch.setattr(google.genai, "Client", _Client)
    adapter = GoogleGenAIRecommendationAdapter("test-key")
    await adapter.generate_content(
        model="gemini-2.5-flash",
        contents="test",
        config={"response_mime_type": "application/json"},
    )

    assert adapter._client.api_key == "test-key"
    assert adapter._client.aio.models.model == "gemini-2.5-flash"
    assert adapter._client.aio.models.call_count == 1


@pytest.mark.asyncio
async def test_missing_or_placeholder_gemini_key_uses_fallback_without_redis(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(recommendation_service_module.settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(
        recommendation_service_module.settings,
        "GEMINI_TEST_API",
        "your_gemini_api_key_placeholder",
    )
    monkeypatch.setattr(recommendation_service_module.settings, "GEMINI_DEMO_API", "")
    monkeypatch.setattr(
        recommendation_service_module, "get_redis", lambda: pytest.fail("Redis should be skipped")
    )
    service = RecommendationService(db_session)
    assert service.gemini_client is None
    result = await service._generate_justifications(
        user_pref=None,
        candidates=[
            (
                SimpleNamespace(
                    id=uuid4(),
                    name="Pho fallback",
                    category=ItemCategory.NOODLES,
                    remaining_quantity=1,
                ),
                None,
                0.5,
            )
        ],
    )
    assert "Pho fallback" in next(iter(result.values()))


# --------------------------------------------------------------------------- #
# C4: Real google-genai t_schema compatibility (zero AnyOf errors)
# --------------------------------------------------------------------------- #


def test_gemini_response_schemas_pass_real_genai_t_schema() -> None:
    """Both _GeminiSemanticSearchFilter and _JustificationBatch must pass t_schema."""
    from google.genai import Client, _transformers

    from app.services.recommendation_service import _GeminiSemanticSearchFilter

    client = Client(api_key="dummy")
    sem_schema = _transformers.t_schema(client._api_client, _GeminiSemanticSearchFilter)
    just_schema = _transformers.t_schema(client._api_client, _JustificationBatch)

    assert sem_schema is not None
    assert sem_schema.properties is not None
    assert "max_price" in sem_schema.properties
    assert just_schema is not None
    assert just_schema.properties is not None
    assert "justifications" in just_schema.properties


@pytest.mark.asyncio
async def test_semantic_search_uses_gemini_compatible_schema_and_converts_decimal(
    db_session: AsyncSession,
) -> None:
    """_extract_semantic_filters passes _GeminiSemanticSearchFilter & converts float to Decimal."""
    from app.services.recommendation_service import _GeminiSemanticSearchFilter

    captured_configs: list[Any] = []

    class _CapturingGemini:
        async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:
            captured_configs.append(config)
            return _FakeGeminiResponse(
                _GeminiSemanticSearchFilter(
                    max_price=28500.0,
                    categories=[ItemCategory.NOODLES],
                    dietary=DietaryPreference.VEGETARIAN,
                    keywords=["pho"],
                    excluded_allergens=["đậu phộng"],
                )
            )

    service = RecommendationService(db_session, gemini_client=_CapturingGemini())
    filters, is_fallback = await service._extract_semantic_filters("Phở chay dưới 28.5k")

    assert is_fallback is False
    assert captured_configs[0]["response_schema"] is _GeminiSemanticSearchFilter
    assert isinstance(filters, SemanticSearchFilter)
    assert filters.max_price == Decimal("28500")
    assert filters.categories == [ItemCategory.NOODLES]
    assert filters.dietary == DietaryPreference.VEGETARIAN
    assert filters.excluded_allergens == ["PEANUTS"]


# --------------------------------------------------------------------------- #
# H9: Regex fallback word boundaries, multi-category, dietary keywords, negations
# --------------------------------------------------------------------------- #


def test_fallback_semantic_filters_word_boundaries_and_multi_category() -> None:
    from app.services.recommendation_service import (
        _extract_query_exclusions,
        _fallback_semantic_filters,
    )

    # "đậu phộng" must NEVER trigger "pho" -> NOODLES; dietary/negated words don't pollute keywords
    vegan_no_peanut = _fallback_semantic_filters("Đồ chay không đậu phộng")
    assert vegan_no_peanut.categories == []
    assert vegan_no_peanut.dietary == DietaryPreference.VEGETARIAN
    assert vegan_no_peanut.excluded_allergens == ["PEANUTS"]
    assert vegan_no_peanut.keywords == []

    # "Tìm đồ ăn chay gần đây" must leave keywords empty so vegetarian dishes aren't discarded
    nearby_veg = _fallback_semantic_filters("Tìm đồ ăn chay gần đây")
    assert nearby_veg.categories == []
    assert nearby_veg.dietary == DietaryPreference.VEGETARIAN
    assert nearby_veg.keywords == []

    # Multi-category extraction: BAKERY AND BEVERAGE both present (no elif short-circuit)
    bakery_and_coffee = _fallback_semantic_filters("Bánh mì và cà phê")
    assert ItemCategory.BAKERY in bakery_and_coffee.categories
    assert ItemCategory.BEVERAGE in bakery_and_coffee.categories

    # Negated non-allergen culinary preferences must NOT become false-positive allergens
    assert _extract_query_exclusions("Phở bò không hành") == []
    assert _extract_query_exclusions("Bún bò không cay") == []
    assert _extract_query_exclusions("Bánh mì không cần nóng") == []
    assert _extract_query_exclusions("Bánh mì không cà chua") == []
    assert _extract_query_exclusions("Đồ chay không đậu phộng") == ["PEANUTS"]
    # Longest non-overlapping match: "óc chó" -> TREE_NUTS only (not MOLLUSCS "oc")
    assert _extract_query_exclusions("Bánh không óc chó") == ["TREE_NUTS"]


@pytest.mark.asyncio
async def test_semantic_search_fallback_returns_valid_vegan_dish_for_veg_queries(
    db_session: AsyncSession,
) -> None:
    """'Đồ chay không đậu phộng' & 'Tìm đồ ăn chay gần đây' return valid vegan dishes."""
    user = await _create_user(db_session, email="veg-semantic@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    await _create_dish(
        db_session,
        store=store,
        name="Đậu hũ nấm rơm",
        category=ItemCategory.RICE,
        dietary_type=DietaryType.VEGAN,
    )
    await _create_dish(
        db_session,
        store=store,
        name="Gỏi cuốn chay đậu phộng",
        category=ItemCategory.OTHER,
        dietary_type=DietaryType.VEGAN,
        allergens=[{"allergen": "Đậu phộng", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await _create_dish(
        db_session,
        store=store,
        name="Cơm sườn nướng",
        category=ItemCategory.RICE,
        dietary_type=DietaryType.NON_VEGAN,
    )

    service = RecommendationService(db_session, gemini_client=None)

    res1 = await service.search_semantic(
        user_id=str(user.id),
        query="Đồ chay không đậu phộng",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )
    assert [i["name"] for i in res1["items"]] == ["Đậu hũ nấm rơm"]

    res2 = await service.search_semantic(
        user_id=str(user.id),
        query="Tìm đồ ăn chay gần đây",
        lat=10.77,
        lng=106.70,
        radius_km=3.0,
    )
    assert {i["name"] for i in res2["items"]} == {"Đậu hũ nấm rơm", "Gỏi cuốn chay đậu phộng"}


# --------------------------------------------------------------------------- #
# H10 + H1-Rec: get_personalized dietary SQL filter, max_budget, allergen norm, VN TZ
# --------------------------------------------------------------------------- #


@pytest.mark.asyncio
async def test_get_personalized_filters_vegan_vegetarian_in_sql_and_enforces_max_budget(
    db_session: AsyncSession,
) -> None:
    """VEGAN/VEGETARIAN users never get NON_VEGAN dishes; dishes above max_budget are skipped."""
    user = await _create_user(db_session, email="diet-budget@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)

    await _create_dish(
        db_session,
        store=store,
        name="Com chay re",
        dietary_type=DietaryType.VEGAN,
        original_price=Decimal("40000"),
        override_discounted_price=Decimal("20000"),
    )
    await _create_dish(
        db_session,
        store=store,
        name="Com chay dat",
        dietary_type=DietaryType.VEGAN,
        original_price=Decimal("80000"),
        override_discounted_price=Decimal("50000"),
    )
    await _create_dish(
        db_session,
        store=store,
        name="Banh flan vegetarian",
        dietary_type=DietaryType.VEGETARIAN,
        original_price=Decimal("30000"),
        override_discounted_price=Decimal("15000"),
    )
    await _create_dish(
        db_session,
        store=store,
        name="Com suon non-vegan",
        dietary_type=DietaryType.NON_VEGAN,
        original_price=Decimal("30000"),
        override_discounted_price=Decimal("15000"),
    )

    # VEGAN + max_budget=30000 -> only "Com chay re"
    await preference_repo.create_or_update(
        db_session,
        user.id,
        dietary_preference=DietaryPreference.VEGAN,
        max_budget=Decimal("30000"),
    )
    service = RecommendationService(db_session, gemini_client=None)
    vegan_res = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=10
    )
    assert [i["name"] for i in vegan_res["items"]] == ["Com chay re"]

    # VEGETARIAN + max_budget=30000 -> "Com chay re" and "Banh flan vegetarian", never NON_VEGAN
    await preference_repo.create_or_update(
        db_session,
        user.id,
        dietary_preference=DietaryPreference.VEGETARIAN,
        max_budget=Decimal("30000"),
    )
    veg_res = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=10
    )
    assert {i["name"] for i in veg_res["items"]} == {"Com chay re", "Banh flan vegetarian"}


@pytest.mark.asyncio
async def test_get_personalized_normalizes_non_canonical_stored_allergens(
    db_session: AsyncSession,
) -> None:
    """Even if legacy/raw Vietnamese allergens exist in user_preferences, SQL excludes them."""
    user = await _create_user(db_session, email="legacy-pref@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)

    # Write non-canonical raw Vietnamese string directly into DB row
    pref = UserPreference(
        user_id=user.id,
        preferred_categories=[],
        dietary_preference=DietaryPreference.NONE,
        excluded_allergens=["Hải sản"],
        max_budget=None,
    )
    db_session.add(pref)
    await _create_dish(
        db_session,
        store=store,
        name="Cá kho",
        allergens=[{"allergen": "Cá", "risk_level": "HIGH", "source": "EXPLICIT"}],
    )
    await _create_dish(db_session, store=store, name="Cơm gà", allergens=[])
    await db_session.commit()

    service = RecommendationService(db_session, gemini_client=None)
    result = await service.get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0, top_k=10
    )
    assert [i["name"] for i in result["items"]] == ["Cơm gà"]


def test_current_price_uses_vietnam_timezone(monkeypatch: pytest.MonkeyPatch) -> None:
    """_current_price must pass Asia/Ho_Chi_Minh time into DishService discount calculation."""
    from datetime import datetime

    from app.core.time import VIETNAM_TZ

    # Rush window: 19:15..20:00 (45 min before 20:00) -> 70% off = 30,000 from 100,000
    rush_vn = datetime(2026, 12, 4, 19, 30, 0, tzinfo=VIETNAM_TZ)
    monkeypatch.setattr(recommendation_service_module, "now_vietnam", lambda: rush_vn)

    dish = SimpleNamespace(
        original_price=Decimal("100000"),
        rescue_price=Decimal("50000"),
        pickup_start_time=time(17, 0),
        pickup_end_time=time(20, 0),
        override_discounted_price=None,
        rule_discount_start_time=None,
    )
    price, rush_active = RecommendationService._current_price(dish)
    assert rush_active is True
    assert price == Decimal("30000.00")


def test_explicit_none_gemini_client_disables_configured_adapter(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Passing gemini_client=None must never invoke _configured_gemini_adapter()."""
    sentinel_client = _FakeGeminiClient()
    monkeypatch.setattr(
        recommendation_service_module, "_configured_gemini_adapter", lambda: sentinel_client
    )

    offline_svc = RecommendationService(db_session, gemini_client=None)
    assert offline_svc.gemini_client is None

    default_svc = RecommendationService(db_session)
    assert default_svc.gemini_client is sentinel_client


@pytest.mark.asyncio
async def test_personalized_sets_is_fallback_flag_and_prompt_includes_store_and_rescue_price(
    db_session: AsyncSession,
) -> None:
    """R-07: is_fallback tracks live vs fallback; prompt includes store + rescue price."""
    user = await _create_user(db_session, email="r07-prompt@ecobite.vn")
    store = await _create_store(db_session, owner=user, lat=10.77, lng=106.70)
    store.name = "Bếp Giải Cứu Quận 1"
    await db_session.flush()

    dish = await _create_dish(
        db_session,
        store=store,
        name="Cơm gà xối mỡ",
        original_price=Decimal("60000"),
        override_discounted_price=Decimal("24000"),
    )

    # 1. Direct prompt check with (dish, store, score) tuple ordering
    prompt = RecommendationService._build_justification_prompt(
        user_pref=None,
        candidates=[(dish, store, 0.92)],
    )
    assert "Bếp Giải Cứu Quận 1" in prompt
    assert "24000" in prompt
    assert "60000" in prompt

    # 2. gemini_client=None -> is_fallback=True
    offline_res = await RecommendationService(db_session, gemini_client=None).get_personalized(
        user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0
    )
    assert offline_res["is_fallback"] is True

    # 3. Live Gemini success -> is_fallback=False and prompt sent contains store + rescue price
    gemini = _FakeGeminiClient(
        parsed=_JustificationBatch(
            justifications=[
                _DishJustification(
                    dish_id=str(dish.id),
                    justification="Cơm gà nóng hổi giảm sâu tại Bếp Giải Cứu Quận 1.",
                )
            ]
        )
    )
    live_res = await RecommendationService(
        db_session,
        gemini_client=gemini,
        redis_client=_FakeRedis(),
    ).get_personalized(user_id=str(user.id), lat=10.77, lng=106.70, radius_km=3.0)
    assert live_res["is_fallback"] is False
    assert gemini.last_contents is not None
    assert "Bếp Giải Cứu Quận 1" in gemini.last_contents
    assert "24000" in gemini.last_contents
