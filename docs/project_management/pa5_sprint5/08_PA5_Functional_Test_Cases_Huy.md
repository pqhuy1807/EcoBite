# PA5 — Test Cases dành cho Phùng Quốc Huy

> **Owner:** Phùng Quốc Huy (AI & Data Lead / PM)  
> **Mã SV:** 24127402  
> **Tasks được giao:** `UC05-01..10` (10 cases) + `UC07-01..02` (2 cases) = **12 cases** *(+ review an toàn output AI-2 cùng Phúc & xác minh phụ trợ backend)*  
> **Execution date:** 2026-12-20  
> **Test environment:** Linux (`x86_64`), Python `3.11.18` (conda env `ecobite`), FastAPI + Uvicorn (`http://127.0.0.1:8001`, `/health` `200 OK`), **PostgreSQL `18.3` + PostGIS `3.6`** (`25` stores, `24` menu_items, `25` dishes đã seed), **Live Gemini API** (`GEMINI_MODEL=gemini-flash-lite-latest`, `GEMINI_QUICK_POST_THINKING_BUDGET=0`, key nạp từ biến môi trường, không lưu vào tài liệu); Frontend Vitest `5.1.1` (`jsdom`)  
> **Baseline Commit SHA:** `081f2ff8e821d6367e6d4822f50214d89ab31bff` (`dev`)

---

## 1. Use Case UC-05 — AI Voice Quick-Post Surplus Batch (10 cases)

**Feature lead:** Phùng Quốc Huy  
**Reviewer:** Đặng Trọng Phúc  
**Endpoint chính:** `POST /api/v1/ml/parse-dish-nlp` (`multipart/form-data`, không ghi dữ liệu vào DB cho đến khi chủ quán xác nhận qua `POST /api/v1/dishes/batch`).  
**Tuyên bố an toàn:** Cảnh báo dị ứng tầng `INFERRED` là gợi ý suy luận ẩm thực hỗ trợ chủ quán rà soát nhanh, **không phải** bảo đảm y khoa tuyệt đối; mọi output dưới đây đã che toàn bộ token/credentials.

