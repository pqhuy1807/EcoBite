"""Phase 4 Benchmark (Spec 008 T013): 1-Stage Native Audio vs. 2-Stage Cascaded ASR + LLM.

Compares end-to-end Native Audio extraction (Gemini multimodal audio bytes) against a
2-stage Cascaded ASR (Whisper / PhoWhisper) -> Text-LLM extraction pipeline on the exact
same Vietnamese audio cases in ``ml/eval/golden_ai1_dataset.json``.

Guardrail #8 compliance:
    ASR libraries (``faster-whisper`` or ``transformers`` for ``vinai/PhoWhisper-*``) are
    imported lazily ONLY inside this ``ml/eval/`` research script — never in ``backend/``.

Usage:
    # Offline dry-run (verifies comparison harness without GPU or API quota):
    python ml/eval/eval_ai1_cascaded_asr.py --dry-run

    # Live comparison using PhoWhisper-small (HuggingFace transformers) + Gemini Flash:
    python ml/eval/eval_ai1_cascaded_asr.py \
        --asr-backend transformers \
        --asr-model vinai/PhoWhisper-small \
        --model gemini-3.1-flash-lite \
        --output-json ml/eval/results/ai1_native_vs_cascaded.json

    # Live comparison using faster-whisper (large-v3-turbo):
    python ml/eval/eval_ai1_cascaded_asr.py \
        --asr-backend faster-whisper \
        --asr-model large-v3-turbo \
        --output-json ml/eval/results/ai1_native_vs_whisper.json
"""

# ruff: noqa: E402
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
for _p in (str(BACKEND_DIR), str(EVAL_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from datetime import datetime

from eval_ai1_quick_post import (
    ERROR_TYPOLOGY_KEYS,
    GEMINI_FLASH_INPUT_USD_PER_1M,
    GEMINI_FLASH_OUTPUT_USD_PER_1M,
    CaseScore,
    DryRunExpectedAdapter,
    MetricsRecordingAdapter,
    _normalize_text,
    _percentile,
    _score_case,
    _seed_case_db,
)

from app.core.config import Settings, settings
from app.db.base import Base
from app.services.quick_post_service import (
    GoogleGenAIQuickPostAdapter,
    QuickPostService,
)


@dataclass
class ASRResult:
    transcript: str
    asr_latency_ms: float


class BaseASRTranscriber:
    """Minimal pluggable ASR interface for Stage 1 of the Cascaded pipeline."""

    def transcribe(self, audio_path: Path, case: dict[str, Any]) -> ASRResult:
        raise NotImplementedError


class DryRunASRTranscriber(BaseASRTranscriber):
    """Offline transcriber using reference transcript or raw_text for harness testing."""

    def transcribe(self, audio_path: Path, case: dict[str, Any]) -> ASRResult:
        _ = audio_path
        transcript = (
            case.get("reference_transcript")
            or case.get("raw_text")
            or " ".join(it["dish_name"] for it in case["expected"]["items"])
        )
        return ASRResult(transcript=transcript, asr_latency_ms=0.0)


class FasterWhisperTranscriber(BaseASRTranscriber):
    """Stage 1 ASR via ``faster-whisper`` (install in ``ml/`` venv only)."""

    def __init__(self, model_name: str = "large-v3-turbo", device: str = "cpu") -> None:
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed. Install it in your ml/ venv: "
                "`pip install faster-whisper`"
            ) from exc
        compute_type = "float16" if device == "cuda" else "int8"
        self._model = WhisperModel(model_name, device=device, compute_type=compute_type)

    def transcribe(self, audio_path: Path, case: dict[str, Any]) -> ASRResult:
        _ = case
        started = time.perf_counter()
        segments, _ = self._model.transcribe(str(audio_path), language="vi")
        text = " ".join(seg.text.strip() for seg in segments if seg.text.strip())
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return ASRResult(transcript=text, asr_latency_ms=latency_ms)


class TransformersASRTranscriber(BaseASRTranscriber):
    """Stage 1 ASR via HuggingFace ``transformers`` (e.g. ``vinai/PhoWhisper-small``)."""

    def __init__(self, model_name: str = "vinai/PhoWhisper-small", device: str = "cpu") -> None:
        try:
            from transformers import pipeline  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "transformers is not installed. Install it in your ml/ venv: "
                "`pip install transformers torchaudio`"
            ) from exc
        device_id = 0 if device == "cuda" else -1
        self._pipe = pipeline(
            "automatic-speech-recognition",
            model=model_name,
            device=device_id,
        )

    def transcribe(self, audio_path: Path, case: dict[str, Any]) -> ASRResult:
        _ = case
        started = time.perf_counter()
        output = self._pipe(str(audio_path))
        text = str(output.get("text", "")).strip() if isinstance(output, dict) else str(output)
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return ASRResult(transcript=text, asr_latency_ms=latency_ms)


