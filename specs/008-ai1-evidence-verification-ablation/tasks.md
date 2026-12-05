# Tasks: AI-1 Evidence-Grounded Allergen Verification, Latency Optimization & Controlled Ablation Suite

> **⚠️ PERSONAL RESEARCH ENHANCEMENT (Phùng Quốc Huy — Non-Blocking PA5 Extension)**
> **Branch**: `feat/ai1-research-evidence-ablation`
> **Input**: [`spec.md`](./spec.md), [`plan.md`](./plan.md), [`contracts/api-contracts.md`](./contracts/api-contracts.md)
> **Rule**: TDD First (Red → Green → Refactor). Every backend task must keep `ruff`, `mypy`, and all existing `pytest` suites 100% green.

---

## Phase 1: Backward-Compatible Schema & Deterministic Evidence Verifier (TDD)

- [X] **T001** [US1] Write unit tests in `backend/tests/unit/test_nlp_schemas.py` verifying `EvidenceVerificationStatus` enum values and backward compatibility of `NLPAllergenWarning` when `evidence_span` and `verification_status` are omitted (`None` defaults)
- [X] **T002** [US1] Update `backend/app/schemas/nlp.py` adding `EvidenceVerificationStatus` (`VERIFIED_TEXT`, `VERIFIED_CATALOG`, `DOWNGRADED_TO_INFERRED`, `UNVERIFIED_AUDIO`, `INFERRED_CULINARY`) and optional `evidence_span: str | None = None`, `verification_status: EvidenceVerificationStatus | None = None` on `NLPAllergenWarning`
- [X] **T003** [US1] Write unit tests in `backend/tests/unit/test_quick_post_service.py` covering `_verify_allergen_evidence` across all 5 verification outcomes:
  1. `EXPLICIT` with exact/diacritic-folded Vietnamese `evidence_span` in `raw_text` → stays `EXPLICIT` + `VERIFIED_TEXT`
  2. `EXPLICIT` with hallucinated/missing `evidence_span` in text mode → downgraded to `INFERRED` + `DOWNGRADED_TO_INFERRED` (allergen preserved, zero recall loss)
  3. `EXPLICIT` in audio-only mode (`raw_text=None`) → stays `EXPLICIT` + `UNVERIFIED_AUDIO`
  4. `INFERRED` supported by matched `MenuItem.base_allergens` / `standard_ingredients` → `VERIFIED_CATALOG`
  5. `INFERRED` from general Vietnamese culinary knowledge → `INFERRED_CULINARY`
- [X] **T004** [US1] Implement Vietnamese diacritic-safe normalization (`đ`/`Đ` → `d` + NFD strip) and `_verify_allergen_evidence()` inside `QuickPostService._post_validate_extraction()` in `backend/app/services/quick_post_service.py` (preserving `EXPLICIT > INFERRED` deduplication priority)

---

## Phase 2: Prompt v2 Refinement & P95 Latency Optimization (`< 3.0s`)

- [X] **T005** [P] [US2] Add `GEMINI_QUICK_POST_THINKING_BUDGET: int | None = 0` to `Settings` in `backend/app/core/config.py` and document it in `backend/.env.example` (no secrets)
- [X] **T006** [US2] Write unit tests in `backend/tests/unit/test_quick_post_service.py` verifying:
  - `_sanitize_gemini_json_schema(..., compact=True)` strips verbose descriptions while preserving types/enums/constraints
  - `GoogleGenAIQuickPostAdapter` attaches `ThinkingConfig(thinking_budget=...)` when supported and degrades safely if SDK/model rejects it
  - Prompt v2 (`QUICK_POST_SYSTEM_INSTRUCTION`) includes Rule 4 dish-title `EXPLICIT` guidance and `evidence_span` requirement
- [X] **T007** [US2] Update `QUICK_POST_SYSTEM_INSTRUCTION` (Prompt v2, keeping `QUICK_POST_SYSTEM_INSTRUCTION_V1` constant for ablation comparison), add schema compaction in `_sanitize_gemini_json_schema`, and wire `thinking_budget` in `GoogleGenAIQuickPostAdapter` inside `backend/app/services/quick_post_service.py`
- [X] **T008** [US2] Run full backend verification gate (`ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ -v`) and verify 0 errors

---

## Phase 3: Controlled Ablation Harness & Expanded Multimodal Dataset (`60–80` Cases)

- [X] **T009** [US3] Add `--ablation {full, no-grounding, no-postval, v1-prompt, no-evidence-verifier}`, `--thinking-budget`, and `--output-json` flags to `ml/eval/eval_ai1_quick_post.py`
- [X] **T010** [US3] Implement **Evidence Faithfulness Rate** metric, slice-based metric aggregation, and automatic **Error Typology** classifier (`ENTITY_ATTRIBUTE_MISBINDING`, `SOURCE_TIER_CONFUSION`, `UNVERIFIED_EXPLICIT_CLAIM`, `IMPLICIT_ALLERGEN_OMISSION`, `TEMPORAL_GROUNDING_ERROR`, `CATALOG_FALSE_MATCH`) in `ml/eval/eval_ai1_quick_post.py`
- [X] **T011** [US3] Expand `ml/eval/golden_ai1_dataset.json` from `20` to `60` curated Vietnamese cases tagged with `slice` metadata (`standard`, `dialect_slang`, `multi_dish_binding`, `implicit_allergens`, `adversarial_unlisted`, `audio_multimodal`) — *(tùy chọn ghi âm thêm `10–15` clip giọng người thật `< 5 MB`/file bổ sung vào `ml/eval/audio/` thành `AI1-61`..`AI1-75`)*
- [X] **T012** [US3] Run `--dry-run` verification and live ablation suite (`A0`–`A4`), saving reproducible JSON outputs under `ml/eval/results/` (`ai1_v1-prompt.json`, `ai1_no-grounding.json`, `ai1_no-postval.json`, `ai1_no-evidence-verifier.json`, `ai1_full.json`)

---

## Phase 4: Native Audio vs. Cascaded ASR + LLM Study & Research Report

- [X] **T013** [US4] Create `ml/eval/eval_ai1_cascaded_asr.py` (using `ml/requirements.txt` only — Guardrail #8) running Whisper/PhoWhisper transcription → `QuickPostService` text pipeline on the audio slice, measuring WER, Field Accuracy, Allergen Recall, Evidence Faithfulness, P50/P95 Latency, and Cost vs. 1-stage Native Audio
- [X] **T014** [US4] Update `docs/project_management/pa5_sprint5/research_ai1_quick_post_eval.md` with Controlled Ablation Table (`A0`–`A4`), Slice-Based Evaluation (`N = 60`), Quantitative Error Typology Breakdown, and Key Research Findings *(bảng `A5` Cascaded ASR+LLM bổ sung thêm ngay khi chạy `eval_ai1_cascaded_asr.py`)*
- [X] **T015** Final verification (`ruff`, `mypy`, `pytest`, zero secrets/large files) and commit/push on `feat/ai_1_quick_post` ready for portfolio/CV link