### UC05-01 — Text tiếng Việt có nhiều món, số lượng, giá và khung giờ (Live Gemini)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-01 |
| **Use Case** | UC-05 |
| **Title/Objective** | Chủ quán `APPROVED` gửi văn bản tiếng Việt nhiều món, số lượng, giá xả và khung giờ → AI trả danh sách draft hợp lệ theo `QuickPostExtractionResponse` |
| **Priority** | Critical (Core AI-1 Flow + Guardrail #6) |
| **Preconditions** | - Backend chạy live trên PostgreSQL 18.3 / PostGIS 3.6 + `GEMINI_API_KEY` hợp lệ<br>- Tài khoản `merchant.bui@ecobite.vn` có cửa hàng `APPROVED` (*Cơm Tấm Bụi Sài Gòn - Hai Bà Trưng*) với thực đơn gốc đang hoạt động |
| **Test Data** | `merchant.bui@ecobite.vn`; `raw_text = "Còn 5 suất cơm sườn bì chả, 3 phần bún thịt nướng xả giá 20k từ 18h đến 20h30"` |
| **Steps** | 1. Đăng nhập `merchant.bui@ecobite.vn` qua `POST /api/v1/auth/login` lấy JWT<br>2. Gửi `POST /api/v1/ml/parse-dish-nlp` với `raw_text` trên<br>3. Kiểm tra HTTP status, schema `QuickPostExtractionResponse`, số món, số lượng, giá và `matched_menu_id` |
| **Expected Result** | - HTTP `200 OK`<br>- `pickup_start == "18:00:00"`, `pickup_end == "20:30:00"`<br>- Trả về đúng 2 món khớp thực đơn gốc: Cơm sườn bì chả (`quantity=5`, `original_price=55000.0`, `override_discounted_price=null`) và Bún thịt nướng (`quantity=3`, `original_price=42000.0`, `override_discounted_price=20000.0`) |
| **Actual Result** | ✅ PASS (Live Gemini — `3043.2ms`): HTTP `200 OK`; `pickup_start: "18:00:00"`, `pickup_end: "20:30:00"`; trả đúng 2 món khớp thực đơn gốc (`77be82cb-...` SL `5`, giá gốc `55000.0`, `override=null`; `11504cb8-...` SL `3`, giá gốc `42000.0`, `override=20000.0`), kèm đầy đủ cảnh báo dị ứng `VERIFIED_CATALOG` (`Eggs`, `Fish`, `Peanuts`, `Gluten`). |
| **Execution Date/Time** | 2026-12-20 15:59:41+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-01`); `backend/tests/integration/test_api_ml.py::test_parse_dish_nlp_text_success_200` |
| **Related Automated Test** | `test_parse_dish_nlp_text_success_200`, `test_multi_dish_text_preserves_all_dishes_two_tier_allergens_and_prices` (PASS) |
| **Bug ID** | — |

---

### UC05-02 — Audio tiếng Việt hợp lệ, không kèm text (Live Gemini Multimodal)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-02 |
| **Use Case** | UC-05 |
| **Title/Objective** | Gửi file ghi âm tiếng Việt hợp lệ (`.wav`, không kèm `raw_text`) → AI bóc tách được draft có cấu trúc hợp lệ từ audio gốc |
| **Priority** | Critical (Native Multimodal Voice Quick-Post) |
| **Preconditions** | - Backend chạy live với `GEMINI_API_KEY` hợp lệ<br>- Tài khoản `merchant.huynhhoa@ecobite.vn` có cửa hàng `APPROVED`<br>- Mẫu ghi âm hợp lệ được phép dùng: `ml/eval/audio/sample_02.wav` (`280 KB`, `audio/wav`, khung giờ 18h–20h) |
| **Test Data** | `merchant.huynhhoa@ecobite.vn`; `audio_file = ml/eval/audio/sample_02.wav` (`audio/wav`), không truyền `raw_text` |
| **Steps** | 1. Đăng nhập `merchant.huynhhoa@ecobite.vn`<br>2. Gửi multipart `POST /api/v1/ml/parse-dish-nlp` chỉ kèm `audio_file=sample_02.wav`<br>3. Kiểm tra HTTP status, `pickup_start`/`pickup_end`, danh sách `items` và nhãn `verification_status` |
| **Expected Result** | - HTTP `200 OK`<br>- Bóc tách được món bánh mì thịt chả (`quantity=6`, khung giờ `18:00:00`–`20:00:00`) từ audio<br>- Các cảnh báo dị ứng `EXPLICIT` từ audio được gắn `verification_status = "UNVERIFIED_AUDIO"` đúng chuẩn Spec 008 |
| **Actual Result** | ✅ PASS (Live Gemini — `2792.2ms`): HTTP `200 OK`; `pickup_start: "18:00:00"`, `pickup_end: "20:00:00"`, bóc tách `Bánh Mì Thịt Chả Có Trứng Ốp La` (`quantity: 6`), cảnh báo `Gluten` (`EXPLICIT`, `UNVERIFIED_AUDIO`), `Eggs` (`EXPLICIT`, `UNVERIFIED_AUDIO`) và `Soybeans` (`INFERRED`, `INFERRED_CULINARY`). *(Ghi chú bổ sung: khi chạy thử `sample_01.m4a` nói "đến 3h chiều" vào lúc `15:59+07:00`, backend chủ động trả `503` vì `pickup_end <= pickup_start`, xác nhận guard khung giờ hoạt động đúng.)* |
| **Execution Date/Time** | 2026-12-20 16:03:46+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Sample `ml/eval/audio/sample_02.wav` + Live HTTP log mục §4.1 (`UC05-02`); `backend/tests/integration/test_api_ml.py::test_parse_dish_nlp_audio_only_success_200` |
| **Related Automated Test** | `test_parse_dish_nlp_audio_only_success_200` (4 formats: `.m4a/.mp3/.wav/.webm`), `frontend/__tests__/hooks/useVoiceRecorder.test.ts` (6/6 PASS) |
| **Bug ID** | — |

---

### UC05-03 — Audio và text cùng request (Live Gemini Multimodal)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-03 |
| **Use Case** | UC-05 |
| **Title/Objective** | Gửi đồng thời `audio_file` và `raw_text` bổ sung ghi chú → AI kết hợp cả hai nguồn đúng contract, không nhân đôi món |
| **Priority** | High (Multimodal Fusion) |
| **Preconditions** | - Tài khoản `merchant.huynhhoa@ecobite.vn` (`APPROVED`) và `merchant.phohoa@ecobite.vn` (`APPROVED`)<br>- File mẫu `ml/eval/audio/sample_02.wav` và `ml/eval/audio/sample_03.mp3` |
| **Test Data** | (a) `merchant.huynhhoa@ecobite.vn`: `sample_02.wav` + `raw_text = "Nhớ ghi chú không ớt, để riêng đồ chua"`<br>(b) `merchant.phohoa@ecobite.vn`: `sample_03.mp3` + `raw_text = "Nhớ ghi chú không hành lá"` |
| **Steps** | 1. Gửi multipart `POST /api/v1/ml/parse-dish-nlp` kèm cả `audio_file` và `raw_text`<br>2. Kiểm tra số lượng phần tử trong `items`, `dietary_notes` và tuân thủ `QuickPostExtractionResponse` |
| **Expected Result** | - HTTP `200 OK`<br>- Hợp nhất thông tin từ audio và ghi chú text (`dietary_notes`), không nhân đôi món<br>- Phản hồi khớp schema `QuickPostExtractionResponse` |
| **Actual Result** | ✅ PASS (Live Gemini):<br>- Lượt (a) `sample_02.wav + text` (`2656.8ms`): HTTP `200 OK`, trả đúng **1 món** (không nhân đôi), khớp `matched_menu_id: "b160fc8b-..."` (*Bánh Mì Patê Chả Thịt Nguội Đặc Biệt*), `quantity: 6`, `original_price: 65000.0`, `override_discounted_price: 15000.0`, `dietary_notes: ["không ớt", "để riêng đồ chua"]`.<br>- Lượt (b) `sample_03.mp3 + text` (`3075.2ms`): HTTP `200 OK`, `19:00:00–21:00:00`, khớp `matched_menu_id: "8a5c215d-..."` (*Phở Bò Tái Nạm Gầu Bò*), `quantity: 4`, `original_price: 75000.0`, `dietary_notes: ["Không hành lá"]`. |
| **Execution Date/Time** | 2026-12-20 16:03:48+07:00 – 16:03:52+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Samples `ml/eval/audio/sample_02.wav`, `ml/eval/audio/sample_03.mp3` + Live HTTP log mục §4.1 (`UC05-03`) |
| **Related Automated Test** | `test_api_ml.py::test_parse_dish_nlp_audio_and_text_combined_200` (PASS) |
| **Bug ID** | — |

---

### UC05-04 — Tên món khớp menu của đúng cửa hàng (Menu Grounding)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-04 |
| **Use Case** | UC-05 |
| **Title/Objective** | Món khớp thực đơn gốc của cửa hàng → `matched_menu_id` trỏ đúng item; giá gốc và `base_allergens` kế thừa từ thực đơn gốc, không lấy giá xả AI nói làm giá gốc |
| **Priority** | Critical (Menu Grounding — Guardrail #6) |
| **Preconditions** | - `merchant.bui@ecobite.vn` có món gốc `Cơm Sườn Bì Chả Nướng Mật Ong` (`id = 77be82cb-bab0-4bfc-8bca-7d18e3ac6742`, `original_price = 55000.00`, `base_allergens = ["Eggs (Trứng)", "Fish (Nước mắm)"]`) |
| **Test Data** | `raw_text = "Còn 4 suất cơm sườn bì chả xả giá 25k từ 18h đến 20h"` |
| **Steps** | 1. Gửi `POST /api/v1/ml/parse-dish-nlp` với `raw_text` nêu giá xả `25k` (không nêu giá gốc)<br>2. Đối chiếu `matched_menu_id`, `original_price`, `override_discounted_price` và `allergens` với bản ghi `menu_items` trong DB<br>3. Đối chiếu schema `DishBatchItem` khi publish sang `POST /api/v1/dishes/batch` |
| **Expected Result** | - HTTP `200 OK`<br>- `matched_menu_id == "77be82cb-bab0-4bfc-8bca-7d18e3ac6742"`<br>- `original_price == 55000.0` (kế thừa từ `menu_items`, không lấy `25000.0` làm giá gốc), `override_discounted_price == 25000.0`<br>- `Eggs` & `Fish` kế thừa với `verification_status == "VERIFIED_CATALOG"` |
| **Actual Result** | ✅ PASS (Live Gemini — `2284.5ms`): HTTP `200 OK`; `matched_menu_id: "77be82cb-bab0-4bfc-8bca-7d18e3ac6742"`, `dish_name: "Cơm Sườn Bì Chả Nướng Mật Ong"`, `quantity: 4`, `original_price: 55000.0`, `override_discounted_price: 25000.0`; `Eggs` & `Fish` đều gắn `INFERRED` + `VERIFIED_CATALOG`. *(Ghi chú QA biên: khi thử nhắc tường minh "giá gốc 99k", draft preview giữ `99000.0` theo thiết kế hiện hành tại `test_preserves_spoken_original_price_on_matched_menu_item`, nhưng khi đăng thật qua `POST /api/v1/dishes/batch`, schema `DishBatchItem` không nhận `original_price` nên luôn ép lấy đúng `55000.0` từ `menu_items`.)* |
| **Execution Date/Time** | 2026-12-20 16:03:54+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-04`); `backend/app/schemas/dish.py` (`DishBatchItem`); `test_api_ml.py::test_parse_dish_nlp_output_hands_off_directly_to_dishes_batch_201` |
| **Related Automated Test** | `test_quick_post_service.py::test_post_validation_clears_fabricated_uuid_and_appends_warning`, `test_post_validation_rejects_cross_store_and_inactive_menu_uuid`, `test_api_ml.py::test_parse_dish_nlp_output_hands_off_directly_to_dishes_batch_201` (PASS) |
| **Bug ID** | — |

