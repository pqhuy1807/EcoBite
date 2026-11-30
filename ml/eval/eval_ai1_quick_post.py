"""Offline evaluation harness for AI Feature 1 — Batch Quick-Post Multimodal Assistant.

Executes every Golden Case in `ml/eval/golden_ai1_dataset.json` through the real
`QuickPostService.parse_dish_nlp` pipeline (including SQLite menu catalog lookup,
prompt construction, Gemini 2.5 Flash Structured Output, and deterministic
post-validation) and reports all 6 Week-6 KPIs:

1. Schema Validity Rate       (target >= 98%)
2. Field Extraction Accuracy  (target >= 90%)
3. Menu Grounding Accuracy    (target >= 90%) & False UUID Rate (target 0%)
4. Allergen Recall            (target >= 95%)
5. 2-Tier Source Accuracy     (target >= 85%)
6. Latency P50 / P95          (target P95 < 3.0s) + token / estimated cost summary

Usage:
    # Live benchmark against Gemini 2.5 Flash (uses GEMINI_TEST_API from backend/.env):
    backend/venv_backend/bin/python ml/eval/eval_ai1_quick_post.py \
        --dataset ml/eval/golden_ai1_dataset.json

    # Offline dry-run (verifies dataset integrity & metric logic without spending API quota):
    backend/venv_backend/bin/python ml/eval/eval_ai1_quick_post.py \
        --dataset ml/eval/golden_ai1_dataset.json --dry-run
"""

# ruff: noqa: E402
from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
import time
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

# Ensure `backend/` is importable regardless of the caller's working directory.
REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

import app.models as _models  # noqa: F401
from app.core.config import Settings, settings
from app.db.base import Base
from app.models.menu_item import DietaryType, ItemCategory, MenuItem
from app.models.store import KycStatus, Store
from app.models.user import User, UserRole
from app.schemas.nlp import (
    AllergenRiskLevel,
    DetectionSource,
    EUAllergen,
    NLPAllergenWarning,
    QuickPostExtractionResponse,
    SurplusDishItem,
)
from app.services.quick_post_service import (
    GoogleGenAIQuickPostAdapter,
    QuickPostService,
)

# Gemini 2.5 Flash indicative pricing (USD per 1M tokens — standard tier)
GEMINI_FLASH_INPUT_USD_PER_1M = 0.15
GEMINI_FLASH_OUTPUT_USD_PER_1M = 0.60


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class MetricsRecordingAdapter:
    """Thin wrapper around GoogleGenAIQuickPostAdapter capturing token usage per call."""

    def __init__(self, inner: GoogleGenAIQuickPostAdapter) -> None:
        self._inner = inner
        self.last_usage = TokenUsage()

    async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        response = await self._inner.generate_content(
            model=model,
            contents=contents,
            config=config,
        )
        meta = getattr(response, "usage_metadata", None)
        if meta is not None:
            self.last_usage = TokenUsage(
                prompt_tokens=int(getattr(meta, "prompt_token_count", 0) or 0),
                output_tokens=int(getattr(meta, "candidates_token_count", 0) or 0),
                total_tokens=int(getattr(meta, "total_token_count", 0) or 0),
            )
        else:
            self.last_usage = TokenUsage()
        return response