def compute_wer(reference: str, hypothesis: str) -> float:
    """Compute normalized Word Error Rate (Levenshtein distance / len(ref_words))."""
    ref_words = _normalize_text(reference).split()
    hyp_words = _normalize_text(hypothesis).split()
    if not ref_words:
        return 0.0 if not hyp_words else 1.0

    prev = list(range(len(hyp_words) + 1))
    for i, r_word in enumerate(ref_words, start=1):
        curr = [i] + [0] * len(hyp_words)
        for j, h_word in enumerate(hyp_words, start=1):
            cost = 0 if r_word == h_word else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return round(prev[-1] / len(ref_words), 4)


def _summarize_pipeline(scores: list[CaseScore], extra_latencies: list[float]) -> dict[str, Any]:
    total = len(scores)
    valid = sum(1 for s in scores if s.schema_valid)
    f_hits = sum(s.field_hits for s in scores)
    f_tot = sum(s.field_total for s in scores)
    m_hits = sum(s.menu_hits for s in scores)
    m_tot = sum(s.menu_total for s in scores)
    a_hits = sum(s.allergen_hits for s in scores)
    a_tot = sum(s.allergen_total for s in scores)
    s_hits = sum(s.source_hits for s in scores)
    s_tot = sum(s.source_total for s in scores)
    ev_ok = sum(s.evidence_verified for s in scores)
    ev_tot = sum(s.evidence_explicit_total for s in scores)
    prompt_tok = sum(s.usage.prompt_tokens for s in scores)
    out_tok = sum(s.usage.output_tokens for s in scores)
    est_cost = (prompt_tok / 1_000_000) * GEMINI_FLASH_INPUT_USD_PER_1M + (
        out_tok / 1_000_000
    ) * GEMINI_FLASH_OUTPUT_USD_PER_1M
    total_lats = [
        round(s.latency_ms + extra, 1)
        for s, extra in zip(scores, extra_latencies, strict=True)
        if s.schema_valid
    ]
    return {
        "total_cases": total,
        "schema_validity_rate": round(100.0 * valid / total, 2) if total else 0.0,
        "field_extraction_accuracy": round(100.0 * f_hits / f_tot, 2) if f_tot else 0.0,
        "menu_grounding_accuracy": round(100.0 * m_hits / m_tot, 2) if m_tot else 0.0,
        "allergen_recall": round(100.0 * a_hits / a_tot, 2) if a_tot else 0.0,
        "two_tier_source_accuracy": round(100.0 * s_hits / s_tot, 2) if s_tot else 0.0,
        "evidence_faithfulness_rate": (round(100.0 * ev_ok / ev_tot, 2) if ev_tot else None),
        "verified_text_explicit_count": ev_ok,
        "latency_p50_ms": round(_percentile(total_lats, 50), 1),
        "latency_p95_ms": round(_percentile(total_lats, 95), 1),
        "total_prompt_tokens": prompt_tok,
        "total_output_tokens": out_tok,
        "estimated_cost_usd": round(est_cost, 6),
        "error_typology": {
            k: sum(s.error_tags.get(k, 0) for s in scores) for k in ERROR_TYPOLOGY_KEYS
        },
    }


