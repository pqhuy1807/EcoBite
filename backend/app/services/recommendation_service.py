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
import re
import uuid
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, ValidationError
from redis.exceptions import RedisError

from app.core.allergens import fold_vietnamese, normalize_allergens
from app.core.config import settings
from app.core.redis import get_redis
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
        db,
        *,
        gemini_client: GeminiClient | None = None,
        redis_client: Any | None = None,
    ) -> None:
        self.db = db
        if gemini_client is None:
            gemini_client = _configured_gemini_adapter()
        self.gemini_client = gemini_client
        self.redis_client = redis_client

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
    ) -> dict[str, Any]:
        """Return Top-K personalized, allergen-safe dish recommendations.

        Pipeline:
          1. Load user preference (excluded allergens, taste, budget).
          2. Layer 1: SQL candidate selection + allergen hard filter.
          3. Layer 2: heuristic scoring and Top-K ranking.
          4. Layer 3: Gemini justification (deterministic fallback).
        """
        # 1. User preference (allergen exclusions are canonical EUAllergen keys).
        pref: UserPreference | None = await preference_repo.get_by_user_id(
            self.db, uuid.UUID(user_id)
        )
        excluded_allergens = list(pref.excluded_allergens or []) if pref else []
        preferred_categories = list(pref.preferred_categories or []) if pref else []
        dietary_preference = pref.dietary_preference if pref else DietaryPreference.NONE
        max_budget = pref.max_budget if pref else None

        # 2. Layer 1 — SQL candidates (allergen-safe already).
        candidates = await recommendation_repo.list_candidate_dishes(
            self.db,
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            excluded_allergens=excluded_allergens,
            limit=max(top_k * 5, 20),
        )

        # 3. Layer 2 — deterministic multi-factor scoring.
        scored = []
        for dish, dist_m, store in candidates:
            score, breakdown = self._score_dish(
                dish=dish,
                dist_m=dist_m,
                radius_km=radius_km,
                preferred_categories=preferred_categories,
                dietary_preference=dietary_preference,
                max_budget=max_budget,
            )
            scored.append((score, dish, store, dist_m, breakdown))

        scored.sort(key=lambda item: item[0], reverse=True)
        top = scored[:top_k]

        # 4. Layer 3 — Gemini justification with deterministic fallback.
        top_dishes = [(d, store, _) for _, d, store, _, _ in top]
        justification_map = await self._generate_justifications(
            user_pref=pref,
            candidates=top_dishes,
        )

        items = []
        for score, dish, store, dist_m, breakdown in top:
            items.append(
                {
                    "id": str(dish.id),
                    "store_id": str(dish.store_id),
                    "store_name": store.name,
                    "name": dish.name,
                    "category": dish.category,
                    "current_price": self._current_price(dish)[0],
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
        }

    async def search_semantic(
        self,
        *,
        user_id: str | None,
        query: str,
        lat: float,
        lng: float,
        radius_km: float = 3.0,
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
            normalize_allergens(preference.excluded_allergens or [], strict=False)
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
            current_price = self._current_price(dish)[0]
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
                    "current_price": self._current_price(dish)[0],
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
                        "response_schema": SemanticSearchFilter,
                    },
                ),
                timeout=settings.GEMINI_RECOMMENDATION_TIMEOUT_SECONDS,
            )
            parsed = getattr(response, "parsed", None)
            if parsed is None:
                parsed = SemanticSearchFilter.model_validate_json(
                    getattr(response, "text", "") or ""
                )
            elif not isinstance(parsed, SemanticSearchFilter):
                parsed = SemanticSearchFilter.model_validate(parsed)
            parsed.excluded_allergens = normalize_allergens(parsed.excluded_allergens, strict=False)
            return parsed, False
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
    ) -> tuple[float, dict[str, float]]:
        """Return (total_score, component_breakdown) for a single dish."""
        # Current active price + whether rush discount is active.
        current_price, rush_active = self._current_price(dish)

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
    def _dietary_match(dish_dietary, user_dietary: DietaryPreference) -> float:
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
    def _current_price(cls, dish: Any) -> tuple[object, bool]:
        """Return the currently active price and whether rush pricing applies."""
        try:
            from app.services.dish_service import DishService

            current_price, _, rush_active = DishService.calculate_time_shifted_discount(
                original_price=dish.original_price,
                pickup_start_time=dish.pickup_start_time,
                pickup_end_time=dish.pickup_end_time,
                override_discounted_price=dish.override_discounted_price,
                rule_discount_start_time=dish.rule_discount_start_time,
            )
            return current_price, rush_active
        except Exception:  # pragma: no cover - defensive
            return dish.rescue_price if dish.rescue_price else dish.original_price, False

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
            return results

        try:
            prompt = self._build_justification_prompt(user_pref, uncached)
            response = await asyncio.wait_for(
                self.gemini_client.generate_content(
                    model=settings.GEMINI_MODEL,
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": _JustificationBatch,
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

        for dish, _, _ in uncached:
            results.setdefault(str(dish.id), self._fallback_justification(dish))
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

    @staticmethod
    def _build_justification_prompt(
        user_pref: UserPreference | None,
        candidates: list[tuple[Any, float, Any]],
    ) -> str:
        excluded = ", ".join(user_pref.excluded_allergens) if user_pref else "không có"
        lines = [
            "Bạn là trợ lý ẩm thực của EcoBite (giảm lãng thực thực).",
            f"Khiév dị ứng của người dùng: {excluded}.",
            "Dưới đây là Top 3 món đã được lọc sạch dị ứng và tính điểm gợi ý.",
            "Hãy viết lý do ngắn gọn (20-30 từ tiếng Việt) tại sao nên chọn từng món,",
            "không nhắc đến dị ứng đã loại trừ. Trả về CHỈ JSON theo schema:",
            "{justifications: [{dish_id, justification}]}.",
        ]
        for dish, _score, _store in candidates:
            lines.append(
                f"- {dish.id}: {dish.name} ({dish.category.value}), "
                f"giá {dish.original_price} VND, kho còn {dish.remaining_quantity}"
            )
        return "\n".join(lines)

    @staticmethod
    def _fallback_justification(dish: Any) -> str:
        """Deterministic template used when Gemini is unavailable."""
        return (
            f"{dish.name} ({dish.category.value}) là lựa chọn ăn cứu vặt hoàn hảo, "
            f"giá đã giảm sâu và còn {dish.remaining_quantity} suất — hãy nhanh tay đặt món!"
        )


def _fallback_semantic_filters(query: str) -> SemanticSearchFilter:
    """Extract deterministic budget, category, dietary, keyword, and allergen filters."""
    normalized = fold_vietnamese(query)
    categories = []

    if "banh mi" in normalized or re.search(r"\bbanh\b", normalized):
        categories.append("BAKERY")
    elif any(term in normalized for term in ("tra sua", "ca phe", "sinh to", "do uong")):
        categories.append("BEVERAGE")
    if any(
        term in normalized for term in ("mon nuoc", "pho", "bun", "hu tieu", "mi quang", "mien")
    ):
        categories.append("NOODLES")
    if re.search(r"\bcom\b", normalized):
        categories.append("RICE")

    dietary = None
    if "vegan" in normalized or "thuan chay" in normalized:
        dietary = DietaryPreference.VEGAN
    elif "vegetarian" in normalized or re.search(r"\bchay\b", normalized):
        dietary = DietaryPreference.VEGETARIAN

    keywords: list[str] = []
    keyword_groups = (
        (("mon nuoc", "pho", "bun", "hu tieu", "mi quang", "mien"), ["pho", "bun", "hu tieu"]),
        (("com",), ["com"]),
        (("banh mi", "banh"), ["banh"]),
        (("tra sua", "ca phe", "sinh to"), ["tra sua", "ca phe", "sinh to"]),
    )
    for triggers, terms in keyword_groups:
        if any(term in normalized for term in triggers):
            keywords.extend(terms)
    if not keywords and not categories:
        stop_words = {
            "an",
            "day",
            "gan",
            "hay",
            "khong",
            "mon",
            "tim",
            "toi",
            "duoi",
            "re",
            "nhe",
            "cho",
            "da",
            "nghin",
            "ngan",
            "canh",
            "dong",
        }
        keywords = [
            word
            for word in re.findall(r"[a-z0-9]+", normalized)
            if word not in stop_words and not word.isdigit()
        ][:5]

    return SemanticSearchFilter(
        max_price=_extract_budget(normalized),
        categories=list(dict.fromkeys(categories)),
        dietary=dietary,
        keywords=list(dict.fromkeys(keywords)),
        excluded_allergens=_extract_query_exclusions(normalized),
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
    normalized = fold_vietnamese(query)
    exclusions: list[str] = []
    for match in re.finditer(r"\b(?:khong|tranh)\s+([^,;]+)", normalized):
        segment = re.split(
            r"\b(?:duoi|toi da|khong qua|tam|khoang|gan day)\b",
            match.group(1),
            maxsplit=1,
        )[0]
        words = segment.split()[:6]
        for start in range(len(words)):
            for end in range(start + 1, min(len(words), start + 4) + 1):
                exclusions.extend(normalize_allergens([" ".join(words[start:end])], strict=False))
    return list(dict.fromkeys(exclusions))
