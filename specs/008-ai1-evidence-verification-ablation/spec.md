# Feature Specification: AI-1 Evidence-Grounded Allergen Verification, Latency Optimization & Controlled Ablation Suite

> **⚠️ PERSONAL RESEARCH ENHANCEMENT (PHẦN NÂNG CAO RIÊNG CỦA CÁ NHÂN)**:
> - **Owner**: Phùng Quốc Huy (`24127402` — AI & Data Lead)
> - **Status**: Personal Research Track (Non-Blocking PA5 Extension — **không chặn** tiến độ nhóm PA5, phát triển trên nhánh riêng `feat/ai1-research-evidence-ablation`)
> - **Base Feature**: Mở rộng tương thích ngược từ [`specs/002-ai-quick-post-nlp/`](../002-ai-quick-post-nlp/spec.md)
> - **Created**: `2026-12-04`
> - **Target Standard**: Nghiên cứu thực nghiệm chuẩn NLP / Trustworthy AI (Evidence Verification, Controlled Ablation, Native Audio vs. Cascaded ASR+LLM, Error Typology)

---

## 1. Problem Statement & Motivation

Baseline của **AI Feature 1 (`POST /api/v1/ml/parse-dish-nlp`)** đã đạt `5/5` chỉ số chất lượng ở mốc PA5 (`100%` Schema Validity, `98.61%` Field Extraction, `95.83%` Menu Grounding, `0%` False UUID, `98.0%` EU FIC Allergen Recall) trên 20 mẫu ban đầu (`research_ai1_quick_post_eval.md`). Tuy nhiên, phân tích sâu bộc lộ **4 khoảng trống quan trọng** cả về độ tin cậy hệ thống lẫn tính chặt chẽ học thuật:

1. **Unverified `EXPLICIT` Claims (Thiếu lớp kiểm chứng bằng chứng)**: Hiện tại, nếu LLM tự gắn nhãn `source = "EXPLICIT"` cho một dị ứng không hề được chủ quán nhắc tới trong lời nói/văn bản, backend chưa có cơ chế kiểm chứng tất định (deterministic verification) để phát hiện và hạ bậc an toàn.
2. **Boundary Errors trên nhãn `EXPLICIT` vs `INFERRED` (`89.80%`)**: 5/20 ca baseline bị nhầm dị ứng nằm ngay trong tên món chủ quán đọc (*trứng muối*, *mắm tôm*, *tôm thịt*) thành `INFERRED`.
3. **Latency P95 vượt ngưỡng (`5,394 ms` > `3,000 ms`)**: Cấu hình hiện tại chưa tắt/giới hạn thinking budget cho tác vụ trích xuất JSON tất định và còn mang mô tả schema dài.
4. **Thiếu thực nghiệm đối chứng (Controlled Ablation) & tập dữ liệu còn nhỏ (`20` mẫu, `3` clip TTS)**: Chưa đo được định lượng đóng góp của từng thành phần (*Menu Grounding*, *Post-Validation*, *Evidence Verifier*, *Prompt v2*, *Thinking Budget*) và chưa so sánh **1-stage Native Audio** với **2-stage Cascaded ASR (Whisper/PhoWhisper) + LLM** trên giọng người thật có nhiễu.

---

## 2. User Stories & Research Questions

### User Story 1 — Evidence-Grounded 2-Tier Allergen Verification (Priority: P1)
*As a Store Partner and Food-Safety Reviewer, I want every AI-detected allergen warning to carry a verifiable `evidence_span` and a deterministic `verification_status` so that hallucinated `EXPLICIT` labels are automatically caught and downgraded to `INFERRED` without losing allergen recall.*

- **Acceptance Criteria (Given – When – Then)**:
  - **Given** a text or audio+text Quick-Post request where the LLM returns `source = EXPLICIT` with `evidence_span = "đậu phộng rang"` and `raw_text` contains `"đậu phộng rang"` (bất kể hoa/thường hoặc thiếu dấu tiếng Việt), **When** `_post_validate_extraction` runs, **Then** `source` remains `EXPLICIT` and `verification_status == "VERIFIED_TEXT"`.
  - **Given** a text request where the LLM returns `source = EXPLICIT` with an `evidence_span` NOT present in `raw_text` (or `evidence_span is None`), **When** `_post_validate_extraction` runs, **Then** the deterministic verifier automatically downgrades `source` to `INFERRED`, sets `verification_status == "DOWNGRADED_TO_INFERRED"`, and preserves the allergen entry (zero recall loss).
  - **Given** an `INFERRED` allergen supported by the matched `MenuItem.base_allergens` or `MenuItem.standard_ingredients`, **When** verified, **Then** `verification_status == "VERIFIED_CATALOG"`; otherwise `verification_status == "INFERRED_CULINARY"`.
  - **Given** an audio-only request (`raw_text` is empty), **When** the LLM returns `EXPLICIT`, **Then** `source` is preserved and `verification_status == "UNVERIFIED_AUDIO"` (clearly signaling audio-only provenance unless a transcript is supplied).

### User Story 2 — Prompt v2 Refinement & Sub-3s P95 Latency Optimization (Priority: P1)
*As a Store Partner posting surplus food at closing time, I want `POST /api/v1/ml/parse-dish-nlp` to classify allergens inside spoken dish titles as `EXPLICIT` and respond with P95 latency `< 3,000 ms` while keeping 100% schema validity.*

