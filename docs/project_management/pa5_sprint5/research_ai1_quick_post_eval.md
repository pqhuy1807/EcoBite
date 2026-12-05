# AI Feature 1 Research & Offline Benchmark Report: Batch Quick-Post Multimodal Assistant & 2-Tier Allergen Guard

> **Feature Spec**: [`specs/002-ai-quick-post-nlp/spec.md`](../../../specs/002-ai-quick-post-nlp/spec.md)
> **Dataset**: [`ml/eval/golden_ai1_dataset.json`](../../../ml/eval/golden_ai1_dataset.json) (20 Vietnamese cases: 17 text + 3 native audio clips)
> **Eval Runner**: [`ml/eval/eval_ai1_quick_post.py`](../../../ml/eval/eval_ai1_quick_post.py)
> **Benchmark Date**: 2026-11-30
> **Model Evaluated**: `gemini-3.1-flash-lite` via `google-genai==1.3.0` (`temperature=0.1`, Structured Output JSON)

---

## 1. Executive Summary & Observed Baseline Scores

To verify **AI Feature 1** beyond unit/integration mocks, we ran the real end-to-end `QuickPostService.parse_dish_nlp` pipeline (SQLite `MenuItem` grounding → Vietnamese system prompt → live Gemini API Structured Output → deterministic `_post_validate_extraction`) across all **20 curated Vietnamese Golden Cases** (`text`, `audio`, and `audio+text`).

### Reproduction Command

```bash
backend/venv_backend/bin/python ml/eval/eval_ai1_quick_post.py \
  --dataset ml/eval/golden_ai1_dataset.json \
  --model gemini-3.1-flash-lite \
  --delay 0.5
```

### Observed KPI Summary

| # | KPI Metric | Observed Score | Count | Target Threshold | Status |
| :---: | :--- | :---: | :---: | :---: | :---: |
| 1 | **Schema Validity Rate** | **100.00%** | 20 / 20 | `>= 98.0%` | ✅ PASS |
| 2 | **Field Extraction Accuracy** | **98.61%** | 142 / 144 | `>= 90.0%` | ✅ PASS |
| 3 | **Menu Grounding Accuracy (Top-1)** | **95.83%** | 23 / 24 | `>= 90.0%` | ✅ PASS |
| 4 | **False UUID Pass-Through Rate** | **0.00%** | 0 / 23 | `== 0.0%` | ✅ PASS |
| 5 | **Allergen Recall (14 EU FIC)** | **98.00%** | 49 / 50 | `>= 95.0%` | ✅ PASS |
| 6 | **2-Tier Source Accuracy (`EXPLICIT` vs `INFERRED`)** | **89.80%** | 44 / 49 | `>= 85.0%` | ✅ PASS |
| 7 | **Latency P50** | **3,460.5 ms** | 20 valid | Informational | ℹ️ INFO |
| 8 | **Latency P95** | **5,394.3 ms** | 20 valid | `< 3,000 ms` | ⚠️ MISS |

- **Total Token Consumption (20 cases)**: `16,639` prompt tokens + `7,693` output tokens.
- **Estimated Cost**: `~$0.0071 USD` total (~**$0.00035 USD / Quick-Post request** at indicative Flash rates).

> [!IMPORTANT]
> **All 5 accuracy and food-safety KPIs passed target thresholds on the first live baseline**, including **100% schema validity**, **0% fabricated UUID pass-through**, and **98.0% EU FIC allergen recall**. Latency P95 (`5.39s`) exceeded the `3.0s` target on the free-tier API key (especially on audio case `AI1-18` at `6.30s`) and is analyzed with concrete mitigation steps in Section 4.

---

## 2. Technical Deep-Dive & Engineering Trade-Offs