class DryRunExpectedAdapter:
    """Synthetic client returning ground-truth payloads to verify the eval harness offline."""

    def __init__(self, case: dict[str, Any]) -> None:
        self._case = case
        self.last_usage = TokenUsage()

    async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        _ = (model, contents, config)
        expected = self._case["expected"]
        items: list[SurplusDishItem] = []
        for exp_item in expected["items"]:
            qty = exp_item["quantity"] if exp_item["quantity"] is not None else 2
            warnings = ["Chưa rõ số lượng chính xác"] if exp_item["quantity"] is None else []
            allergens = [
                NLPAllergenWarning(
                    allergen=EUAllergen(a["allergen"]),
                    risk_level=AllergenRiskLevel.HIGH,
                    source=DetectionSource(a["source"]),
                    reason="Dry-run ground truth",
                )
                for a in exp_item.get("expected_allergens", [])
            ]
            items.append(
                SurplusDishItem(
                    matched_menu_id=(
                        uuid.UUID(exp_item["matched_menu_id"])
                        if exp_item["matched_menu_id"]
                        else None
                    ),
                    dish_name=exp_item["dish_name"],
                    quantity=qty,
                    original_price=exp_item["original_price"],
                    override_discounted_price=exp_item["override_discounted_price"],
                    allergens=allergens,
                    missing_fields_warning=warnings,
                )
            )
        parsed = QuickPostExtractionResponse(
            pickup_start=expected["pickup_start"],
            pickup_end=expected["pickup_end"],
            items=items,
        )

        class _FakeResp:
            def __init__(self, obj: QuickPostExtractionResponse) -> None:
                self.parsed = obj
                self.text = None

        return _FakeResp(parsed)


@dataclass
class CaseScore:
    case_id: str
    category: str
    input_mode: str
    schema_valid: bool = False
    error: str | None = None
    latency_ms: float = 0.0
    field_hits: int = 0
    field_total: int = 0
    menu_hits: int = 0
    menu_total: int = 0
    false_uuids: int = 0
    returned_uuids: int = 0
    allergen_hits: int = 0
    allergen_total: int = 0
    source_hits: int = 0
    source_total: int = 0
    usage: TokenUsage = field(default_factory=TokenUsage)
    notes: list[str] = field(default_factory=list)


def _normalize_text(text: str) -> str:
    """Lowercase, strip Vietnamese diacritics, and collapse whitespace for fuzzy dish names."""
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return " ".join(stripped.split())


def _dish_names_match(actual: str, expected: str) -> bool:
    norm_actual = _normalize_text(actual)
    norm_expected = _normalize_text(expected)
    if norm_actual == norm_expected:
        return True
    if norm_actual in norm_expected or norm_expected in norm_actual:
        return True
    actual_tokens = set(norm_actual.split())
    expected_tokens = set(norm_expected.split())
    if not expected_tokens:
        return False
    overlap = len(actual_tokens & expected_tokens) / len(expected_tokens)
    return overlap >= 0.6


def _price_equal(actual: float | None, expected: float | None) -> bool:
    if actual is None and expected is None:
        return True
    if actual is None or expected is None:
        return False
    return math.isclose(actual, expected, rel_tol=1e-4, abs_tol=1.0)


def _match_extracted_item(
    exp_item: dict[str, Any],
    candidates: list[SurplusDishItem],
    used_indices: set[int],
) -> tuple[int, SurplusDishItem] | None:
    """Align an expected item to the best unused extracted item (by UUID first, then name)."""
    exp_uuid = exp_item.get("matched_menu_id")
    if exp_uuid is not None:
        for idx, cand in enumerate(candidates):
            if (
                idx not in used_indices
                and cand.matched_menu_id is not None
                and str(cand.matched_menu_id) == exp_uuid
            ):
                return idx, cand
    for idx, cand in enumerate(candidates):
        if idx not in used_indices and _dish_names_match(cand.dish_name, exp_item["dish_name"]):
            return idx, cand
    for idx, cand in enumerate(candidates):
        if idx not in used_indices:
            return idx, cand
    return None