- **Acceptance Criteria**:
  - **Given** Rule 4 in `QUICK_POST_SYSTEM_INSTRUCTION` (Prompt v2) explicitly defines dish-title ingredients (*trứng muối*, *mắm tôm*, *tôm thịt*, *bánh mì*, *đậu phộng*) as `EXPLICIT` with mandatory `evidence_span`, **When** benchmarked on the golden dataset, **Then** 2-Tier Source Accuracy reaches `>= 95.0%` (up from `89.80%`).
  - **Given** configurable `GEMINI_QUICK_POST_THINKING_BUDGET` (default `0` when supported by SDK/model) and compact schema descriptions sent to Gemini, **When** benchmarked live, **Then** P95 latency drops from `5,394 ms` to `< 3,000 ms` with `< 1%` accuracy regression.

### User Story 3 — Controlled Ablation Harness & Expanded Multimodal Benchmark (Priority: P1)
*As an AI Researcher, I want an automated, reproducible CLI harness supporting controlled ablations and a 60–80 case Vietnamese multimodal benchmark (including real noisy human voice clips) with an explicit Error Typology so every engineering decision is backed by quantitative evidence.*

- **Acceptance Criteria**:
  - `ml/eval/eval_ai1_quick_post.py` supports `--ablation {full, no-grounding, no-postval, v1-prompt, no-evidence-verifier}` and `--thinking-budget <int>`.
  - `ml/eval/golden_ai1_dataset.json` expands from `20` to `60–80` curated Vietnamese cases across 6 difficulty slices (*Standard*, *Dialect & Slang*, *Multi-Dish Binding*, *Implicit Vietnamese Allergens*, *Adversarial / Unlisted Dishes*, *Real Human Noisy Audio*).
  - Output includes both JSON and Markdown summary tables with slice-based accuracy, **Evidence Faithfulness Rate**, and structured **Error Typology** counts.

### User Story 4 — 1-Stage Native Audio vs. 2-Stage Cascaded ASR + LLM Study (Priority: P2)
*As an AI Researcher, I want to compare end-to-end Native Audio extraction against a 2-stage Cascaded ASR (Whisper / PhoWhisper) + Text-LLM pipeline on the same Vietnamese audio clips to quantify accuracy, multi-dish binding (`AI1-18`), latency, and cost trade-offs.*

- **Acceptance Criteria**:
  - Implemented **strictly inside `ml/eval/`** (tuân thủ Guardrail #8 — tuyệt đối không cài Whisper/ASR vào `backend/requirements.txt`).
  - Produces a side-by-side table comparing `Native Audio` vs `Cascaded ASR + LLM` on WER (if reference transcript exists), Field Extraction Accuracy, Allergen Recall, Evidence Faithfulness, P50/P95 Latency, and Estimated Cost.

---

## 3. Functional & Non-Functional Requirements

| ID | Requirement | Target / Constraint |
| :--- | :--- | :--- |
| **FR-01** | Backward-compatible schema extension on `NLPAllergenWarning` | `evidence_span: str \| None = None`, `verification_status: EvidenceVerificationStatus \| None = None` (defaults `None` so existing clients & tests pass unchanged) |
| **FR-02** | Deterministic Vietnamese Evidence Verifier | Fold `đ`/`Đ` → `d` before NFD diacritic stripping; verify `EXPLICIT` span against `raw_text` (exact/normalized substring or token-overlap `>= 0.80`) |
| **FR-03** | Prompt v2 + Configurable `thinking_budget` + Schema Compaction | Env-driven `GEMINI_QUICK_POST_THINKING_BUDGET: int \| None = 0`, safe fallback if SDK/model rejects `ThinkingConfig` |
| **FR-04** | Controlled Ablation CLI | `--ablation`, `--thinking-budget`, `--output-json`, `--slice-report` in `ml/eval/eval_ai1_quick_post.py` |
| **FR-05** | Error Typology Classifier | Automatic diagnostic tagging: `ENTITY_ATTRIBUTE_MISBINDING`, `SOURCE_TIER_CONFUSION`, `UNVERIFIED_EXPLICIT_CLAIM`, `IMPLICIT_ALLERGEN_OMISSION`, `TEMPORAL_GROUNDING_ERROR`, `CATALOG_FALSE_MATCH` |
| **NFR-01** | Guardrail #6 & #8 Compliance | Zero heavy ML libraries in `backend/requirements.txt`; 100% existing `pytest`, `ruff`, `mypy` green |
| **NFR-02** | Research KPI Targets (Full System) | Schema Validity `>= 99%`, Field Accuracy `>= 95%`, Menu Grounding `>= 95%`, False UUID `0.0%`, Allergen Recall `>= 98%`, 2-Tier Source Accuracy `>= 95%`, Evidence Faithfulness `>= 98%`, Latency P95 `< 3,000 ms` |

---

## 4. Out of Scope (Deferred to Future Work / Release 1.1+)
- **Hybrid Menu Retrieval (BM25 + Dense Bi-Encoder)** for >200-item restaurant catalogs (deferred to a follow-up `ml/eval/` IR experiment after PA5 submission `12/12/2026`).
- UI changes on Frontend (Frontend already renders `NLPAllergenWarning` gracefully and ignores unknown optional fields; displaying `evidence_span` tooltip is optional polish).
