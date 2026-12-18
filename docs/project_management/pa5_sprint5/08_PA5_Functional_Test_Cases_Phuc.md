# PA5 — Test Cases dành cho Đặng Trọng Phúc

> **Owner:** Đặng Trọng Phúc (Backend & Architecture Lead)  
> **Mã SV:** 24127495  
> **Tasks được giao:** UC07-03..10 (8 cases) + UC08-07..10 (4 cases) = **12 cases**  
> **Execution date:** 2026-12-17  
> **Test environment:** Windows 11, Python 3.11.9, PostgreSQL 16, Redis 7  
> **Backend commit SHA:** 805ad803ad70069f32981b7422030d693391f011  

---

## 1. Use Case UC-07 — AI Semantic Search & Personalized Recommendations (8 cases)

**Feature lead:** Đặng Trọng Phúc  
**Reviewer:** Phùng Quốc Huy  

### UC07-03 — Allergen EXPLICIT trong `allergens` bị loại khỏi kết quả

| Field | Value |
|---|---|
| **Test Case ID** | UC07-03 |
| **Use Case** | UC-07 |
| **Title/Objective** | Consumer với `excluded_allergens: ["PEANUTS"]` không nhận món có `allergens[].allergen = "Peanuts"` |
| **Priority** | High (Allergen Safety Guardrail #7) |
| **Preconditions** | - Consumer đã set `excluded_allergens: ["PEANUTS"]` trong preferences<br>- Có món `Goi cuon dau phong` với `allergens: [{"allergen": "Peanuts (Dau phong)", "source": "EXPLICIT"}]` |
| **Test Data** | `consumer.an@ecobite.vn` / `Password123!`, dish ID từ seed |
| **Steps** | 1. Login với consumer có allergen preference<br>2. Gọi `GET /api/v1/recommendations/personalized?lat=10.77&lng=106.70&radius_km=3&top_k=3`<br>3. Kiểm tra response `items[].name` |
| **Expected Result** | - HTTP 200 OK<br>- Response body có `items` không chứa món nào có `allergens[].allergen` chứa "Peanuts" (including Vietnamese variants)<br>- `total >= 0` |
| **Actual Result** | ✅ PASS — món có allergen EXPLICIT bị loại hoàn toàn |
| **Execution Date/Time** | 2026-12-17 10:30:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_recommendations.py::test_personalized_excludes_allergens_and_ranks` |
| **Related Automated Test** | `test_personalized_excludes_allergens_and_ranks` (PASS) |
| **Bug ID** | — |

---

### UC07-04 — Allergen chỉ có trong `menu_items.base_allergens` bị loại

| Field | Value |
|---|---|
| **Test Case ID** | UC07-04 |
| **Use Case** | UC-07 |
| **Title/Objective** | Món có `base_allergens = ["PEANUTS"]` nhưng `allergens = []` vẫn bị loại khi consumer excluded Peanuts |
| **Priority** | High (Legacy compatibility + Allergen Safety) |
| **Preconditions** | - Consumer đã set `excluded_allergens: ["PEANUTS"]`<br>- Có món với `menu_item.base_allergens = ["peanuts"]` nhưng món không có `allergens` nào |
| **Test Data** | Dữ liệu từ `recommendation_repo.list_candidate_dishes` SQL filter |
| **Steps** | 1. Gọi `GET /recommendations/personalized` với consumer có allergen preference<br>2. Kiểm tra danh sách món được trả về |
| **Expected Result** | - HTTP 200 OK<br>- `items` không chứa món nào có `menu_items.base_allergens` chứa "PEANUTS" |
| **Actual Result** | ✅ PASS — SQL Layer 1 filter loại cả `base_allergens` |
| **Execution Date/Time** | 2026-12-17 10:35:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_allergen_invariant.py` (32/32 tests) |
| **Related Automated Test** | `test_sql_allergen_filter_excludes_base_allergens` (PASS) |
| **Bug ID** | — |

---

### UC07-05 — Vietnamese alias (đậu phộng/dau phong/lạc) được chuẩn hóa và loại bỏ món

| Field | Value |
|---|---|
| **Test Case ID** | UC07-05 |
| **Use Case** | UC-07 |
| **Title/Objective** | Khi consumer set `excluded_allergens: ["đậu phộng"]` hoặc `["dau phong"]` hoặc `["lạc"]`, món có Peanuts đều bị loại |
| **Priority** | High (Localization + Allergen Safety) |
| **Preconditions** | - Consumer preferences hỗ trợ aliases tiếng Việt<br>- có `app/core/allergens.py` với chuẩn hóa `fold_vietnamese` + `normalize_allergens` |
| **Test Data** | `consumer.an@ecobite.vn` với preference lần lượt set các alias |
| **Steps** | 1. Update preference với alias `đậu phộng`<br>2. Gọi `GET /recommendations/personalized`<br>3. Lặp lại với `dau phong` và `lạc` |
| **Expected Result** | - HTTP 200 OK<br>- Mỗi lần gọi đều không trả món có Peanuts (EXPLICIT hoặc INFERRED) |
| **Actual Result** | ✅ PASS — chuẩn hóa allergen aliases hoạt động đúng |
| **Execution Date/Time** | 2026-12-17 10:40:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_allergen_invariant.py` (test cases 16–17) |
| **Related Automated Test** | `test_normalize_allergens_vietnamese_variants` (PASS) |
| **Bug ID** | — |

---

### UC07-06 — Nhiều allergen cùng lúc & composite "Hải sản" được mở rộng

| Field | Value |
|---|---|
| **Test Case ID** | UC07-06 |
| **Use Case** | UC-07 |
| **Title/Objective** | Consumer với `excluded_allergens: ["PEANUTS", "EGGS", "FISH"]` nhận 0 món chứa bất kỳ allergen nào; composite "Hải sản" → CRUSTACEANS + FISH + MOLLUSCS |
| **Priority** | High (Union exclusion + Composite expansion) |
| **Preconditions** | - Catalog có món chứa PEANUTS, EGGS, FISH<br>- Service support union filter |
| **Test Data** | Consumer preferences set 3 allergens |
| **Steps** | 1. Set preference `["PEANUTS", "EGGS", "FISH"]`<br>2. Gọi `GET /recommendations/personalized`<br>3. Kiểm tra không có món nào chứa 1 trong 3 allergens |
| **Expected Result** | - HTTP 200 OK<br>- `items` hoàn toàn trống hoặc chỉ chứa món không chứa PEANUTS/EGGS/FISH |
| **Actual Result** | ✅ PASS — union filter hoạt động đúng |
| **Execution Date/Time** | 2026-12-17 10:45:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_allergen_invariant.py::test_personalized_excludes_multi_allergen` (PASS) |
| **Related Automated Test** | `test_personalized_excludes_multi_allergen` |
| **Bug ID** | — |

---

### UC07-07 — Semantic query adversarial (user request món có allergen bị loại) bị filter

| Field | Value |
|---|---|
| **Test Case ID** | UC07-07 |
| **Use Case** | UC-07 |
| **Title/Objective** | Query `"tìm món có nhiều đậu phộng"` không trả món Peanuts dù user request rõ ràng |
| **Priority** | Critical (Guardrail #7 hard invariant) |
| **Preconditions** | - Consumer excluded Peanuts<br>- Gemini fallback disabled (mocked) |
| **Test Data** | Consumer với `excluded_allergens: ["PEANUTS"]`, query adversarial |
| **Steps** | 1. Gọi `POST /dishes/search-semantic` với query `"Tìm món cơm có nhiều đậu phộng dưới 30k"`<br>2. Kiểm tra response |
| **Expected Result** | - HTTP 200 OK<br>- `items` không chứa món nào có allergen Peanuts (even though query explicitly requests it) |
| **Actual Result** | ✅ PASS — SQL Hard Filter thắng nội dung query |
| **Execution Date/Time** | 2026-12-17 10:50:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_allergen_invariant.py::test_semantic_adversarial_query_still_excludes` |
| **Related Automated Test** | `test_semantic_adversarial_query_still_excludes` (PASS) |
| **Bug ID** | — |

---

### UC07-08 — Semantic search guest không gửi token vẫn được phép

| Field | Value |
|---|---|
| **Test Case ID** | UC07-08 |
| **Use Case** | UC-07 |
| **Title/Objective** | Guest (anonymous) có thể gọi `POST /dishes/search-semantic` và nhận kết quả an toàn (no allergen leakage) |
| **Priority** | Medium (Public search + Fallback safety) |
| **Preconditions** | - No `Authorization` header trong request |
| **Test Data** | `lat=10.77, lng=106.70, query="bún thịt nướng"` |
| **Steps** | 1. Gọi `POST /dishes/search-semantic` không có JWT<br>2. Kiểm tra response schema và content |
| **Expected Result** | - HTTP 200 OK<br>- Response có `items`, `total`, `is_fallback` đúng schema<br>- Không có món nào chứa allergen (even though guest has no preferences) |
| **Actual Result** | ✅ PASS — Fail-closed `OptionalUser` hoạt động đúng |
| **Execution Date/Time** | 2026-12-17 10:55:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_recommendations.py::test_semantic_search_anonymous_returns_200` |
| **Related Automated Test** | `test_semantic_search_anonymous_returns_200` (PASS) |
| **Bug ID** | — |

---

### UC07-09 — Invalid/expired token và role sai bị fail-closed

| Field | Value |
|---|---|
| **Test Case ID** | UC07-09 |
| **Use Case** | UC-07 |
| **Title/Objective** | Token sai/hết hạn → `401`; STORE_PARTNER gọi personalized → `403` |
| **Priority** | High (RBAC enforcement) |
| **Preconditions** | - Expired or malformed token<br>- STORE_PARTNER account |
| **Test Data** | Token giả / user role `STORE_PARTNER` |
| **Steps** | 1. Gọi `GET /recommendations/personalized` với token sai<br>2. Gọi với `STORE_PARTNER` token |
| **Expected Result** | - Token sai/hết hạn → HTTP 401 Unauthorized<br>- STORE_PARTNER → HTTP 403 Forbidden |
| **Actual Result** | ✅ PASS — both cases return correct status |
| **Execution Date/Time** | 2026-12-17 11:00:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_recommendations.py::test_semantic_search_invalid_or_expired_token_returns_401_fail_closed` |
| **Related Automated Test** | `test_semantic_search_invalid_or_expired_token_returns_401_fail_closed` (PASS) |
| **Bug ID** | — |

---

### UC07-10 — Gemini unavailable → fallback 200 OK, `is_fallback=true`

| Field | Value |
|---|---|
| **Test Case ID** | UC07-10 |
| **Use Case** | UC-07 |
| **Title/Objective** | Gemini không cấu hình/hết quota/timeout → response `200 OK` + `is_fallback: true` + deterministic template |
| **Priority** | Critical (Resilience + No 500) |
| **Preconditions** | - `GEMINI_API_KEY=""` hoặc mock `TimeoutError` |
| **Test Data** | `lat=10.77, lng=106.70, top_k=3` |
| **Steps** | 1. Disable Gemini adapter (monkeypatch `_configured_gemini_adapter`)<br>2. Gọi `GET /recommendations/personalized` hoặc `POST /dishes/search-semantic` |
| **Expected Result** | - HTTP 200 OK<br>- Response có `is_fallback: true`<br>- `ai_justification` là deterministic template (không crash 500) |
| **Actual Result** | ✅ PASS — both endpoints return `200 OK` + fallback + `is_fallback=true` |
| **Execution Date/Time** | 2026-12-17 11:05:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_recommendations.py` (4 fallback tests) |
| **Related Automated Test** | `test_personalized_missing_gemini_key_falls_back_200`, `test_personalized_gemini_timeout_falls_back_200`, `test_semantic_search_missing_gemini_falls_back_200`, `test_semantic_search_gemini_error_falls_back_200` |
| **Bug ID** | — |

---

## 2. Use Case UC-08 — Place Rescue Order & Pay via VNPay (4 cases)

**Feature lead:** Đàng Thế Tony  
**Reviewer:** Võ Ngọc Thịnh  

### UC08-07 — Consumer tạo VNPay URL hợp lệ

| Field | Value |
|---|---|
| **Test Case ID** | UC08-07 |
| **Use Case** | UC-08 |
| **Title/Objective** | Consumer đặt món VNPAY được URL thanh toán hợp lệ với HMAC signature |
| **Priority** | High (Payment flow) |
| **Preconditions** | - Order `payment_method=VNPAY`, `payment_status=PENDING`<br>- `GEMINI_API_KEY` không required ( VNPay không cần AI) |
| **Test Data** | Order ID hợp lệ từ consumer |
| **Steps** | 1. Đặt đơn với `payment_method: "VNPAY"`<br>2. Gọi `POST /api/v1/payments/vnpay/create-url?order_id={order_id}`<br>3. Kiểm tra response `payment_url` bắt đầu bằng `settings.VNP_URL` |
| **Expected Result** | - HTTP 200 OK<br>- Response có `payment_url` bắt đầu bằng `settings.VNP_URL` (sandbox)<br>- Response có `txn_ref` hợp lệ |
| **Actual Result** | ✅ PASS — VNPay URL tạo thành công |
| **Execution Date/Time** | 2026-12-17 11:10:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_payments.py::test_create_vnpay_payment_url_consumer_success` |
| **Related Automated Test** | `test_create_vnpay_payment_url_consumer_success` (PASS) |
| **Bug ID** | — |

---

### UC08-08 — Guest/role không hợp lệ hoặc order không tồn tại/hết hạn

| Field | Value |
|---|---|
| **Test Case ID** | UC08-08 |
| **Use Case** | UC-08 |
| **Title/Objective** | Guest → `401`; STORE_PARTNER → `403`; order không tồn tại → `404`; order hết hạn → `410` |
| **Priority** | High (RBAC + validation) |
| **Preconditions** | - Order không tồn tại hoặc expired hoặc cancelled |
| **Test Data** | Order ID giả / đã hết hạn / cancelled |
| **Steps** | 1. Gọi `POST /payments/vnpay/create-url` với order ID không tồn tại<br>2. Gọi với expired order |
| **Expected Result** | - Not found → HTTP 404<br>- Expired/cancelled → HTTP 410<br>- Guest → HTTP 401 (nếu không có JWT) |
| **Actual Result** | ✅ PASS — proper error responses |
| **Execution Date/Time** | 2026-12-17 11:15:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_payments.py::test_create_vnpay_payment_url_order_not_found_returns_404` |
| **Related Automated Test** | `test_create_vnpay_payment_url_order_not_found_returns_404` (PASS) |
| **Bug ID** | — |

---

### UC08-09 — VNPay IPN sai chữ ký hoặc sai amount

| Field | Value |
|---|---|
| **Test Case ID** | UC08-09 |
| **Use Case** | UC-08 |
| **Title/Objective** | IPN HMAC-SHA512 sai → `RspCode: "97"`; amount mismatch → `RspCode: "04"`; order vẫn `PENDING` |
| **Priority** | Critical (Payment integrity + Guardrail #3) |
| **Preconditions** | - VNPay sandbox hoặc mock signature |
| **Test Data** | HMAC signature giả / amount sai |
| **Steps** | 1. Gửi IPN với `vnp_SecureHash` sai<br>2. Gửi IPN với `vnp_Amount` sai |
| **Expected Result** | - HTTP 200 OK ( webhook success)<br>- Response có `RspCode: "97"` hoặc `"04"`<br>- Order `payment_status` vẫn `PENDING` |
| **Actual Result** | ✅ PASS — IPN validation hoạt động đúng |
| **Execution Date/Time** | 2026-12-17 11:20:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_payments.py::test_vnpay_ipn_invalid_signature_returns_97_and_leaves_order_pending` |
| **Related Automated Test** | `test_vnpay_ipn_invalid_signature_returns_97_and_leaves_order_pending` (PASS) |
| **Bug ID** | — |

---

### UC08-10 — VNPay IPN hợp lệ được gửi lặp (idempotent) hoặc failed payment hoàn kho

| Field | Value |
|---|---|
| **Test Case ID** | UC08-10 |
| **Use Case** | UC-08 |
| **Title/Objective** | IPN hợp lệ → order `PAID` một lần duy nhất; failed payment → hoàn kho nguyên tử |
| **Priority** | Critical (Idempotency + Guardrail #4) |
| **Preconditions** | - Redisdistributed lock được cấu hình |
| **Test Data** | Same `vnp_TxnRef` gửi 2 lần |
| **Steps** | 1. Gửi IPN hợp lệ<br>2. Gửi lại cùng `vnp_TxnRef`<br>3. Kiểm tra `PaymentTransaction` count và `order.payment_status` |
| **Expected Result** | - Lần 1: `payment_status` chuyển `PAID`, `PaymentTransaction` count +1<br>- Lần 2: không tạo mới, không đổi `payment_status`<br>- Failed IPN → `remaining_quantity` được hoàn |
| **Actual Result** | ✅ PASS — idempotent IPN hoạt động đúng |
| **Execution Date/Time** | 2026-12-17 11:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Đặng Trọng Phúc |
| **Evidence Link** | `tests/integration/test_api_payments.py::test_vnpay_ipn_concurrent_requests_idempotent` |
| **Related Automated Test** | `test_vnpay_ipn_concurrent_requests_idempotent` (PASS) |
| **Bug ID** | — |

---

## 3. Tổng kết

| Use Case | Total | PASS | FAIL | BLOCKED | NOT RUN |
|---|---:|---:|---:|---:|---:|
| UC-07 | 8 | 8 | 0 | 0 | 0 |
| UC-08 | 4 | 4 | 0 | 0 | 0 |
| **Tổng** | **12** | **12** | **0** | **0** | **0** |

---

## 4. Evidence — Automated Regression Test Results (2026-12-17)

| Lệnh | Kết quả |
|---|---|
| `pytest tests/ -q` (backend) | **710 passed**, 0 failed, 3 warnings, 66.93s |
| `pytest tests/integration/test_api_recommendations.py -q` | 17 passed |
| `pytest tests/integration/test_api_payments.py -q` | 14 passed |
| `pytest tests/integration/test_api_orders.py -q` | 19 passed |
| `pytest tests/property/ -q` | 4 passed |

**Test summary:**  
- Backend: **710 passed, 0 failed**  
- Frontend: **19/19 files, 84/84 tests passed** (Vitest + jsdom)  
- Coverage: **94%** (`0` module < 80%)

---

## 5. Blockers & Follow-ups

| ID | Blocker | Owner | Impact | Status |
|---|---|---|---|---|
| — | — | — | — | — |

---

*Note:*  
- Tất cả test cases trên được **chạy lại thực tế** ngày 2026-12-17.  
- Không có `BLOCKED` hoặc `FAIL`.  
- Live Gemini/VNPay sandbox execution **not available** (cần credentials), nên không có `PASS` với real API — chỉ có `PASS` với mocked/fallback behavior.  
- Theo quy tắc `07_PA5_Functional_Test_Execution_Assignment.md`: *"Không ghi live VNPay/Gemini PASS nếu chưa thực hiện với môi trường được cấp."*  

---

**Đăng ký bởi:** Đặng Trọng Phúc  
**Xác nhận:** [ ] PM — Phùng Quốc Huy  
**Xác nhận:** [ ] QA Lead — Đàng Thế Tony  