def _score_case(
    case: dict[str, Any],
    result: QuickPostExtractionResponse,
    score: CaseScore,
) -> None:
    expected = case["expected"]
    valid_catalog_ids = {m["id"] for m in case["menu_catalog"]}

    # 1. Pickup window fields
    score.field_total += 2
    if result.pickup_start == expected["pickup_start"]:
        score.field_hits += 1
    else:
        score.notes.append(
            f"pickup_start mismatch: got {result.pickup_start}, expected {expected['pickup_start']}"
        )
    if result.pickup_end == expected["pickup_end"]:
        score.field_hits += 1
    else:
        score.notes.append(
            f"pickup_end mismatch: got {result.pickup_end}, expected {expected['pickup_end']}"
        )

    # 2. Check zero fabricated / cross-store UUID pass-through across ALL returned items
    for item in result.items:
        if item.matched_menu_id is not None:
            score.returned_uuids += 1
            if str(item.matched_menu_id) not in valid_catalog_ids:
                score.false_uuids += 1
                score.notes.append(f"FALSE UUID passed post-validation: {item.matched_menu_id}")

    # 3. Align expected items vs extracted items
    used_indices: set[int] = set()
    for exp_item in expected["items"]:
        matched = _match_extracted_item(exp_item, result.items, used_indices)
        exp_allergens = exp_item.get("expected_allergens", [])

        # Core fields: dish_name, quantity, original_price, override_discounted_price
        score.field_total += 4
        if exp_item.get("matched_menu_id") is not None:
            score.menu_total += 1
        score.allergen_total += len(exp_allergens)

        if matched is None:
            score.notes.append(f"Missing expected dish: {exp_item['dish_name']}")
            continue

        idx, actual = matched
        used_indices.add(idx)

        if _dish_names_match(actual.dish_name, exp_item["dish_name"]):
            score.field_hits += 1
        else:
            score.notes.append(
                f"dish_name mismatch: got '{actual.dish_name}', expected '{exp_item['dish_name']}'"
            )

        if exp_item["quantity"] is None:
            # Ambiguous quantity case: positive integer + warning expected
            if actual.quantity > 0 and len(actual.missing_fields_warning) > 0:
                score.field_hits += 1
            else:
                score.notes.append(
                    f"ambiguous_qty check failed for '{actual.dish_name}': "
                    f"qty={actual.quantity}, warnings={actual.missing_fields_warning}"
                )
        elif actual.quantity == exp_item["quantity"]:
            score.field_hits += 1
        else:
            score.notes.append(
                f"quantity mismatch for '{exp_item['dish_name']}': "
                f"got {actual.quantity}, expected {exp_item['quantity']}"
            )

        if _price_equal(actual.original_price, exp_item["original_price"]):
            score.field_hits += 1
        else:
            score.notes.append(
                f"original_price mismatch for '{exp_item['dish_name']}': "
                f"got {actual.original_price}, expected {exp_item['original_price']}"
            )

        if _price_equal(actual.override_discounted_price, exp_item["override_discounted_price"]):
            score.field_hits += 1
        else:
            score.notes.append(
                f"override_price mismatch for '{exp_item['dish_name']}': "
                f"got {actual.override_discounted_price}, "
                f"expected {exp_item['override_discounted_price']}"
            )

        # Menu grounding accuracy (top-1 match for in-catalog items)
        exp_mid = exp_item.get("matched_menu_id")
        actual_mid = str(actual.matched_menu_id) if actual.matched_menu_id else None
        if exp_mid is not None:
            if actual_mid == exp_mid:
                score.menu_hits += 1
            else:
                score.notes.append(
                    f"menu_id mismatch for '{exp_item['dish_name']}': "
                    f"got {actual_mid}, expected {exp_mid}"
                )
        elif actual_mid is not None:
            score.notes.append(
                f"out-of-menu dish '{exp_item['dish_name']}' incorrectly matched {actual_mid}"
            )

        # Allergen recall & 2-tier source accuracy
        actual_allergen_map = {str(a.allergen): str(a.source) for a in actual.allergens}
        for exp_alg in exp_allergens:
            alg_name = exp_alg["allergen"]
            exp_src = exp_alg["source"]
            if alg_name in actual_allergen_map:
                score.allergen_hits += 1
                score.source_total += 1
                if actual_allergen_map[alg_name] == exp_src:
                    score.source_hits += 1
                else:
                    score.notes.append(
                        f"allergen source mismatch ({alg_name}): "
                        f"got {actual_allergen_map[alg_name]}, expected {exp_src}"
                    )
            else:
                score.notes.append(f"MISSED allergen ({alg_name}) on '{exp_item['dish_name']}'")


