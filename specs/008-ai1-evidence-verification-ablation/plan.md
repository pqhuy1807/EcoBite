# Implementation Plan: AI-1 Evidence-Grounded Verification & Controlled Ablation Suite

> **⚠️ PERSONAL RESEARCH ENHANCEMENT (Phùng Quốc Huy — Non-Blocking PA5 Extension)**
> **Branch**: `feat/ai1-research-evidence-ablation` (branched from `dev`)
> **Base Spec**: [`spec.md`](./spec.md) · **Contract**: [`contracts/api-contracts.md`](./contracts/api-contracts.md)

---

## 1. Architecture & Data Flow

```text
Store Partner Input (raw_text and/or audio_bytes)
        │
        ▼
[1] Menu Grounding & Server Clock (Asia/Ho_Chi_Minh)
        │
        ▼
[2] Gemini Flash Structured Output (Prompt v2 + thinking_budget=0 + Compact Sanitized Schema)
        │   Returns QuickPostExtractionResponse (with optional evidence_span per allergen)
        ▼
[3] Deterministic Post-Validation & Evidence Verifier (quick_post_service.py)
    ├── Pickup Window Guard (pickup_end > pickup_start)
    ├── Zero Fabricated UUID Guard (against full_catalog_map)
    ├── Price Inheritance (catalog.original_price when unspoken)
    ├── Deterministic Evidence Verifier (NEW):
    │     • Normalize Vietnamese (đ/Đ -> d, NFD strip, lowercase, collapse spaces)
    │     • EXPLICIT + raw_text available:
    │         - span matches raw_text  --> VERIFIED_TEXT (keep EXPLICIT)
    │         - span missing/unmatched --> DOWNGRADED_TO_INFERRED (downgrade to INFERRED, append note)
    │     • EXPLICIT + audio-only      --> UNVERIFIED_AUDIO (keep EXPLICIT)
    │     • INFERRED + catalog support --> VERIFIED_CATALOG
    │     • INFERRED + culinary rule   --> INFERRED_CULINARY
    └── O(n) Allergen Deduplication (EXPLICIT > INFERRED; VERIFIED > UNVERIFIED)
        │
        ▼
Backward-Compatible QuickPostExtractionResponse JSON
```

---

## 2. Exact File Map (Minimal Footprint, Zero Impact on Other Team Lanes)

| File | Action | Purpose |
| :--- | :---: | :--- |
| `backend/app/schemas/nlp.py` | Edit | Add `EvidenceVerificationStatus` enum + optional `evidence_span` & `verification_status` fields on `NLPAllergenWarning` (100% backward compatible) |
| `backend/app/core/config.py` & `backend/.env.example` | Edit | Add `GEMINI_QUICK_POST_THINKING_BUDGET: int \| None = 0` |
| `backend/app/services/quick_post_service.py` | Edit | Prompt v2 (Rule 4 + `evidence_span` instruction), compact schema descriptions + safe `ThinkingConfig` wiring, deterministic `_verify_allergen_evidence()` + Vietnamese normalizer, optional ablation flags on service constructor for eval harness |
| `backend/tests/unit/test_quick_post_service.py` & `test_nlp_schemas.py` | Edit | Unit tests for Evidence Verifier (`VERIFIED_TEXT`, `DOWNGRADED_TO_INFERRED`, `VERIFIED_CATALOG`, `INFERRED_CULINARY`, `UNVERIFIED_AUDIO`), Vietnamese diacritic matching, schema compaction, `thinking_budget` config |
| `ml/eval/golden_ai1_dataset.json` | Expand | Expand from `20` → `60–80` cases across 6 difficulty slices + `10–15` real human audio clips in `ml/eval/audio/` |
| `ml/eval/eval_ai1_quick_post.py` | Edit | Add `--ablation`, `--thinking-budget`, `--output-json`, **Evidence Faithfulness** KPI, slice-based metrics, and automatic **Error Typology** classifier |
| `ml/eval/eval_ai1_cascaded_asr.py` | New *(ml/ only)* | 2-stage Cascaded ASR (Whisper / PhoWhisper via `ml/requirements.txt`) + Gemini Text-LLM benchmark runner comparing against 1-stage Native Audio |
| `docs/project_management/pa5_sprint5/research_ai1_quick_post_eval.md` | Edit | Append Ablation Table, Latency Before/After, Native vs. Cascaded ASR+LLM Table, and Error Typology Diagnostics |

---

## 3. Controlled Ablation Matrix

| Run ID | Configuration | What It Isolates / Proves |
| :--- | :--- | :--- |
| `A0` (Baseline) | `v1-prompt`, default thinking, no evidence verifier | Reproduces `2026-11-30` baseline (`89.8%` 2-tier, `5.39s` P95) |
| `A1` (No Grounding) | `full` minus `menu_items` catalog in prompt | Quantifies Menu Grounding impact on Top-1 UUID & Allergen Recall |
| `A2` (No Post-Val) | `full` minus `_post_validate_extraction` | Quantifies Deterministic Guard impact on False UUID & invalid windows |
| `A3` (No Evidence Verifier) | `v2-prompt` + `thinking_budget=0`, verifier OFF | Measures raw LLM `EXPLICIT` hallucination rate vs verifier catch rate |
| `A4` (**Full System**) | `v2-prompt` + `thinking_budget=0` + Compact Schema + Evidence Verifier | Target production/research configuration (`P95 < 3.0s`, `>= 95%` 2-tier, `>= 98%` faithfulness) |
| `A5` (Cascaded ASR+LLM) | `PhoWhisper/Whisper` → `A4` text pipeline (on audio slice) | Quantifies 1-stage Native Audio vs 2-stage Cascaded ASR+LLM trade-offs |

---

## 4. Guardrails & Verification Gate
- **Guardrail #6**: Structured Output + 2-Tier Allergen Guard + Menu Grounding preserved and strengthened.
- **Guardrail #8**: ASR/Whisper dependencies stay strictly in `ml/requirements.txt`, never in `backend/requirements.txt`. Audio clips in `ml/eval/audio/` stay `< 5 MB` each (pre-commit file-size hook safe).
- **Backend Gate**: `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ -v` must all exit `0`.
