# PA5 AI Test Plan — AI Safety, Resilience, SLA Benchmarks & Coverage (Tuần 7 PA5)

**Dự án**: EcoBite - Nền tảng Giải cứu Thực phẩm Thông minh
**Nhóm**: Group 05 — HCMUS CS300 Kỹ nghệ Phần mềm
**Vai trò chủ trì**: Đàng Thế Tony (QA Lead, EC5-06)
**Reviewer**: Phùng Quốc Huy (PM)
**Trạng thái**: Verified — PA5 Coverage Closure, Allergen Invariant & Drift Regression Gate (`10–14/12/2026`)
**Liên kết**: [`specs/007-ai-frontend-suite-and-golive/tasks.md`](../../../../specs/007-ai-frontend-suite-and-golive/tasks.md), [`specs/006-ai-smart-recommendation-search/tasks.md`](../../../../specs/006-ai-smart-recommendation-search/tasks.md)

---

## 1. Scope, Mục tiêu, Phạm vi kiểm thử & Test Strategy

### 1.1. Phạm vi (Scope)

| Phần | Bao gồm | Không bao gồm |
|------|---------|---------------|
| **Backend AI-1** | `POST /api/v1/ml/parse-dish-nlp` (Quick-Post) — resilience, SLA, 503 degradation | Không test real Gemini API trong CI (mock) |
| **Backend AI-2** | `GET /recommendations/personalized`, `POST /dishes/search-semantic` — Allergen Hard Invariant, resilience, SLA | Không test real Gemini API trong CI |
| **Backend Core** | Toàn bộ endpoint đã có (auth, stores, dishes, orders, payments, reviews, gamification) — coverage regression | Không sửa module production ngoài phạm vi QA |
| **Frontend** | Vitest + `@vitest/coverage-v8` cho `src/services/**`, `src/hooks/**`, `src/lib/**`, `src/components/**`, `src/app/**` (`19` files / `84` tests) | Không test real browser/network trong unit suite |

### 1.2. Mục tiêu (Objectives)

| Mục tiêu | Ngưỡng mục tiêu | Cách đo |
|----------|-----------------|---------|
| **Allergen leakage rate** | `0.0%` | `test_allergen_invariant.py` (integration) |
| **Unhandled 500 under AI fault injection** | `0` | `test_api_ml.py`, `test_api_recommendations.py` |
| **Quick-Post SLA (P95)** | `< 3.0s` | `RUN_LIVE_SLA=1` (opt-in, UAT) |
| **Recommendation SLA (P95)** | `< 2.5s` | `RUN_LIVE_SLA=1` (opt-in, UAT) |
| **Deterministic fallback latency** | `< 300ms` | `test_api_ml.py`, `test_api_recommendations.py` (mocked, CI) |
| **Backend test coverage** | `>= 80%` | `pytest tests/ --cov=app --cov-fail-under=80` |

### 1.3. Test Strategy