async def _seed_case_db(
    db: AsyncSession,
    case: dict[str, Any],
) -> User:
    """Create an approved store partner and active menu catalog for one Golden Case."""
    partner = User(
        email=f"eval-{case['case_id'].lower()}@ecobite.vn",
        hashed_password="eval-only-not-for-auth",
        full_name="Eval Partner",
        role=UserRole.STORE_PARTNER,
    )
    db.add(partner)
    await db.flush()

    store = Store(
        owner_id=partner.id,
        name=f"Eval Store {case['case_id']}",
        address="123 Nguyen Hue, Q1, TP.HCM",
        location="POINT(106.7009 10.7769)",
        kyc_status=KycStatus.APPROVED,
    )
    db.add(store)
    await db.flush()

    for m in case["menu_catalog"]:
        menu_item = MenuItem(
            id=uuid.UUID(m["id"]),
            store_id=store.id,
            name=m["name"],
            description=m.get("description", ""),
            category=ItemCategory(m.get("category", "OTHER")),
            original_price=Decimal(str(m["original_price"])),
            image_url=f"https://cdn.ecobite.vn/eval/{m['id']}.jpg",
            standard_ingredients=m.get("standard_ingredients", []),
            base_allergens=m.get("base_allergens", []),
            dietary_type=DietaryType(m.get("dietary_type", "NON_VEGAN")),
            is_active=True,
        )
        db.add(menu_item)

    await db.commit()
    return partner


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(0, math.ceil((pct / 100.0) * len(ordered)) - 1)
    return ordered[rank]


