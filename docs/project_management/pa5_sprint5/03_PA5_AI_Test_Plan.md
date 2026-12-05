# PA5 AI Test Plan — AI Safety, Resilience, SLA Benchmarks & Coverage (Tuần 7 PA5)

**Dự án**: EcoBite - Nền tảng Giải cứu Thực phẩm Thông minh
**Nhóm**: Group 05 — HCMUS CS300 Kỹ nghệ Phần mềm
**Vai trò chủ trì**: Đàng Thế Tony (QA Lead, EC5-06)
**Reviewer**: Phùng Quốc Huy (PM)
**Trạng thái**: Draft — chờ chạy test thực nghiệm để điền số liệu
**Liên kết**: [`specs/007-ai-frontend-suite-and-golive/tasks.md`](../../../../specs/007-ai-frontend-suite-and-golive/tasks.md), [`specs/006-ai-smart-recommendation-search/tasks.md`](../../../../specs/006-ai-smart-recommendation-search/tasks.md)

---

## 1. Scope, Mục tiêu, Phạm vi kiểm thử & Test Strategy

### 1.1. Phạm vi (Scope)

| Phần | Bao gồm | Không bao gồm |
|------|---------|---------------|
| **Backend AI-1** | `POST /api/v1/ml/parse-dish-nlp` (Quick-Post) — resilience, SLA, 503 degradation | Không test real Gemini API trong CI (mock) |
| **Backend AI-2** | `GET /recommendations/personalized`, `POST /dishes/search-semantic` — Allergen Hard Invariant, resilience, SLA | Không test real Gemini API trong CI |
| **Backend Core** | Todos endpoint đã có (auth, stores, dishes, orders, payments, reviews, gamification) — coverage regression | Không sửa module production ngoài phạm vi QA |
| **Frontend** | Vitest scope cho `src/services/**`, `src/hooks/**`, `src/lib/**`, `quick-post/**`, `recommendations/**`, `search/**`, `preferences/**` | Không triển khai Vitest trong phần 1 (chưa có test runner) |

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
| Allergen leakage rate | `0.0%` | **Chưa có số liệu** (chưa chạy `test_allergen_invariant.py`) | File test chưa tồn tại, sẽ tạo trong T023 (phần 2) |

---

## 3. Resilience / Fault-Injection Test Matrix

Mục tiêu: **0 lỗi HTTP 500** khi AI/Gemini/Redeis gặp sự cố.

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
| R14 | Anonymous semantic search (no auth) | `200 OK` (fail-closed optional auth) | `test_api_recommendations.py` |
| R15 | Invalid coordinates / radius / limit / blank query | `422 Unprocessable Entity` | `test_api_recommendations.py` |

### 3.3. Tiêu chí mục tiêu vs kết quả thực nghiệm

| Tiêu chí | Mục tiêu | Kết quả đã chạy thực nghiệm | Ghi chú |
|----------|----------|----------------------------|---------|
| Unhandled 500 under fault injection | `0` | **Chưa có số liệu** | Các test file resilience chưa được mở rộng đầy đủ (T024, T025) |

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
|-----------|-----------|----------------|------------|
| 1 | Thêm `pytest-cov` vào `backend/requirements.txt` | `backend/requirements.txt` | ✅ Đã làm (T002) |
| 2 | Chạy `pytest tests/ --cov=app --cov-report=term-missing` để lấy baseline | — | Đang làm (Verification) |
| 3 | Xác định các file/service có coverage thấp (< 80%) | `app/services/`, `app/repositories/`, `app/api/` | Chưa làm |
| 4 | Viết unit test bổ sung cho các gap coverage | `tests/unit/`, `tests/integration/` | Chưa làm (T026) |
| 5 | Chạy lại cho đến khi `--cov-fail-under=80` pass | — | Chưa làm (T026) |

### 5.3. Bảng coverage baseline (sẽ điền sau khi chạy)

| Module | Lines | Missed | Coverage | Ghi chú |
|--------|-------|--------|----------|---------|
| `app/core/allergens.py` | Chưa có | Chưa có | Chưa có | — |
| `app/repositories/recommendation_repo.py` | Chưa có | Chưa có | Chưa có | — |
| `app/services/recommendation_service.py` | Chưa có | Chưa có | Chưa có | — |
| `app/api/v1/endpoints/recommendations.py` | Chưa có | Chưa có | Chưa có | — |
| `app/api/v1/endpoints/ml.py` | Chưa có | Chưa có | Chưa có | — |
| `app/services/quick_post_service.py` | Chưa có | Chưa có | Chưa có | — |
| **TỔNG KẾT `app/`** | Chưa có | Chưa có | **Chưa có** | Mục tiêu >= 80% |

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
| `test_allergen_invariant.py` | **Chưa tồn tại** — sẽ tạo trong T023 (phần 2) |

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

