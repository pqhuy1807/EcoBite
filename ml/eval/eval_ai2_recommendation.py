# ruff: noqa: E402
"""Offline evaluation harness for AI Feature 2 — Smart Food Recommendation Engine.

Executes every scenario in ``ml/eval/golden_ai2_dataset.json`` through the **real**
``RecommendationRepository`` (Layer 1 SQL Allergen Hard Filter) and
``RecommendationService`` (Layer 2 deterministic scoring + Layer 3 Gemini or
deterministic fallback justifications + real ``search_semantic``) on an ephemeral
SQLite in-memory database, and reports all 5 AI-2 KPIs:

1. **Allergen Leakage Rate**            (target == 0.0%)
2. **Ranking Quality**  NDCG@3 >= 0.85  &  Precision@3  (personalized)
3. **Semantic Intent Accuracy**         (target >= 90%)
4. **Justification Faithfulness**       (target >= 95%, 0% hallucinated numbers)
5. **Latency**  P95 < 2.5s  &  Fallback < 300ms

Usage:
    # Offline / deterministic fallback mode (default, CI-safe, zero network):
    python ml/eval/eval_ai2_recommendation.py

    # Live mode (uses real Gemini 2.5 Flash if a Gemini key is configured;
    # gracefully degrades to deterministic fallback otherwise):
    python ml/eval/eval_ai2_recommendation.py --live

    # Save a JSON benchmark report:
    python ml/eval/eval_ai2_recommendation.py \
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
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from datetime import time as _time
from decimal import Decimal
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

from app.core.allergens import normalize_allergens
from app.core.config import settings
from app.core.time import VIETNAM_TZ
from app.db.base import Base
from app.models.dish import Dish, DishStatus
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.store import KycStatus, Store
from app.models.user import DietaryPreference, User, UserPreference, UserRole
from app.services.recommendation_service import (
    GoogleGenAIRecommendationAdapter,
    RecommendationService,
)
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

# --------------------------------------------------------------------------- #
# Constants
# --------------------------------------------------------------------------- #

DEFAULT_REFERENCE_TIME = datetime(2026, 12, 4, 12, 30, 0, tzinfo=VIETNAM_TZ)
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


def _parse_reference_time(dataset: dict[str, Any]) -> datetime:
    raw = dataset.get("reference_server_time")
    if isinstance(raw, str) and raw.strip():
        parsed = datetime.fromisoformat(raw.strip())
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=VIETNAM_TZ)
        return parsed.astimezone(VIETNAM_TZ)
    return DEFAULT_REFERENCE_TIME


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
    text = text.lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.split())


# --------------------------------------------------------------------------- #
# Justification faithfulness verifier (Layer 3 guard)
# --------------------------------------------------------------------------- #

_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*(?:\s*[kK]\b)?")


def _parse_claimed_number(raw: str) -> list[float]:
    """Parse a numeric token from Vietnamese prose (e.g. '0.5', '0,5', '25.000', '25k')."""
    cleaned = raw.strip()
    multiplier = 1.0
    if cleaned.lower().endswith("k"):
        multiplier = 1000.0
        cleaned = cleaned[:-1].strip()

    candidates: list[float] = []
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", cleaned):
        candidates.append(float(cleaned.replace(".", "").replace(",", "")) * multiplier)
        if cleaned.count(".") + cleaned.count(",") == 1:
            candidates.append(float(cleaned.replace(",", ".")) * multiplier)
    else:
        candidates.append(float(cleaned.replace(",", ".")) * multiplier)
    return candidates


def verify_justification_faithful(
    *,
    justification: str,
    dish: Dish,
    store: Store | None,
    distance_meters: float,
    current_price: Decimal | None,
    original_price: Decimal,
) -> tuple[bool, list[str], list[str]]:
    """Return ``(faithful, reasons, hallucinated_numbers)``.

    Separates ungrounded/hallucinated numbers from word-count and medical-claim
    policy checks so the benchmark reports accurate, independent KPIs.
    """
    _ = store  # retained in signature for future store-name faithfulness checks
    reasons: list[str] = []
    hallucinated_numbers: list[str] = []

    words = justification.split()
    if not (20 <= len(words) <= 30):
        reasons.append(f"word count {len(words)} outside 20-30")

    low = justification.lower()
    for pat in MEDICAL_CLAIM_PATTERNS:
        if re.search(pat, low):
            reasons.append(f"medical claim pattern '{pat}'")

    claimed = [m.group(0) for m in _NUMBER_RE.finditer(justification)]
    db_facts: list[float] = []
    if current_price is not None:
        db_facts.append(float(current_price))
    db_facts.append(float(original_price))
    if original_price > 0 and current_price is not None:
        disc = float((original_price - current_price) / original_price * 100)
        db_facts.append(disc)
        db_facts.append(float(round(disc)))
        db_facts.append(float(original_price - current_price))
    dist_km = distance_meters / 1000.0
    db_facts.extend(
        [
            dist_km,
            round(dist_km, 1),
            round(dist_km, 2),
            distance_meters,
            float(round(distance_meters)),
            float(dish.remaining_quantity),
            float(dish.total_quantity),
        ]
    )

    for num in claimed:
        try:
            parsed_candidates = _parse_claimed_number(num)
        except ValueError:
            hallucinated_numbers.append(num)
            reasons.append(f"ungrounded number '{num}'")
            continue

        matched = any(
            any(abs(val - fact) <= (0.05 if fact < 100.0 else 1e-6) for fact in db_facts)
            for val in parsed_candidates
        )
        if not matched:
            hallucinated_numbers.append(num)
            reasons.append(f"ungrounded number '{num}'")

    return (len(reasons) == 0), reasons, hallucinated_numbers


# --------------------------------------------------------------------------- #
# Seeding
# --------------------------------------------------------------------------- #


@dataclass
class SeedContext:
    engine: Any
    session: AsyncSession
    menu_items: dict[str, MenuItem] = field(default_factory=dict)
    menu_items_by_uuid: dict[uuid.UUID, MenuItem] = field(default_factory=dict)
    dishes: dict[str, Dish] = field(default_factory=dict)
    dishes_by_uuid: dict[uuid.UUID, Dish] = field(default_factory=dict)
    stores: dict[str, Store] = field(default_factory=dict)
    stores_by_uuid: dict[uuid.UUID, Store] = field(default_factory=dict)
    uuid_by_string: dict[str, uuid.UUID] = field(default_factory=dict)
    string_by_uuid: dict[uuid.UUID, str] = field(default_factory=dict)


def _register(ctx: SeedContext, string_id: str) -> uuid.UUID:
    uid = _uid(string_id)
    ctx.uuid_by_string[string_id] = uid
    ctx.string_by_uuid[uid] = string_id
    return uid


async def _seed_scenario(
    db: AsyncSession, scenario: dict[str, Any], ctx: SeedContext
) -> uuid.UUID:
    """Seed one scenario's catalog + a consumer user with preferences."""
    consumer = User(
        email=f"eval-{scenario['case_id'].lower()}@ecobite.vn",
        hashed_password="eval-only-not-for-auth",
        full_name="Eval Consumer",
        role=UserRole.CONSUMER,
    )
    db.add(consumer)
    await db.flush()

    for s in scenario["stores"]:
        uid = _register(ctx, s["id"])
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
        ctx.stores_by_uuid[uid] = store
    await db.flush()

    for m in scenario["menu_items"]:
        uid = _register(ctx, m["id"])
        store_uid = _uid(m["store_id"])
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
        ctx.menu_items_by_uuid[uid] = mi
    await db.flush()

    for d in scenario["dishes"]:
        uid = _register(ctx, d["id"])
        store_uid = _uid(d["store_id"])
        menu_item_uid = _uid(d["menu_item_id"]) if d.get("menu_item_id") else None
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
        ctx.dishes_by_uuid[uid] = dish
    await db.flush()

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
        max_budget=(
            Decimal(str(profile["max_budget"]))
            if profile.get("max_budget") is not None
            else None
        ),
    )
    db.add(pref)
    await db.commit()
    return consumer.id