---

### UC05-05 — Tên món không khớp menu của cửa hàng

| Field | Value |
|---|---|
| **Test Case ID** | UC05-05 |
| **Use Case** | UC-05 |
| **Title/Objective** | Món không tồn tại trong thực đơn gốc → `matched_menu_id = null`, trả `missing_fields_warning`, và UI chặn publish khi chưa chọn món gốc |
| **Priority** | High (Anti-Hallucination Grounding) |
| **Preconditions** | - `merchant.bui@ecobite.vn` không có món *"Lẩu thái hải sản đặc biệt"* trong `menu_items` |
| **Test Data** | `raw_text = "Còn 3 phần lẩu thái hải sản đặc biệt giá 120k từ 18h đến 20h"` |
| **Steps** | 1. Gửi `POST /api/v1/ml/parse-dish-nlp` với món ngoài thực đơn<br>2. Kiểm tra `matched_menu_id` và `missing_fields_warning` trong response<br>3. Kiểm tra hành vi chặn publish của `QuickPostDraftEditor` trên Frontend |
| **Expected Result** | - HTTP `200 OK`<br>- `matched_menu_id == null` (không bịa UUID)<br>- `missing_fields_warning` chứa `"Dish does not match the Store's Menu"`<br>- UI `QuickPostDraftEditor` chặn nút đăng hàng loạt cho đến khi chủ quán chọn món gốc |
| **Actual Result** | ✅ PASS (Live Gemini `1822.0ms` + FE Vitest): HTTP `200 OK`; `matched_menu_id: null`, `dish_name: "Lẩu thái hải sản đặc biệt"`, `quantity: 3`, `missing_fields_warning: ["Dish does not match the Store's Menu"]`, vẫn bảo toàn cảnh báo `Crustaceans` (`EXPLICIT`, `VERIFIED_TEXT`) & `Fish` (`INFERRED`, `INFERRED_CULINARY`). Trên Frontend, `QuickPostDraftEditor.test.tsx` xác nhận chặn `batchCreateSurplusDishes` khi còn thẻ `matched_menu_id === null`. |
| **Execution Date/Time** | 2026-12-20 15:59:54+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-05`); `frontend/__tests__/components/QuickPostDraftEditor.test.tsx` (5/5 PASS) |
| **Related Automated Test** | `QuickPostDraftEditor.test.tsx` (`chặn Đăng hàng loạt nếu vẫn còn thẻ có matched_menu_id === null`), `test_quick_post_service.py::test_post_validation_clears_fabricated_uuid_and_appends_warning` (PASS) |
| **Bug ID** | — |

---

### UC05-06 — Output dị ứng 2 tầng (`EXPLICIT` & `INFERRED`) + kiểm chứng Spec 008

| Field | Value |
|---|---|
| **Test Case ID** | UC05-06 |
| **Use Case** | UC-05 |
| **Title/Objective** | Phân biệt rõ nguồn dị ứng `EXPLICIT` vs `INFERRED`, kèm `evidence_span` và `verification_status` hợp lệ; UI hiển thị huy hiệu phân tầng + disclaimer không thay thế tư vấn y khoa |
| **Priority** | Critical (Food Safety — Guardrail #6 & Spec 008) |
| **Preconditions** | - `merchant.bui@ecobite.vn` có sẵn `Bún Thịt Nướng Chả Giò` và `Cơm Sườn Bì Chả Nướng Mật Ong` |
| **Test Data** | `raw_text = "Còn 3 phần bún thịt nướng có nhiều đậu phộng rang và 2 cơm sườn bì chả từ 18h đến 20h"` |
| **Steps** | 1. Gửi `POST /api/v1/ml/parse-dish-nlp` với văn bản nêu trực tiếp *"đậu phộng rang"* và ẩn trứng/nước mắm trong tên món<br>2. Kiểm tra `source`, `evidence_span`, `verification_status` cho từng allergen<br>3. Kiểm tra hiển thị badge 2 tầng & disclaimer trên `QuickPostDraftEditor` |
| **Expected Result** | - HTTP `200 OK`<br>- `Peanuts` có `source == "EXPLICIT"`, `evidence_span` khớp nguyên văn văn bản, `verification_status == "VERIFIED_TEXT"`<br>- `Fish`, `Gluten`, `Eggs` có `source == "INFERRED"`, `verification_status == "VERIFIED_CATALOG"`<br>- UI hiển thị huy hiệu Đỏ (`EXPLICIT`) vs Hổ phách (`INFERRED`) kèm disclaimer không diễn giải `INFERRED` là bảo đảm y khoa |
| **Actual Result** | ✅ PASS (Live Gemini `3400.0ms` + FE Vitest): HTTP `200 OK`; trên *Bún Thịt Nướng Chả Giò*: `Peanuts` = `EXPLICIT`, `evidence_span: "đậu phộng rang"`, `verification_status: "VERIFIED_TEXT"`; `Fish` & `Gluten` = `INFERRED`, `verification_status: "VERIFIED_CATALOG"`. Trên *Cơm Sườn Bì Chả Nướng Mật Ong*: `Eggs` & `Fish` = `INFERRED`, `verification_status: "VERIFIED_CATALOG"`. FE `QuickPostDraftEditor.test.tsx` xác nhận phân tầng badge + disclaimer. |
| **Execution Date/Time** | 2026-12-20 15:59:58+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-06`); `backend/tests/unit/test_quick_post_service.py` (`TestEvidenceGroundedAllergenVerification`); `frontend/__tests__/components/QuickPostDraftEditor.test.tsx` |
| **Related Automated Test** | `test_quick_post_service.py` (62/62 PASS), `test_nlp_schemas.py` (8/8 PASS), `QuickPostDraftEditor.test.tsx` (5/5 PASS) |
| **Bug ID** | — |

