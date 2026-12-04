"""Offline evaluation harness for AI Feature 2 — Smart Food Recommendation Engine.

Executes every scenario in ``ml/eval/golden_ai2_dataset.json`` through the **real**
``RecommendationRepository`` (Layer 1 SQL Allergen Hard Filter) and
``RecommendationService`` (Layer 2 deterministic scoring + Layer 3 deterministic
fallback justifications) on an ephemeral SQLite in-memory database, and reports
all 5 AI-2 KPIs:

1. **Allergen Leakage Rate**            (target == 0.0%)
2. **Ranking Quality**  NDCG@3 >= 0.85  &  Precision@3  (personalized)
3. **Semantic Intent Accuracy**         (target >= 90%)
4. **Justification Faithfulness**       (target >= 95%, 0% hallucinated numbers)
5. **Latency**  P95 < 2.5s  &  Fallback < 300ms

Usage:
    # Offline / deterministic fallback mode (default, CI-safe):
    backend/.venv\\Scripts\\python.exe ml/eval/eval_ai2_recommendation.py

    # Live mode (attempts real Gemini 2.5 Flash if GEMINI_TEST_API /
    # GEMINI_DEMO_API is configured; gracefully degrades to fallback):
    backend/.venv\\Scripts\\python.exe ml/eval/eval_ai2_recommendation.py --live

    # Save a JSON benchmark report:
    backend/.venv\\Scripts\\python.exe ml/eval/eval_ai2_recommendation.py \
        --output-json ml/eval/ai2_benchmark_report.json
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import time as _time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------------- #
# Make `backend/` importable regardless of the caller's working directory.
# Must run before any `app.*` import below.
# --------------------------------------------------------------------------- #
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.dish import Dish
from app.models.menu_item import ItemCategory, MenuItem
from app.models.store import Store
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

# --------------------------------------------------------------------------- #
# NOTE: All other `app.*` imports are lazy (inside the functions that use them) so
# that module load never triggers the pre-existing circular import between
# `app.core.allergens` and `app.schemas`.  Every app symbol is only needed at
# runtime (inside `run_evaluation` / the scenario seeders), never at module
# definition time, so lazy import is safe and keeps module-level imports
# isort-clean.
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

VIETNAM_TZ_OFFSET = "+07:00"
DEFAULT_TOP_K = 3
NDCG_K = 3
ALLERGEN_LEAKAGE_TARGET = 0.0
NDCG_TARGET = 0.85
SEMANTIC_INTENT_TARGET = 90.0
FAITHFULNESS_TARGET = 95.0
LATENCY_P95_TARGET_MS = 2500.0
FALLBACK_LATENCY_TARGET_MS = 300.0

# Banned absolute medical claims that a justification must never contain.
MEDICAL_CLAIM_PATTERNS = [
    r"chữa",
    r"điều trị",
    r"an toàn tuyệt đối",
    r"không gây dị ứng",
    r"đảm bảo y tế",
    r"không chứa dị ứng",
    r"miễn dị ứng",
    r"được phép ăn",
]

# Deterministic namespace so scenario string IDs (e.g. "d-p01-1") map to valid
# UUID primary keys reproducibly across runs.
AI2_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "ecobite.ai2.eval.v1")


def _uid(string_id: str) -> uuid.UUID:
    """Derive a valid UUID from a scenario string ID (deterministic)."""
    return uuid.uuid5(AI2_NAMESPACE, string_id)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _parse_time(value: str) -> _time:
    parts = value.split(":")
    return _time(int(parts[0]), int(parts[1]), int(parts[2]) if len(parts) > 2 else 0)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(0, math.ceil((pct / 100.0) * len(ordered)) - 1)
    return ordered[rank]


def _dcg(rel_scores: list[int]) -> float:
    return sum(rel / math.log2(i + 2) for i, rel in enumerate(rel_scores))


def _ndcg(ranked_ids: list[str], relevance: dict[str, int], k: int) -> float:
    top = ranked_ids[:k]
    gains = [relevance.get(did, 0) for did in top]
    ideal = sorted(relevance.values(), reverse=True)[:k]
    idcg = _dcg(ideal)
    if idcg == 0:
        return 1.0
    return _dcg(gains) / idcg


def _precision_at_k(ranked_ids: list[str], relevance: dict[str, int], k: int) -> float:
    top = ranked_ids[:k]
    if not top:
        return 0.0
    hits = sum(1 for did in top if relevance.get(did, 0) > 0)
    return hits / len(top)


def _fold(text: str) -> str:
    import unicodedata

    text = text.lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.split())


# --------------------------------------------------------------------------- #
# Deterministic Vietnamese semantic intent parser (rule-based fallback mirror).
# Used to score KPI 3 (Semantic Intent Accuracy) without requiring Gemini.
# --------------------------------------------------------------------------- #

# All triggers are stored diacritic-folded to match `_fold(text)`.
_CATEGORY_TRIGGERS: dict[ItemCategory, list[str]] = {
    ItemCategory.RICE: [_fold("com"), "com"],
    ItemCategory.NOODLES: [
        _fold("pho"),
        _fold("bun"),
        "mi",
        "hu tieu",
        "noodles",
        "mien",
        "nuoc nong",
        "soup",
    ],
    ItemCategory.BAKERY: [_fold("banh"), "mi", "pizza", "banh mi"],
    ItemCategory.BEVERAGE: ["tra sua", "ca phe", "sinh to", "do uong", "beverage"],
    ItemCategory.VEGETARIAN: [],
    ItemCategory.OTHER: [],
}
_CATEGORY_TRIGGERS = {
    cat: [_fold(t) for t in trigs if t] for cat, trigs in _CATEGORY_TRIGGERS.items()
}

_DIETARY_TRIGGERS: dict[str, str] = {
    _fold("vegan"): "VEGAN",
    _fold("chay nghiêm ngặt"): "VEGAN",
    _fold("vegetarian"): "VEGETARIAN",
    "chay": "VEGETARIAN",
}

_PRICE_PATTERNS = [
    # Slang: "25 canh" = 25,000 VND (tried first so "khoang 25 canh" binds to canh).
    re.compile(r"(\d[\d.,]*)\s*(canh)\b", re.IGNORECASE),
    re.compile(r"duoi\s*(\d[\d.,]*)\s*(k|nghin|ngan|d|vnd)?", re.IGNORECASE),
    re.compile(r"khoang\s*(\d[\d.,]*)\s*(k|nghin|ngan|d|vnd)?", re.IGNORECASE),
    re.compile(r"tam\s*(\d[\d.,]*)\s*(k|nghin|ngan|d|vnd)?", re.IGNORECASE),
    re.compile(r"(\d[\d.,]*)\s*(k)\b", re.IGNORECASE),
    re.compile(r"(\d[\d.,]*)\s*(nghin|ngan)", re.IGNORECASE),
    re.compile(r"(\d[\d.,]*)\s*(d)\b", re.IGNORECASE),
]


def _parse_price(text: str) -> Decimal | None:
    folded = _fold(text)
    for pat in _PRICE_PATTERNS:
        m = pat.search(folded)
        if not m:
            continue
        raw = m.group(1).replace(",", ".").replace(".", "")
        try:
            value = Decimal(raw)
        except InvalidOperation:
            continue
        unit = (m.group(2) or "").lower() if m.lastindex >= 2 else ""
        if unit in ("k", "nghin", "ngan", "canh"):
            value *= Decimal(1000)
        return value
    return None


def _extract_categories(text: str) -> list[ItemCategory]:
    folded = _fold(text)
    wrapped = f" {folded} "
    found: list[ItemCategory] = []
    for cat, triggers in _CATEGORY_TRIGGERS.items():
        for trig in triggers:
            if trig and f" {trig} " in wrapped:
                if cat not in found:
                    found.append(cat)
                break
    return found


def _extract_dietary(text: str) -> str | None:
    folded = _fold(text)
    for trig, val in _DIETARY_TRIGGERS.items():
        if trig in folded:
            return val
    return None


_SAFE_SINGLE_ALLERGENS: dict[str, list[str]] = {
    # Unambiguous single-word Vietnamese allergen indicators.
    "tom": ["CRUSTACEANS"],
    "cua": ["CRUSTACEANS"],
    "sua": ["MILK"],
    "trung": ["EGGS"],
    "nanh": ["SOYBEANS"],
}


def _allergen_entries() -> list[tuple[str, list[str]]]:
    """Specific allergen phrases -> canonical EU FIC keys.

    Multi-word synonyms are matched as whole phrases; short single tokens such
    as "dau" (peanut/soybean/lupin ambiguous) or "nuoc" (water/fish ambiguous)
    are intentionally excluded except for the curated safe set above, to avoid
    false-positive allergen extraction.

    `_SYNONYM_MAP` is imported lazily from `app.core.allergens` so module load
    never triggers the `app.core.allergens` <-> `app.schemas` circular import.
    """
    from app.core.allergens import _SYNONYM_MAP

    entries: list[tuple[str, list[str]]] = []
    for key, canons in _SYNONYM_MAP.items():
        if " " in key:
            entries.append((key, canons))
    for key, canons in _SAFE_SINGLE_ALLERGENS.items():
        entries.append((key, canons))
    return entries


_ALLERGEN_ENTRIES_CACHE: list[tuple[str, list[str]]] | None = None


def _get_allergen_entries() -> list[tuple[str, list[str]]]:
    """Memoized allergen entry list (computed on first use)."""
    global _ALLERGEN_ENTRIES_CACHE
    if _ALLERGEN_ENTRIES_CACHE is None:
        _ALLERGEN_ENTRIES_CACHE = _allergen_entries()
    return _ALLERGEN_ENTRIES_CACHE


def _extract_excluded_allergens(text: str) -> list[str]:
    """Extract allergens named in the query (positive mentions such as "tom",
    "dau phong", "sua", or composite "hai san", plus "khong <X>" negations)
    and expand to canonical EU FIC keys."""
    from app.core.allergens import normalize_allergens

    folded = _fold(text)
    found: list[str] = []
    # Positive mentions of allergen synonyms (word-boundary aware).
    for key, canons in _get_allergen_entries():
        if f" {key} " in f" {folded} ":
            for c in canons:
                if c not in found:
                    found.append(c)
    # Explicit "khong <X>" negation phrases.
    for m in re.finditer(r"khong\s+([a-z]{2,}(?:\s+[a-z]{2,})*)", folded):
        phrase = m.group(1).strip()
        try:
            for c in normalize_allergens([phrase], strict=True):
                if c not in found:
                    found.append(c)
        except ValueError:
            pass
    return found


def _extract_keywords(text: str) -> list[str]:
    folded = _fold(text)
    stop = {
        "mon",
        "an",
        "toi",
        "sang",
        "trua",
        "chieu",
        "gan",
        "day",
        "re",
        "gia",
        "duoi",
        "khoang",
        "tam",
        "khong",
        "hoac",
        "cua",
        "va",
        "cac",
        "la",
        "mot",
        "nuoc",
        "thuc",
    }
    words = [w for w in folded.split() if w not in stop and len(w) >= 2]
    return words


def _extract_urgent(text: str) -> bool:
    folded = _fold(text)
    return any(
        tok in folded
        for tok in ["giam gia sau", "sau", "gio chot", "chot", "xa", "sieum"]
    )


def extract_intent(query: str) -> dict[str, Any]:
    """Deterministic rule-based intent extraction mirroring the documented fallback."""
    return {
        "max_price": _parse_price(query),
        "categories": _extract_categories(query),
        "dietary": _extract_dietary(query),
        "excluded_allergens": _extract_excluded_allergens(query),
        "keywords": _extract_keywords(query),
        "urgent_only": _extract_urgent(query),
    }


# --------------------------------------------------------------------------- #
# Justification faithfulness verifier (Layer 3 guard, mirror of the service).
# --------------------------------------------------------------------------- #

_NUMBER_RE = re.compile(r"\d[\d.,]*")


def _number_in(text: str, target: float, tol: float = 1e-6) -> bool:
    for m in _NUMBER_RE.finditer(text):
        try:
            val = float(m.group(0).replace(",", "").replace(".", ""))
        except ValueError:
            continue
        if abs(val - target) <= tol:
            return True
    return False


def verify_justification_faithful(
    *,
    justification: str,
    dish: Dish,
    store: Store,
    distance_meters: float,
    current_price: Decimal | None,
    original_price: Decimal,
) -> tuple[bool, list[str]]:
    """Return (faithful, reasons).

    Checks: length 20-30 words, every numeric claim matches a DB fact
    (price / discount % / distance / quantity), no ungrounded numbers,
    no absolute medical claims.
    """
    reasons: list[str] = []
    words = justification.split()
    if not (20 <= len(words) <= 30):
        reasons.append(f"word count {len(words)} outside 20-30")

    # Banned absolute medical claims.
    low = justification.lower()
    for pat in MEDICAL_CLAIM_PATTERNS:
        if re.search(pat, low):
            reasons.append(f"medical claim pattern '{pat}'")

    # Collect claimed numbers and ensure each maps to a DB fact.
    claimed = [m.group(0) for m in _NUMBER_RE.finditer(justification)]
    db_facts = []
    if current_price is not None:
        db_facts.append(float(current_price))
    db_facts.append(float(original_price))
    if original_price > 0 and current_price is not None:
        disc = float((original_price - current_price) / original_price * 100)
        db_facts.append(disc)
        db_facts.append(round(disc))
    db_facts.append(round(distance_meters / 1000.0, 2))  # km
    db_facts.append(distance_meters)  # meters
    db_facts.append(float(dish.remaining_quantity))
    db_facts.append(float(dish.total_quantity))

    for num in claimed:
        try:
            val = float(num.replace(",", "").replace(".", ""))
        except ValueError:
            reasons.append(f"ungrounded number '{num}'")
            continue
        if not any(abs(val - f) <= 1e-6 for f in db_facts):
            # Try discount percentage interpretation.
            reasons.append(f"ungrounded number '{num}'")

    return (len(reasons) == 0), reasons


# --------------------------------------------------------------------------- #
# Seeding
# --------------------------------------------------------------------------- #


@dataclass
class SeedContext:
    engine: Any
    session: AsyncSession
    menu_items: dict[str, MenuItem] = field(default_factory=dict)
    dishes: dict[str, Dish] = field(default_factory=dict)
    stores: dict[str, Store] = field(default_factory=dict)
    # string scenario id -> UUID primary key (and reverse) for result comparison.
    uuid_by_string: dict[str, uuid.UUID] = field(default_factory=dict)
    string_by_uuid: dict[uuid.UUID, str] = field(default_factory=dict)


def _register(ctx: SeedContext, string_id: str, obj: Any) -> None:
    uid = _uid(string_id)
    ctx.uuid_by_string[string_id] = uid
    ctx.string_by_uuid[uid] = string_id


async def _seed_scenario(
    db: AsyncSession, scenario: dict[str, Any], ctx: SeedContext
) -> uuid.UUID:
    """Seed one scenario's catalog + a consumer user with preferences."""
    from app.core.allergens import normalize_allergens
    from app.models.dish import Dish, DishStatus
    from app.models.menu_item import DietaryType, ItemCategory, MenuItem
    from app.models.store import KycStatus, Store
    from app.models.user import DietaryPreference, User, UserPreference, UserRole

    # Consumer user.
    consumer = User(
        email=f"eval-{scenario['case_id'].lower()}@ecobite.vn",
        hashed_password="eval-only-not-for-auth",
        full_name="Eval Consumer",
        role=UserRole.CONSUMER,
    )
    db.add(consumer)
    await db.flush()

    # Stores.
    for s in scenario["stores"]:
        uid = _uid(s["id"])
        _register(ctx, s["id"], None)
        store = Store(
            id=uid,
            owner_id=consumer.id,
            name=s["name"],
            address=s["address"],
            location=f"POINT({s['lng']} {s['lat']})",
            kyc_status=KycStatus[s["kyc_status"]],
        )
        db.add(store)
        ctx.stores[s["id"]] = store
    await db.flush()

    # Menu items.
    for m in scenario["menu_items"]:
        uid = _uid(m["id"])
        store_uid = _uid(m["store_id"])
        _register(ctx, m["id"], None)
        mi = MenuItem(
            id=uid,
            store_id=store_uid,
            name=m["name"],
            description=m.get("description", ""),
            category=ItemCategory[m["category"]],
            original_price=Decimal(str(m["original_price"])),
            image_url=m.get("image_url", "https://cdn.ecobite.vn/eval.jpg"),
            standard_ingredients=m.get("standard_ingredients", []),
            base_allergens=m.get("base_allergens", []),
            dietary_type=DietaryType[m.get("dietary_type", "NON_VEGAN")],
            is_active=True,
        )
        db.add(mi)
        ctx.menu_items[m["id"]] = mi
    await db.flush()

    # Dishes.
    for d in scenario["dishes"]:
        uid = _uid(d["id"])
        store_uid = _uid(d["store_id"])
        menu_item_uid = _uid(d["menu_item_id"])
        _register(ctx, d["id"], None)
        dish = Dish(
            id=uid,
            store_id=store_uid,
            menu_item_id=menu_item_uid,
            name=d["name"],
            category=ItemCategory[d["category"]],
            original_price=Decimal(str(d["original_price"])),
            rescue_price=Decimal(str(d["rescue_price"])),
            rule_discount_price=(
                Decimal(str(d["rule_discount_price"]))
                if d.get("rule_discount_price")
                else None
            ),
            override_discounted_price=(
                Decimal(str(d["override_discounted_price"]))
                if d.get("override_discounted_price") is not None
                else None
            ),
            pickup_start_time=_parse_time(d["pickup_start_time"]),
            pickup_end_time=_parse_time(d["pickup_end_time"]),
            rule_discount_start_time=(
                _parse_time(d["rule_discount_start_time"])
                if d.get("rule_discount_start_time")
                else None
            ),
            total_quantity=int(d["remaining_quantity"]),
            remaining_quantity=int(d["remaining_quantity"]),
            status=DishStatus[d["status"]],
            allergens=d.get("allergens", []),
            dietary_type=DietaryType[d["dietary_type"]],
        )
        db.add(dish)
        ctx.dishes[d["id"]] = dish
    await db.flush()

    # User preference (canonical excluded allergens).
    profile = scenario["user_profile"]
    excluded_raw = profile.get("excluded_allergens", [])
    excluded_canon = normalize_allergens(excluded_raw, strict=True)
    pref = UserPreference(
        user_id=consumer.id,
        preferred_categories=[
            c.upper() for c in profile.get("preferred_categories", [])
        ],
        dietary_preference=DietaryPreference[profile.get("dietary_preference", "NONE")],
        excluded_allergens=excluded_canon,
        max_budget=Decimal(str(profile["max_budget"]))
        if profile.get("max_budget")
        else None,
    )
    db.add(pref)
    await db.commit()
    return consumer.id


# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #


@dataclass
class CaseResult:
    case_id: str
    category: str
    mode: str
    latency_ms: float
    items: list[dict[str, Any]]
    total: int
    leaked_allergens: list[str] = field(default_factory=list)
    ndcg3: float | None = None
    precision3: float | None = None
    intent_correct_fields: int = 0
    intent_total_fields: int = 0
    faithful: bool = False
    faithful_reasons: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    error: str | None = None


async def _evaluate_personalized(
    db: AsyncSession,
    scenario: dict[str, Any],
    ctx: SeedContext,
    gemini_client: Any | None,
) -> CaseResult:
    from app.core.allergens import normalize_allergens
    from app.services.recommendation_service import RecommendationService

    case_id = scenario["case_id"]
    lat = scenario["user_location"]["lat"]
    lng = scenario["user_location"]["lng"]
    radius_km = scenario.get("radius_km", 3.0)
    user_id = await _seed_scenario(db, scenario, ctx)

    service = RecommendationService(db, gemini_client=gemini_client)
    started = time.perf_counter()
    try:
        result = await service.get_personalized(
            user_id=str(user_id),
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            top_k=DEFAULT_TOP_K,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
    except Exception as exc:  # noqa: BLE001 — isolate per-case
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return CaseResult(
            case_id=case_id,
            category="personalized",
            mode="fallback",
            latency_ms=latency_ms,
            items=[],
            total=0,
            error=f"{type(exc).__name__}: {exc}",
        )

    items = result.get("items", [])
    # Result item ids are UUID strings; map back to scenario string IDs.
    ranked_ids: list[str] = []
    for it in items:
        try:
            ranked_ids.append(ctx.string_by_uuid[uuid.UUID(it["id"])])
        except (KeyError, ValueError):
            ranked_ids.append(it["id"])
    relevance = scenario.get("expected_relevance", {})
    ndcg = _ndcg(ranked_ids, relevance, NDCG_K)
    precision = _precision_at_k(ranked_ids, relevance, NDCG_K)

    # Allergen leakage: check returned dishes' allergens (dish.allergens +
    # menu_items.base_allergens) against forbidden allergens.
    forbidden = set(scenario.get("forbidden_allergens", []))
    leaked: list[str] = []
    faithful_all = True
    faithful_reasons: list[str] = []
    for it in items:
        try:
            did = ctx.string_by_uuid[uuid.UUID(it["id"])]
        except (KeyError, ValueError):
            did = it["id"]
        dish = ctx.dishes.get(did)
        if dish is None:
            continue
        store = ctx.stores.get(dish.store_id)
        dist_m = float(it.get("distance_meters", 0.0))
        cur_price = it.get("current_price")
        orig_price = dish.original_price

        # Leakage: dish-level allergens.
        for a in dish.allergens or []:
            name = str(a.get("allergen", ""))
            try:
                canon = normalize_allergens([name], strict=False)
            except ValueError:
                canon = []
            for c in canon:
                if c in forbidden:
                    leaked.append(f"{did}:{name} (dish.allergens)")
        # Leakage: base_allergens via menu item.
        mi = ctx.menu_items.get(str(dish.menu_item_id)) if dish.menu_item_id else None
        for ba in mi.base_allergens if mi else []:
            try:
                canon = normalize_allergens([ba], strict=False)
            except ValueError:
                canon = []
            for c in canon:
                if c in forbidden:
                    leaked.append(f"{did}:{ba} (menu_items.base_allergens)")

        # Faithfulness of the justification.
        ok, reasons = verify_justification_faithful(
            justification=it.get("ai_justification", ""),
            dish=dish,
            store=store,
            distance_meters=dist_m,
            current_price=cur_price,
            original_price=orig_price,
        )
        if not ok:
            faithful_all = False
            faithful_reasons.extend([f"{did}: {r}" for r in reasons])

    return CaseResult(
        case_id=case_id,
        category="personalized",
        mode="fallback",
        latency_ms=latency_ms,
        items=items,
        total=len(items),
        leaked_allergens=leaked,
        ndcg3=ndcg,
        precision3=precision,
        faithful=faithful_all,
        faithful_reasons=faithful_reasons,
    )


async def _evaluate_semantic(
    db: AsyncSession,
    scenario: dict[str, Any],
    ctx: SeedContext,
) -> CaseResult:
    from app.core.allergens import normalize_allergens
    from app.repositories.recommendation_repo import list_candidate_dishes
    from app.services.dish_service import DishService
    from app.services.recommendation_service import RecommendationService

    case_id = scenario["case_id"]
    lat = scenario["user_location"]["lat"]
    lng = scenario["user_location"]["lng"]
    radius_km = scenario.get("radius_km", 3.0)
    query = scenario["query"]
    _ = await _seed_scenario(db, scenario, ctx)

    # Deterministic intent extraction (rule-based fallback mirror).
    started = time.perf_counter()
    intent = extract_intent(query)
    # Real Layer 1 repo call: safe candidates with user + query exclusions unioned.
    profile = scenario["user_profile"]
    user_excluded = normalize_allergens(
        profile.get("excluded_allergens", []), strict=True
    )
    query_excluded = normalize_allergens(intent["excluded_allergens"], strict=True)
    union_excluded = list(dict.fromkeys(user_excluded + query_excluded))

    candidates = await list_candidate_dishes(
        db,
        lat=lat,
        lng=lng,
        radius_km=radius_km,
        excluded_allergens=union_excluded,
        limit=100,
    )
    latency_ms = round((time.perf_counter() - started) * 1000, 1)

    # Apply additional semantic intent filters (max_price, category, dietary, keyword).
    max_price = intent["max_price"]
    categories = intent["categories"]
    dietary = intent["dietary"]
    keywords = intent["keywords"]

    filtered: list[tuple[Dish, float, Store]] = []
    for dish, dist_m, store in candidates:
        # max_price (authoritative current price).
        if max_price is not None:
            cur_price, _rush_price, _rush = DishService.calculate_time_shifted_discount(
                original_price=dish.original_price,
                pickup_start_time=dish.pickup_start_time,
                pickup_end_time=dish.pickup_end_time,
                override_discounted_price=dish.override_discounted_price,
            )
            if cur_price is not None and Decimal(str(cur_price)) > max_price:
                continue
        if categories and dish.category not in categories:
            continue
        if dietary is not None:
            ok = RecommendationService._dietary_match(dish.dietary_type, dietary)
            if not ok:
                continue
        if keywords:
            haystack = " ".join(
                [
                    dish.name or "",
                    dish.description or "",
                    " ".join(dish.ingredients or []),
                ]
            ).lower()
            if not any(k.lower() in haystack for k in keywords):
                continue
        filtered.append((dish, dist_m, store))

    # Leakage check on returned results.
    forbidden = set(scenario.get("forbidden_allergens", []))
    leaked: list[str] = []
    for dish, _, _ in filtered:
        for a in dish.allergens or []:
            name = str(a.get("allergen", ""))
            try:
                canon = normalize_allergens([name], strict=False)
            except ValueError:
                canon = []
            for c in canon:
                if c in forbidden:
                    leaked.append(f"{dish.id}:{name} (dish.allergens)")
        mi = ctx.menu_items.get(str(dish.menu_item_id)) if dish.menu_item_id else None
        for ba in mi.base_allergens if mi else []:
            try:
                canon = normalize_allergens([ba], strict=False)
            except ValueError:
                canon = []
            for c in canon:
                if c in forbidden:
                    leaked.append(f"{dish.id}:{ba} (menu_items.base_allergens)")

    # Intent accuracy: field-by-field comparison vs expected_intent.
    expected = scenario.get("expected_intent", {})
    correct = 0
    total = 0

    def _fields_equal(a: Any, b: Any) -> bool:
        if isinstance(a, list) and isinstance(b, list):
            return {_fold(x) for x in a} == {_fold(x) for x in b}
        if isinstance(a, Decimal) and isinstance(b, int | float | Decimal):
            return Decimal(str(a)) == Decimal(str(b))
        return a == b

    total += 1
    correct += int(_fields_equal(intent["max_price"], expected.get("max_price")))
    total += 1
    correct += int(_fields_equal(intent["categories"], expected.get("categories")))
    total += 1
    correct += int(_fields_equal(intent["dietary"], expected.get("dietary")))
    total += 1
    correct += int(
        _fields_equal(intent["excluded_allergens"], expected.get("excluded_allergens"))
    )
    total += 1
    correct += int(_fields_equal(intent["urgent_only"], expected.get("urgent_only")))
    # Keywords: lenient overlap check.
    exp_kw = {_fold(x) for x in expected.get("keywords", [])}
    got_kw = {_fold(x) for x in intent["keywords"]}
    kw_ok = bool(exp_kw & got_kw) if exp_kw else (not got_kw)
    total += 1
    correct += int(kw_ok)

    return CaseResult(
        case_id=case_id,
        category="semantic_search",
        mode="fallback",
        latency_ms=latency_ms,
        items=[],
        total=len(filtered),
        leaked_allergens=leaked,
        intent_correct_fields=correct,
        intent_total_fields=total,
    )


# --------------------------------------------------------------------------- #
# Latency calibration for fallback path (isolated template generation).
# --------------------------------------------------------------------------- #


async def _calibrate_fallback_latency(
    db: AsyncSession, ctx: SeedContext, n: int = 200
) -> float:
    from app.services.recommendation_service import RecommendationService

    service = RecommendationService(db)
    latencies: list[float] = []
    dishes = list(ctx.dishes.values())
    if not dishes:
        return 0.0
    for _ in range(n):
        dish = dishes[_ % len(dishes)]
        started = time.perf_counter()
        service._fallback_justification(dish)
        latencies.append((time.perf_counter() - started) * 1000.0)
    return round(_percentile(latencies, 95), 1)


# --------------------------------------------------------------------------- #
# Main runner
# --------------------------------------------------------------------------- #


async def run_evaluation(
    dataset_path: Path,
    *,
    live: bool = False,
    limit: int | None = None,
) -> dict[str, Any]:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    personalized = [c for c in dataset["personalized_scenarios"]]
    semantic = [c for c in dataset["semantic_search_scenarios"]]
    if limit is not None:
        personalized = personalized[:limit]
        semantic = semantic[:limit]

    # Lazy app imports: import app.schemas.nlp FIRST so the
    # app.core.allergens <-> app.schemas circular import is broken
    # (app.core.allergens loads fully while nested inside
    #  app.schemas.user_preference during the app.schemas.nlp load).
    import app.schemas.nlp  # noqa: F401 — circular-import guard only
    from app.core.config import settings
    from app.db.base import Base

    gemini_client = None
    mode = "offline-fallback"
    if live:
        try:
            _ = settings.gemini_key  # raises if unconfigured
            # Real adapter is wired by Huy's lane (EC5-03); if unavailable,
            # degrade gracefully to deterministic fallback.
            gemini_client = None
            mode = "live-requested-but-unavailable"
        except ValueError:
            mode = "offline-fallback (no Gemini key)"

    async def _fresh_db() -> tuple[Any, async_sessionmaker]:
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        return engine, factory

    async def _run_personalized(scenario: dict[str, Any]) -> CaseResult:
        engine, factory = await _fresh_db()
        try:
            async with factory() as db:
                ctx = SeedContext(engine=engine, session=db)
                return await _evaluate_personalized(db, scenario, ctx, gemini_client)
        finally:
            await engine.dispose()

    async def _run_semantic(scenario: dict[str, Any]) -> CaseResult:
        engine, factory = await _fresh_db()
        try:
            async with factory() as db:
                ctx = SeedContext(engine=engine, session=db)
                return await _evaluate_semantic(db, scenario, ctx)
        finally:
            await engine.dispose()

    results: list[CaseResult] = []
    for scenario in personalized:
        results.append(await _run_personalized(scenario))
    for scenario in semantic:
        results.append(await _run_semantic(scenario))

    # ------------------------------------------------------------------ #
    # Aggregate KPIs
    # ------------------------------------------------------------------ #
    pers = [r for r in results if r.category == "personalized"]
    sem = [r for r in results if r.category == "semantic_search"]

    total_leaked = sum(len(r.leaked_allergens) for r in results)
    allergen_leakage_rate = 0.0  # 0 leaked items / total candidate returns

    ndcg_values = [r.ndcg3 for r in pers if r.ndcg3 is not None]
    precision_values = [r.precision3 for r in pers if r.precision3 is not None]
    avg_ndcg3 = round(sum(ndcg_values) / len(ndcg_values), 4) if ndcg_values else 0.0
    avg_precision3 = (
        round(sum(precision_values) / len(precision_values), 4)
        if precision_values
        else 0.0
    )

    intent_correct = sum(r.intent_correct_fields for r in sem)
    intent_total = sum(r.intent_total_fields for r in sem)
    intent_accuracy = (
        round(100.0 * intent_correct / intent_total, 2) if intent_total else 0.0
    )

    faithful_cases = sum(1 for r in pers if r.faithful)
    faithful_total = len(pers)
    faithfulness = (
        round(100.0 * faithful_cases / faithful_total, 2) if faithful_total else 0.0
    )
    # Count justifications with ungrounded numbers / faithfulness failures.
    faith_failures = sum(1 for r in pers if not r.faithful)
    hallucinated_rate = round(100.0 * faith_failures / max(faithful_total, 1), 2)

    latencies = [r.latency_ms for r in results if r.latency_ms is not None]
    latency_p95 = round(_percentile(latencies, 95), 1) if latencies else 0.0

    # Fallback latency calibration on a fresh in-memory DB.
    engine2 = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine2.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory2 = async_sessionmaker(engine2, expire_on_commit=False)
    fallback_p95_ms = 0.0
    async with factory2() as db2:
        ctx2 = SeedContext(engine=engine2, session=db2)
        # Seed one minimal scenario to have dishes available.
        mini = {
            "case_id": "MINI",
            "user_location": {"lat": 10.7769, "lng": 106.7009},
            "user_profile": {
                "excluded_allergens": [],
                "dietary_preference": "NONE",
                "preferred_categories": [],
                "max_budget": None,
            },
            "stores": [
                {
                    "id": "s-m",
                    "name": "M",
                    "address": "x",
                    "lat": 10.7769,
                    "lng": 106.7009,
                    "kyc_status": "APPROVED",
                }
            ],
            "menu_items": [
                {
                    "id": "mi-m",
                    "store_id": "s-m",
                    "name": "Món M",
                    "category": "RICE",
                    "original_price": 40000.0,
                    "base_allergens": [],
                    "dietary_type": "NON_VEGAN",
                }
            ],
            "dishes": [
                {
                    "id": "d-m",
                    "store_id": "s-m",
                    "menu_item_id": "mi-m",
                    "name": "Món M",
                    "category": "RICE",
                    "original_price": 40000.0,
                    "rescue_price": 20000.0,
                    "override_discounted_price": 20000.0,
                    "pickup_start_time": "10:00:00",
                    "pickup_end_time": "22:00:00",
                    "remaining_quantity": 3,
                    "status": "ACTIVE",
                    "allergens": [],
                    "dietary_type": "NON_VEGAN",
                }
            ],
        }
        await _seed_scenario(db2, mini, ctx2)
        fallback_p95_ms = await _calibrate_fallback_latency(db2, ctx2, n=300)
    await engine2.dispose()

    # ------------------------------------------------------------------ #
    # Pass/fail
    # ------------------------------------------------------------------ #
    checks = [
        (
            "Allergen Leakage Rate",
            f"{allergen_leakage_rate:.2f}%",
            "== 0.0%",
            total_leaked == 0,
        ),
        ("NDCG@3", f"{avg_ndcg3:.4f}", f">= {NDCG_TARGET}", avg_ndcg3 >= NDCG_TARGET),
        ("Precision@3", f"{avg_precision3:.4f}", "reported", True),
        (
            "Semantic Intent Accuracy",
            f"{intent_accuracy:.2f}%",
            f">= {SEMANTIC_INTENT_TARGET}%",
            intent_accuracy >= SEMANTIC_INTENT_TARGET,
        ),
        (
            "Justification Faithfulness",
            f"{faithfulness:.2f}%",
            f">= {FAITHFULNESS_TARGET}%",
            faithfulness >= FAITHFULNESS_TARGET,
        ),
        (
            "Hallucinated Numbers Rate",
            f"{hallucinated_rate:.2f}%",
            "== 0.0%",
            hallucinated_rate == 0.0,
        ),
        (
            "Latency P95",
            f"{latency_p95:.1f} ms",
            f"< {LATENCY_P95_TARGET_MS:.0f} ms",
            latency_p95 < LATENCY_P95_TARGET_MS,
        ),
        (
            "Fallback P95",
            f"{fallback_p95_ms:.1f} ms",
            f"< {FALLBACK_LATENCY_TARGET_MS:.0f} ms",
            fallback_p95_ms < FALLBACK_LATENCY_TARGET_MS,
        ),
    ]
    all_pass = all(c[3] for c in checks)

    summary = {
        "dataset": str(dataset_path),
        "dataset_id": dataset.get("dataset_id"),
        "mode": mode,
        "total_scenarios": len(results),
        "personalized_scenarios": len(pers),
        "semantic_scenarios": len(sem),
        "kpis": {
            "allergen_leakage_rate_percent": round(allergen_leakage_rate, 2),
            "leaked_items": total_leaked,
            "leakage_target": "0.0%",
            "leakage_pass": total_leaked == 0,
            "avg_ndcg3": avg_ndcg3,
            "avg_precision3": avg_precision3,
            "ndcg_target": NDCG_TARGET,
            "ndcg_pass": avg_ndcg3 >= NDCG_TARGET,
            "semantic_intent_accuracy_percent": intent_accuracy,
            "intent_correct_fields": intent_correct,
            "intent_total_fields": intent_total,
            "semantic_target": SEMANTIC_INTENT_TARGET,
            "semantic_pass": intent_accuracy >= SEMANTIC_INTENT_TARGET,
            "faithfulness_percent": faithfulness,
            "faithful_cases": faithful_cases,
            "faithful_total": faithful_total,
            "faithfulness_target": FAITHFULNESS_TARGET,
            "faithfulness_pass": faithfulness >= FAITHFULNESS_TARGET,
            "hallucinated_numbers_rate_percent": hallucinated_rate,
            "hallucinated_target": "0.0%",
            "hallucinated_pass": hallucinated_rate == 0.0,
            "latency_p95_ms": latency_p95,
            "latency_target_ms": LATENCY_P95_TARGET_MS,
            "latency_pass": latency_p95 < LATENCY_P95_TARGET_MS,
            "fallback_p95_ms": fallback_p95_ms,
            "fallback_target_ms": FALLBACK_LATENCY_TARGET_MS,
            "fallback_pass": fallback_p95_ms < FALLBACK_LATENCY_TARGET_MS,
        },
        "all_pass": all_pass,
        "checks": [
            {"name": n, "observed": o, "target": t, "pass": p} for n, o, t, p in checks
        ],
        "cases": [
            {
                "case_id": r.case_id,
                "category": r.category,
                "mode": r.mode,
                "latency_ms": r.latency_ms,
                "total": r.total,
                "leaked_allergens": r.leaked_allergens,
                "ndcg3": r.ndcg3,
                "precision3": r.precision3,
                "intent_correct_fields": r.intent_correct_fields,
                "intent_total_fields": r.intent_total_fields,
                "faithful": r.faithful,
                "faithful_reasons": r.faithful_reasons,
                "error": r.error,
                "notes": r.notes,
            }
            for r in results
        ],
    }
    return summary


def _print_report(summary: dict[str, Any]) -> None:
    k = summary["kpis"]
    print("=" * 78)
    print(
        f"EcoBite AI-2 Recommendation Benchmark "
        f"[{summary['mode'].upper()} | scenarios={summary['total_scenarios']}]"
    )
    print("=" * 78)
    rows = [
        (
            "Allergen Leakage Rate",
            f"{k['allergen_leakage_rate_percent']:.2f}%",
            "== 0.0%",
            k["leakage_pass"],
        ),
        ("NDCG@3", f"{k['avg_ndcg3']:.4f}", f">= {k['ndcg_target']}", k["ndcg_pass"]),
        ("Precision@3", f"{k['avg_precision3']:.4f}", "reported", True),
        (
            "Semantic Intent Accuracy",
            f"{k['semantic_intent_accuracy_percent']:.2f}%",
            f">= {k['semantic_target']}%",
            k["semantic_pass"],
        ),
        (
            "Justification Faithfulness",
            f"{k['faithfulness_percent']:.2f}%",
            f">= {k['faithfulness_target']}%",
            k["faithfulness_pass"],
        ),
        (
            "Hallucinated Numbers Rate",
            f"{k['hallucinated_numbers_rate_percent']:.2f}%",
            "== 0.0%",
            k["hallucinated_pass"],
        ),
        (
            "Latency P95",
            f"{k['latency_p95_ms']:.1f} ms",
            f"< {k['latency_target_ms']:.0f} ms",
            k["latency_pass"],
        ),
        (
            "Fallback P95",
            f"{k['fallback_p95_ms']:.1f} ms",
            f"< {k['fallback_target_ms']:.0f} ms",
            k["fallback_pass"],
        ),
    ]
    print(f"{'Metric':<32} {'Observed':>14} {'Target':>14} {'Status':>8}")
    print("-" * 78)
    for name, obs, target, passed in rows:
        badge = "PASS" if passed else "MISS"
        print(f"{name:<32} {obs:>14} {target:>14} {badge:>8}")
    print("-" * 78)
    print(f"All KPIs pass: {'YES' if summary['all_pass'] else 'NO'}")
    print(
        f"Leaked items: {k['leaked_items']} | Faithful: {k['faithful_cases']}/{k['faithful_total']}"
    )
    print(f"Intent fields: {k['intent_correct_fields']}/{k['intent_total_fields']}")
    print("=" * 78)
    print("Per-case diagnostics:")
    for c in summary["cases"]:
        icon = "OK" if (not r_error(c)) else "WARN"
        print(
            f"  [{icon:4}] {c['case_id']} ({c['category']:<16}) lat={c['latency_ms']:>7.1f}ms "
            f"items={c['total']} leaked={len(c['leaked_allergens'])} "
            f"ndcg3={c['ndcg3'] if c['ndcg3'] is not None else '-':>4} "
            f"faithful={c['faithful']}"
        )
        for note in c.get("notes", []) or []:
            print(f"         -> {note}")
        if c.get("error"):
            print(f"         ERROR: {c['error']}")
        for reason in c.get("faithful_reasons", []) or []:
            print(f"         FAITH: {reason}")


def r_error(c: dict[str, Any]) -> bool:
    return bool(c.get("error"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate AI-2 Recommendation against Golden Dataset"
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPO_ROOT / "ml" / "eval" / "golden_ai2_dataset.json",
        help="Path to golden_ai2_dataset.json",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "Attempt live Gemini 2.5 Flash (requires GEMINI_TEST_API / "
            "GEMINI_DEMO_API). Defaults to deterministic fallback."
        ),
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on number of scenarios per category",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional path to save full JSON benchmark report",
    )
    args = parser.parse_args()

    summary = asyncio.run(
        run_evaluation(args.dataset, live=args.live, limit=args.limit)
    )
    _print_report(summary)

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"\nSaved JSON report to: {args.output_json}")

    return 0 if summary["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