async def run_comparison(
    dataset_path: Path,
    *,
    asr_backend: str = "dry-run",
    asr_model: str = "vinai/PhoWhisper-small",
    asr_device: str = "cpu",
    dry_run: bool = False,
    delay_seconds: float = 0.5,
    model_override: str | None = None,
    thinking_budget: int | None = 0,
) -> dict[str, Any]:
    all_cases: list[dict[str, Any]] = json.loads(dataset_path.read_text(encoding="utf-8"))
    audio_cases = [c for c in all_cases if c.get("audio_path")]
    if not audio_cases:
        raise ValueError(f"No audio cases found in {dataset_path}")

    effective_model = model_override or settings.gemini_model
    original_model = settings.GEMINI_MODEL
    if model_override:
        settings.GEMINI_MODEL = model_override

    transcriber: BaseASRTranscriber
    if dry_run or asr_backend == "dry-run":
        transcriber = DryRunASRTranscriber()
    elif asr_backend == "faster-whisper":
        transcriber = FasterWhisperTranscriber(model_name=asr_model, device=asr_device)
    elif asr_backend == "transformers":
        transcriber = TransformersASRTranscriber(model_name=asr_model, device=asr_device)
    else:
        raise ValueError(f"Unsupported asr_backend: {asr_backend!r}")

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
                thinking_budget=None if thinking_budget == -1 else thinking_budget,
                compact_schema=True,
            )
        )

    dataset_dir = dataset_path.parent
    native_scores: list[CaseScore] = []
    cascaded_scores: list[CaseScore] = []
    asr_latencies: list[float] = []
    wer_values: list[float] = []
    per_case_details: list[dict[str, Any]] = []

    for idx, case in enumerate(audio_cases):
        audio_file = dataset_dir / case["audio_path"]
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio fixture not found: {audio_file}")
        audio_bytes = audio_file.read_bytes()
        ref_time = datetime.fromisoformat(case["reference_server_time"])

        # --- Pipeline A: 1-Stage Native Audio ---
        native_score = await _run_single_case(
            case=case,
            adapter=DryRunExpectedAdapter(case) if dry_run else live_adapter,
            raw_text=case.get("raw_text"),
            audio_bytes=audio_bytes,
            audio_mime_type=case.get("audio_mime_type"),
            audio_filename=audio_file.name,
            ref_time=ref_time,
            input_mode="audio+text" if case.get("raw_text") else "audio",
        )
        native_scores.append(native_score)

        # --- Pipeline B: 2-Stage Cascaded ASR + Text-LLM ---
        asr_res = transcriber.transcribe(audio_file, case)
        asr_latencies.append(asr_res.asr_latency_ms)

        wer: float | None = None
        if case.get("reference_transcript"):
            wer = compute_wer(case["reference_transcript"], asr_res.transcript)
            wer_values.append(wer)

        combined_text = asr_res.transcript
        if case.get("raw_text"):
            combined_text = f"{asr_res.transcript}\n{case['raw_text']}".strip()

        cascaded_score = await _run_single_case(
            case=case,
            adapter=DryRunExpectedAdapter(case) if dry_run else live_adapter,
            raw_text=combined_text,
            audio_bytes=None,
            audio_mime_type=None,
            audio_filename=None,
            ref_time=ref_time,
            input_mode="cascaded_asr",
        )
        cascaded_scores.append(cascaded_score)

        per_case_details.append(
            {
                "case_id": case["case_id"],
                "audio_path": case["audio_path"],
                "asr_transcript": asr_res.transcript,
                "wer": wer,
                "asr_latency_ms": asr_res.asr_latency_ms,
                "native": {
                    "latency_ms": native_score.latency_ms,
                    "fields": f"{native_score.field_hits}/{native_score.field_total}",
                    "menu": f"{native_score.menu_hits}/{native_score.menu_total}",
                    "allergens": f"{native_score.allergen_hits}/{native_score.allergen_total}",
                    "sources": f"{native_score.source_hits}/{native_score.source_total}",
                    "notes": native_score.notes,
                },
                "cascaded": {
                    "llm_latency_ms": cascaded_score.latency_ms,
                    "total_latency_ms": round(
                        asr_res.asr_latency_ms + cascaded_score.latency_ms, 1
                    ),
                    "fields": f"{cascaded_score.field_hits}/{cascaded_score.field_total}",
                    "menu": f"{cascaded_score.menu_hits}/{cascaded_score.menu_total}",
                    "allergens": f"{cascaded_score.allergen_hits}/{cascaded_score.allergen_total}",
                    "sources": f"{cascaded_score.source_hits}/{cascaded_score.source_total}",
                    "notes": cascaded_score.notes,
                },
            }
        )

        if delay_seconds > 0 and idx < len(audio_cases) - 1 and not dry_run:
            await asyncio.sleep(delay_seconds)

    if model_override:
        settings.GEMINI_MODEL = original_model

    avg_wer = round(sum(wer_values) / len(wer_values), 4) if wer_values else None
    return {
        "mode": "dry-run" if dry_run else "live",
        "llm_model": effective_model,
        "asr_backend": "dry-run" if dry_run else asr_backend,
        "asr_model": asr_model,
        "audio_cases_count": len(audio_cases),
        "avg_wer": avg_wer,
        "avg_asr_latency_ms": round(sum(asr_latencies) / len(asr_latencies), 1),
        "native_audio": _summarize_pipeline(native_scores, [0.0] * len(native_scores)),
        "cascaded_asr_llm": _summarize_pipeline(cascaded_scores, asr_latencies),
        "cases": per_case_details,
    }