def _check_dish_allergen_leakage(
    *,
    dish: Dish,
    dish_label: str,
    ctx: SeedContext,
    forbidden: set[str],
) -> list[str]:
    """Check BOTH ``dish.allergens`` and ``menu_items.base_allergens`` for leakage."""
    leaked: list[str] = []
    if not forbidden:
        return leaked

    for entry in dish.allergens or []:
        name = str(entry.get("allergen", ""))
        for canon in normalize_allergens([name], strict=False):
            if canon in forbidden:
                leaked.append(f"{dish_label}:{name} (dish.allergens)")

    mi = ctx.menu_items_by_uuid.get(dish.menu_item_id) if dish.menu_item_id else None
    for base_allergen in mi.base_allergens if mi else []:
        for canon in normalize_allergens([base_allergen], strict=False):
            if canon in forbidden:
                leaked.append(f"{dish_label}:{base_allergen} (menu_items.base_allergens)")

    return leaked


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
    hallucinated_numbers: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    error: str | None = None


async def _evaluate_personalized(
    db: AsyncSession,
    scenario: dict[str, Any],
    ctx: SeedContext,
    gemini_client: Any | None,
    reference_time: datetime,
) -> CaseResult:
    case_id = scenario["case_id"]
    lat = scenario["user_location"]["lat"]
    lng = scenario["user_location"]["lng"]
    radius_km = scenario.get("radius_km", 3.0)
    user_id = await _seed_scenario(db, scenario, ctx)
    case_mode = "live" if gemini_client is not None else "fallback"

    service = RecommendationService(db, gemini_client=gemini_client)
    started = time.perf_counter()
    try:
        result = await service.get_personalized(
            user_id=str(user_id),
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            top_k=DEFAULT_TOP_K,
            current_time_vn=reference_time,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
    except Exception as exc:  # noqa: BLE001 — isolate per-case
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return CaseResult(
            case_id=case_id,
            category="personalized",
            mode=case_mode,
            latency_ms=latency_ms,
            items=[],
            total=0,
            error=f"{type(exc).__name__}: {exc}",
        )

    items = result.get("items", [])
    ranked_ids: list[str] = []
    for it in items:
        try:
            ranked_ids.append(ctx.string_by_uuid[uuid.UUID(it["id"])])
        except (KeyError, ValueError):
            ranked_ids.append(it["id"])
    relevance = scenario.get("expected_relevance", {})
    ndcg = _ndcg(ranked_ids, relevance, NDCG_K)
    precision = _precision_at_k(ranked_ids, relevance, NDCG_K)

    forbidden = set(
        normalize_allergens(
            [
                *scenario.get("forbidden_allergens", []),
                *scenario.get("user_profile", {}).get("excluded_allergens", []),
            ],
            strict=False,
        )
    )
    leaked: list[str] = []
    faithful_all = True
    faithful_reasons: list[str] = []
    hallucinated_numbers: list[str] = []

    for it in items:
        dish_uuid = uuid.UUID(it["id"])
        did = ctx.string_by_uuid.get(dish_uuid, it["id"])
        dish = ctx.dishes_by_uuid.get(dish_uuid)
        if dish is None:
            continue
        store = ctx.stores_by_uuid.get(dish.store_id)
        dist_m = float(it.get("distance_meters", 0.0))
        cur_price = it.get("current_price")
        orig_price = dish.original_price

        leaked.extend(
            _check_dish_allergen_leakage(
                dish=dish, dish_label=did, ctx=ctx, forbidden=forbidden
            )
        )

        ok, reasons, bad_nums = verify_justification_faithful(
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
        if bad_nums:
            hallucinated_numbers.extend([f"{did}: {n}" for n in bad_nums])

    return CaseResult(
        case_id=case_id,
        category="personalized",
        mode=case_mode,
        latency_ms=latency_ms,
        items=items,
        total=len(items),
        leaked_allergens=leaked,
        ndcg3=ndcg,
        precision3=precision,
        faithful=faithful_all,
        faithful_reasons=faithful_reasons,
        hallucinated_numbers=hallucinated_numbers,
    )


def _keyword_tokens(values: list[str]) -> set[str]:
    tokens: set[str] = set()
    for val in values:
        tokens.update(re.findall(r"[a-z0-9]+", _fold(val)))
    return tokens


async def _evaluate_semantic(
    db: AsyncSession,
    scenario: dict[str, Any],
    ctx: SeedContext,
    gemini_client: Any | None,
    reference_time: datetime,
) -> CaseResult:
    case_id = scenario["case_id"]
    lat = scenario["user_location"]["lat"]
    lng = scenario["user_location"]["lng"]
    radius_km = scenario.get("radius_km", 3.0)
    query = scenario["query"]
    user_id = await _seed_scenario(db, scenario, ctx)

    service = RecommendationService(db, gemini_client=gemini_client)
    started = time.perf_counter()
    try:
        result = await service.search_semantic(
            user_id=str(user_id),
            query=query,
            lat=lat,
            lng=lng,
            radius_km=radius_km,
            current_time_vn=reference_time,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
    except Exception as exc:  # noqa: BLE001 — isolate per-case
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return CaseResult(
            case_id=case_id,
            category="semantic_search",
            mode="fallback" if gemini_client is None else "live",
            latency_ms=latency_ms,
            items=[],
            total=0,
            error=f"{type(exc).__name__}: {exc}",
        )

    filters = result["extracted_filters"]
    items = result.get("items", [])
    case_mode = "fallback" if result.get("is_fallback", True) else "live"

    # Allergen leakage check across BOTH dish.allergens and menu_items.base_allergens.
    forbidden = set(
        normalize_allergens(
            [
                *scenario.get("forbidden_allergens", []),
                *scenario.get("user_profile", {}).get("excluded_allergens", []),
                *filters.excluded_allergens,
            ],
            strict=False,
        )
    )
    leaked: list[str] = []
    for it in items:
        dish_uuid = uuid.UUID(it["id"])
        did = ctx.string_by_uuid.get(dish_uuid, it["id"])
        dish = ctx.dishes_by_uuid.get(dish_uuid)
        if dish is None:
            continue
        leaked.extend(
            _check_dish_allergen_leakage(
                dish=dish, dish_label=did, ctx=ctx, forbidden=forbidden
            )
        )

    # Intent accuracy: compare real SemanticSearchFilter fields against expected_intent.
    expected = scenario.get("expected_intent", {})
    correct = 0
    total = 0

    def _fields_equal(a: Any, b: Any) -> bool:
        if isinstance(a, list) and isinstance(b, list):
            return {_fold(str(x)) for x in a} == {_fold(str(x)) for x in b}
        if isinstance(a, Decimal) and isinstance(b, int | float | Decimal):
            return Decimal(str(a)) == Decimal(str(b))
        return a == b

    got_categories = [c.value for c in filters.categories]
    got_dietary = filters.dietary.value if filters.dietary is not None else None

    total += 1
    correct += int(_fields_equal(filters.max_price, expected.get("max_price")))
    total += 1
    correct += int(_fields_equal(got_categories, expected.get("categories", [])))
    total += 1
    correct += int(_fields_equal(got_dietary, expected.get("dietary")))
    total += 1
    correct += int(
        _fields_equal(
            filters.excluded_allergens,
            expected.get("excluded_allergens", []),
        )
    )

    exp_kw = _keyword_tokens(expected.get("keywords", []))
    got_kw = _keyword_tokens(filters.keywords)
    kw_ok = bool(exp_kw & got_kw) if exp_kw else (not got_kw)
    total += 1
    correct += int(kw_ok)

    return CaseResult(
        case_id=case_id,
        category="semantic_search",
        mode=case_mode,
        latency_ms=latency_ms,
        items=items,
        total=len(items),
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
    service = RecommendationService(db, gemini_client=None)
    latencies: list[float] = []
    dishes = list(ctx.dishes.values())
    if not dishes:
        return 0.0
    for idx in range(n):
        dish = dishes[idx % len(dishes)]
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
    reference_time = _parse_reference_time(dataset)
    personalized = list(dataset["personalized_scenarios"])
    semantic = list(dataset["semantic_search_scenarios"])
    if limit is not None:
        personalized = personalized[:limit]
        semantic = semantic[:limit]

    gemini_client: Any | None = None
    mode = "offline-fallback"
    if live:
        try:
            api_key = settings.gemini_key
            gemini_client = GoogleGenAIRecommendationAdapter(api_key)
            mode = "live-gemini"
        except ValueError:
            gemini_client = None
            mode = "offline-fallback (no Gemini key)"

    async def _fresh_db() -> tuple[Any, async_sessionmaker[AsyncSession]]:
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
                return await _evaluate_personalized(
                    db, scenario, ctx, gemini_client, reference_time
                )
        finally:
            await engine.dispose()

    async def _run_semantic(scenario: dict[str, Any]) -> CaseResult:
        engine, factory = await _fresh_db()
        try:
            async with factory() as db:
                ctx = SeedContext(engine=engine, session=db)
                return await _evaluate_semantic(
                    db, scenario, ctx, gemini_client, reference_time
                )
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
    total_returned = sum(r.total for r in results)
    allergen_leakage_rate = (
        (total_leaked / total_returned * 100.0) if total_returned > 0 else 0.0
    )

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
    hallucinated_cases = sum(1 for r in pers if r.hallucinated_numbers)
    hallucinated_rate = round(100.0 * hallucinated_cases / max(faithful_total, 1), 2)

    latencies = [r.latency_ms for r in results if r.latency_ms is not None]
    latency_p95 = round(_percentile(latencies, 95), 1) if latencies else 0.0

    # Fallback latency calibration on a fresh in-memory DB.
    engine2, factory2 = await _fresh_db()
    fallback_p95_ms = 0.0
    try:
        async with factory2() as db2:
            ctx2 = SeedContext(engine=engine2, session=db2)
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
    finally:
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
        "reference_server_time": reference_time.isoformat(),
        "mode": mode,
        "total_scenarios": len(results),
        "personalized_scenarios": len(pers),
        "semantic_scenarios": len(sem),
        "kpis": {
            "allergen_leakage_rate_percent": round(allergen_leakage_rate, 2),
            "leaked_items": total_leaked,
            "total_returned_items": total_returned,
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
            "hallucinated_cases": hallucinated_cases,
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
                "hallucinated_numbers": r.hallucinated_numbers,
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
        f"Leaked items: {k['leaked_items']}/{k['total_returned_items']} "
        f"| Faithful: {k['faithful_cases']}/{k['faithful_total']}"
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
            "Attempt live Gemini 2.5 Flash (requires GEMINI_API_KEY / "
            "GEMINI_TEST_API / GEMINI_DEMO_API). Defaults to deterministic fallback."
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
