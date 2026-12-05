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

---

## Coverage Baseline – 05–06/12

> Đây là số liệu đo trong phiên Part 3; mục này thay thế các placeholder coverage ở những phần trên. Không có dependency, source code, test, hay coverage config nào được sửa trong quá trình đo.

### 5.1 Backend Coverage Baseline

**Môi trường và cấu hình**

| Thuộc tính | Giá trị đo/kiểm tra |
|---|---|
| Interpreter | `backend\.venv\Scripts\python.exe`, Python 3.11.9 |
| pytest | 8.2.2 |
| pytest-cov | 5.0.0 |
| coverage.py | 7.18.0 |
| Coverage source | `app`, theo CLI `--cov=app` |
| Branch coverage | Không bật (`branch: False`) |
| Threshold cấu hình | Không có; coverage.py `fail_under=0.0`. Mục tiêu dự án 80% là tiêu chí đánh giá, không phải gate của lệnh |
| Omit/include và exclusions riêng | Không cấu hình. Coverage.py mặc định loại các dòng `pragma: no cover`, `TYPE_CHECKING`, và ellipsis theo `exclude_list` mặc định |
| Config files | Không có `pytest.ini`, `setup.cfg`, `.coveragerc`, `tox.ini`; `pyproject.toml` có pytest/ruff/mypy nhưng không có section coverage |
| File dữ liệu coverage | `.coverage` đã tồn tại trước khi đo; phép đo dùng file tạm riêng và xóa file tạm sau đó để giữ nguyên dữ liệu cũ |

**Lệnh đo:** từ `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ --cov=app --cov-report=term-missing
```

**Kết quả:** Coverage report được tạo; suite trong lần đo này có **523 passed, 1 failed, 0 skipped, 0 errors**, trong 319.96 giây. Tổng coverage `app`: **90%**, 3,814 statements, 398 missed. Failure là `tests/integration/test_api_dishes.py::test_create_dish_grounds_menu_data_and_calculates_prices` (actual `rescue_price=13500.00`, expected `22500.00`). Coverage được đo trên lần chạy có failure, nên đây là kết quả coverage thực tế nhưng không phải một lần chạy suite xanh.

Coverage theo từng file/module (cột `Missing` là line numbers từ report):