## 7. Phân biệt Tiêu chí Mục tiêu vs Kết quả Đã Chạy Thực Teszt

| Tiêu chí | Mục tiêu | Kết quả đã chạy thực nghiệm | Trạng thái |
|----------|----------|----------------------------|------------|
| Allergen leakage rate | `0.0%` | **Chưa có số liệu** | File `test_allergen_invariant.py` chưa tồn tại (T023, phần 2) |
| Unhandled 500 (ML fault injection) | `0` | **Chưa có số liệu** | `test_api_ml.py` cần mở rộng (T024, phần 2) |
| Unhandled 500 (Recs fault injection) | `0` | **Chưa có số liệu** | `test_api_recommendations.py` cần mở rộng (T025, phần 2) |
| Quick-Post P95 SLA | `< 3.0s` | **Chưa có số liệu** | Cần `RUN_LIVE_SLA=1` trong UAT |
| Recommendation P95 SLA | `< 2.5s` | **Chưa có số liệu** | Cần `RUN_LIVE_SLA=1` trong UAT |
| Fallback latency | `< 300ms` | **Chưa có số liệu** | Cần chạy test mocked |
| Backend coverage | `>= 80%` | **Chưa có số liệu** | Cần chạy `pytest --cov=app` |

> **Lưu ý quan trọng**: Tất cả mục tiêu ở trên là **ngưỡng kế hoạch**, Chưa phải số liệu đã được chứng minh bằng test thực nghiệm. Việc điền số liệu thực sẽ diễn ra sau khi các file test (`test_allergen_invariant.py`, mở rộng `test_api_ml.py`, `test_api_recommendations.py`) được triển khai và chạy trong T023–T026 (phần 2 của Tuần 7).

---

## 8. Lịch triển khai (tham chiếu specs/007 tasks.md)

| Task | ID | Mô tả | Trạng thái |
|------|-----|-------|------------|
| T002 | [P] | Thêm `pytest-cov` vào `backend/requirements.txt` | ✅ Đã làm |
| T022 | [P] [US3] | Tạo `03_PA5_AI_Test_Plan.md` (Allergen matrix, fault-injection, SLA, coverage plan) | ✅ Đã làm (file này) |
| T023 | [P] [US3] | Implement `test_allergen_invariant.py` | ✅ Đã verify |
| T024 | [P] [US3] | Mở rộng `test_api_ml.py` fault-injection + SLA | ✅ Đã verify |
| T025 | [P] [US3] | Mở rộng `test_api_recommendations.py` fault-injection + SLA | ✅ Đã verify |
| T026 | [US3] | Chạy coverage `>= 80%`, ghi số liệu vào file này | ⏳ Phần 2 |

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
| Full backend suite | 524 | 523 | 1 | FAIL do một test pricing ngoài scope |

Warning thực tế:
- `PytestWarning: Unknown config option: asyncio_default_fixture_loop_scope`
- Full suite duration: 275.15 giây.

Lỗi ngoài scope phát hiện:
- `tests/integration/test_api_dishes.py::test_create_dish_grounds_menu_data_and_calculates_prices`
- Kết quả: `rescue_price` = `13500.00`, expected = `22500.00`.
- `rule_discount_price` = `13500.00` là giá rule 30%.
- Nguyên nhân cần xác nhận: logic trong `DishService.calculate_time_shifted_discount()` và `_build_dish()` phụ thuộc thời gian chạy; việc tạo món trong khung giờ chót hiện có thể ghi giá rush vào field `rescue_price`.
- Phạm vi đã dừng: không sửa production dish/pricing vì EC5-06 Part 2 chỉ ràng buộc AI Safety/Resilience/Coverage.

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
| Coverage baseline số liệu thực tế | Chưa chạy coverage gate `--cov-fail-under=80` trong phiên xác minh này |
| Frontend Vitest coverage | Chưa có test runner frontend (phần khác) |
| Benchmark P50/P95 Quick-Post live Gemini | NOT MEASURED — không gọi Gemini thật |
| Benchmark P50/P95 Recommendation live Gemini | NOT MEASURED — không gọi Gemini thật |
| Deterministic fallback latency P50/P95 | Không ghi P50/P95; test hiện tại chỉ assert mocked fallback `< 300ms` và đã PASS |

---

*Cập nhật cuối cùng: 2026-12-05 — Phần 2 (EC5-06) đã triển khai và verify targeted tests. Targeted 72/72 PASS; toàn bộ suite 523/524 PASS, với một failure pricing ngoài scope; coverage và live Gemini benchmark chưa đo.*