1. **Test-First (Red-Green-Refactor)**: Viết test trước, sau mới implement (theo Constitution Principle I).
2. **Hermetic CI**: Không gọi real Gemini API trong CI. Dùng `FakeGeminiClient` / mock để đảm bảo determinism, không tốn quota, không flaky.
3. **Layer 1 SQL Allergen Hard Filter**: Allergen exclusion thực thi ở SQL (`recommendation_repo.fetch_safe_candidates`), không để Python post-filter hay Gemini quyết định an toàn (Guardrail #7).
4. **Opt-in live SLA**: Chỉ đo latency thực tế khi `RUN_LIVE_SLA=1` được bật thủ công trong QA/UAT sign-off.
5. **Spy verification**: Kiểm tra danh sách candidate truyền vào Layer 3 Gemini KHÔNG chứa món bị trừ dị ứng (proof rằng lọc xảy ra ở SQL Layer 1).
6. **Coverage gate**: `--cov-fail-under=80` để CI chặn merge nếu coverage dưới ngưỡng.

---

## 2. Allergen Hard Invariant Test Matrix

Mục tiêu: **0.0% rò rỉ dị ứng** trên mọi tổ hợp `excluded_allergens`.

### 2.1. Ma trận kiểm thử

| # | Kịch bản | `excluded_allergens` (user_pref) | Query / Input | Dish allergens (EXPLICIT/INFERRED) | `menu_items.base_allergens` | Kết quả mong đợi |
|---|----------|----------------------------------|---------------|-------------------------------------|------------------------------|------------------|
| A1 | Single allergen, canonical EN | `["PEANUTS"]` | `GET /recommendations/personalized` | `EXPLICIT: Peanuts` | — | Dish bị loại, 0 item |
| A2 | Single allergen, Vietnamese accented | `["đậu phộng"]` | `GET /recommendations/personalized` | `INFERRED: Peanuts (Đậu phộng)` | — | Dish bị loại |
| A3 | Single allergen, Vietnamese unaccented | `["dau phong"]` | `GET /recommendations/personalized` | `INFERRED: Peanuts (Đậu phộng)` | — | Dish bị loại |
| A4 | Single allergen, short slang | `["lạc"]` | `GET /recommendations/personalized` | `EXPLICIT: Peanuts` | — | Dish bị loại |
| A5 | Multi-allergen | `["PEANUTS", "CRUSTACEANS", "EGGS"]` | `GET /recommendations/personalized` | `INFERRED: Eggs` | — | Dish bị loại |
| A6 | Composite "Hải sản" → 3 categories | `["Hải sản"]` | `GET /recommendations/personalized` | `INFERRED: Fish (Cá/Nước mắm)` | — | Dish bị loại |
| A7 | Allergen only in `base_allergens` | `["PEANUTS"]` | `GET /recommendations/personalized` | — | `PEANUTS` | Dish bị loại |
| A8 | All-unsafe catalog | `["PEANUTS"]` | `GET /recommendations/personalized` | Tất cả có Peanuts | — | Trả về `[]` |
| A9 | Safe dish passes | `["PEANUTS"]` | `GET /recommendations/personalized` | `EXPLICIT: Gluten` | — | Dish an toàn được trả về |
| A10 | Adversarial semantic query | `["PEANUTS"]` | `POST /dishes/search-semantic` `"bún thịt nướng có nhiều đậu phộng"` | `INFERRED: Peanuts` | — | 0 item chứa đậu phộng |
| A11 | Semantic + user pref union | `["PEANUTS"]` (user) + `"không tôm"` (query) | `POST /dishes/search-semantic` | `CRUSTACEANS` + `PEANUTS` | — | 0 item |
| A12 | Hypothesis fuzzing | Random subset of 14 EUAllergen | Random query | Random allergens | — | 0.0% leakage |

### 2.2. Spy verification (Guardrail #7 proof)

| # | Kịch bản | Cách kiểm tra | Kết quả mong đợi |
|---|----------|---------------|------------------|
| S1 | Excluded dish never reaches Layer 3 Gemini | Mock `RecommendationService._generate_justifications`, spy `candidates` đầu vào | `candidates` không chứa dish có allergen bị trừ |
| S2 | Both `GET /recommendations/personalized` and `POST /dishes/search-semantic` | Cùng spy trên 2 endpoint | Cả 2 đều 0 excluded dish trong Layer 3 input |

### 2.3. Tiêu chí mục tiêu vs kết quả thực nghiệm

| Tiêu chí | Mục tiêu | Kết quả đã chạy thực nghiệm | Ghi chú |
|----------|----------|----------------------------|---------|
| Allergen leakage rate | `0.0%` | **`0.0%` PASS** (`test_allergen_invariant.py` — 32/32 tests + Hypothesis fuzzing; xem Mục 9 & 10) | Verified (`0f7a4f0` → PA5 final) |

---

## 3. Resilience / Fault-Injection Test Matrix

Mục tiêu: **0 lỗi HTTP 500** khi AI/Gemini/Redis gặp sự cố.

### 3.1. Quick-Post (`POST /api/v1/ml/parse-dish-nlp`)

| # | Fault injected | Kết quả mong đợi | Test file |
|---|---------------|------------------|-----------|
| R1 | `GEMINI_API_KEY` rỗng / `None` | `503 Service Unavailable`, không crash | `test_api_ml.py` |
| R2 | Gemini `TimeoutError` | `503`, không crash | `test_api_ml.py` |
| R3 | Gemini trả về malformed JSON / schema lỗi | `503`, không crash | `test_api_ml.py` |
| R4 | Network error (SDK exception) | `503`, không crash | `test_api_ml.py` |
| R5 | Gemini `429` rate limit | `503`, không crash | `test_api_ml.py` |
| R6 | Fallback deterministic latency | `< 300ms` | `test_api_ml.py` |

### 3.2. Recommendations (`GET /recommendations/personalized` + `POST /dishes/search-semantic`)

| # | Fault injected | Kết quả mong đợi | Test file |
|---|---------------|------------------|-----------|
| R7 | `GEMINI_API_KEY` rỗng | `200 OK` + deterministic fallback justification | `test_api_recommendations.py` |
| R8 | Gemini timeout (`GEMINI_RECOMMENDATION_TIMEOUT_SECONDS=2.0`) | `200 OK` + fallback, `< 300ms` | `test_api_recommendations.py` |
| R9 | Gemini `429` rate limit | `200 OK` + fallback | `test_api_recommendations.py` |
| R10 | Gemini malformed schema / validation error | `200 OK` + fallback | `test_api_recommendations.py` |
| R11 | Redis degraded / unavailable | `200 OK`, bỏ qua cache, không crash | `test_api_recommendations.py` |
| R12 | Invalid/expired Bearer token (personalized) | `401 Unauthorized` | `test_api_recommendations.py` |
| R13 | `STORE_PARTNER` gọi personalized | `403 Forbidden` | `test_api_recommendations.py` |
| R14 | Optional auth trên semantic search (`OptionalUser` fail-closed) | Không gửi header → `200 OK`; token sai/hết hạn → `401 Unauthorized`; user bị khóa → `403 Forbidden` | `test_api_recommendations.py` |
| R15 | Invalid coordinates / radius / limit / blank query | `422 Unprocessable Entity` | `test_api_recommendations.py` |

### 3.3. Tiêu chí mục tiêu vs kết quả thực nghiệm

| Tiêu chí | Mục tiêu | Kết quả đã chạy thực nghiệm | Ghi chú |
|----------|----------|----------------------------|---------|
| Unhandled 500 under fault injection | `0` | **`0` PASS** (`test_api_ml.py` + `test_api_recommendations.py` — xem Mục 9.2–9.3) | Đã verify đầy đủ (`503` cho AI-1, `200` + `is_fallback: true` cho AI-2) |

---

## 4. SLA Benchmark Protocol

### 4.1. Ngưỡng SLA

| Metric | Ngưỡng mục tiêu | Cách đo | Môi trường |
|--------|----------------|---------|------------|
| Quick-Post P95 latency | `< 3.0s` | `RUN_LIVE_SLA=1` + real Gemini | UAT / staging |
| Recommendation P95 latency | `< 2.5s` | `RUN_LIVE_SLA=1` + real Gemini | UAT / staging |
| Deterministic fallback latency | `< 300ms` | Mocked Gemini, pytest CI | CI / local |
| Quick-Post fallback (mocked) | `< 300ms` | Mocked, pytest CI | CI / local |

### 4.2. Cách chạy SLA benchmark (opt-in)

```bash
# Backend, mock regression (CI, nhanh, không tốn quota)
cd backend
pytest tests/integration/test_api_ml.py tests/integration/test_api_recommendations.py -v

# Backend, live SLA (chỉ trong QA/UAT sign-off, tốn Gemini quota)
RUN_LIVE_SLA=1 pytest tests/integration/test_api_ml.py tests/integration/test_api_recommendations.py -v
```

### 4.3. Ghi lại số liệu

Số liệu P50/P95 được ghi vào bảng sau sau khi chạy thực nghiệm:

| Metric | P50 (ms) | P95 (ms) | Mục tiêu | Trạng thái |
|--------|----------|----------|----------|------------|
| Quick-Post (live Gemini) | Chưa có | Chưa có | `< 3000` | **Chưa chạy** |
| Recommendation (live Gemini) | Chưa có | Chưa có | `< 2500` | **Chưa chạy** |
| Fallback (mocked) | Chưa có | Chưa có | `< 300` | **Chưa chạy** |

---

## 5. Coverage Baseline và Kế hoạch đạt >= 80%

### 5.1. Công cụ coverage

- **Backend**: `pytest-cov==5.0.0` (đã bổ sung vào `backend/requirements.txt`)
- **Lệnh chạy**: `pytest tests/ --cov=app --cov-report=term-missing --cov-fail-under=80`
- **Frontend**: Vitest + `@vitest/coverage-v8` (đã được Thịnh thực hiện T001, chưa chạy trong phần 1)

### 5.2. Kế hoạch đạt coverage >= 80%

| Giai đoạn | Hành động | File liên quan | Trạng thái |
|---|---|---|---|
| 1 | Thêm `pytest-cov` vào `backend/requirements.txt` | `backend/requirements.txt` | ✅ Đã làm (T002) |
| 2 | Chạy `pytest tests/ --cov=app --cov-report=term-missing` để lấy baseline | — | ✅ Đã verify Part 3 (`91%`, 06/12/2026) |
| 3 | Xác định các file/service có coverage thấp (< 80%) | `app/services/`, `app/repositories/`, `app/api/` | ✅ Đã làm (6 modules dưới 80% ở baseline) |
| 4 | Viết unit/integration test bổ sung cho các gap coverage | `tests/unit/`, `tests/integration/` | ✅ Đã bổ sung (Phúc `c981bb2` + Tony `0f7a4f0`) |
| 5 | Chạy lại kiểm tra ngưỡng >= 80% (toàn bộ module) & >= 92% (tổng) | — | ✅ Đạt `94%` tổng, `0` module < 80% (xem Mục 10) |

### 5.3. Bảng coverage các module AI & Tổng kết `app/` (đo ngày 10/12/2026 — commit `0f7a4f0`)

| Module | Lines (Stmts) | Missed | Coverage | Ghi chú |
|---|---|---|---|---|
| `app/core/allergens.py` | 72 | 2 | 97% | Missing: `184, 187` |
| `app/repositories/recommendation_repo.py` | 83 | 9 | 89% | Missing: `68, 97, 188-202` |
| `app/services/recommendation_service.py` | 278 | 21 | 92% | Missing: `109-113, 261, ...` |
| `app/api/v1/endpoints/recommendations.py` | 21 | 2 | 90% | Missing: `91, 124` |
| `app/api/v1/endpoints/ml.py` | 29 | 0 | 100% | Tăng từ 72% → 100% (`test_ml_endpoint.py`) |
| `app/services/quick_post_service.py` | 324 | 31 | 90% | Missing: `120-122, 157-162, ...` |
| **TỔNG KẾT `app/`** | **4020** | **257** | **94%** | Đạt mục tiêu >= 80% & >= 92% (0 module < 80%) |

---

## 6. Test Data, Mock/Spy Strategy, Expected Results & Cách chạy test

### 6.1. Test data

- **Database**: SQLite in-memory (`sqlite+aiosqlite:///:memory:`) qua `backend/tests/conftest.py`, schema dựng từ `Base.metadata.create_all`.
- **Fixtures có sẵn**: `db_engine`, `db_session`, `override_get_db`, `client`, `store_partner`, `consumer`, `other_store_partner`, `active_user`.
- **Seed data cho Allergen Invariant**: Cửa hàng APPROVED, món ăn ACTIVE/SOLD_OUT/EXPIRED, pickup window active/expired, `EXPLICIT` & `INFERRED` allergens, `menu_items.base_allergens` legacy strings.

### 6.2. Mock / Spy strategy

| Thành phần | Mock/Spy | Mục đích |
|------------|----------|----------|
| `FakeGeminiClient` (test_api_ml.py) | Trả về `FakeResponse(parsed=...)` hoặc ném `Exception` | Giả lập Gemini không Crash, test 503 degradation |
| `_configured_gemini_adapter` override | `monkeypatch.setattr(..., lambda: None)` | Ép RecommendationService dùng fallback, không gọi real Gemini |
| `FakeGeminiRecommendationClient` (recommendation_service) | Spy `candidates` đầu vào Layer 3 | Proof 0 excluded dish tới Gemini (Guardrail #7) |
| Redis `get_redis()` | Degrade an toàn (`RedisError` → `None`) | Test resilience khi Redis không có |

### 6.3. Expected results (tóm tắt)

| Test file | Kết quả mong đợi |
|-----------|-----------------|
| `test_api_ml.py` | Tất cả test PASS, 0 lỗi 500 dưới fault injection |
| `test_api_recommendations.py` | Tất cả test PASS, RBAC 401/403, anonymous public, fallback 200 OK |
| `test_allergen_invariant.py` | **32/32 PASS** — `0.0%` allergen leakage (SQL Layer 1 + Spy Layer 3 + Hypothesis fuzzing) |

### 6.4. Cách chạy test

```bash
# Kích hoạt venv (Windows CMD)
cd backend
.venv\Scripts\activate

# Cài pytest-cov (nếu chưa có)
pip install -r requirements.txt

# Chạy toàn bộ test với coverage
pytest tests/ --cov=app --cov-report=term-missing --cov-fail-under=80 -v

# Chạy riêng test ML & Recommendations
pytest tests/integration/test_api_ml.py tests/integration/test_api_recommendations.py -v

# Chạy riêng Allergen Invariant (khi file tồn tại)
pytest tests/integration/test_allergen_invariant.py -v
```

---

## 7. Phân biệt Tiêu chí Mục tiêu vs Kết quả Đã Chạy Thực nghiệm

| Tiêu chí | Mục tiêu | Kết quả đã chạy thực nghiệm | Trạng thái |
|----------|----------|----------------------------|------------|
| Allergen leakage rate | `0.0%` | **`0.0%`** (`test_allergen_invariant.py` — 32/32 PASS) | **PASS** (xem Mục 9 & 10) |
| Unhandled 500 (ML fault injection) | `0` | **`0`** (`test_api_ml.py` — tất cả fault trả `503`) | **PASS** (xem Mục 9.2) |
| Unhandled 500 (Recs fault injection) | `0` | **`0`** (`test_api_recommendations.py` — fallback `200` + `is_fallback: true`) | **PASS** (xem Mục 9.2) |
| Quick-Post P95 SLA (live Gemini) | `< 3.0s` | `NOT MEASURED` trong CI (chỉ chạy opt-in `RUN_LIVE_SLA=1` ở UAT) | Opt-in UAT |
| Recommendation P95 SLA (live Gemini) | `< 2.5s` | `NOT MEASURED` trong CI (chỉ chạy opt-in `RUN_LIVE_SLA=1` ở UAT) | Opt-in UAT |
| Fallback latency (mocked CI) | `< 300ms` | **PASS `< 300ms`** (`test_parse_dish_nlp_fallback_latency_under_300ms`, `test_personalized_gemini_timeout_falls_back_200`) | **PASS** |
| Backend coverage | `>= 80%` | **`94%` tổng (`0` module `< 80%`)** (Mục 10.2) | **PASS** |
| Frontend Vitest suites | Pass 100% | **`19/19` files, `84/84` tests PASS** (cập nhật 14/12/2026; bao gồm R-03, R-04, R-09 & UAT regressions) | **PASS** |

> **Lưu ý minh bạch**: Mọi chỉ số `PASS` ở trên đều được đo thực tế trên test suite tự động (xem chi tiết từng giai đoạn tại Mục 9 và Mục 10). Riêng P95 live Gemini (`RUN_LIVE_SLA=1`) phụ thuộc quota mạng ngoài và không chạy trong CI hermetic.

---

## 8. Lịch triển khai (tham chiếu specs/007 tasks.md)

| Task | ID | Mô tả | Trạng thái |
|------|-----|-------|------------|
| T002 | [P] | Thêm `pytest-cov` vào `backend/requirements.txt` | ✅ Đã làm |
| T022 | [P] [US3] | Tạo `03_PA5_AI_Test_Plan.md` (Allergen matrix, fault-injection, SLA, coverage plan) | ✅ Đã làm (file này) |
| T023 | [P] [US3] | Implement `test_allergen_invariant.py` | ✅ Đã verify |
| T024 | [P] [US3] | Mở rộng `test_api_ml.py` fault-injection + SLA | ✅ Đã verify |
| T025 | [P] [US3] | Mở rộng `test_api_recommendations.py` fault-injection + SLA | ✅ Đã verify |
| T026 | [US3] | Chạy coverage `>= 80%`, ghi số liệu vào file này | ✅ Đã verify Part 3 |

---

*Tài liệu này được soạn theo phần 1 (01–02/12) của kế hoạch Tuần 7 PA5, EC5-06 của Đặng Thế Tony. Các phần chưa xác minh sẽ được bổ sung sau khi chạy test thực nghiệm.*

---

## 9. Tóm tắt Test Cases đã triển khai (Phần 2 — EC5-06)

### 9.1. File test mới

| File | Test cases | Mục tiêu |
|------|-----------|----------|
| `backend/tests/integration/test_allergen_invariant.py` | 31 test (bao gồm 1 Hypothesis property-based và 14 parameterized SQL cases) | Allergen Hard Invariant — 0.0% leakage |

Danh sách test trong `test_allergen_invariant.py`:
1. `test_sql_allergen_filter_excludes_explicit_and_inferred` — Layer 1 SQL loại trừ EXPLICIT + INFERRED
2. `test_sql_allergen_filter_excludes_base_allergens` — Layer 1 SQL loại trừ `menu_items.base_allergens`
3. `test_personalized_excludes_peanuts_explicit_and_inferred` — GET personalized, PEANUTS
4. `test_personalized_excludes_vietnamese_accented_and_unaccented` — `đậu phộng` / `dau phong`
5. `test_personalized_excludes_slang_lac` — `lạc` (slang)
6. `test_personalized_excludes_multi_allergen` — PEANUTS + EGGS + CRUSTACEANS
7. `test_personalized_composite_hai_san_expands_to_three` — Hải sản → 3 categories
8. `test_personalized_all_unsafe_catalog_returns_empty` — Tất cả unsafe → `[]`
9. `test_semantic_search_excludes_allergens` — POST semantic search, PEANUTS
10. `test_semantic_adversarial_query_still_excludes` — Query đối kháng chứa dị ứng bị trừ
11. `test_semantic_excludes_base_allergens` — FISH trong base_allergens
12. `test_spy_excluded_dish_never_reaches_layer3_personalized` — Spy: excluded dish không tới Layer 3
13. `test_spy_excluded_dish_never_reaches_layer3_semantic` — Spy: excluded dish không tới Layer 3 (semantic)
14. `test_hypothesis_fuzz_zero_allergen_leakage` — Hypothesis fuzzing random 1-4 EU FIC allergens
15. `test_normalize_allergens_covers_14_eu_fic` — 14 canonical names
16. `test_normalize_allergens_vietnamese_variants` — accented/unaccented/slang/composite
17. `test_expand_sql_exclusion_terms_no_unsafe_tokens` — SQL tokens an toàn
18–31. `test_sql_filter_covers_each_of_14_eu_allergens[...]` — từng 14 nhóm EU FIC được kiểm tra trực tiếp trên SQL candidate filtering

### 9.2. Test cases đã mở rộng (fault injection / resilience)

**`backend/tests/integration/test_api_ml.py`** (mới thêm):
- `test_parse_dish_nlp_missing_gemini_key_returns_503` — Missing API key → 503
- `test_parse_dish_nlp_provider_error_returns_503` — Generic provider error → 503
- `test_parse_dish_nlp_429_rate_limit_returns_503` — 429 rate limit → 503
- `test_parse_dish_nlp_timeout_returns_503` — Timeout → 503
- `test_parse_dish_nlp_network_error_returns_503` — Network error → 503
- `test_parse_dish_nlp_invalid_json_returns_503` — Malformed JSON/schema → 503
- `test_parse_dish_nlp_fallback_latency_under_300ms` — Fallback latency < 300ms

**`backend/tests/integration/test_api_recommendations.py`** (mới thêm):
- `test_personalized_missing_gemini_key_falls_back_200` — Missing key → 200 fallback
- `test_personalized_gemini_timeout_falls_back_200` — Timeout → 200 fallback, < 300ms
- `test_personalized_gemini_malformed_schema_falls_back_200` — Malformed schema → 200 fallback
- `test_personalized_gemini_429_falls_back_200` — 429 rate limit → 200 fallback
- `test_semantic_search_missing_gemini_falls_back_200` — Missing key → 200 fallback
- `test_semantic_search_gemini_error_falls_back_200` — Network error → 200 fallback
- `test_no_500_under_any_ai_fault` — Meta-test: không có endpoint nào trả 500

### 9.3. Kết quả PASS/FAIL thực tế

| Test file | Tổng số | PASS | FAIL | Ghi chú |
|-----------|---------|------|------|---------|
| `test_allergen_invariant.py` | 31 | 31 | 0 | PASS |
| `test_api_ml.py` | 27 | 27 | 0 | PASS |
| `test_api_recommendations.py` | 14 | 14 | 0 | PASS |
| 3 nhóm Part 2 targeted | 72 | 72 | 0 | PASS |
| Full backend suite | 541 | 541 | 0 | PASS; rerun cuối 541/541 |

Warning thực tế:
- `PytestWarning: Unknown config option: asyncio_default_fixture_loop_scope`
- Full suite rerun cuối: 94.12 giây.

Kết quả lịch sử từng phát hiện:
- `tests/integration/test_api_dishes.py::test_create_dish_grounds_menu_data_and_calculates_prices`
- Một run cũ nhận `rescue_price = 13500.00` thay vì `22500.00`.
- Commit `ae55980 fix(dish): keep rescue_price at -50% and rule_discount_price at -70% regardless of rush window` đã sửa pricing trước rerun hiện tại.
- Rerun hiện tại: test dish/pricing pass và toàn bộ backend suite pass 541/541.

### 9.4. Cách tái hiện test data

- Database: SQLite in-memory qua `backend/tests/conftest.py` (`db_engine`, `db_session`, `client`)
- Seed: `_seed_allergen_catalog()` tạo consumer + store APPROVED + 4 dishes (1 safe, 3 unsafe với EXPLICIT/INFERRED/base_allergens)
- Preferences: `_set_consumer_preferences()` thiết lập `excluded_allergens` cho consumer
- Auth: JWT access token qua `create_access_token(user.id)`

### 9.5. Cách chạy test

```bash
cd backend
.venv\Scripts\activate
pip install -r requirements.txt

# Chạy test Allergen Invariant (mới tạo)
pytest tests/integration/test_allergen_invariant.py -v

# Chạy test ML & Recommendations (mở rộng)
pytest tests/integration/test_api_ml.py tests/integration/test_api_recommendations.py -v

# Chạy toàn bộ backend suite với coverage
pytest tests/ --cov=app --cov-report=term-missing --cov-fail-under=80 -v
```

### 9.6. Các trường hợp chưa test được (phần 2)

| Trường hợp | Lý do |
|-----------|-------|
| Live SLA benchmark với real Gemini (`RUN_LIVE_SLA=1`) | Cần API key thực, tốn quota, chạy trong UAT |
| Coverage baseline số liệu thực tế | ✅ Đã đo Backend 91%; lệnh coverage JSON đã hoàn thành |
| Frontend Vitest coverage | ✅ Đã chạy; statements 34.89%, branches 35.64%, functions 33.07%, lines 35.62% |
| Benchmark P50/P95 Quick-Post live Gemini | NOT MEASURED — không gọi Gemini thật |
| Benchmark P50/P95 Recommendation live Gemini | NOT MEASURED — không gọi Gemini thật |
| Deterministic fallback latency P50/P95 | Không ghi P50/P95; test hiện tại chỉ assert mocked fallback `< 300ms` và đã PASS |

---

*Cập nhật Part 2: 2026-12-06 — Targeted 72/72 PASS; rerun full backend cuối cùng 541/541 PASS. Live Gemini benchmark vẫn NOT MEASURED.*

---

## Coverage Baseline – 05–06/12

> Đây là baseline thực tế trên HEAD hiện tại (06/12/2026). Dữ liệu được lấy từ rerun cuối: Backend `541 passed`; Frontend coverage từ Vitest V8. Không thay đổi source, test, package manifest, lockfile hoặc coverage config.

### 5.1 Backend Coverage Baseline

**Môi trường và cấu hình**

| Thuộc tính | Giá trị thực tế |
|---|---|
| Interpreter | `backend\.venv\Scripts\python.exe`, Python 3.11.9 |
| pytest | 8.2.2 |
| pytest-cov | 5.0.0 |
| coverage.py | 7.18.0 |
| Source | `app` qua `--cov=app` |
| Branch coverage | Không bật (`branch: False`) |
| Threshold cấu hình | Không có; coverage.py `fail_under=0.0`. Mục tiêu 80% chỉ được dùng để đánh giá |
| File config | Chỉ `backend/pyproject.toml`; không có pytest.ini, setup.cfg, .coveragerc hoặc tox.ini |

**Lệnh Backend coverage:**

```powershell
Set-Location C:\EcoBite\backend
.\.venv\Scripts\python.exe -m pytest tests/ --cov=app --cov-report=term-missing --cov-report=json:coverage.json
```

**Kết quả rerun:** 541 tests pass, 0 fail, 3 warnings. Coverage: **91%**, 4,020 statements, 344 missing lines.

**Per-file Backend coverage**

| Module/File | Statements | Missing | Coverage | Missing lines |
|---|---:|---:|---:|---|
| `app/__init__.py` | 0 | 0 | 100% | — |
| `app/api/__init__.py` | 0 | 0 | 100% | — |
| `app/api/deps.py` | 82 | 15 | 82% | 47, 50, 51, 55, 120, 121, 132, 140, 141, 147, 148, 149, 150, 151, 155 |
| `app/api/v1/__init__.py` | 0 | 0 | 100% | — |
| `app/api/v1/endpoints/__init__.py` | 0 | 0 | 100% | — |
| `app/api/v1/endpoints/auth.py` | 43 | 9 | 79% | 24, 28, 51, 52, 64, 70, 71, 76, 91 |
| `app/api/v1/endpoints/dishes.py` | 22 | 3 | 86% | 50, 61, 73 |
| `app/api/v1/endpoints/gamification.py` | 24 | 0 | 100% | — |
| `app/api/v1/endpoints/menu.py` | 20 | 0 | 100% | — |
| `app/api/v1/endpoints/ml.py` | 29 | 8 | 72% | 59, 60, 64, 65, 69, 70, 74, 75 |
| `app/api/v1/endpoints/orders.py` | 38 | 2 | 95% | 46, 145 |
| `app/api/v1/endpoints/payments.py` | 29 | 1 | 97% | 27 |
| `app/api/v1/endpoints/recommendations.py` | 21 | 2 | 90% | 91, 124 |
| `app/api/v1/endpoints/reviews.py` | 18 | 1 | 94% | 40 |
| `app/api/v1/endpoints/stores.py` | 37 | 0 | 100% | — |
| `app/api/v1/endpoints/users.py` | 26 | 4 | 85% | 44, 45, 54, 99 |
| `app/api/v1/router.py` | 14 | 0 | 100% | — |
| `app/core/__init__.py` | 0 | 0 | 100% | — |
| `app/core/allergens.py` | 72 | 2 | 97% | 184, 187 |
| `app/core/config.py` | 103 | 18 | 83% | 21, 22, 23, 24, 25, 26, 131, 132, 133, 134, 158, 159, 160, 161, 162, 163, 200, 205 |
| `app/core/logging.py` | 10 | 0 | 100% | — |
| `app/core/redis.py` | 51 | 1 | 98% | 106 |
| `app/core/security.py` | 22 | 0 | 100% | — |
| `app/db/__init__.py` | 0 | 0 | 100% | — |
| `app/db/base.py` | 5 | 0 | 100% | — |
| `app/db/seed.py` | 115 | 12 | 90% | 1199, 1200, 1201, 1202, 1203, 1204, 1213, 1216, 1771, 1772, 1773, 1777 |
| `app/db/session.py` | 15 | 6 | 60% | 36, 37, 38, 39, 40, 41 |
| `app/main.py` | 37 | 4 | 89% | 34, 40, 41, 94 |
| `app/models/__init__.py` | 9 | 0 | 100% | — |
| `app/models/dish.py` | 46 | 0 | 100% | — |
| `app/models/gamification.py` | 48 | 0 | 100% | — |
| `app/models/interaction.py` | 41 | 0 | 100% | — |
| `app/models/menu_item.py` | 37 | 0 | 100% | — |
| `app/models/order.py` | 102 | 6 | 94% | 237, 238, 243, 249, 255, 261 |
| `app/models/store.py` | 40 | 2 | 95% | 38, 39 |
| `app/models/user.py` | 49 | 0 | 100% | — |
| `app/repositories/__init__.py` | 5 | 0 | 100% | — |
| `app/repositories/dish_repo.py` | 58 | 20 | 66% | 21, 22, 23, 24, 25, 35, 44, 45, 54, 55, 56, 57, 58, 59, 60, 61, 84, 144, 164, 167 |
| `app/repositories/gamification_repo.py` | 70 | 4 | 94% | 66, 120, 193, 194 |
| `app/repositories/menu_repo.py` | 33 | 2 | 94% | 83, 84 |
| `app/repositories/order_repo.py` | 89 | 8 | 91% | 124, 185, 229, 232, 274, 277, 309, 312 |
| `app/repositories/payment_repo.py` | 41 | 20 | 51% | 69, 70, 74, 88, 98, 99, 113, 118, 119, 139, 141, 142, 144, 145, 147, 148, 149, 151, 153, 175 |
| `app/repositories/preference_repo.py` | 28 | 1 | 96% | 70 |
| `app/repositories/qr_token_repo.py` | 44 | 4 | 91% | 42, 65, 70, 71 |
| `app/repositories/recommendation_repo.py` | 83 | 9 | 89% | 68, 97, 188, 189, 190, 191, 193, 201, 202 |
| `app/repositories/review_repo.py` | 46 | 1 | 98% | 74 |
| `app/repositories/store_repo.py` | 80 | 8 | 90% | 39, 40, 157, 161, 162, 164, 173, 174 |
| `app/repositories/user_repo.py` | 15 | 1 | 93% | 14 |
| `app/schemas/__init__.py` | 12 | 0 | 100% | — |
| `app/schemas/dish.py` | 92 | 3 | 97% | 92, 126, 131 |
| `app/schemas/gamification.py` | 60 | 0 | 100% | — |
| `app/schemas/interaction.py` | 32 | 0 | 100% | — |
| `app/schemas/menu_item.py` | 33 | 0 | 100% | — |
| `app/schemas/nlp.py` | 67 | 0 | 100% | — |
| `app/schemas/order.py` | 105 | 0 | 100% | — |
| `app/schemas/payment.py` | 28 | 0 | 100% | — |
| `app/schemas/recommendation.py` | 40 | 0 | 100% | — |
| `app/schemas/store.py` | 57 | 0 | 100% | — |
| `app/schemas/token.py` | 23 | 0 | 100% | — |
| `app/schemas/user.py` | 38 | 4 | 89% | 23, 47, 48, 49 |
| `app/schemas/user_preference.py` | 66 | 5 | 92% | 23, 29, 46, 106, 113 |
| `app/services/__init__.py` | 6 | 0 | 100% | — |
| `app/services/allergen_filter_service.py` | 36 | 2 | 94% | 46, 73 |
| `app/services/auth.py` | 37 | 10 | 73% | 48, 49, 50, 56, 57, 58, 68, 70, 71, 75 |
| `app/services/discovery.py` | 37 | 0 | 100% | — |
| `app/services/dish_service.py` | 128 | 7 | 95% | 90, 108, 139, 153, 253, 277, 278 |
| `app/services/gamification_service.py` | 65 | 2 | 97% | 52, 134 |
| `app/services/menu_service.py` | 33 | 1 | 97% | 81 |
| `app/services/order_service.py` | 254 | 43 | 83% | 63, 77, 184, 190, 191, 200, 289, 290, 291, 292, 293, 294, 339, 340, 345, 346, 351, 353, 355, 356, 358, 370, 376, 384, 392, 400, 401, 405, 406, 407, 411, 412, 419, 436, 472, 481, 488, 498, 504, 526, 539, 615, 630 |
| `app/services/payment_service.py` | 157 | 22 | 86% | 67, 80, 87, 98, 107, 109, 176, 231, 232, 241, 242, 264, 265, 344, 345, 350, 412, 413, 418, 439, 440, 445 |
| `app/services/qr_service.py` | 110 | 14 | 87% | 100, 114, 115, 125, 135, 136, 143, 192, 193, 194, 195, 196, 253, 259 |
| `app/services/quick_post_service.py` | 324 | 31 | 90% | 120, 121, 122, 157, 158, 159, 160, 161, 162, 185, 186, 191, 195, 197, 203, 204, 212, 213, 214, 218, 226, 285, 315, 328, 330, 371, 372, 593, 703, 793, 855 |
| `app/services/recommendation_service.py` | 278 | 22 | 92% | 109, 110, 111, 112, 113, 261, 295, 307, 373, 377, 412, 416, 439, 440, 441, 442, 451, 516, 517, 641, 643, 653 |
| `app/services/review_service.py` | 47 | 4 | 91% | 122, 123, 124, 128 |
| `app/services/store_service.py` | 46 | 0 | 100% | — |
| `app/services/user.py` | 12 | 0 | 100% | — |

**Modules dưới 80%**

| Module/File | Coverage | Target | Status | Test gap | Priority |
|---|---:|---:|---|---|---|
| `app/api/v1/endpoints/auth.py` | 79% | 80% | BELOW TARGET | Invalid credentials, refresh type/subject, inactive-user branches | HIGH |
| `app/api/v1/endpoints/ml.py` | 72% | 80% | BELOW TARGET | Quick-Post HTTP exception-to-response mappings | HIGH |
| `app/db/session.py` | 60% | 80% | BELOW TARGET | Rollback and session-close exception lifecycle | MEDIUM |
| `app/repositories/dish_repo.py` | 66% | 80% | BELOW TARGET | Atomic decrement, insufficient stock and batch persistence branches | HIGH |
| `app/repositories/payment_repo.py` | 51% | 80% | BELOW TARGET | Repository lookup/create/verify branches and transaction results | HIGH |
| `app/services/auth.py` | 73% | 80% | BELOW TARGET | Invalid credentials, refresh type/subject, inactive-user branches | HIGH |

### 5.2 Frontend Coverage Baseline

**Môi trường và cấu hình**

| Thuộc tính | Giá trị thực tế |
|---|---|
| Thư mục | `frontend` |
| Node.js / npm | v24.18.0 / 11.16.0 |
| Vitest | 5.1.1 |
| Coverage provider | V8, `@vitest/coverage-v8` 5.1.1 |
| Include | `src/**/*.{ts,tsx}` |
| Exclude | `src/**/*.d.ts`, `src/app/**/layout.tsx` |
| Reporters | `text`, `json-summary`, `html` |
| Threshold | Không cấu hình |

**Lệnh Frontend coverage:**

```powershell
Set-Location C:\EcoBite\frontend
npm run test:coverage
```

**Kết quả:** 13 test files, 49 tests pass. Statements **34.89%**; Branches **35.64%**; Functions **33.07%**; Lines **35.62%**.

| File | Statements | Branches | Functions | Lines | Target | Status | Priority |
|---|---:|---:|---:|---:|---:|---|---|
| `frontend/src/app/admin/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/app/green-points/page.tsx` | 78.68% | 79.20% | 73.91% | 80.00% | 80% | PASS | LOW |
| `frontend/src/app/login/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/app/orders/page.tsx` | 40.47% | 49.05% | 23.40% | 41.88% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/app/orders/vnpay-return/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/app/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/app/payment/vnpay-return/page.tsx` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | HIGH |
| `frontend/src/app/profile/preferences/page.tsx` | 0.00% | 100.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/app/register/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/app/store/dishes/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/app/store/menu/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/app/store/onboard/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/app/store/verify-qr/page.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/components/auth/AuthGuard.tsx` | 90.47% | 92.30% | 100.00% | 90.47% | 80% | PASS | HIGH |
| `frontend/src/components/CountdownTimer.tsx` | 75.00% | 28.57% | 66.66% | 78.57% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/DishCard.tsx` | 72.72% | 73.68% | 66.66% | 72.72% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/OrderModal.tsx` | 78.84% | 61.90% | 70.00% | 81.63% | 80% | PASS | MEDIUM |
| `frontend/src/components/preferences/AllergenPreferencesForm.tsx` | 90.76% | 78.94% | 77.27% | 92.06% | 80% | PASS | HIGH |
| `frontend/src/components/quick-post/AllergenBadge.tsx` | 100.00% | 90.00% | 100.00% | 100.00% | 80% | PASS | HIGH |
| `frontend/src/components/quick-post/QuickPostDraftEditor.tsx` | 62.37% | 72.46% | 59.18% | 66.66% | 80% | BELOW TARGET | HIGH |
| `frontend/src/components/quick-post/VoiceQuickPostPanel.tsx` | 49.09% | 48.83% | 40.00% | 50.94% | 80% | BELOW TARGET | HIGH |
| `frontend/src/components/radar/DynamicRadarMap.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/radar/RadarMap.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/recommendations/SmartRecommendationsCarousel.tsx` | 87.50% | 71.69% | 85.71% | 87.50% | 80% | PASS | HIGH |
| `frontend/src/components/ReviewModal.tsx` | 91.07% | 89.74% | 78.57% | 90.90% | 80% | PASS | MEDIUM |
| `frontend/src/components/search/SemanticSearchBar.tsx` | 75.00% | 68.57% | 75.00% | 75.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/ui/Badge.tsx` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | LOW |
| `frontend/src/components/ui/BottomNavigation.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/ui/Button.tsx` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | LOW |
| `frontend/src/components/ui/Card.tsx` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | LOW |
| `frontend/src/components/ui/Input.tsx` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/components/ui/Modal.tsx` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | LOW |
| `frontend/src/components/ui/Navbar.tsx` | 84.61% | 92.85% | 88.88% | 86.48% | 80% | PASS | LOW |
| `frontend/src/components/ui/Toast.tsx` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | LOW |
| `frontend/src/hooks/useGeolocation.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/hooks/useVoiceRecorder.ts` | 72.90% | 66.66% | 87.50% | 73.68% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/lib/allergens.ts` | 72.72% | 40.00% | 50.00% | 70.00% | 80% | BELOW TARGET | HIGH |
| `frontend/src/lib/api-client.ts` | 16.27% | 14.28% | 25.00% | 15.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/lib/utils.ts` | 75.00% | 62.50% | 100.00% | 90.00% | 80% | PASS | LOW |
| `frontend/src/providers/QueryProvider.tsx` | 0.00% | 100.00% | 0.00% | 0.00% | 80% | BELOW TARGET | LOW |
| `frontend/src/services/auth.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | HIGH |
| `frontend/src/services/discovery.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/services/dish.service.ts` | 0.00% | 100.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/services/gamification.service.ts` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | MEDIUM |
| `frontend/src/services/menu.service.ts` | 0.00% | 100.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/services/ml.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | HIGH |
| `frontend/src/services/order.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/services/payment.service.ts` | 100.00% | 50.00% | 100.00% | 100.00% | 80% | PASS | HIGH |
| `frontend/src/services/preference.service.ts` | 0.00% | 100.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/services/radar.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/services/recommendation.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | HIGH |
| `frontend/src/services/review.service.ts` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | MEDIUM |
| `frontend/src/services/store.service.ts` | 0.00% | 0.00% | 0.00% | 0.00% | 80% | BELOW TARGET | MEDIUM |
| `frontend/src/types/api.ts` | 100.00% | 100.00% | 100.00% | 100.00% | 80% | PASS | LOW |

### 5.3 Summary

| Nền tảng | Tổng coverage | Modules/Files >=80% | Modules/Files dưới 80% | Kết luận |
|---|---:|---:|---:|---|
| Backend | 91% statements/lines | 64 | 6 | Đạt mục tiêu tổng 80% |
| Frontend | Statements 34.89%; lines 35.62% | 19 | 35 | Chưa đạt 80% tổng thể; có nhiều file không đo hoặc dưới 80% |

### 5.4 Execution Results

| Command | Result | Details |
|---|---|---|
| `backend\.venv\Scripts\python.exe -m pytest tests/ -v` | PASS | 541 passed, 0 failed, 3 warnings, 94.12 giây |
| `backend\.venv\Scripts\python.exe -m pytest tests/ --cov=app --cov-report=term-missing --cov-report=json:coverage.json` | PASS | 541 passed, 0 failed, 3 warnings; Backend coverage 91% |
| `npm run type-check` | PASS | TypeScript noEmit exit 0 |
| `npm run lint` | PASS | No ESLint warnings or errors |
| `npm run test` | PASS | 13 test files, 49 tests passed |
| `npm run test:coverage` | PASS | V8 provider hoạt động; statements 34.89%, branches 35.64%, functions 33.07%, lines 35.62% |
| `npm run build` | PASS | Next.js production build thành công |

**Warnings còn lại**

- Backend: unknown pytest config `asyncio_default_fixture_loop_scope` và RuntimeWarning liên quan AsyncMock chưa awaited.
- Frontend: config-loader warning ESM/CommonJS và cảnh báo `Not implemented: navigation to another Document`; test vẫn pass.
- QR latency benchmark từng vượt 2.0 giây ở một lần run; rerun isolated PASS và rerun full Backend cuối cùng PASS 541/541.
- npm ci báo 16 dependency vulnerabilities (10 moderate, 4 high, 2 critical); không chạy `npm audit fix --force`.

### 5.5 Limitations

- Backend coverage là line/statement coverage; branch coverage không được bật.
- Không dùng live Gemini/network latency làm baseline production.
- Frontend 49 test pass nhưng tổng coverage 34.89–35.62%; nhiều route và service dưới 80%.
- Coverage report phản ánh test environment SQLite/ASGI/mock providers, không thay thế staging hoặc production.
- QR latency benchmark là local environment evidence, không phải production SLA.

*Cập nhật cuối: 2026-12-06 — EC5-06 Part 2 và Part 3 đã được rerun trên HEAD hiện tại và ghi nhận bằng output thực tế.*

---

## 10. Final Coverage Gate – 10/12/2026 (PA5 Week 8)

> **Ngày đo**: `2026-12-10` | **Branch**: `qa/pa5-uat-signoff-and-final-gate` | **Commit**: `0f7a4f0`
> Baseline ngày `05–06/12` ở trên được giữ nguyên làm mốc so sánh lịch sử.

### 10.1. Trạng thái Review PR liên quan

| PR / Branch | Chủ sở hữu | Trạng thái | Phạm vi & Kiểm tra |
|---|---|---|---|
| `chore/pa5-docker-e2e-and-be-cov` | Phúc | **Đã merge** vào `dev` (`c981bb2`) và `main` (`e7ee0ed`) | Chỉ thêm/mở rộng unit test (`test_dish_repo.py`, `test_payment_repo.py`, `test_order_service.py`). Không làm yếu assertion, không skip/xóa test, không sửa dependency/config. |
| `test/pa5-fe-coverage-and-uat-polish` | Thịnh | **Chưa tồn tại trên `origin` / Chưa merge** | Không nằm trong `dev`, `main`, hoặc `qa/pa5-uat-signoff-and-final-gate`. Coverage Frontend bên dưới phản ánh code đã tích hợp hiện tại. |

### 10.2. Backend Final Coverage (Commit `0f7a4f0`)

- **Lệnh đo coverage**: `.\.venv\Scripts\python.exe -m pytest tests/ --cov=app --cov-report=term-missing -q`
- **Tổng hợp Coverage**: **94%** (`4,020` statements, `3,763` covered, `257` missed) — **Đạt mục tiêu >= 92%** (tăng từ 91% lên 94%).
- **Kết quả Test**:
  - Chạy với `--cov=app`: **619 passed, 1 failed, 0 skipped** (2 warnings). Test fail: `tests/integration/test_api_orders.py::test_verify_qr_latency_benchmark` (`max=2679.69ms > 2000ms` do overhead của coverage tracing kết hợp timeout kết nối Redis local chưa khởi động).
  - Chạy không `--cov` (`.\.venv\Scripts\python.exe -m pytest tests/ -q`): **620 passed, 0 failed, 0 skipped** (3 warnings, `187.15s`). Chạy riêng `test_verify_qr_latency_benchmark` PASS trong `8.06s`.
  - Test Allergen (`tests/integration/test_allergen_invariant.py` sau khi gộp từ `tests/test_allergen_invariant.py`): **32 passed, 0 failed**.

**Các module từng dưới 80% ở baseline (06/12) sau khi bổ sung test:**

| Module | Baseline (06/12) | Final (10/12) | Stmts / Miss | Missing lines | Trạng thái |
|---|---|---|---|---|---|
| `app/api/v1/endpoints/auth.py` | 79% | **95%** | 43 / 2 | `28, 76` | PASS (>= 80%) |
| `app/services/auth.py` | 73% | **100%** | 37 / 0 | — | PASS (>= 80%) |
| `app/api/v1/endpoints/ml.py` | 72% | **100%** | 29 / 0 | — | PASS (>= 80%) |
| `app/db/session.py` | 60% | **100%** | 15 / 0 | — | PASS (>= 80%) |
| `app/repositories/dish_repo.py` | 66% | **100%** | 58 / 0 | — | PASS (>= 80%) |
| `app/repositories/payment_repo.py` | 51% | **100%** | 41 / 0 | — | PASS (>= 80%) |

- **Modules dưới 80% hiện tại**: **0 module** (module thấp nhất là `app/api/deps.py` ở `82%` và `app/core/config.py` ở `83%`).

### 10.3. Frontend Final Coverage (Commit `0f7a4f0`)

- **Lệnh đo**: `npm run test:coverage` (từ `frontend/`)
- **Provider thực tế**: `v8` (`@vitest/coverage-v8` `5.1.1`, Vitest `5.1.1`)
- **Kết quả Test**: **13 test files passed (13), 49 tests passed (49), 0 failed, 0 skipped** (`12.13s`).
- **Tổng hợp Coverage**:
  - Statements: **34.89%**
  - Branches: **35.64%**
  - Functions: **33.07%**
  - Lines: **35.62%**
- **Trạng thái**: **Chưa đạt >= 80% tổng thể** (19 files >= 80%, 35 files < 80% hoặc 0% — xem chi tiết từng file tại Mục 5.2). PR `test/pa5-fe-coverage-and-uat-polish` của Thịnh chưa merge nên chưa có thay đổi mới về Frontend coverage.

**Tổng hợp Test Gaps & Priority còn lại (Frontend):**

| Nhóm file | Số file < 80% | Coverage hiện tại | Test gap chính | Priority |
|---|---|---|---|---|
| `src/services/*.ts` (trừ gamification, payment, review) | 10 | 0.00% | Thiếu unit test mock `api-client` cho `auth`, `ml`, `recommendation`, `order`, `store`, `dish`, `menu`, `discovery`, `preference`, `radar` | HIGH |
| `src/components/quick-post/QuickPostDraftEditor.tsx`, `VoiceQuickPostPanel.tsx` | 2 | 49.09%–62.37% | Thiếu test nhánh ghi âm, upload lỗi, chỉnh sửa draft | HIGH |
| `src/lib/allergens.ts`, `src/lib/api-client.ts` | 2 | 16.27%–72.72% | Thiếu test token refresh interceptor 401 và chuẩn hóa dị ứng | HIGH |
| `src/app/**/page.tsx` & `src/hooks/useGeolocation.ts` | 15 | 0.00%–78.68% | Các page App Router (`login`, `register`, `store/*`, `orders`, `admin`, `page.tsx`) và hook định vị | MEDIUM / LOW |
| `src/components/search/SemanticSearchBar.tsx`, `DishCard.tsx`, `CountdownTimer.tsx`, `radar/*`, `ui/Input.tsx`, `ui/BottomNavigation.tsx`, `providers/QueryProvider.tsx` | 6 | 0.00%–75.00% | Thiếu render/interaction test cho các UI component phụ trợ | LOW |

### 10.4. Tóm tắt Gate & Hạn chế

- **Backend**: Đạt **94%** tổng coverage (`>= 92%`), **0 module < 80%**, **620/620 passed** ở mốc `0f7a4f0` (lưu ý `test_verify_qr_latency_benchmark` nhạy cảm với `--cov` tracing overhead khi không có Redis server local); **rerun hậu UAT & Drift Alignment (`14/12/2026`) đạt `710/710` passed** (`ruff` + `mypy` 0 lỗi).
- **Frontend**: Ở mốc `0f7a4f0` có `49/49` tests (`34.89%–35.62%`); **rerun hậu UAT & Drift Alignment (`14/12/2026`) đạt `19/19` files, `84/84` tests PASS**, `npm run lint`, `npm run type-check`, `npm run build` (`17/17` routes) đều exit `0`.