async def run_evaluation(
    dataset_path: Path,
    *,
    dry_run: bool = False,
    limit: int | None = None,
    delay_seconds: float = 0.0,
    model_override: str | None = None,
) -> dict[str, Any]:
    cases: list[dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))
    if limit is not None:
        cases = cases[:limit]

    effective_model = model_override or settings.gemini_model
    original_model = settings.GEMINI_MODEL
    if model_override:
        settings.GEMINI_MODEL = model_override

    live_adapter: MetricsRecordingAdapter | None = None
    if not dry_run:
        try:
            api_key = settings.gemini_key
            timeout_seconds = settings.GEMINI_TIMEOUT_SECONDS
        except ValueError:
            backend_settings = Settings(_env_file=BACKEND_DIR / ".env")
            api_key = backend_settings.gemini_key
            timeout_seconds = backend_settings.GEMINI_TIMEOUT_SECONDS
        live_adapter = MetricsRecordingAdapter(
            GoogleGenAIQuickPostAdapter(
                api_key=api_key,
                timeout_seconds=timeout_seconds,
            )
        )

    dataset_dir = dataset_path.parent
    scores: list[CaseScore] = []

    for idx, case in enumerate(cases):
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            poolclass=StaticPool,
            connect_args={"check_same_thread": False},
        )
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            partner = await _seed_case_db(db, case)

            audio_bytes: bytes | None = None
            audio_mime_type: str | None = case.get("audio_mime_type")
            audio_filename: str | None = None
            if case.get("audio_path"):
                audio_file = dataset_dir / case["audio_path"]
                if not audio_file.exists():
                    raise FileNotFoundError(
                        f"Audio fixture not found for {case['case_id']}: {audio_file}"
                    )
                audio_bytes = audio_file.read_bytes()
                audio_filename = audio_file.name

            raw_text = case.get("raw_text")
            if audio_bytes is not None and raw_text:
                input_mode = "audio+text"
            elif audio_bytes is not None:
                input_mode = "audio"
            else:
                input_mode = "text"

            adapter: Any = DryRunExpectedAdapter(case) if dry_run else live_adapter
            service = QuickPostService(db, gemini_client=adapter)
            ref_time = datetime.fromisoformat(case["reference_server_time"])

            case_score = CaseScore(
                case_id=case["case_id"],
                category=case["category"],
                input_mode=input_mode,
            )

            started = time.perf_counter()
            try:
                result = await service.parse_dish_nlp(
                    owner_id=partner.id,
                    raw_text=raw_text,
                    audio_bytes=audio_bytes,
                    audio_mime_type=audio_mime_type,
                    audio_filename=audio_filename,
                    reference_time=ref_time,
                )
                case_score.latency_ms = round((time.perf_counter() - started) * 1000, 1)
                case_score.schema_valid = True
                case_score.usage = adapter.last_usage
                _score_case(case, result, case_score)
            except Exception as exc:  # noqa: BLE001 — eval harness isolates per-case failures
                case_score.latency_ms = round((time.perf_counter() - started) * 1000, 1)
                case_score.schema_valid = False
                case_score.error = f"{type(exc).__name__}: {exc}"
                case_score.notes.append(case_score.error)

            scores.append(case_score)

        await engine.dispose()

        if delay_seconds > 0 and idx < len(cases) - 1 and not dry_run:
            await asyncio.sleep(delay_seconds)

    total_cases = len(scores)
    valid_cases = sum(1 for s in scores if s.schema_valid)
    field_hits = sum(s.field_hits for s in scores)
    field_total = sum(s.field_total for s in scores)
    menu_hits = sum(s.menu_hits for s in scores)
    menu_total = sum(s.menu_total for s in scores)
    false_uuids = sum(s.false_uuids for s in scores)
    returned_uuids = sum(s.returned_uuids for s in scores)
    allergen_hits = sum(s.allergen_hits for s in scores)
    allergen_total = sum(s.allergen_total for s in scores)
    source_hits = sum(s.source_hits for s in scores)
    source_total = sum(s.source_total for s in scores)

    latencies = [s.latency_ms for s in scores if s.schema_valid]
    total_prompt_tokens = sum(s.usage.prompt_tokens for s in scores)
    total_output_tokens = sum(s.usage.output_tokens for s in scores)
    est_cost_usd = (total_prompt_tokens / 1_000_000) * GEMINI_FLASH_INPUT_USD_PER_1M + (
        total_output_tokens / 1_000_000
    ) * GEMINI_FLASH_OUTPUT_USD_PER_1M

    summary = {
        "mode": "dry-run" if dry_run else "live",
        "model": effective_model,
        "total_cases": total_cases,
        "schema_validity_rate": round(100.0 * valid_cases / total_cases, 2) if total_cases else 0.0,
        "field_extraction_accuracy": (
            round(100.0 * field_hits / field_total, 2) if field_total else 0.0
        ),
        "menu_grounding_accuracy": (
            round(100.0 * menu_hits / menu_total, 2) if menu_total else 0.0
        ),
        "false_uuid_rate": (
            round(100.0 * false_uuids / returned_uuids, 2) if returned_uuids else 0.0
        ),
        "allergen_recall": (
            round(100.0 * allergen_hits / allergen_total, 2) if allergen_total else 0.0
        ),
        "two_tier_source_accuracy": (
            round(100.0 * source_hits / source_total, 2) if source_total else 0.0
        ),
        "latency_p50_ms": round(_percentile(latencies, 50), 1),
        "latency_p95_ms": round(_percentile(latencies, 95), 1),
        "total_prompt_tokens": total_prompt_tokens,
        "total_output_tokens": total_output_tokens,
        "estimated_cost_usd": round(est_cost_usd, 6),
        "counts": {
            "valid_cases": f"{valid_cases}/{total_cases}",
            "fields": f"{field_hits}/{field_total}",
            "menu_grounding": f"{menu_hits}/{menu_total}",
            "false_uuids": f"{false_uuids}/{returned_uuids}",
            "allergen_recall": f"{allergen_hits}/{allergen_total}",
            "source_accuracy": f"{source_hits}/{source_total}",
        },
        "cases": [
            {
                "case_id": s.case_id,
                "category": s.category,
                "input_mode": s.input_mode,
                "schema_valid": s.schema_valid,
                "latency_ms": s.latency_ms,
                "fields": f"{s.field_hits}/{s.field_total}",
                "menu": f"{s.menu_hits}/{s.menu_total}",
                "allergens": f"{s.allergen_hits}/{s.allergen_total}",
                "sources": f"{s.source_hits}/{s.source_total}",
                "notes": s.notes,
            }
            for s in scores
        ],
    }
    if model_override:
        settings.GEMINI_MODEL = original_model
    return summary