| Module/file | Statements | Missing | Coverage | Missing lines |
|---|---:|---:|---:|---|
| `app/__init__.py` | 0 | 0 | 100% | — |
| `app/api/__init__.py` | 0 | 0 | 100% | — |
| `app/api/deps.py` | 82 | 15 | 82% | 47, 50-51, 55, 120-121, 132, 140-141, 147-155 |
| `app/api/v1/__init__.py` | 0 | 0 | 100% | — |
| `app/api/v1/endpoints/__init__.py` | 0 | 0 | 100% | — |
| `app/api/v1/endpoints/auth.py` | 43 | 9 | 79% | 24-28, 51-52, 64, 70-76, 91 |
| `app/api/v1/endpoints/dishes.py` | 22 | 3 | 86% | 50, 61, 73 |
| `app/api/v1/endpoints/gamification.py` | 24 | 0 | 100% | — |
| `app/api/v1/endpoints/menu.py` | 20 | 0 | 100% | — |
| `app/api/v1/endpoints/ml.py` | 29 | 8 | 72% | 59-75 |
| `app/api/v1/endpoints/orders.py` | 38 | 2 | 95% | 46, 145 |
| `app/api/v1/endpoints/payments.py` | 29 | 4 | 86% | 27, 105-107 |
| `app/api/v1/endpoints/recommendations.py` | 21 | 2 | 90% | 91, 124 |
| `app/api/v1/endpoints/reviews.py` | 18 | 1 | 94% | 40 |
| `app/api/v1/endpoints/stores.py` | 37 | 0 | 100% | — |
| `app/api/v1/endpoints/users.py` | 26 | 4 | 85% | 44-54, 99 |
| `app/api/v1/router.py` | 14 | 0 | 100% | — |
| `app/core/__init__.py` | 0 | 0 | 100% | — |
| `app/core/allergens.py` | 72 | 2 | 97% | 184, 187 |
| `app/core/config.py` | 78 | 9 | 88% | 84, 108-113, 150, 155 |
| `app/core/logging.py` | 10 | 0 | 100% | — |
| `app/core/redis.py` | 38 | 0 | 100% | — |
| `app/core/security.py` | 22 | 0 | 100% | — |
| `app/db/__init__.py` | 0 | 0 | 100% | — |
| `app/db/base.py` | 5 | 0 | 100% | — |
| `app/db/seed.py` | 115 | 12 | 90% | 1199-1204, 1213-1216, 1771-1773, 1777 |
| `app/db/session.py` | 15 | 6 | 60% | 36-41 |
| `app/main.py` | 37 | 4 | 89% | 34-41, 94 |
| `app/models/__init__.py` | 9 | 0 | 100% | — |
| `app/models/dish.py` | 46 | 0 | 100% | — |
| `app/models/gamification.py` | 48 | 0 | 100% | — |
| `app/models/interaction.py` | 41 | 0 | 100% | — |
| `app/models/menu_item.py` | 37 | 0 | 100% | — |
| `app/models/order.py` | 102 | 6 | 94% | 237-238, 243, 249, 255, 261 |
| `app/models/store.py` | 40 | 2 | 95% | 38-39 |
| `app/models/user.py` | 49 | 0 | 100% | — |
| `app/repositories/__init__.py` | 5 | 0 | 100% | — |
| `app/repositories/dish_repo.py` | 58 | 18 | 69% | 21-25, 35-45, 54-61, 84, 167 |
| `app/repositories/gamification_repo.py` | 70 | 3 | 96% | 66, 193-194 |
| `app/repositories/menu_repo.py` | 33 | 2 | 94% | 83-84 |
| `app/repositories/order_repo.py` | 70 | 12 | 83% | 124, 181-194, 229, 232 |
| `app/repositories/payment_repo.py` | 41 | 26 | 37% | 55-74, 88-99, 113-119, 139-153, 167-175 |
| `app/repositories/preference_repo.py` | 28 | 1 | 96% | 70 |
| `app/repositories/qr_token_repo.py` | 44 | 5 | 89% | 42, 65-71, 105 |
| `app/repositories/recommendation_repo.py` | 83 | 9 | 89% | 68, 97, 188-202 |
| `app/repositories/review_repo.py` | 46 | 1 | 98% | 74 |
| `app/repositories/store_repo.py` | 80 | 8 | 90% | 39-40, 157-174 |
| `app/repositories/user_repo.py` | 15 | 1 | 93% | 14 |
| `app/schemas/__init__.py` | 12 | 0 | 100% | — |
| `app/schemas/dish.py` | 92 | 3 | 97% | 92, 126, 131 |
| `app/schemas/gamification.py` | 60 | 0 | 100% | — |
| `app/schemas/interaction.py` | 32 | 0 | 100% | — |
| `app/schemas/menu_item.py` | 33 | 0 | 100% | — |
| `app/schemas/nlp.py` | 59 | 0 | 100% | — |
| `app/schemas/order.py` | 105 | 0 | 100% | — |
| `app/schemas/payment.py` | 28 | 0 | 100% | — |
| `app/schemas/recommendation.py` | 40 | 0 | 100% | — |
| `app/schemas/store.py` | 57 | 0 | 100% | — |
| `app/schemas/token.py` | 23 | 0 | 100% | — |
| `app/schemas/user.py` | 38 | 4 | 89% | 23, 47-49 |
| `app/schemas/user_preference.py` | 66 | 5 | 92% | 23, 29, 46, 106, 113 |
| `app/services/__init__.py` | 6 | 0 | 100% | — |
| `app/services/allergen_filter_service.py` | 36 | 2 | 94% | 46, 73 |
| `app/services/auth.py` | 37 | 10 | 73% | 48-50, 56-58, 68, 70-71, 75 |
| `app/services/discovery.py` | 37 | 0 | 100% | — |
| `app/services/dish_service.py` | 124 | 7 | 94% | 90, 108, 139, 153, 242, 266-267 |
| `app/services/gamification_service.py` | 65 | 13 | 80% | 52, 110, 115, 120, 132-138, 159-163 |
| `app/services/menu_service.py` | 33 | 1 | 97% | 81 |
| `app/services/order_service.py` | 254 | 96 | 62% | 63, 77, 144, 174-200, 250-294, 339-358, 370, 376, 384, 392, 400-419, 436, 472, 481, 488, 498, 504, 518-577, 615, 630 |
| `app/services/payment_service.py` | 149 | 18 | 88% | 67, 80, 87, 98, 107-109, 176, 231-232, 241-242, 264-265, 373-381, 402-408 |
| `app/services/qr_service.py` | 110 | 14 | 87% | 100, 114-115, 125, 135-136, 143, 192-196, 253, 259 |
| `app/services/quick_post_service.py` | 195 | 24 | 88% | 83-98, 112-123, 154-155, 466 |
| `app/services/recommendation_service.py` | 278 | 22 | 92% | 109-113, 261, 295, 307, 373, 377, 412, 416, 439-451, 516-517, 641, 643, 653 |
| `app/services/review_service.py` | 47 | 4 | 91% | 122-124, 128 |
| `app/services/store_service.py` | 46 | 0 | 100% | — |
| `app/services/user.py` | 12 | 0 | 100% | — |
| **TOTAL** | **3814** | **398** | **90%** | — |