---

### UC05-07 — Quy đổi cụm giờ tương đối theo đồng hồ máy chủ `Asia/Ho_Chi_Minh`

| Field | Value |
|---|---|
| **Test Case ID** | UC05-07 |
| **Use Case** | UC-05 |
| **Title/Objective** | Quy đổi mốc giờ tường minh và tương đối về `HH:MM:SS` theo giờ máy chủ `Asia/Ho_Chi_Minh`, bỏ qua đồng hồ giả mạo phía client |
| **Priority** | High (Time Determinism — Guardrail #5 & #6) |
| **Preconditions** | - Giờ máy chủ VN tại thời điểm chạy là `15:59:58+07:00`<br>- Truyền cố ý tham số client giả `current_server_time = "01:00:00"` |
| **Test Data** | (a) `raw_text = "Còn 2 cơm sườn bì chả từ 18h đến 20h30"`, `current_server_time = "01:00:00"`<br>(b) `raw_text = "Còn 2 cơm sườn bì chả bán từ bây giờ đến 2 tiếng nữa"`, `current_server_time = "01:00:00"` |
| **Steps** | 1. Gửi request (a) và request (b) cùng kèm `current_server_time = "01:00:00"`<br>2. So sánh `pickup_start` và `pickup_end` trả về với giờ thực tế `Asia/Ho_Chi_Minh` (`15:59:58–16:00:01`) |
| **Expected Result** | - HTTP `200 OK` cho cả hai request<br>- Request (a): `pickup_start == "18:00:00"`, `pickup_end == "20:30:00"`<br>- Request (b): `pickup_start` quanh `16:00:00` và `pickup_end` = `pickup_start + 2h` (`~18:00:00`), **không** dùng `01:00:00` từ client |
| **Actual Result** | ✅ PASS (Live Gemini — tổng `5274.8ms` cho 2 lượt):<br>- Lượt (a): HTTP `200 OK`, `pickup_start: "18:00:00"`, `pickup_end: "20:30:00"`.<br>- Lượt (b): HTTP `200 OK`, `pickup_start: "16:00:01"`, `pickup_end: "18:00:01"` — khớp chính xác đồng hồ máy chủ `Asia/Ho_Chi_Minh`, hoàn toàn bỏ qua `01:00:00` từ client. |
| **Execution Date/Time** | 2026-12-20 15:59:58+07:00 – 16:00:03+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-07`); `backend/app/api/v1/endpoints/ml.py#L40-L56` (`reference_time=None`) |
| **Related Automated Test** | `test_api_ml.py::test_parse_dish_nlp_text_success_200`, `test_quick_post_service.py::test_multi_dish_text_preserves_all_dishes_two_tier_allergens_and_prices` (PASS) |
| **Bug ID** | — |

---

### UC05-08 — Upload file không được hỗ trợ (`.txt`)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-08 |
| **Use Case** | UC-05 |
| **Title/Objective** | Từ chối upload tệp ngoài 4 định dạng âm thanh cho phép (`.m4a`, `.mp3`, `.wav`, `.webm`) với mã `415` trước khi gọi Gemini |
| **Priority** | High (Input Validation & Cost Guard) |
| **Preconditions** | - Đã đăng nhập `merchant.bui@ecobite.vn` (`APPROVED`) |
| **Test Data** | `audio_file = ("menu.txt", b"Con 3 com tam", "text/plain")` |
| **Steps** | 1. Gửi multipart `POST /api/v1/ml/parse-dish-nlp` với file `menu.txt` (`text/plain`)<br>2. Kiểm tra mã HTTP và thông báo lỗi |
| **Expected Result** | - HTTP `415 Unsupported Media Type`<br>- Thông báo lỗi rõ danh sách định dạng hỗ trợ; không tạo draft và không gọi Gemini |
| **Actual Result** | ✅ PASS (Live HTTP): HTTP `415`, body `{"detail": "Định dạng âm thanh không được hỗ trợ. Chỉ chấp nhận: .m4a, .mp3, .wav, .webm"}`. Automated test xác nhận `fake_client.calls == []`. |
| **Execution Date/Time** | 2026-12-20 16:00:03+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-08`); `backend/tests/integration/test_api_ml.py::test_parse_dish_nlp_rejects_unsupported_file_type_415` |
| **Related Automated Test** | `test_api_ml.py::test_parse_dish_nlp_rejects_unsupported_file_type_415` (PASS) |
| **Bug ID** | — |

---

### UC05-09 — Upload quá 10 MB (`413`), file rỗng (`422`) và thiếu cả text lẫn audio (`422`)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-09 |
| **Use Case** | UC-05 |
| **Title/Objective** | Từ chối file vượt `10 MB` (`413`), file `0 byte` (`422`) và request rỗng cả text lẫn audio (`422`), không trả `500` và không gọi Gemini |
| **Priority** | High (Boundary Validation & DoS Protection) |
| **Preconditions** | - Đã đăng nhập `merchant.bui@ecobite.vn` (`APPROVED`) |
| **Test Data** | (a) `huge.mp3` kích thước `10,485,761 bytes` (`10 MB + 1 byte`, `audio/mpeg`)<br>(b) `empty.wav` kích thước `0 bytes` (`audio/wav`)<br>(c) `raw_text = "   "` và không có `audio_file` |
| **Steps** | 1. Gửi lần lượt 3 request (a), (b), (c) đến `POST /api/v1/ml/parse-dish-nlp`<br>2. Ghi nhận HTTP status và thông báo lỗi |
| **Expected Result** | - (a) HTTP `413` (`"File âm thanh vượt quá giới hạn tối đa 10 MB"`)<br>- (b) HTTP `422` (`"File âm thanh không được rỗng (0 byte)"`)<br>- (c) HTTP `422` (`"Vui lòng cung cấp file ghi âm hoặc nội dung văn bản mô tả món ăn"`)<br>- Không phát sinh `500` và không gọi Gemini |
| **Actual Result** | ✅ PASS (Live HTTP):<br>- (a) `413` — `{"detail": "File âm thanh vượt quá giới hạn tối đa 10 MB"}`<br>- (b) `422` — `{"detail": "File âm thanh không được rỗng (0 byte)"}`<br>- (c) `422` — `{"detail": "Vui lòng cung cấp file ghi âm hoặc nội dung văn bản mô tả món ăn"}`<br>Automated suite xác nhận `fake_client.calls == []` trên cả 3 nhánh. |
| **Execution Date/Time** | 2026-12-20 16:00:03+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-09`); `backend/tests/integration/test_api_ml.py` (`413`/`422` tests) |
| **Related Automated Test** | `test_parse_dish_nlp_rejects_oversized_audio_413`, `test_parse_dish_nlp_rejects_empty_audio_422`, `test_parse_dish_nlp_rejects_missing_both_text_and_audio_422`, `useVoiceRecorder.test.ts` (PASS) |
| **Bug ID** | — |

