"""Recommendation service: Layer 2 heuristic scoring + Layer 3 Gemini justification.

Implements AI Feature 2 baseline:

* Layer 1 (SQL hard safety invariant): delegated to
  ``recommendation_repo.list_candidate_dishes`` — allergen exclusion is a hard
  invariant, never delegated to Gemini (Guardrail #7).
* Layer 2 (deterministic multi-factor scoring):
  ``Score = 0.40 * S_proximity + 0.30 * S_discount_urgency + 0.30 * S_taste_match``.
* Layer 3 (Gemini 2.5 Flash justification): generates a short Vietnamese
  ``ai_justification`` for each Top-K dish. Falls back to a deterministic
  template when Gemini is unconfigured, errors, times out or returns invalid
  output — the endpoint never crashes because of the LLM.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
import unicodedata
import uuid
from datetime import datetime, time
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field, ValidationError
from redis.exceptions import RedisError

from app.core.allergens import (
    fold_vietnamese,
    normalize_allergens,
    normalize_allergens_preserve_unknown,
)
from app.core.config import settings
from app.core.redis import get_redis
from app.core.time import now_vietnam, to_vietnam_time
from app.models.menu_item import ItemCategory
from app.models.user import DietaryPreference, UserPreference
from app.repositories import preference_repo, recommendation_repo
from app.schemas.recommendation import SemanticSearchFilter

logger = logging.getLogger(__name__)

PROXIMITY_WEIGHT = 0.40
DISCOUNT_WEIGHT = 0.30
TASTE_WEIGHT = 0.30
DEFAULT_TOP_K = 3
SEMANTIC_SEARCH_LIMIT = 30
JUSTIFICATION_CACHE_TTL_SECONDS = 300
CACHE_IO_TIMEOUT_SECONDS = 0.1


@runtime_checkable
class GeminiClient(Protocol):
    """Duck-typed Gemini client — only ``generate_content`` is required."""

    async def generate_content(
        self,
        *,
        model: str,
        contents: str,
        config: Any,
    ) -> Any:  # pragma: no cover - protocol stub
        """Generate content and return an object with ``.parsed`` / ``.text``."""
        ...


class _DishJustification(BaseModel):
    dish_id: str
    justification: str


class _JustificationBatch(BaseModel):
    justifications: list[_DishJustification]


class _GeminiSemanticSearchFilter(BaseModel):
    """Gemini-compatible mirror of ``SemanticSearchFilter``.

    Uses ``float | None`` for ``max_price`` because ``Decimal | None`` emits a
    JSON Schema ``anyOf`` union (number/string/null) that ``google-genai==1.3.0``
    rejects in ``t_schema``.
    """

    max_price: float | None = None
    categories: list[ItemCategory] = Field(default_factory=list)
    dietary: DietaryPreference | None = None
    keywords: list[str] = Field(default_factory=list)
    excluded_allergens: list[str] = Field(default_factory=list)


def _to_semantic_search_filter(parsed: _GeminiSemanticSearchFilter) -> SemanticSearchFilter:
    """Convert Gemini-compatible filter output back to domain ``SemanticSearchFilter``."""
    max_price: Decimal | None = None
    if parsed.max_price is not None:
        if not math.isfinite(parsed.max_price):
            raise ValueError("Non-finite max_price returned by Gemini")
        max_price = (
            Decimal(int(parsed.max_price))
            if parsed.max_price.is_integer()
            else Decimal(str(parsed.max_price))
        )
    return SemanticSearchFilter(
        max_price=max_price,
        categories=list(parsed.categories),
        dietary=parsed.dietary,
        keywords=list(parsed.keywords),
        excluded_allergens=list(parsed.excluded_allergens),
    )


_GEMINI_CLIENT_UNSET: Any = object()


class GoogleGenAIRecommendationAdapter:
    """Async adapter for the pinned Google GenAI SDK."""

    def __init__(self, api_key: str) -> None:
        from google.genai import Client

        self._client = Client(api_key=api_key)

    async def generate_content(
        self,
        *,
        model: str,
        contents: str,
        config: Any,
    ) -> Any:
        from google.genai import types

        sdk_config = types.GenerateContentConfig(**config) if isinstance(config, dict) else config
        return await self._client.aio.models.generate_content(
            model=model,
            contents=contents,
            config=sdk_config,
        )


_gemini_adapter: GoogleGenAIRecommendationAdapter | None = None
_gemini_key_fingerprint: str | None = None


def _configured_gemini_adapter() -> GoogleGenAIRecommendationAdapter | None:
    """Reuse the SDK's process-level async client; this SDK version has no public close API."""
    global _gemini_adapter, _gemini_key_fingerprint
    try:
        api_key = settings.gemini_key
    except ValueError:
        return None

    fingerprint = hashlib.sha256(api_key.encode()).hexdigest()
    if _gemini_adapter is None or fingerprint != _gemini_key_fingerprint:
        _gemini_adapter = GoogleGenAIRecommendationAdapter(api_key)
        _gemini_key_fingerprint = fingerprint
    return _gemini_adapter