**Modules dưới 80% (7/76):**

| Module/file | Coverage | Target | Status | Test gap nên xem xét | Priority |
|---|---:|---:|---|---|---|
| `app/api/v1/endpoints/auth.py` | 79% | 80% | BELOW TARGET | Bổ sung/đảm bảo các test nhánh JSON/form không hợp lệ và refresh-token response mapping ở các dòng còn thiếu. | HIGH |
| `app/api/v1/endpoints/ml.py` | 72% | 80% | BELOW TARGET | Bổ sung/đảm bảo integration assertions đi qua từng exception-to-HTTP mapping còn thiếu. | HIGH |
| `app/db/session.py` | 60% | 80% | BELOW TARGET | Kiểm tra exception trong dependency có rollback rồi re-raise, cùng lifecycle đóng session. | MEDIUM |
| `app/repositories/dish_repo.py` | 69% | 80% | BELOW TARGET | Thêm coverage trực tiếp cho create/list/update và atomic decrement: quantity không hợp lệ, thiếu tồn kho, đủ tồn kho. | HIGH |
| `app/repositories/payment_repo.py` | 37% | 80% | BELOW TARGET | Hiện chưa có test file trực tiếp cho repository; bổ sung unit/integration tests cho commit/flush, lookup có/không kết quả, verify missing/present. | HIGH |
| `app/services/auth.py` | 73% | 80% | BELOW TARGET | Bổ sung các trường hợp refresh token sai type/subject, UUID không hợp lệ, user không tồn tại hoặc inactive. | HIGH |
| `app/services/order_service.py` | 62% | 80% | BELOW TARGET | Bổ sung test theo các nhánh lifecycle, collision/retry, rollback và khôi phục tồn kho còn thiếu; module hiện đã có test service rộng nhưng vẫn còn nhiều dòng chưa chạy. | HIGH |

Không có file có executable statements với coverage 0% trong report. Các file `__init__.py` có 0 statements được report 100%; không xem đây là chứng cứ test logic.

### 5.2 Frontend Coverage Baseline

**Môi trường và cấu hình**

| Thuộc tính | Giá trị đo/kiểm tra |
|---|---|
| Thư mục | `frontend` |
| Node.js / npm | Node.js v24.18.0 / npm 11.16.0 |
| Vitest | 5.1.1 |
| Coverage provider | V8; `@vitest/coverage-v8` 5.1.1 được khai báo trong `package.json` và lockfile |
| Provider runtime | **Không cài trong `node_modules`** (`npm ls @vitest/coverage-v8` trả empty, exit 1) |
| Include/exclude | `src/**/*.{ts,tsx}`; loại `src/**/*.d.ts` và `src/app/**/layout.tsx` |
| Reporters | `text`, `json-summary`, `html` |
| Threshold | Không cấu hình |

Có 56 file TS/TSX dưới `src/` và 13 file test frontend. Lệnh coverage không tạo report do provider còn thiếu; do đó statements, branches, functions, lines và per-file coverage đều **NOT MEASURED** — không coi các file không có report là 0%.

| File/component/service | Statements | Branches | Functions | Lines | Target | Status | Missing tests | Priority |
|---|---:|---:|---:|---:|---:|---|---|---|
| `frontend/src/**/*.{ts,tsx}` (include config) | NOT MEASURED | NOT MEASURED | NOT MEASURED | NOT MEASURED | 80% | BLOCKED | Cần khôi phục dependency đã được lock, rồi chạy lại `npm run test:coverage` để xác định gap theo file. | HIGH for auth/payment/allergen surfaces; remaining files not ranked |

Các test hiện có chạy được 49/49 trên 13 test files; điều đó không thay thế coverage per-file. Ưu tiên coverage tiếp theo sau khi provider hoạt động: auth/API client, payment services/flows, allergen preferences, recommendation/semantic search và Quick-Post logic; phần trăm từng khu vực hiện chưa đo.