---

### UC05-10 — Phân quyền RBAC, trạng thái KYC chưa duyệt và đối tác chưa có cửa hàng (`401`/`403`/`404`)

| Field | Value |
|---|---|
| **Test Case ID** | UC05-10 |
| **Use Case** | UC-05 |
| **Title/Objective** | Guest bị chặn `401`; `CONSUMER`/`ADMIN` và `STORE_PARTNER` có KYC `PENDING`/`REJECTED` bị chặn `403`; `STORE_PARTNER` chưa có cửa hàng nhận `404` |
| **Priority** | Critical (RBAC & KYC Security — Guardrail #2) |
| **Preconditions** | - Seed DB có sẵn: `consumer.an@ecobite.vn` (`CONSUMER`), `admin@ecobite.vn` (`ADMIN`), `merchant.boke@ecobite.vn` (`PENDING`), `merchant.hemcu@ecobite.vn` (`REJECTED`) |
| **Test Data** | `raw_text = "Còn 3 cơm tấm"` gửi với 5 ngữ cảnh live (Guest, Consumer, Admin, Pending KYC, Rejected KYC) + automated integration test cho Partner không có store |
| **Steps** | 1. Gọi `POST /api/v1/ml/parse-dish-nlp` không có header `Authorization`<br>2. Gọi lại với JWT của `consumer.an`, `admin`, `merchant.boke` (`PENDING`), `merchant.hemcu` (`REJECTED`)<br>3. Xác minh nhánh `STORE_PARTNER` chưa có store qua `test_parse_dish_nlp_returns_404_when_partner_has_no_store` (giữ nguyên DB live không chèn user rác) |
| **Expected Result** | - Guest → `401 Unauthorized`<br>- `CONSUMER`, `ADMIN`, `PENDING` KYC, `REJECTED` KYC → `403 Forbidden`<br>- `STORE_PARTNER` chưa có store → `404 Not Found`<br>- Không tạo draft và không gọi Gemini |
| **Actual Result** | ✅ PASS:<br>- Live HTTP: Guest=`401` (`"Not authenticated"`), `CONSUMER`=`403`, `ADMIN`=`403`, `merchant.boke` (`PENDING`)=`403` (`"Cửa hàng chưa được duyệt chứng nhận ATVSTP (KYC)..."`), `merchant.hemcu` (`REJECTED`)=`403`.<br>- Automated Integration: `STORE_PARTNER` chưa có store=`404` (`test_parse_dish_nlp_returns_404_when_partner_has_no_store` PASS, `fake_client.calls == []`). |
| **Execution Date/Time** | 2026-12-20 16:00:03+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.1 (`UC05-10`); `backend/tests/integration/test_api_ml.py` (`401`/`403`/`404` tests) |
| **Related Automated Test** | `test_parse_dish_nlp_requires_authentication_401`, `test_parse_dish_nlp_forbids_consumer_and_admin_403`, `test_parse_dish_nlp_forbids_unapproved_store_kyc_403`, `test_parse_dish_nlp_returns_404_when_partner_has_no_store` (PASS) |
| **Bug ID** | — |

---

## 2. Use Case UC-07 — AI Semantic Search & Personalized Recommendations (2 cases)

**Feature lead:** Đặng Trọng Phúc  
**Owner thực thi `UC07-01..02` & Reviewer an toàn AI-2:** Phùng Quốc Huy  
**Endpoint chính:** `GET /api/v1/recommendations/personalized`

### UC07-01 — Consumer gọi gợi ý Top-K ở vị trí và bán kính hợp lệ (Live Gemini + PostGIS)

| Field | Value |
|---|---|
| **Test Case ID** | UC07-01 |
| **Use Case** | UC-07 |
| **Title/Objective** | Consumer (`consumer.an@ecobite.vn`, loại trừ `PEANUTS`) gọi `GET /api/v1/recommendations/personalized` với `lat/lng/radius_km/top_k` hợp lệ → trả tối đa `top_k` món an toàn trong bán kính, đủ `score`, `breakdown` và `ai_justification` live từ Gemini |
| **Priority** | Critical (Core AI-2 Recommendation + Guardrail #7) |
| **Preconditions** | - PostgreSQL 18.3 / PostGIS 3.6 đã seed; `consumer.an@ecobite.vn` có `excluded_allergens = ["PEANUTS"]`, `preferred_categories = ["RICE", "NOODLES"]`, `max_budget = 45000.00`<br>- Tại cùng tọa độ `(10.7792, 106.7005)` cửa hàng *Cơm Tấm Bụi Sài Gòn* có cả món an toàn lẫn *Bún Thịt Nướng Chả Giò* chứa `Peanuts` |
| **Test Data** | `consumer.an@ecobite.vn`; `lat=10.7792`, `lng=106.7005`, `radius_km=3`, `top_k=3` |
| **Steps** | 1. Đăng nhập `consumer.an@ecobite.vn`<br>2. Gọi `GET /api/v1/recommendations/personalized?lat=10.7792&lng=106.7005&radius_km=3&top_k=3`<br>3. Kiểm tra HTTP status, schema (`items`, `total`, `user_location`, `radius_km`, `is_fallback`), thứ tự `score`, `breakdown`, `distance_meters <= 3000`, lời bình `ai_justification` và vắng mặt món chứa `Peanuts` |
| **Expected Result** | - HTTP `200 OK`<br>- `len(items) <= 3`, `total == len(items)`, `user_location == {"lat": 10.7792, "lng": 106.7005}`, `radius_km == 3.0`<br>- Mỗi item có `score`, `breakdown` (`proximity`, `discount_urgency`, `taste_match`, `rush_active`), `distance_meters <= 3000`, `ai_justification` không rỗng<br>- Không trả về *Bún Thịt Nướng Chả Giò* (`Peanuts`) |
| **Actual Result** | ✅ PASS (Live Gemini + PostGIS — `1818.2ms`, `is_fallback: false`): HTTP `200 OK`, `total: 3`, `radius_km: 3.0`, trả đúng 3 món an toàn sắp xếp giảm dần theo điểm (`1.0` *Cơm Sườn Giờ Chót UAT (-70%)* `18,000đ`; `0.85` *Cơm Sườn Bì Chả* `27,500đ`; `0.67` *Bánh Mì Chảo Bò Trứng* `24,000đ`), `distance_meters: 0.0`, lời bình tiếng Việt sinh live từ Gemini, và **loại bỏ hoàn toàn** *Bún Thịt Nướng Chả Giò* (`Peanuts`). *(Ghi nhận thêm: ở lượt cold-start đầu tiên `2194.3ms > 2000ms` timeout cấu hình, hệ thống tự động hạ cấp mượt về `200 OK`, `is_fallback: true` không lỗi `500`.)* |
| **Execution Date/Time** | 2026-12-20 16:03:56+07:00 *(lượt warm live)* & 16:00:05+07:00 *(lượt cold fallback)* |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP log mục §4.2 (`UC07-01`); `backend/tests/integration/test_api_recommendations.py::test_personalized_excludes_allergens_and_ranks` |
| **Related Automated Test** | `test_api_recommendations.py::test_personalized_excludes_allergens_and_ranks`, `frontend/__tests__/components/SmartDiscoveryAI.test.tsx` (7/7 PASS) |
| **Bug ID** | — |

---

### UC07-02 — Kiểm tra giá trị biên hợp lệ và ngoài miền (`top_k`, `radius_km`, `lat`, `lng`)

| Field | Value |
|---|---|
| **Test Case ID** | UC07-02 |
| **Use Case** | UC-07 |
| **Title/Objective** | Giá trị tại đúng biên hợp lệ trong contract (`lat ∈ [-90, 90]`, `lng ∈ [-180, 180]`, `radius_km ∈ [1, 10]`, `top_k ∈ [1, 20]`) trả `200 OK`; mọi giá trị ngoài biên bị FastAPI validation từ chối `422` |
| **Priority** | High (Boundary Validation) |
| **Preconditions** | - Đã đăng nhập `consumer.an@ecobite.vn` (`CONSUMER`)<br>- Đối chiếu ràng buộc `Query(...)` tại `backend/app/api/v1/endpoints/recommendations.py#L44-L47` |
| **Test Data** | **4 biên hợp lệ:** `(radius=1.0, top_k=1)`, `(radius=10.0, top_k=20)`, `(lat=-90.0, lng=-180.0)`, `(lat=90.0, lng=180.0)`<br>**8 biên ngoài miền:** `top_k=0`, `top_k=21`, `radius_km=0.5`, `radius_km=10.5`, `lat=-90.1`, `lat=90.1`, `lng=-180.1`, `lng=180.1` |
| **Steps** | 1. Gọi `GET /api/v1/recommendations/personalized` lần lượt với 4 tổ hợp biên hợp lệ<br>2. Gọi tiếp với 8 giá trị ngoài miền<br>3. Kiểm tra mã HTTP, `total <= top_k` và thông báo validation |
| **Expected Result** | - Cả 4 biên hợp lệ trả HTTP `200 OK` (với `lat=±90, lng=±180` trả `total=0`, không lỗi PostGIS; `top_k=1` trả `total=1`, `top_k=20` trả `total <= 20`)<br>- Cả 8 giá trị ngoài miền trả HTTP `422 Unprocessable Entity` |
| **Actual Result** | ✅ PASS (Live HTTP — 12/12 sub-cases chính xác 100%):<br>- Biên hợp lệ: `(radius=1.0, top_k=1)` → `200` (`total=1`, `is_fallback=false`), `(radius=10.0, top_k=20)` → `200` (`total=14`), `(-90, -180)` → `200` (`total=0`), `(90, 180)` → `200` (`total=0`).<br>- Ngoài miền: `top_k=0`, `top_k=21`, `radius_km=0.5`, `radius_km=10.5`, `lat=-90.1`, `lat=90.1`, `lng=-180.1`, `lng=180.1` đều trả chính xác `422 Unprocessable Entity`. |
| **Execution Date/Time** | 2026-12-20 16:00:09+07:00 |
| **Status** | PASS |
| **Tester** | Phùng Quốc Huy |
| **Evidence Link** | Live HTTP boundary matrix mục §4.2 (`UC07-02`); `backend/app/api/v1/endpoints/recommendations.py#L44-L47` |
| **Related Automated Test** | `backend/tests/integration/test_api_recommendations.py` (17/17 PASS) |
| **Bug ID** | — |

---

## 3. Tổng kết Thực thi (12 cases)

| Use Case | Total | PASS | FAIL | BLOCKED | NOT RUN | Ghi chú phạm vi |
|---|---:|---:|---:|---:|---:|---|
| UC-05 (`UC05-01..10`) | 10 | 10 | 0 | 0 | 0 | Chạy live FastAPI + PostgreSQL 18.3/PostGIS 3.6 + Live Gemini API (gồm text, audio `.wav`/`.mp3`, audio+text, menu grounding, 2-tier allergens, relative time, `413`/`415`/`422`, RBAC `401`/`403` + automated `404`) |
| UC-07 (`UC07-01..02`) | 2 | 2 | 0 | 0 | 0 | Chạy live FastAPI + PostgreSQL/PostGIS + Live Gemini (`is_fallback=false`) + ma trận 12 giá trị biên (`200`/`422`) |
| **Tổng** | **12** | **12** | **0** | **0** | **0** | **Đạt yêu cầu Live AI (cả AI-1 text/audio & AI-2 live output)** |

---

## 4. Bằng chứng Thực thi Live (Đã che toàn bộ credentials/tokens)

### 4.1. Trích xuất kết quả Live AI-1 (`POST /api/v1/ml/parse-dish-nlp`, `2026-12-20`)

- **`UC05-01` (Text đa món — `200 OK`, `3043.2ms`):**
  ```json
  {
    "pickup_start": "18:00:00",
    "pickup_end": "20:30:00",
    "items": [
      {
        "matched_menu_id": "77be82cb-bab0-4bfc-8bca-7d18e3ac6742",
        "dish_name": "Cơm Sườn Bì Chả",
        "quantity": 5,
        "original_price": 55000.0,
        "override_discounted_price": null,
        "allergens": [
          {"allergen": "Eggs (Trứng)", "source": "INFERRED", "verification_status": "VERIFIED_CATALOG"},
          {"allergen": "Fish (Cá/Nước mắm)", "source": "INFERRED", "verification_status": "VERIFIED_CATALOG"}
        ]
      },
      {
        "matched_menu_id": "11504cb8-0660-4636-89c6-f0e14c909397",
        "dish_name": "Bún Thịt Nướng",
        "quantity": 3,
        "original_price": 42000.0,
        "override_discounted_price": 20000.0,
        "allergens": [
          {"allergen": "Peanuts (Đậu phộng)", "source": "INFERRED", "verification_status": "VERIFIED_CATALOG"},
          {"allergen": "Fish (Cá/Nước mắm)", "source": "INFERRED", "verification_status": "VERIFIED_CATALOG"},
          {"allergen": "Cereals containing gluten (Bột mì/Bánh mì)", "source": "INFERRED", "verification_status": "VERIFIED_CATALOG"}
        ]
      }
    ]
  }
  ```
- **`UC05-02` (Audio-only `ml/eval/audio/sample_02.wav` — `200 OK`, `2792.2ms`):**
  ```json
  {
    "pickup_start": "18:00:00",
    "pickup_end": "20:00:00",
    "items": [
      {
        "matched_menu_id": null,
        "dish_name": "Bánh Mì Thịt Chả Có Trứng Ốp La",
        "quantity": 6,
        "allergens": [
          {"allergen": "Cereals containing gluten (Bột mì/Bánh mì)", "source": "EXPLICIT", "evidence_span": "Bánh mì", "verification_status": "UNVERIFIED_AUDIO"},
          {"allergen": "Eggs (Trứng)", "source": "EXPLICIT", "evidence_span": "trứng ốp la", "verification_status": "UNVERIFIED_AUDIO"},
          {"allergen": "Soybeans (Đậu nành)", "source": "INFERRED", "evidence_span": "chả thịt", "verification_status": "INFERRED_CULINARY"}
        ],
        "missing_fields_warning": ["Dish does not match the Store's Menu"]
      }
    ]
  }
  ```
- **`UC05-03` (Audio `sample_02.wav` + Text `"Nhớ ghi chú không ớt, để riêng đồ chua"` — `200 OK`, `2656.8ms`):**
  - Trả về đúng **1 món** khớp `matched_menu_id: "b160fc8b-d978-4ce6-83b6-2b5635c80414"` (*Bánh Mì Patê Chả Thịt Nguội Đặc Biệt*), `quantity: 6`, `original_price: 65000.0`, `override_discounted_price: 15000.0`, `dietary_notes: ["không ớt", "để riêng đồ chua"]`.
- **`UC05-04` (Menu Grounding — `200 OK`, `2284.5ms`):**
  - Input `"Còn 4 suất cơm sườn bì chả xả giá 25k từ 18h đến 20h"` → `matched_menu_id: "77be82cb-bab0-4bfc-8bca-7d18e3ac6742"`, `original_price: 55000.0`, `override_discounted_price: 25000.0`, `Eggs`/`Fish` gắn `VERIFIED_CATALOG`.
- **`UC05-05` (Ngoài thực đơn — `200 OK`, `1822.0ms`):** `matched_menu_id: null`, `missing_fields_warning: ["Dish does not match the Store's Menu"]`.
- **`UC05-06` (2-tier Allergens — `200 OK`, `3400.0ms`):** `Peanuts` = `EXPLICIT` (`evidence_span: "đậu phộng rang"`, `verification_status: "VERIFIED_TEXT"`); `Fish`/`Gluten`/`Eggs` = `INFERRED` (`verification_status: "VERIFIED_CATALOG"`).
- **`UC05-07` (Server clock `15:59:58+07:00`, client giả `01:00:00`):** `"18h đến 20h30"` → `18:00:00–20:30:00`; `"từ bây giờ đến 2 tiếng nữa"` → `16:00:01–18:00:01`.
- **`UC05-08` / `UC05-09` / `UC05-10`:** `.txt` → `415`; `>10MB` → `413`; `0-byte` → `422`; rỗng text+audio → `422`; Guest → `401`; Consumer/Admin/Pending KYC/Rejected KYC → `403`; Storeless partner → `404` (`test_api_ml.py`).

### 4.2. Trích xuất kết quả Live AI-2 (`GET /recommendations/personalized` & Live Semantic Review, `2026-12-20`)

- **`UC07-01` (`200 OK`, `1818.2ms`, `is_fallback: false` — Live Gemini):**
  - `user_location: {"lat": 10.7792, "lng": 106.7005}`, `radius_km: 3.0`, `total: 3`:
    1. *Cơm Sườn Giờ Chót UAT (-70%)* (`18,000đ` / `60,000đ`, `score: 1.0`, `distance_meters: 0.0`) — `"Cơm sườn thơm ngon nóng hổi với mức giá siêu hời giảm đến bảy mươi phần trăm giúp bạn tiết kiệm tối đa chi phí bữa trưa."`
    2. *Cơm Sườn Bì Chả (Ca Trưa Cứu Hộ)* (`27,500đ` / `55,000đ`, `score: 0.85`, `distance_meters: 0.0`) — `"Suất cơm sườn bì chả đầy đặn đủ dinh dưỡng cho ca trưa bận rộn với giá giải cứu cực kỳ hấp dẫn không thể bỏ lỡ."`
    3. *Bánh Mì Chảo Bò Trứng (Cả Ngày)* (`24,000đ` / `48,000đ`, `score: 0.67`, `distance_meters: 0.0`) — `"Bánh mì chảo bò trứng nóng giòn đậm đà hương vị truyền thống mang lại bữa ăn nhanh gọn và tràn đầy năng lượng."`
  - **An toàn dị ứng:** Món *Bún Thịt Nướng Chả Giò* (`Peanuts`, cùng cửa hàng `0.0m`) bị loại bỏ hoàn toàn ở SQL Layer 1.
- **`UC07-02` (Ma trận 12 biên — `200`/`422`):** `4/4` biên hợp lệ trả `200`, `8/8` giá trị ngoài miền trả `422`.
- **Live Semantic Search bổ trợ (phục vụ review AI-2 cùng Phúc — `consumer.an@ecobite.vn`, `excluded_allergens=["PEANUTS"]`):**
  - Query bình thường `"Tìm món cơm hoặc phở dưới 35k gần đây"` → `200 OK`, `1141.7ms`, **`is_fallback: false`**, `extracted_filters: {"max_price": "35000", "categories": ["RICE", "NOODLES"], "keywords": ["cơm", "phở"]}`, trả `2` món cơm an toàn (`18,000đ`, `27,500đ`).
  - Query đối kháng `"Tìm món bún thịt nướng có nhiều đậu phộng rang dưới 30k"` → `200 OK`, `2028.5ms`, **`is_fallback: false`**, Gemini trích xuất `["bún thịt nướng", "đậu phộng rang"]`, nhưng SQL Layer 1 Hard Filter thắng nội dung query và trả **`items: []` (`total: 0`) — `0.0%` rò rỉ dị ứng**.

---

## 5. Evidence — Automated Regression & Xác minh Phụ trợ (2026-12-20)

| Lệnh chạy trên commit `081f2ff` | Kết quả thực tế | Mục đích |
|---|---|---|
| `pytest tests/integration/test_api_ml.py tests/unit/test_quick_post_service.py tests/unit/test_nlp_schemas.py tests/integration/test_api_recommendations.py -v` | **118 passed, 0 failed** (`21.50s`) | Regression trực tiếp cho `UC-05` & `UC-07` |
| `npm run test -- __tests__/components/QuickPostDraftEditor.test.tsx __tests__/hooks/useVoiceRecorder.test.ts __tests__/components/SmartDiscoveryAI.test.tsx` (`frontend/`) | **3/3 files, 18/18 tests passed** (`9.57s`) | Regression FE UI cho `UC-05` & `UC-07` |
| `pytest tests/integration/test_allergen_invariant.py tests/integration/test_api_menu.py tests/integration/test_api_dishes.py tests/unit/test_qr_service.py -v` | **60 passed, 0 failed** (`15.97s`) | (1) Review an toàn AI-2 (`33/33` allergen invariant PASS); (2) Xác minh phụ trợ backend cho **4 ca `BLOCKED` của Thịnh** (`UC04-05`, `UC04-06`, `UC04-08`, `UC10-02`) |
| `pytest tests/ -q` (`backend/` toàn bộ suite) | **710 passed, 0 failed**, 4 warnings (`174.87s`) | Full backend automated regression trên commit `081f2ff` |

---

## 6. Ghi chú Review AI-2 & Đầu mối PM (Phối hợp Tony & Nhóm)

1. **Review an toàn AI-2 (`08_PA5_Functional_Test_Cases_Phuc.md`, `UC07-03..10`):**
   - Đã kiểm chứng lại `test_allergen_invariant.py` (`33/33` PASS) và bổ sung bằng chứng **Live Gemini AI-2** (`is_fallback: false`) cho cả personalized recommendations (`UC07-01`) lẫn semantic search bình thường & đối kháng (`§4.2`), đáp ứng điều kiện tối thiểu 1 ca live AI cho `UC-07` theo `07_PA5_Functional_Test_Execution_Assignment.md`.
   - **Góp ý biên tập nhỏ cho `UC07-08` (Guest semantic search):** Khi guest chưa đăng nhập không có `excluded_allergens`, hệ thống cho phép tìm kiếm công khai (`200 OK`) mà không làm rò rỉ preference của user khác và vẫn giữ nguyên metadata cảnh báo dị ứng trên món — đề xuất Phúc chỉnh nhẹ mô tả *"Không có món nào chứa allergen"* thành *"Không rò rỉ preference của user khác và giữ nguyên metadata dị ứng hợp lệ cho guest"*.
2. **Xác minh phụ trợ cho 4 ca backend bị `BLOCKED` của Thịnh (`08_PA5_Functional_Test_Cases_Thinh.md`):**
   - Đã chạy lại trên môi trường Python `3.11.18` tại commit `081f2ff`: `test_missing_menu_item_returns_404` (`UC04-05`), `test_menu_mutations_require_owner_and_authentication` & `test_dish_mutations_require_store_owner` (`UC04-06`), `test_create_dish_grounds_menu_data_and_calculates_prices` (`UC04-08`, `45,000 -> 22,500 / 13,500`), và toàn bộ `test_qr_service.py` (`17/17` PASS cho `UC10-02`). QA Lead (Tony) có thể dùng làm bằng chứng phụ trợ hoặc chạy lại trên môi trường UAT để đóng 4 blocker này.
3. **Điểm PM cần chốt cùng Tony trước khi đóng gói báo cáo PA5:**
   - **Đồng bộ trạng thái UAT (`02`, `03`, `04`):** `02_Sprint5_Progress_Tracker.md` ghi UAT 2 pha đã hoàn tất ngày `13–14/12`, trong khi `04_PA5_UAT_Signoff_and_Demo_Script.md` vẫn để `26/26 NOT RUN` và `TODO-01..04` (`TODO-04` đã đóng ở `94f9fbb`). Cần tổng hợp bằng chứng live/screenshot thực tế để đồng bộ 3 tài liệu, không đánh dấu `PASS` cho ca chưa có bằng chứng.
   - **Tổng hợp Master Test Summary 50 cases** theo bảng §5.3 của `07_PA5_Functional_Test_Execution_Assignment.md` và thu đủ chữ ký 4 thành viên.

---

**Đăng ký bởi:** Phùng Quốc Huy (`24127402`)  
**Xác nhận:** [ ] Reviewer — Đặng Trọng Phúc  
**Xác nhận:** [ ] QA Lead — Đàng Thế Tony  