def _print_report(summary: dict[str, Any]) -> None:
    print("=" * 78)
    print(
        f"EcoBite AI-1 Quick-Post Benchmark "
        f"[{summary['mode'].upper()} | model={summary['model']} | cases={summary['total_cases']}]"
    )
    print("=" * 78)
    rows = [
        (
            "Schema Validity Rate",
            f"{summary['schema_validity_rate']:.2f}%",
            ">= 98.0%",
            summary["schema_validity_rate"] >= 98.0,
        ),
        (
            "Field Extraction Accuracy",
            f"{summary['field_extraction_accuracy']:.2f}%",
            ">= 90.0%",
            summary["field_extraction_accuracy"] >= 90.0,
        ),
        (
            "Menu Grounding Accuracy",
            f"{summary['menu_grounding_accuracy']:.2f}%",
            ">= 90.0%",
            summary["menu_grounding_accuracy"] >= 90.0,
        ),
        (
            "False UUID Pass-Through",
            f"{summary['false_uuid_rate']:.2f}%",
            "== 0.0%",
            summary["false_uuid_rate"] == 0.0,
        ),
        (
            "Allergen Recall (EU FIC)",
            f"{summary['allergen_recall']:.2f}%",
            ">= 95.0%",
            summary["allergen_recall"] >= 95.0,
        ),
        (
            "2-Tier Source Accuracy",
            f"{summary['two_tier_source_accuracy']:.2f}%",
            ">= 85.0%",
            summary["two_tier_source_accuracy"] >= 85.0,
        ),
        ("Latency P50", f"{summary['latency_p50_ms']:.1f} ms", "info", True),
        (
            "Latency P95",
            f"{summary['latency_p95_ms']:.1f} ms",
            "< 3000 ms",
            summary["latency_p95_ms"] < 3000.0,
        ),
    ]
    print(f"{'Metric':<30} {'Observed':>12} {'Target':>12} {'Status':>10}")
    print("-" * 78)
    for name, obs, target, passed in rows:
        badge = "PASS" if passed else "MISS"
        print(f"{name:<30} {obs:>12} {target:>12} {badge:>10}")
    print("-" * 78)
    print(
        f"Tokens: prompt={summary['total_prompt_tokens']} | "
        f"output={summary['total_output_tokens']} | "
        f"est_cost=${summary['estimated_cost_usd']:.6f}"
    )
    print("=" * 78)
    print("Per-case diagnostics:")
    for c in summary["cases"]:
        status_icon = "OK" if c["schema_valid"] and not c["notes"] else "WARN"
        print(
            f"  [{status_icon:4}] {c['case_id']} ({c['category']:<17} | {c['input_mode']:<10}) "
            f"lat={c['latency_ms']:>7.1f}ms | fields={c['fields']} | "
            f"menu={c['menu']} | alg={c['allergens']} | src={c['sources']}"
        )
        for note in c["notes"]:
            print(f"         -> {note}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate AI-1 Quick-Post against Golden Dataset")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPO_ROOT / "ml" / "eval" / "golden_ai1_dataset.json",
        help="Path to golden_ai1_dataset.json",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Use synthetic ground-truth responses instead of calling live Gemini API",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on number of cases to run",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.3,
        help="Delay in seconds between live Gemini calls to respect free-tier rate limits",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Optional Gemini model override (e.g., gemini-3.1-flash-lite, gemini-3.8-flash)",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=None,
        help="Optional path to save full JSON benchmark report",
    )
    args = parser.parse_args()

    summary = asyncio.run(
        run_evaluation(
            args.dataset,
            dry_run=args.dry_run,
            limit=args.limit,
            delay_seconds=args.delay,
            model_override=args.model,
        )
    )
    _print_report(summary)

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nSaved JSON report to: {args.output_json}")


if __name__ == "__main__":
    main()