### 5.3 Summary

| Nền tảng | Tổng baseline | Files đạt >=80% | Files dưới 80% | Kết luận |
|---|---:|---:|---:|---|
| Backend | 90% (3,814 statements, 398 missed) | 69/76 | 7/76 | Đạt mục tiêu tổng thể 80%; suite trong lần đo coverage có 1 failure |
| Frontend | NOT MEASURED | NOT MEASURED | NOT MEASURED | BLOCKED: thiếu provider runtime `@vitest/coverage-v8` |

Backend cần ưu tiên payment repository, order service, dish repository, auth và Quick-Post endpoint theo mức HIGH trong bảng trên. Frontend chưa thể xếp hạng theo coverage cho tới khi có report; các khu vực nhạy cảm/liên quan dữ liệu được nêu là ưu tiên rà soát dựa trên source, không phải kết quả coverage.

### 5.4 Execution Results

| Command | Result | Details |
|---|---|---|
| `backend\.venv\Scripts\python.exe --version` | PASS | Python 3.11.9 |
| `backend\.venv\Scripts\python.exe -m pip show pytest pytest-cov coverage` | PASS | pytest 8.2.2; pytest-cov 5.0.0; coverage.py 7.18.0 |
| `python -m coverage debug config` (dùng interpreter venv) | PASS | Không bật branch/threshold; không có omit; cấu hình không có source/include riêng ngoài CLI |
| `.\.venv\Scripts\python.exe -m pytest tests/ --cov=app --cov-report=term-missing` | FAIL (test); coverage report emitted | 523 passed, 1 failed, 0 skipped, 0 errors; coverage tổng 90%; failure pricing ở `test_api_dishes.py` |
| `.\.venv\Scripts\python.exe -m pytest tests/ -v` | PASS | Lần xác nhận sau: 524 passed, 0 failed, 0 skipped, 1 warning, 272.94 giây |
| `npm run type-check` | PASS | `tsc --noEmit` exit 0 |
| `npm run lint` | PASS | No ESLint warnings or errors |
| `npm run test` | PASS | 13 test files, 49 tests passed; 8.01 giây |
| `npm run test:coverage` | BLOCKED | Exit 1: `MISSING DEPENDENCY Cannot find dependency '@vitest/coverage-v8'`; không tạo coverage report |
| `npm run build` | PASS | Next.js 14.2.35 production build hoàn thành |

Warnings:
- Backend pytest cảnh báo `Unknown config option: asyncio_default_fixture_loop_scope`.
- Vitest báo cảnh báo config loader native về ESM/CommonJS; một test output có `Not implemented: navigation to another Document`, nhưng 49 test vẫn PASS.
- Coverage run bắt được một lỗi pricing theo thời điểm chạy: field `rescue_price` thực tế 13,500.00 thay vì expected 22,500.00. Lệnh full `pytest -v` chạy tiếp theo lại PASS 524 tests; kết quả không ổn định này cần được xem xét riêng, không được che giấu bằng kết quả run xanh.
- Frontend coverage chưa chạy được do provider thiếu trong môi trường cài đặt hiện tại.

### 5.5 Limitations

- Backend đo **line coverage**, không đo branch coverage; coverage configuration không có threshold hoặc omit rules riêng. Phạm vi đo là `app` từ `--cov=app`.
- Backend coverage report gồm 76 file/module trong `app`; không thấy file có executable statements đạt 0%. File không được report không bị suy đoán là chưa test.
- Frontend source include/exclude được xác nhận từ `vitest.config.ts`, nhưng provider bị thiếu trong `node_modules`; không có số liệu per-file hoặc tổng metric đáng tin cậy.
- Không cài package hoặc sửa config theo yêu cầu. `@vitest/coverage-v8@5.1.1` đã có trong manifest/lockfile; đề xuất khôi phục dependencies bằng quy trình dự án rồi chạy lại coverage.
- Test coverage frontend hiện có 49 tests nhưng chỉ đo chức năng được chạy, không chứng minh độ bao phủ toàn source.
- Backend pricing test có kết quả khác nhau giữa các lần chạy; phép đo coverage phản ánh lần có 1 failure, lần `pytest -v` sau đó có 524 pass.

*Cập nhật: 2026-12-05 — EC5-06 Part 3. Không có source, tests, dependency manifests, lockfiles hoặc coverage configuration nào bị thay đổi; chỉ đo kết quả và ghi nhận tại test plan.*