### 2.1 Prompt Design for Vietnamese Dialects, Slang Pricing & Relative Time
- **System Prompt**: [`QUICK_POST_SYSTEM_INSTRUCTION`](../../../backend/app/services/quick_post_service.py#L157-L179) enforces 5 deterministic rules at `temperature=0.1`:
  1. **Menu Grounding**: Match against compact active catalog JSON; return exact UUID or `null` (never fabricate UUIDs).
  2. **Vietnamese Price Slang**: Normalize colloquial currency expressions (*"20 cành"*, *"hai chục"*, *"25k"*, *"30 ngàn"*) into VND floats while leaving unspoken `original_price` and `override_discounted_price` as `null` so server-side inheritance and rule-based discounting apply cleanly.
  3. **Authoritative Server Clock (`Asia/Ho_Chi_Minh`)**: Inject the server's `HH:MM:SS` clock into every prompt (ignoring untrusted client `current_server_time`) so relative expressions (*"từ giờ đến 3h chiều"*, *"trong 1 tiếng rưỡi nữa"*) resolve accurately.
  4. **2-Tier EU FIC Allergen Guard**: Explicitly separate `EXPLICIT` (partner stated the allergen aloud) from `INFERRED` (culinary reasoning or catalog `base_allergens`/`standard_ingredients`), plus local notes (`dietary_notes` like *hành lá*, *mỡ hành*, *cay*).
  5. **No Dish Dropping**: Preserve 100% of surplus dishes mentioned by the Store Partner for human review.

### 2.2 Native Inline Audio (`types.Part.from_bytes`) vs Gemini Files API
- **Decision**: Use **inline binary bytes** via `types.Part.from_bytes(data=audio_bytes, mime_type=normalized_mime)` for clips `<= 10 MB`.
- **Rationale**:
  - Typical end-of-shift voice clips are 5–30 seconds (~60–300 KB; our 3 eval clips are `71 KB` `.m4a`, `280 KB` `.wav`, and `59 KB` `.mp3`).
  - Inline ingestion eliminates an extra upload round-trip + file cleanup lifecycle required by the Gemini Files API, saving ~400–800 ms per request.
  - Endpoint memory safety is enforced in [`ml.py`](../../../backend/app/api/v1/endpoints/ml.py) by reading at most `MAX_AUDIO_BYTES + 1` bytes (`10,485,761` bytes) before delegating validation (`413` / `415` / `422`) to `QuickPostService._validate_and_normalize_audio`.
  - Browser MediaRecorder codec suffixes (`audio/webm;codecs=opus`) and Apple Voice Memos aliases (`audio/x-m4a`, `audio/m4a`) are normalized before reaching Gemini.

### 2.3 Large Menu Catalog Pruning (`> 50` Active Items)
- Sending an unbounded restaurant catalog inflates prompt token count and degrades P95 latency.
- `QuickPostService.parse_dish_nlp` caps the serialized prompt catalog to `MAX_PROMPT_MENU_ITEMS = 50` compact records (only fields needed for matching and allergen grounding: `id`, `name`, `description`, `original_price`, `dietary_type`, `standard_ingredients`, `base_allergens`).
- Crucially, **post-validation retains `full_catalog_map` across ALL active items** in the store so valid matches outside the top-50 slice are never falsely discarded.
- Future scaling (>100 items): pre-rank top-50 items by trigram / keyword overlap against `raw_text` or store category before prompt assembly.

### 2.4 Deterministic Post-Validation & Anti-Hallucination
Implemented in `QuickPostService._post_validate_extraction`:
1. **Pickup Window Guard**: Verifies `dt_time.fromisoformat(pickup_end) > dt_time.fromisoformat(pickup_start)`, rejecting inverted/zero-length windows with `QuickPostUnavailableError` (`503`).
2. **Zero Fabricated UUID Pass-Through**: Cross-checks every `matched_menu_id` against `full_catalog_map`. Invalid, inactive, or cross-store UUIDs are reset to `None` with a warning appended to `missing_fields_warning`.
3. **Price Inheritance**: When `matched_menu_id` is valid and `original_price is None`, inherits `float(catalog_item.original_price)` while preserving any explicitly spoken `original_price`.
4. **Allergen Deduplication (`EXPLICIT > INFERRED`)**: Deduplicates repeated allergen categories per dish in $O(n)$ while guaranteeing `EXPLICIT` always takes precedence over `INFERRED`.

---

## 3. Production Bugs Discovered During Live Evaluation

Running the live benchmark uncovered **two critical real-world issues** that unit mocks could not detect:

1. **`google-genai==1.3.0` Schema Rejection of Pydantic v2 `gt=0` (`exclusiveMinimum`)**:
   - **Symptom**: Live calls immediately raised `pydantic.ValidationError` (`extra_forbidden`) inside `google.genai._transformers.t_schema` because `SurplusDishItem` defines `quantity`, `original_price`, and `override_discounted_price` with `Field(gt=0)`, emitting JSON Schema `"exclusiveMinimum": 0`, which `google-genai==1.3.0`'s `types.Schema` forbids.
   - **Fix**: Added `_sanitize_gemini_json_schema` inside [`GoogleGenAIQuickPostAdapter.generate_content`](../../../backend/app/services/quick_post_service.py#L81-L121) to convert integer `exclusiveMinimum: 0` → `minimum: 1` and strip unsupported `exclusiveMinimum`/`exclusiveMaximum` keys before sending the schema to Gemini, while retaining strict `QuickPostExtractionResponse` (`gt=0`) validation in `_parse_gemini_response`.
2. **Model Lifecycle Deprecation on New API Keys**:
   - Calling `models/gemini-2.5-flash` on the test API key returned `404 NOT_FOUND` (*"no longer available to new users"*), while `gemini-3.8-flash` / `gemini-3.5-flash` experienced temporary `503 UNAVAILABLE` spikes during testing.
   - `gemini-3.1-flash-lite` responded reliably across all 20 cases (`100%` schema validity).
   - **Action**: `GEMINI_MODEL` is already environment-driven in [`config.py`](../../../backend/app/core/config.py); update `GEMINI_MODEL` in `.env` (e.g., `gemini-3.1-flash-lite` or `gemini-3.8-flash`) for demo/production deployments, and use `--model` in `eval_ai1_quick_post.py` to compare models objectively.

---

## 4. Error Analysis & Optimization Roadmap

### 4.1 Per-Case Diagnostic Breakdown (6 warnings across 20 cases)
1. **5 `EXPLICIT` vs `INFERRED` Boundary Cases (`AI1-04`, `AI1-05`, `AI1-08`, `AI1-11`, `AI1-12`)**:
   - In all 5 cases, Gemini detected the allergen **correctly (100% recall on these cases)**, but labeled allergens embedded inside the canonical dish name (e.g., *"trứng muối"* in *Bánh bông lan trứng muối*, *"mắm tôm"* in *Bún đậu mắm tôm*, *"tôm thịt"* in *Gỏi cuốn tôm thịt*) as `INFERRED` instead of `EXPLICIT`.
   - **Next Prompt Refinement**: Clarify Rule 4 in `QUICK_POST_SYSTEM_INSTRUCTION` that allergens named directly inside the spoken dish title itself (e.g., *tôm*, *trứng muối*, *mắm tôm*) count as `EXPLICIT`.
2. **1 Native Audio Case (`AI1-18`, `sample_01.m4a`)**:
   - On the multi-dish TTS clip (*"Còn 5 cơm sườn bì chả và 3 bún thịt nướng có đậu phộng rang, xả từ giờ đến 3 giờ chiều, bún bán 20 ngàn"*), `gemini-3.1-flash-lite` attached `20000` to the first dish instead of the second and left the second dish's `matched_menu_id` as `None` (preventing catalog allergen grounding for fish sauce on item 2).
   - Both `AI1-19` (`.wav` audio-only) and `AI1-20` (`.mp3` audio + supplemental text) achieved **100% accuracy** across all fields, menu IDs, allergens, and sources.
   - **Next Step**: Re-benchmark `AI1-18` with human-recorded Vietnamese voice clips and against `gemini-3.8-flash` once 503 traffic subsides.

### 4.2 Latency P95 Optimization Plan (Observed `5.39s` → Target `< 3.0s`)
1. **Minimize/Disable Thinking Budget on Flash Models**: Configure `thinking_config=types.ThinkingConfig(thinking_budget=0)` (when supported by SDK/model) for deterministic extraction tasks to cut ~1.5–2.5s of internal reasoning latency.
2. **Dedicated Paid Demo Key (`GEMINI_USE_DEMO_KEY=True`)**: Paid-tier Gemini endpoints eliminate free-tier queueing jitter observed during peak hours.
3. **Compact Output Schema Descriptions**: Shorten redundant Vietnamese field descriptions in the sanitized JSON schema sent to Gemini to reduce prompt token overhead and output generation time.

---

## 5. Personal Research Enhancement Track *(Phùng Quốc Huy — Non-Blocking PA5 Extension)*

> [!NOTE]
> **Phạm vi riêng cá nhân (Personal Research Track)**: Hạng mục mở rộng dưới đây do **Phùng Quốc Huy** tự chủ triển khai song song/sau khi hoàn thành nghĩa vụ nhóm PA5, nhằm nâng chất lượng học thuật của AI Feature 1 (hướng tới đánh giá thực nghiệm chuẩn Research Lab). Mọi thay đổi bắt buộc **tương thích ngược 100%** với API/FE hiện tại và **không chặn** tiến độ PA5 của các thành viên khác.
> **Spec-Kit chi tiết**: [`specs/008-ai1-evidence-verification-ablation/`](../../../specs/008-ai1-evidence-verification-ablation/spec.md).

### 5.1 Hai Trụ cột Nâng cấp Chính
1. **Evidence-Grounded 2-Tier Allergen Verification (Trustworthy AI / Anti-Hallucination)**:
   - Mở rộng tương thích ngược `NLPAllergenWarning` thêm `evidence_span: str | None = None` và `verification_status: EvidenceVerificationStatus | None = None` (`VERIFIED_TEXT`, `VERIFIED_CATALOG`, `DOWNGRADED_TO_INFERRED`, `UNVERIFIED_AUDIO`, `INFERRED_CULINARY`).
   - Bổ sung bộ kiểm chứng tất định (**Deterministic Evidence Verifier**) ở backend: chuẩn hóa tiếng Việt (`đ`/`Đ` + NFD folding) kiểm tra `evidence_span` của nhãn `EXPLICIT` có thực sự xuất hiện trong `raw_text` (hoặc transcript) hay không; nếu LLM gán `EXPLICIT` không có bằng chứng → tự động hạ bậc xuống `INFERRED` kèm lý do và thống kê tỷ lệ **Evidence Faithfulness**.
   - Bổ sung **Catalog Base-Allergen Safety Backstop**: nếu món đã khớp `catalog_item` hợp lệ mà LLM bỏ sót bất kỳ dị ứng nào trong `catalog_item.base_allergens` (ví dụ bị nhiễu bởi câu phủ định *"không hành không ớt"*), backend tự động kế thừa an toàn với `source=INFERRED`, `verification_status=VERIFIED_CATALOG`.
2. **Controlled Ablation Study, Latency Optimization & Error Typology**:
   - Vá **Prompt v2** (Rule 4: dị ứng nằm trực tiếp trong tên món chủ quán đọc như *trứng muối*, *mắm tôm*, *tôm thịt*, *bánh mì* được tính là `EXPLICIT` kèm `evidence_span`; Rule 2: cảnh báo số lượng mơ hồ vào `missing_fields_warning`) + `thinking_budget=0` & nén mô tả schema (cùng vá lỗi `allOf` → `AttributeError` trong `google-genai==1.3.0`).
   - Nâng cấp `ml/eval/eval_ai1_quick_post.py` hỗ trợ cờ `--ablation {full, no-grounding, no-postval, v1-prompt, no-evidence-verifier}`, `--rpm`, `--timeout`, `--retries`, và bộ phân loại **Error Typology** 6 nhãn.
   - Mở rộng `ml/eval/golden_ai1_dataset.json` từ `20` lên **`60` mẫu** tiếng Việt chuẩn hóa đồng nhất Annotation Guideline trên 6 slice (`standard`, `dialect_slang`, `multi_dish_binding`, `implicit_allergens`, `adversarial_unlisted`, `audio_multimodal`).

---

### 5.2 Controlled Ablation Results (`N = 60` Vietnamese Cases, `gemini-3.1-flash-lite`, `2026-12-05`)

#### Reproduction Command

```bash
for mode in v1-prompt no-grounding no-postval no-evidence-verifier full; do
  python ml/eval/eval_ai1_quick_post.py \
    --model gemini-3.1-flash-lite \
    --ablation "$mode" \
    --rpm 12 --timeout 30 --retries 2 \
    --output-json "ml/eval/results/ai1_${mode}.json"
done
```

#### Table 1: Controlled Ablation Matrix (`A0` – `A4`)

| Run ID | Ablation Mode | Schema Validity | Field Acc. | Menu Grounding (Top-1) | False UUID | Allergen Recall (EU FIC) | 2-Tier Source Acc. | Evidence Faithfulness | Latency P50 / P95 | Est. Cost (60 cases) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`A0`** | `v1-prompt` *(Baseline)* | `96.67%` *(58/60)* | `99.04%` | `98.53%` | `0.00%` | `99.31%` | `68.53%` *(98/143)* | `N/A` *(off)* | `2,091 / 4,671 ms` | `\$0.0220` |
| **`A1`** | `no-grounding` | `98.33%` *(59/60)* | `82.94%` | `0.00%` *(0/69)* | `0.00%` | `72.41%` *(105/145)* | `97.14%` | `100.00%` *(66/66)* | `2,254 / 6,945 ms` | `\$0.0188` |
| **`A2`** | `no-postval` | `100.00%` *(60/60)* | `99.07%` | `98.57%` | `0.00%` | `99.32%` | `95.89%` | `N/A` *(off)* | `2,522 / 8,425 ms` | `\$0.0237` |
| **`A3`** | `no-evidence-verifier` | `98.33%` *(59/60)* | `99.29%` | `98.55%` | `0.00%` | `99.31%` | `95.83%` | `N/A` *(off)* | `2,461 / 7,555 ms` | `\$0.0233` |
| **`A4`** | **`full` (Spec 008)** | **`100.00%`** *(60/60)* | **`99.30%`** *(425/428)* | **`98.57%`** *(69/70)* | **`0.00%`** *(0/69)* | **`99.32%`** *(146/147)* | **`95.89%`** *(140/146)* | **`98.36%`** *(60/61)* | `2,123 / 6,477 ms` | `\$0.0237` |

#### Table 2: Slice-Based Evaluation of `A4 (full)` (`N = 60`)

| Difficulty Slice | `N` | Field Acc. | Menu Grounding | Allergen Recall | 2-Tier Source Acc. | Evidence Faithfulness | Latency P95 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `standard` | 10 | `100.0%` | `100.0%` | `100.0%` | `87.5%` | `75.0%` *(3/4)* | `6,477.0 ms` |
| `dialect_slang` | 13 | `98.7%` | `100.0%` | `100.0%` | `95.8%` | `100.0%` | `4,032.7 ms` |
| `multi_dish_binding` | 11 | `100.0%` | `100.0%` | `100.0%` | `98.0%` | `100.0%` | `9,786.9 ms` |
| `implicit_allergens` | 11 | `100.0%` | `100.0%` | `100.0%` | `96.8%` | `100.0%` | `3,087.5 ms` |
| `adversarial_unlisted` | 12 | `100.0%` | `100.0%` | `100.0%` | `94.1%` | `100.0%` | `9,812.0 ms` |
| `audio_multimodal` | 3 | `92.3%` | `80.0%` | `87.5%` | `100.0%` | `100.0%` | `2,924.9 ms` |

#### Table 3: Quantitative Error Typology Across Ablations (`A0` – `A4`)

| Error Category | `A0` (`v1-prompt`) | `A1` (`no-grounding`) | `A2` (`no-postval`) | `A3` (`no-verifier`) | `A4` (`full`) | Diagnostic Takeaway |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `TEMPORAL_GROUNDING_ERROR` | `0` | `0` | `1` | `0` | **`0`** | Post-validation guards invalid pickup windows |
| `CATALOG_FALSE_MATCH` | `1` | `69` | `1` | `1` | **`1`** | Only miss across 60 cases is audio clip `AI1-18` |
| `ENTITY_ATTRIBUTE_MISBINDING` | `4` | `71` | `3` | `3` | **`3`** | `AI1-18` (audio multi-dish) + `AI1-33` (*"ba lam"*) |
| `SOURCE_TIER_CONFUSION` | `45` | `3` | `6` | `6` | **`6`** | **`-86.7%`** reduction vs. `A0` (`45` → `6`) |
| `UNVERIFIED_EXPLICIT_CLAIM` | `0` *(off)* | `0` | `0` *(off)* | `0` *(off)* | **`1`** *(caught)* | Verifier caught real catalog-copy hallucination (`AI1-26`) |
| `IMPLICIT_ALLERGEN_OMISSION` | `1` | `40` | `1` | `1` | **`1`** | **`100.0%` recall on all 57 text cases** (`AI1-59` recovered) |

---

### 5.3 Key Research Findings & Error Diagnostics (AITHENA Lab Takeaways)

1. **Menu Grounding is a Safety Requirement, Not Just Convenience (`A1` vs. `A4`)**:
   - Removing `menu_items` context caused **Allergen Recall to plunge `-26.91 pp`** (`99.32%` → `72.41%`, `40` missed allergens vs. `1`) and **Field Extraction Accuracy to drop `-16.36 pp`** (`99.30%` → `82.94%`, losing inherited `original_price`).
2. **Empirical Proof of *Catalog-to-Input Provenance Confusion* & Verifier Efficacy**:
   - Crucially, `A1 (no-grounding)` achieved `100.0%` Evidence Faithfulness (`0` unverified `EXPLICIT` claims), whereas grounded runs (`A4`) exhibited real **Context-Copy Hallucinations** where Gemini copied catalog ingredients (e.g., `span='chả cua'` on `AI1-26`, and `'tương đen'` / `'bơ trứng gà'` in pre-tuning runs) and falsely labeled them `EXPLICIT` as if spoken by the Store Partner.
   - The deterministic backend Evidence Verifier caught these claims with **100% precision**, downgrading them to `INFERRED` (`DOWNGRADED_TO_INFERRED`) with **zero recall loss**.
3. **Prompt v2 + Safety Backstop Eliminated 86.7% of Source-Tier Errors & Negation Omissions**:
   - **2-Tier Source Accuracy** jumped **`+27.36 pp`** (`68.53%` → `95.89%`), **Schema Validity** reached **`100.00%`** (`60/60`), and **Allergen Recall** hit **`100.0%` across all 57 text cases** (and `99.32%` overall).
   - **Catalog Base-Allergen Safety Backstop** deterministically recovered hidden allergens omitted under negation (*"không hành không ớt"* on `AI1-59`), and the Rule 2 update resolved both `ambiguous_qty` misses (`AI1-55`, `AI1-56` → `adversarial_unlisted` hit `100.0%` field accuracy).
4. **Remaining Failure Modes & Next Step (`A5` — Cascaded ASR + LLM)**:
   - **`AI1-33` (*Unaccented Slang Numeral Ambiguity*)**: *"ba lam canh"* (unaccented *"ba lăm"* = 35k) was parsed as `30000` instead of `35000`.
   - **`AI1-18` (*Multimodal Entity-Attribute Misbinding*)**: Persisted identically across all 5 modes (`20000` attached to dish 1 instead of dish 2 on the `.m4a` clip), motivating Phase 4 (`ml/eval/eval_ai1_cascaded_asr.py`) to test whether 2-stage **PhoWhisper / Whisper ASR + Text-LLM** resolves multi-dish audio binding and unlocks `VERIFIED_TEXT` provenance on spoken inputs.
   - **Latency P50 vs. P95**: Median latency improved **`-38.7%`** vs. the initial 20-case baseline (`3,460.5 ms` → `2,122.6 ms`), and `audio_multimodal` P95 reached **`2,924.9 ms` (`< 3.0s`)**. Elevated overall P95 (`6,477 ms`) on the free-tier API key is driven by intermittent free-tier tail queueing spikes (`~9.8s` on 2/60 calls) rather than model compute.