async def _run_single_case(
    *,
    case: dict[str, Any],
    adapter: Any,
    raw_text: str | None,
    audio_bytes: bytes | None,
    audio_mime_type: str | None,
    audio_filename: str | None,
    ref_time: datetime,
    input_mode: str,
) -> CaseScore:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    score = CaseScore(
        case_id=case["case_id"],
        category=case["category"],
        input_mode=input_mode,
        slice_name=case.get("slice", "audio_multimodal"),
    )
    async with factory() as db:
        partner = await _seed_case_db(db, case)
        service = QuickPostService(db, gemini_client=adapter)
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
            score.latency_ms = round((time.perf_counter() - started) * 1000, 1)
            score.schema_valid = True
            score.usage = adapter.last_usage
            _score_case(case, result, score)
        except Exception as exc:  # noqa: BLE001
            score.latency_ms = round((time.perf_counter() - started) * 1000, 1)
            score.schema_valid = False
            score.error = f"{type(exc).__name__}: {exc}"
            score.notes.append(score.error)

    await engine.dispose()
    return score


def _print_comparison(report: dict[str, Any]) -> None:
    nat = report["native_audio"]
    cas = report["cascaded_asr_llm"]
    print("=" * 78)
    print(
        f"AI-1 Audio Study: 1-Stage Native vs. 2-Stage Cascaded ASR+LLM "
        f"[{report['mode'].upper()} | N={report['audio_cases_count']}]"
    )
    print(
        f"LLM={report['llm_model']} | ASR={report['asr_backend']} ({report['asr_model']}) | "
        f"Avg ASR={report['avg_asr_latency_ms']:.1f}ms | Avg WER={report['avg_wer']}"
    )
    print("=" * 78)
    print(f"{'Metric':<30} {'1-Stage Native':>18} {'2-Stage Cascaded':>18}")
    print("-" * 78)

    def _fmt(val: Any, suffix: str = "") -> str:
        return "N/A" if val is None else f"{val}{suffix}"

    rows = [
        (
            "Schema Validity",
            _fmt(nat["schema_validity_rate"], "%"),
            _fmt(cas["schema_validity_rate"], "%"),
        ),
        (
            "Field Extraction Accuracy",
            _fmt(nat["field_extraction_accuracy"], "%"),
            _fmt(cas["field_extraction_accuracy"], "%"),
        ),
        (
            "Menu Grounding Accuracy",
            _fmt(nat["menu_grounding_accuracy"], "%"),
            _fmt(cas["menu_grounding_accuracy"], "%"),
        ),
        (
            "Allergen Recall (EU FIC)",
            _fmt(nat["allergen_recall"], "%"),
            _fmt(cas["allergen_recall"], "%"),
        ),
        (
            "2-Tier Source Accuracy",
            _fmt(nat["two_tier_source_accuracy"], "%"),
            _fmt(cas["two_tier_source_accuracy"], "%"),
        ),
        (
            "Evidence Faithfulness (Text)",
            _fmt(nat["evidence_faithfulness_rate"], "%"),
            _fmt(cas["evidence_faithfulness_rate"], "%"),
        ),
        (
            "End-to-End Latency P50",
            _fmt(nat["latency_p50_ms"], " ms"),
            _fmt(cas["latency_p50_ms"], " ms"),
        ),
        (
            "End-to-End Latency P95",
            _fmt(nat["latency_p95_ms"], " ms"),
            _fmt(cas["latency_p95_ms"], " ms"),
        ),
        (
            "Estimated LLM Cost (USD)",
            f"${nat['estimated_cost_usd']:.6f}",
            f"${cas['estimated_cost_usd']:.6f}",
        ),
    ]
    for label, v_nat, v_cas in rows:
        print(f"{label:<30} {v_nat:>18} {v_cas:>18}")
    print("=" * 78)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare 1-Stage Native Audio vs. 2-Stage Cascaded ASR+LLM on AI-1 audio cases"
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPO_ROOT / "ml" / "eval" / "golden_ai1_dataset.json",
    )
    parser.add_argument(
        "--asr-backend",
        choices=("dry-run", "faster-whisper", "transformers"),
        default="dry-run",
    )
    parser.add_argument(
        "--asr-model",
        type=str,
        default="vinai/PhoWhisper-small",
        help="ASR model name (e.g. vinai/PhoWhisper-small or large-v3-turbo)",
    )
    parser.add_argument("--asr-device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--delay", type=float, default=0.5)
    parser.add_argument("--model", type=str, default=None)
    parser.add_argument("--thinking-budget", type=int, default=0)
    parser.add_argument("--output-json", type=Path, default=None)
    args = parser.parse_args()

    report = asyncio.run(
        run_comparison(
            args.dataset,
            asr_backend=args.asr_backend,
            asr_model=args.asr_model,
            asr_device=args.asr_device,
            dry_run=args.dry_run,
            delay_seconds=args.delay,
            model_override=args.model,
            thinking_budget=args.thinking_budget,
        )
    )
    _print_comparison(report)

    if args.output_json is not None:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Saved comparison JSON to: {args.output_json}")


if __name__ == "__main__":
    main()