class RecommendationService:
    """Multi-factor recommendation engine with Gemini-powered justifications."""

    def __init__(
        self,
        db: Any,
        *,
        gemini_client: GeminiClient | None = _GEMINI_CLIENT_UNSET,
        redis_client: Any | None = None,
    ) -> None:
        self.db = db
        if gemini_client is _GEMINI_CLIENT_UNSET:
            resolved_client: GeminiClient | None = _configured_gemini_adapter()
        else:
            resolved_client = gemini_client
        self.gemini_client = resolved_client
        self.redis_client = redis_client
        self._last_justification_is_fallback: bool = False
        self._active_time_vn: datetime | time | None = None

    # ------------------------------------------------------------------ #
    # Public API: personalized recommendations (GET /recommendations/personalized)
    # ------------------------------------------------------------------ #

    async def get_personalized(
        self,
        *,
        user_id: str,
        lat: float,
        lng: float,
        radius_km: float = 3.0,
        top_k: int = DEFAULT_TOP_K,
        current_time_vn: datetime | time | None = None,
    ) -> dict[str, Any]:
        """Return Top-K personalized, allergen-safe dish recommendations.

        Pipeline:
          1. Load user preference (excluded allergens, taste, budget).
          2. Layer 1: SQL candidate selection + allergen/dietary hard filters.
          3. Layer 2: budget check, heuristic scoring and Top-K ranking.
          4. Layer 3: Gemini justification (deterministic fallback).
        """
        # 1. User preference (allergen exclusions are canonical EUAllergen keys).
        pref: UserPreference | None = await preference_repo.get_by_user_id(
            self.db, uuid.UUID(user_id)
        )
        excluded_allergens = (
            normalize_allergens_preserve_unknown(pref.excluded_allergens or []) if pref else []
        )
        preferred_categories = list(pref.preferred_categories or []) if pref else []
        dietary_preference = pref.dietary_preference if pref else DietaryPreference.NONE
        max_budget = pref.max_budget if pref else None

        # 2. Layer 1 — SQL candidates (allergen-safe + dietary-safe already).
        safe_candidates = await recommendation_repo.fetch_safe_candidates(
            self.db,
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            current_time_vn=current_time_vn,
            excluded_allergens=excluded_allergens,
            dietary_preference=dietary_preference,
            limit=max(top_k * 5, 20),
        )

        # 3. Layer 2 — budget enforcement & deterministic multi-factor scoring.
        scored = []
        for candidate in safe_candidates:
            dish = candidate.dish
            dist_m = candidate.distance_meters
            store = candidate.store
            current_price, _ = self._current_price(dish, current_time=current_time_vn)
            if (
                max_budget is not None
                and current_price is not None
                and Decimal(str(current_price)) > max_budget
            ):
                continue
            score, breakdown = self._score_dish(
                dish=dish,
                dist_m=dist_m,
                radius_km=radius_km,
                preferred_categories=preferred_categories,
                dietary_preference=dietary_preference,
                max_budget=max_budget,
                current_time=current_time_vn,
            )
            scored.append((score, dish, store, dist_m, breakdown))

        scored.sort(key=lambda item: item[0], reverse=True)
        top = scored[:top_k]

        # 4. Layer 3 — Gemini justification with deterministic fallback.
        top_dishes = [(d, store, score) for score, d, store, _, _ in top]
        self._last_justification_is_fallback = False
        self._active_time_vn = current_time_vn
        try:
            justification_map = await self._generate_justifications(
                user_pref=pref,
                candidates=top_dishes,
            )
        finally:
            self._active_time_vn = None
        is_fallback = self._last_justification_is_fallback

        items = []
        for score, dish, store, dist_m, breakdown in top:
            items.append(
                {
                    "id": str(dish.id),
                    "store_id": str(dish.store_id),
                    "store_name": store.name,
                    "name": dish.name,
                    "category": dish.category,
                    "current_price": self._current_price(dish, current_time=current_time_vn)[0],
                    "original_price": dish.original_price,
                    "is_rule_discount_active": breakdown.get("rush_active", False),
                    "distance_meters": round(dist_m, 1),
                    "score": round(score, 4),
                    "breakdown": breakdown,
                    "ai_justification": justification_map.get(
                        str(dish.id), self._fallback_justification(dish)
                    ),
                }
            )

        return {
            "items": items,
            "total": len(items),
            "user_location": {"lat": lat, "lng": lng},
            "radius_km": radius_km,
            "is_fallback": is_fallback,
        }

    async def search_semantic(
        self,
        *,
        user_id: str | None,
        query: str,
        lat: float,
        lng: float,
        radius_km: float = 3.0,
        current_time_vn: datetime | time | None = None,
    ) -> dict[str, Any]:
        """Parse a Vietnamese query and return ranked candidates after SQL safety filtering."""
        filters, is_fallback = await self._extract_semantic_filters(query)
        preference = (
            await preference_repo.get_by_user_id(self.db, uuid.UUID(user_id))
            if user_id is not None
            else None
        )

        query_exclusions = normalize_allergens(
            [*filters.excluded_allergens, *_extract_query_exclusions(query)],
            strict=False,
        )
        filters.excluded_allergens = query_exclusions
        user_exclusions = (
            normalize_allergens_preserve_unknown(preference.excluded_allergens or [])
            if preference
            else []
        )
        excluded_allergens = list(dict.fromkeys([*user_exclusions, *query_exclusions]))

        dietary_preferences = [
            value
            for value in (
                preference.dietary_preference if preference else DietaryPreference.NONE,
                filters.dietary,
            )
            if value is not None and value != DietaryPreference.NONE
        ]
        if DietaryPreference.VEGAN in dietary_preferences:
            dietary_preference = DietaryPreference.VEGAN
        elif dietary_preferences:
            dietary_preference = DietaryPreference.VEGETARIAN
        else:
            dietary_preference = DietaryPreference.NONE

        safe_candidates = await recommendation_repo.fetch_safe_candidates(
            self.db,
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            current_time_vn=current_time_vn,
            excluded_allergens=excluded_allergens,
            dietary_preference=dietary_preference,
            categories=filters.categories or None,
            limit=100,
        )

        budgets = [
            budget
            for budget in (filters.max_price, preference.max_budget if preference else None)
            if budget is not None
        ]
        max_budget = min(budgets) if budgets else None
        preferred_categories = list(preference.preferred_categories or []) if preference else []

        scored: list[tuple[float, Any, Any, float, dict[str, float]]] = []
        for candidate in safe_candidates:
            dish = candidate.dish
            current_price = self._current_price(dish, current_time=current_time_vn)[0]
            if (
                max_budget is not None
                and current_price is not None
                and Decimal(str(current_price)) > max_budget
            ):
                continue
            if filters.keywords:
                haystack = fold_vietnamese(
                    " ".join(
                        [
                            dish.name or "",
                            dish.description or "",
                            " ".join(dish.ingredients or []),
                        ]
                    )
                )
                if not any(fold_vietnamese(keyword) in haystack for keyword in filters.keywords):
                    continue
            score, breakdown = self._score_dish(
                dish=dish,
                dist_m=candidate.distance_meters,
                radius_km=radius_km,
                preferred_categories=preferred_categories,
                dietary_preference=(
                    preference.dietary_preference if preference else DietaryPreference.NONE
                ),
                max_budget=preference.max_budget if preference else None,
                current_time=current_time_vn,
            )
            scored.append((score, dish, candidate.store, candidate.distance_meters, breakdown))

        scored.sort(key=lambda item: (-item[0], item[3], item[1].pickup_end_time, str(item[1].id)))
        items = []
        for score, dish, store, distance_meters, breakdown in scored[:SEMANTIC_SEARCH_LIMIT]:
            items.append(
                {
                    "id": str(dish.id),
                    "store_id": str(dish.store_id),
                    "store_name": store.name,
                    "name": dish.name,
                    "category": dish.category,
                    "current_price": self._current_price(dish, current_time=current_time_vn)[0],
                    "original_price": dish.original_price,
                    "is_rule_discount_active": breakdown.get("rush_active", False),
                    "distance_meters": round(distance_meters, 1),
                    "score": round(score, 4),
                    "breakdown": breakdown,
                    "ai_justification": self._fallback_justification(dish),
                }
            )

        return {
            "items": items,
            "total": len(items),
            "extracted_filters": filters,
            "is_fallback": is_fallback,
        }

    async def _extract_semantic_filters(self, query: str) -> tuple[SemanticSearchFilter, bool]:
        if self.gemini_client is None:
            return _fallback_semantic_filters(query), True

        prompt = (
            "Trích xuất truy vấn tìm món EcoBite bằng tiếng Việt thành JSON theo schema. "
            "max_price là ngân sách VND; categories chỉ dùng RICE, NOODLES, BAKERY, "
            "BEVERAGE, VEGETARIAN, OTHER; dietary chỉ dùng NONE, VEGAN, VEGETARIAN; "
            "keywords là các tên món/đặc tính cần tìm; excluded_allergens là các tên "
            "EU FIC canonical cần tránh. Không tự suy diễn dị ứng. "
            f'Truy vấn: """{query}"""'
        )
        try:
            response = await asyncio.wait_for(
                self.gemini_client.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": _GeminiSemanticSearchFilter,
                    },
                ),
                timeout=settings.GEMINI_RECOMMENDATION_TIMEOUT_SECONDS,
            )
            parsed = getattr(response, "parsed", None)
            if parsed is None:
                gemini_parsed = _GeminiSemanticSearchFilter.model_validate_json(
                    getattr(response, "text", "") or ""
                )
                result = _to_semantic_search_filter(gemini_parsed)
            elif isinstance(parsed, SemanticSearchFilter):
                result = parsed.model_copy(deep=True)
            elif isinstance(parsed, _GeminiSemanticSearchFilter):
                result = _to_semantic_search_filter(parsed)
            else:
                gemini_parsed = _GeminiSemanticSearchFilter.model_validate(parsed)
                result = _to_semantic_search_filter(gemini_parsed)
            result.excluded_allergens = normalize_allergens(result.excluded_allergens, strict=False)
            return result, False
        except Exception as exc:
            logger.warning(
                "Semantic search intent extraction failed (%s); using regex fallback",
                type(exc).__name__,
            )
            return _fallback_semantic_filters(query), True

    # ------------------------------------------------------------------ #
    # Layer 2 — deterministic heuristic scoring
    # ------------------------------------------------------------------ #

    def _score_dish(
        self,
        *,
        dish: Any,
        dist_m: float,
        radius_km: float,
        preferred_categories: list[str],
        dietary_preference: DietaryPreference,
        max_budget: object | None,
        current_time: datetime | time | None = None,
    ) -> tuple[float, dict[str, float]]:
        """Return (total_score, component_breakdown) for a single dish."""
        # Current active price + whether rush discount is active.
        current_price, rush_active = self._current_price(dish, current_time=current_time)

        # --- S_proximity: closer = higher (clamped [0, 1]) ---
        radius_m = radius_km * 1000.0
        s_proximity = max(0.0, 1.0 - min(dist_m / radius_m, 1.0))

        # --- S_discount_urgency: rush/discounted price = higher ---
        original_price = dish.original_price
        if rush_active:
            s_discount = 1.0
        elif original_price > 0 and current_price is not None and current_price < original_price:
            s_discount = float(min(1.0, (original_price - current_price) / original_price))
        else:
            s_discount = 0.0

        # --- S_taste_match: category + dietary preference ---
        s_category = 1.0 if dish.category.value in preferred_categories else 0.0
        s_dietary = self._dietary_match(dish.dietary_type, dietary_preference)
        s_taste = 0.6 * s_category + 0.4 * s_dietary

        total = (
            PROXIMITY_WEIGHT * s_proximity + DISCOUNT_WEIGHT * s_discount + TASTE_WEIGHT * s_taste
        )
        breakdown = {
            "proximity": round(s_proximity, 4),
            "discount_urgency": round(s_discount, 4),
            "taste_match": round(s_taste, 4),
            "rush_active": rush_active,
        }
        return total, breakdown

    @staticmethod
    def _dietary_match(dish_dietary: Any, user_dietary: DietaryPreference) -> float:
        """1.0 when the dish satisfies the user's dietary preference."""
        if user_dietary == DietaryPreference.NONE:
            return 1.0
        if user_dietary == DietaryPreference.VEGAN:
            return 1.0 if dish_dietary == DietaryPreference.VEGAN else 0.0
        if user_dietary == DietaryPreference.VEGETARIAN:
            return (
                1.0
                if dish_dietary
                in (
                    DietaryPreference.VEGAN,
                    DietaryPreference.VEGETARIAN,
                )
                else 0.0
            )
        return 1.0

    @classmethod
    def _current_price(
        cls,
        dish: Any,
        *,
        current_time: datetime | time | None = None,
    ) -> tuple[Any, bool]:
        """Return the currently active price and whether rush pricing applies."""
        try:
            from app.services.dish_service import DishService

            effective_time: datetime | time = (
                to_vietnam_time(current_time) if current_time is not None else now_vietnam()
            )
            current_price, _, rush_active = DishService.calculate_time_shifted_discount(
                original_price=dish.original_price,
                pickup_start_time=dish.pickup_start_time,
                pickup_end_time=dish.pickup_end_time,
                override_discounted_price=dish.override_discounted_price,
                current_time=effective_time,
                rule_discount_start_time=dish.rule_discount_start_time,
            )
            return current_price, rush_active
        except Exception:  # pragma: no cover - defensive
            fallback_price = getattr(dish, "rescue_price", None) or getattr(
                dish, "original_price", None
            )
            return fallback_price, False

    # ------------------------------------------------------------------ #
    # Layer 3 — Gemini justification (with deterministic fallback)
    # ------------------------------------------------------------------ #

    async def _generate_justifications(
        self,
        *,
        user_pref: UserPreference | None,
        candidates: list[tuple[Any, Any, Any]],
    ) -> dict[str, str]:
        """Return ``{dish_id: justification}`` via Gemini or fallback template."""
        if self.gemini_client is None:
            logger.warning("Recommendation: no Gemini client configured — using fallback")
            self._last_justification_is_fallback = True
            return {str(d.id): self._fallback_justification(d) for d, _, _ in candidates}

        results: dict[str, str] = {}
        uncached: list[tuple[Any, Any, Any]] = []
        cache_keys: dict[str, str] = {}
        for dish, store, score in candidates:
            dish_id = str(dish.id)
            cache_key = self._justification_cache_key(user_pref, dish_id)
            cache_keys[dish_id] = cache_key
            cached = await self._get_cached_justification(cache_key)
            if cached:
                results[dish_id] = cached
            else:
                uncached.append((dish, store, score))

        if not uncached:
            self._last_justification_is_fallback = False
            return results

        try:
            prompt = self._build_justification_prompt(
                user_pref, uncached, current_time=self._active_time_vn
            )
            response = await asyncio.wait_for(
                self.gemini_client.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": _JustificationBatch,
                        "temperature": 0.2,
                    },
                ),
                timeout=settings.GEMINI_RECOMMENDATION_TIMEOUT_SECONDS,
            )
            parsed = getattr(response, "parsed", None)
            if parsed is None:
                raw = getattr(response, "text", "") or ""
                parsed = _JustificationBatch.model_validate_json(raw)
            if not isinstance(parsed, _JustificationBatch):
                parsed = _JustificationBatch.model_validate(parsed)
            generated = {
                item.dish_id: item.justification.strip()
                for item in parsed.justifications
                if item.justification.strip()
            }
            for dish, _, _ in uncached:
                dish_id = str(dish.id)
                justification = generated.get(dish_id)
                if justification is not None:
                    results[dish_id] = justification
                    await self._set_cached_justification(cache_keys[dish_id], justification)
        except (ValidationError, ValueError) as exc:
            logger.warning(
                "Recommendation: Gemini output failed schema validation (%s); using fallback",
                type(exc).__name__,
            )
        except Exception as exc:  # timeout, network, quota, etc.
            logger.warning("Recommendation: Gemini call failed (%s) — fallback", type(exc).__name__)

        used_fallback = False
        for dish, _, _ in uncached:
            dish_id = str(dish.id)
            if dish_id not in results:
                results[dish_id] = self._fallback_justification(dish)
                used_fallback = True
        self._last_justification_is_fallback = used_fallback
        return results

    @staticmethod
    def _justification_cache_key(user_pref: UserPreference | None, dish_id: str) -> str:
        preferences = {
            "excluded_allergens": sorted(
                normalize_allergens(user_pref.excluded_allergens or [], strict=False)
            )
            if user_pref
            else [],
            "preferred_categories": sorted(
                str(category).upper() for category in (user_pref.preferred_categories or [])
            )
            if user_pref
            else [],
            "dietary_preference": (
                str(
                    getattr(user_pref.dietary_preference, "value", user_pref.dietary_preference)
                ).upper()
                if user_pref
                else DietaryPreference.NONE.value
            ),
            "max_budget": (
                str(Decimal(str(user_pref.max_budget)).normalize())
                if user_pref and user_pref.max_budget is not None
                else None
            ),
        }
        normalized = json.dumps(
            {"preferences": preferences, "dish_id": dish_id},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        return f"recommendation:justification:{hashlib.sha256(normalized.encode()).hexdigest()}"

    async def _get_cached_justification(self, key: str) -> str | None:
        try:
            client = self.redis_client if self.redis_client is not None else get_redis()
            value = await asyncio.wait_for(
                client.get(key),
                timeout=min(CACHE_IO_TIMEOUT_SECONDS, settings.REDIS_SOCKET_TIMEOUT_SECONDS),
            )
            return value if isinstance(value, str) and value else None
        except (RedisError, OSError, TimeoutError) as exc:
            logger.warning(
                "Recommendation cache read failed (%s); continuing without cache",
                type(exc).__name__,
            )
            return None

    async def _set_cached_justification(self, key: str, value: str) -> None:
        try:
            client = self.redis_client if self.redis_client is not None else get_redis()
            await asyncio.wait_for(
                client.set(key, value, ex=JUSTIFICATION_CACHE_TTL_SECONDS),
                timeout=min(CACHE_IO_TIMEOUT_SECONDS, settings.REDIS_SOCKET_TIMEOUT_SECONDS),
            )
        except (RedisError, OSError, TimeoutError) as exc:
            logger.warning(
                "Recommendation cache write failed (%s); continuing without cache",
                type(exc).__name__,
            )

    @classmethod
    def _build_justification_prompt(
        cls,
        user_pref: UserPreference | None,
        candidates: list[tuple[Any, Any, float]],
        *,
        current_time: datetime | time | None = None,
    ) -> str:
        excluded = ", ".join(user_pref.excluded_allergens) if user_pref else "không có"
        lines = [
            "Bạn là trợ lý ẩm thực của EcoBite (nền tảng giải cứu thực phẩm giảm lãng phí).",
            f"Nhóm dị ứng cần loại trừ của người dùng: {excluded}.",
            "Dưới đây là Top 3 món đã được lọc sạch dị ứng và tính điểm gợi ý.",
            "Hãy viết lý do ngắn gọn (20-30 từ tiếng Việt chuẩn chính tả UTF-8, tự nhiên, "
            "không sai dấu) tại sao nên chọn từng món,",
            "không nhắc đến dị ứng đã loại trừ. Trả về CHỈ JSON theo schema:",
            "{justifications: [{dish_id, justification}]}.",
        ]
        for dish, store, _score in candidates:
            current_price, _ = cls._current_price(dish, current_time=current_time)
            store_name = getattr(store, "name", None) or "Cửa hàng đối tác"
            original_price = getattr(dish, "original_price", None)
            if (
                current_price is not None
                and original_price is not None
                and current_price != original_price
            ):
                price_label = f"giá giải cứu {current_price} VND (giá gốc {original_price} VND)"
            else:
                effective_price = current_price if current_price is not None else original_price
                price_label = f"giá giải cứu {effective_price} VND"
            lines.append(
                f"- {dish.id}: {dish.name} tại {store_name} ({dish.category.value}), "
                f"{price_label}, kho còn {dish.remaining_quantity}"
            )
        return "\n".join(lines)

    @staticmethod
    def _fallback_justification(dish: Any) -> str:
        """Deterministic template used when Gemini is unavailable."""
        return (
            f"{dish.name} ({dish.category.value}) là lựa chọn giải cứu món ăn hoàn hảo, "
            f"giá đã giảm sâu và còn {dish.remaining_quantity} suất — hãy nhanh tay đặt món!"
        )


_FALLBACK_STOP_WORDS = frozenset(
    {
        "an",
        "canh",
        "chay",
        "cho",
        "da",
        "day",
        "do",
        "dong",
        "duoi",
        "gan",
        "gia",
        "hay",
        "hoac",
        "khong",
        "khoang",
        "mon",
        "ngan",
        "nghin",
        "nhe",
        "qua",
        "quan",
        "re",
        "tam",
        "thuan",
        "tim",
        "toi",
        "tranh",
        "uong",
        "va",
        "vegan",
        "vegetarian",
    }
)

_HOMOGRAPH_VALID_ACCENTED_FORMS: dict[str, frozenset[str]] = {
    "ca": frozenset({"ca", "cá"}),
    "cua": frozenset({"cua"}),  # excludes "của"
    "so": frozenset({"so", "sò"}),  # excludes "số", "sở", "sợ"
    "oc": frozenset({"oc", "ốc"}),  # excludes "óc"
    "me": frozenset({"me", "mè"}),  # excludes "mẹ", "mê"
}


def _has_phrase(normalized_text: str, phrase: str) -> bool:
    """Match ``phrase`` on word boundaries inside diacritic-folded text."""
    return re.search(rf"\b{re.escape(phrase)}\b", normalized_text) is not None


def _is_non_allergen_homograph(raw_word: str, folded_word: str) -> bool:
    """Return True when accented diacritics prove a single token is NOT the allergen."""
    allowed = _HOMOGRAPH_VALID_ACCENTED_FORMS.get(folded_word)
    if allowed is None:
        return False
    return raw_word not in allowed


def _extract_query_exclusions_with_spans(query: str) -> tuple[list[str], list[tuple[int, int]]]:
    """Recognize explicitly negated allergens using longest non-overlapping matching.

    Returns ``(canonical_exclusions, raw_spans_in_nfc_lower)`` so fallback
    keyword extraction can exclude negated allergen phrases.
    """
    nfc_lower = unicodedata.normalize("NFC", query).lower()
    exclusions: list[str] = []
    matched_spans: list[tuple[int, int]] = []

    for clause_match in re.finditer(r"[^,;]+", nfc_lower):
        clause_offset = clause_match.start()
        clause_text = clause_match.group(0)
        tokens: list[tuple[str, str, int, int]] = [
            (
                tok.group(0),
                fold_vietnamese(tok.group(0)),
                clause_offset + tok.start(),
                clause_offset + tok.end(),
            )
            for tok in re.finditer(r"[^\W_]+", clause_text)
        ]

        i = 0
        while i < len(tokens):
            _, folded_tok, neg_start, _ = tokens[i]
            if folded_tok not in {"khong", "tranh"}:
                i += 1
                continue

            # Collect up to 6 tokens after negation, stopping at budget/location boundaries.
            window: list[tuple[str, str, int, int]] = []
            j = i + 1
            while j < len(tokens) and len(window) < 6:
                cur_folded = tokens[j][1]
                next_folded = tokens[j + 1][1] if j + 1 < len(tokens) else ""
                if cur_folded in {"khong", "tranh", "duoi", "tam", "khoang"}:
                    break
                if (cur_folded, next_folded) in {("toi", "da"), ("gan", "day")}:
                    break
                window.append(tokens[j])
                j += 1

            # Longest non-overlapping greedy match against canonical allergen synonyms.
            idx = 0
            while idx < len(window):
                matched_len = 0
                matched_canons: list[str] = []
                max_len = min(4, len(window) - idx)
                for length in range(max_len, 0, -1):
                    sub = window[idx : idx + length]
                    if length == 1 and _is_non_allergen_homograph(sub[0][0], sub[0][1]):
                        continue
                    phrase = " ".join(tok[1] for tok in sub)
                    canons = normalize_allergens([phrase], strict=False)
                    if canons:
                        matched_len = length
                        matched_canons = canons
                        break
                if matched_len > 0:
                    exclusions.extend(matched_canons)
                    span_start = neg_start if idx == 0 else window[idx][2]
                    span_end = window[idx + matched_len - 1][3]
                    matched_spans.append((span_start, span_end))
                    idx += matched_len
                else:
                    idx += 1

            i = j

    return list(dict.fromkeys(exclusions)), matched_spans


def _strip_spans(text: str, spans: list[tuple[int, int]]) -> str:
    """Replace character ranges with spaces so remaining tokens stay separated."""
    if not spans:
        return text
    chars = list(text)
    for start, end in spans:
        for pos in range(max(0, start), min(len(chars), end)):
            chars[pos] = " "
    return "".join(chars)


def _fallback_semantic_filters(query: str) -> SemanticSearchFilter:
    """Extract deterministic budget, category, dietary, keyword, and allergen filters."""
    normalized = fold_vietnamese(query)
    categories: list[ItemCategory] = []

    if _has_phrase(normalized, "banh mi") or _has_phrase(normalized, "banh"):
        categories.append(ItemCategory.BAKERY)
    if any(_has_phrase(normalized, term) for term in ("tra sua", "ca phe", "sinh to", "do uong")):
        categories.append(ItemCategory.BEVERAGE)
    if any(
        _has_phrase(normalized, term)
        for term in ("mon nuoc", "pho", "bun", "hu tieu", "mi quang", "mien")
    ):
        categories.append(ItemCategory.NOODLES)
    if _has_phrase(normalized, "com"):
        categories.append(ItemCategory.RICE)

    dietary = None
    if any(_has_phrase(normalized, term) for term in ("vegan", "thuan chay", "chay nghiem ngat")):
        dietary = DietaryPreference.VEGAN
    elif _has_phrase(normalized, "vegetarian") or _has_phrase(normalized, "chay"):
        dietary = DietaryPreference.VEGETARIAN

    excluded_allergens, excluded_spans = _extract_query_exclusions_with_spans(query)

    keywords: list[str] = []
    keyword_groups = (
        (("mon nuoc", "pho", "bun", "hu tieu", "mi quang", "mien"), ["pho", "bun", "hu tieu"]),
        (("com",), ["com"]),
        (("banh mi", "banh"), ["banh"]),
        (("tra sua", "ca phe", "sinh to"), ["tra sua", "ca phe", "sinh to"]),
    )
    for triggers, terms in keyword_groups:
        if any(_has_phrase(normalized, term) for term in triggers):
            keywords.extend(terms)

    if not keywords and not categories:
        nfc_lower = unicodedata.normalize("NFC", query).lower()
        keyword_source = fold_vietnamese(_strip_spans(nfc_lower, excluded_spans))
        keywords = [
            word
            for word in re.findall(r"[a-z0-9]+", keyword_source)
            if word not in _FALLBACK_STOP_WORDS
            and not word.isdigit()
            and not re.fullmatch(r"\d+(?:k|d|vnd)", word)
        ][:5]

    return SemanticSearchFilter(
        max_price=_extract_budget(normalized),
        categories=list(dict.fromkeys(categories)),
        dietary=dietary,
        keywords=list(dict.fromkeys(keywords)),
        excluded_allergens=excluded_allergens,
    )


def _extract_budget(query: str) -> Decimal | None:
    """Parse common Vietnamese VND forms such as 30k, 25 cành, and 35.000đ."""
    patterns = (
        re.compile(
            r"(?:duoi|toi da|khong qua|tam|khoang)\s*"
            r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*"
            r"(k|nghin|ngan|canh|dong|d)?\b"
        ),
        re.compile(r"\b(\d{1,3}(?:[.,]\d{3})+)\s*(?:dong|d)?\b"),
        re.compile(r"\b(\d+)\s*(k|nghin|ngan|canh|dong)\b"),
    )
    for pattern in patterns:
        match = pattern.search(query)
        if not match:
            continue
        raw_amount = match.group(1)
        suffix = (match.group(2) or "").lower() if match.lastindex and match.lastindex > 1 else ""
        if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw_amount):
            amount = Decimal(raw_amount.replace(".", "").replace(",", ""))
        else:
            amount = Decimal(raw_amount.replace(",", "."))
        if suffix in {"k", "nghin", "ngan", "canh"}:
            amount *= 1000
        return amount
    return None


def _extract_query_exclusions(query: str) -> list[str]:
    """Recognize explicitly negated allergen names without asking Gemini to decide safety."""
    exclusions, _ = _extract_query_exclusions_with_spans(query)
    return exclusions
