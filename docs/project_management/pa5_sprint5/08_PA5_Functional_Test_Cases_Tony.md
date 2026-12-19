# PA5 — Test Cases dành cho Đàng Thế Tony

> **Owner:** Đàng Thế Tony (QA / Testing Lead — Backend Engineer)  
> **Mã SV:** 24127561  
> **Tasks được giao:** UC08-01..06 (6 cases) + UC10-04..10 (7 cases) = **13 cases**  
> **Execution date:** 2026-12-19  
> **Test environment:** Windows 11, Python 3.11.9, SQLite in-memory / FastAPI ASGI  
> **Backend commit SHA:** `d91641329001ca2b1769641a67f2895da69e6e65`

---

## 1. Use Case UC-08 — Place Rescue Order & Pay via VNPay (6 cases)

**Feature lead:** Đàng Thế Tony  
**Reviewer:** Võ Ngọc Thịnh  

### UC08-01 — Consumer đặt món còn hàng hợp lệ

| Field | Value |
|---|---|
| **Test Case ID** | UC08-01 |
| **Use Case** | UC-08 |
| **Title/Objective** | Consumer đặt món còn hàng hợp lệ, backend tự tính tổng tiền và trừ kho nguyên tử |
| **Priority** | High (Core Order Flow + Guardrail #4) |
| **Preconditions** | - Món `dish_id` có `status = ACTIVE`, `remaining_quantity >= quantity`, trong khung giờ nhận món<br>- Tài khoản `CONSUMER` đã đăng nhập |
| **Test Data** | `consumer.an@ecobite.vn` / `Password123!`, `dish_id`, `quantity = 2`, `payment_method = "COD"` |
| **Steps** | 1. Đăng nhập vai trò `CONSUMER`<br>2. Gửi `POST /api/v1/orders` với `dish_id`, `quantity = 2`, `payment_method = "COD"`<br>3. Kiểm tra response và `remaining_quantity` của món |
| **Expected Result** | - HTTP 201 Created<br>- `total_amount` do backend tự tính theo giá giải cứu hiện hành<br>- `remaining_quantity` giảm đúng 1 lần theo `quantity` |
| **Actual Result** | ✅ PASS — đơn hàng được tạo (`201`), tổng tiền backend tự tính và tồn kho giảm đúng |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_consumer_places_order_and_stock_decrements` |
| **Related Automated Test** | `test_consumer_places_order_and_stock_decrements` (PASS) |
| **Bug ID** | — |

---

### UC08-02 — Đặt vượt tồn hoặc hai consumer cùng lấy suất cuối

| Field | Value |
|---|---|
| **Test Case ID** | UC08-02 |
| **Use Case** | UC-08 |
| **Title/Objective** | Chống overselling khi đặt vượt tồn hoặc 2 consumer tranh chấp suất cuối đồng thời |
| **Priority** | Critical (Anti-Overselling Guardrail #4) |
| **Preconditions** | - Món `dish_id` có `remaining_quantity = 1`, `status = ACTIVE`<br>- Hai tài khoản `CONSUMER` hợp lệ |
| **Test Data** | 2 consumer accounts, `quantity = 1` đồng thời (và `quantity > remaining_quantity`) |
| **Steps** | 1. Gửi `POST /api/v1/orders` với `quantity` vượt tồn<br>2. Reset tồn về `1`, gửi 2 request `POST /api/v1/orders` (`quantity = 1`) đồng thời |
| **Expected Result** | - Đặt vượt tồn trả HTTP 409 Conflict<br>- Tranh chấp đồng thời: đúng 1 request trả HTTP 201 Created, request còn lại trả HTTP 409 Conflict; `remaining_quantity = 0` (không âm) |
| **Actual Result** | ✅ PASS — atomic decrement và concurrency lock chặn oversell 100% |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_order_with_insufficient_stock_returns_409`; `tests/integration/test_order_concurrency.py::test_order_placement_concurrency_benchmark` |
| **Related Automated Test** | `test_order_with_insufficient_stock_returns_409`, `test_order_placement_concurrency_benchmark` (PASS) |
| **Bug ID** | — |

---

### UC08-03 — Guest hoặc role không phải consumer gọi đặt đơn

| Field | Value |
|---|---|
| **Test Case ID** | UC08-03 |
| **Use Case** | UC-08 |
| **Title/Objective** | Chỉ `CONSUMER` được phép đặt đơn; Guest (`401`) và `STORE_PARTNER`/`ADMIN` (`403`) bị chặn |
| **Priority** | High (RBAC Enforcement) |
| **Preconditions** | - Món `dish_id` đang `ACTIVE`<br>- Có request không token và token `STORE_PARTNER` |
| **Test Data** | Guest (no `Authorization` header), `merchant.bui@ecobite.vn` |
| **Steps** | 1. Gọi `POST /api/v1/orders` không kèm token<br>2. Gọi `POST /api/v1/orders` với token `STORE_PARTNER` |
| **Expected Result** | - Guest → HTTP 401 Unauthorized<br>- `STORE_PARTNER` → HTTP 403 Forbidden<br>- Không tạo order và không trừ kho |
| **Actual Result** | ✅ PASS — RBAC chặn đúng role không phải consumer |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_store_partner_cannot_place_rescue_order` |
| **Related Automated Test** | `test_store_partner_cannot_place_rescue_order` (PASS) |
| **Bug ID** | — |

---

### UC08-04 — Consumer hủy đơn chưa thanh toán còn trong thời hạn

| Field | Value |
|---|---|
| **Test Case ID** | UC08-04 |
| **Use Case** | UC-08 |
| **Title/Objective** | Consumer hủy đơn `CONFIRMED` (`payment_status = PENDING`) trước `pickup_deadline` và hoàn kho đúng 1 lần |
| **Priority** | High (Order Lifecycle + Inventory Restore) |
| **Preconditions** | - Có đơn `order_id` ở trạng thái `CONFIRMED`, chưa thanh toán, chưa quá `pickup_deadline` |
| **Test Data** | `consumer.an@ecobite.vn`, `order_id` |
| **Steps** | 1. Consumer sở hữu đơn gọi `PATCH /api/v1/orders/{order_id}/cancel`<br>2. Kiểm tra trạng thái đơn và `remaining_quantity` của món |
| **Expected Result** | - HTTP 200 OK<br>- Đơn chuyển `status = CANCELLED`<br>- `remaining_quantity` được hoàn lại đúng số lượng đã đặt |
| **Actual Result** | ✅ PASS — hủy đơn thành công và hoàn kho nguyên tử đúng 1 lần |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_consumer_can_cancel_own_order_before_deadline` |
| **Related Automated Test** | `test_consumer_can_cancel_own_order_before_deadline` (PASS) |
| **Bug ID** | — |

---

### UC08-05 — Hủy đơn đã `PAID` hoặc qua pickup deadline

| Field | Value |
|---|---|
| **Test Case ID** | UC08-05 |
| **Use Case** | UC-08 |
| **Title/Objective** | Chặn hủy đơn đã `PAID` hoặc đã quá `pickup_deadline` (`409 Conflict`) |
| **Priority** | High (Business Guardrail) |
| **Preconditions** | - Có đơn đã qua `pickup_deadline` hoặc đã `payment_status = PAID` |
| **Test Data** | `order_id` đã quá hạn / đã thanh toán |
| **Steps** | 1. Gọi `PATCH /api/v1/orders/{order_id}/cancel` với đơn quá hạn / đơn `PAID`<br>2. Kiểm tra trạng thái đơn và tồn kho |
| **Expected Result** | - HTTP 409 Conflict<br>- Trạng thái đơn và tồn kho không bị sửa đổi |
| **Actual Result** | ✅ PASS — cả đơn quá deadline và đơn `PAID` đều bị chặn với `409 Conflict` |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_cancel_after_pickup_deadline_returns_409` |
| **Related Automated Test** | `test_cancel_after_pickup_deadline_returns_409` (PASS) |
| **Bug ID** | — |

---

### UC08-06 — Xem order list/detail, filter và quyền sở hữu

| Field | Value |
|---|---|
| **Test Case ID** | UC08-06 |
| **Use Case** | UC-08 |
| **Title/Objective** | Lọc/phân trang lịch sử đơn, kiểm tra quyền sở hữu và ẩn `qr_token` đúng role/trạng thái |
| **Priority** | High (Privacy + RBAC) |
| **Preconditions** | - Có đơn thuộc các consumer/store khác nhau với nhiều trạng thái |
| **Test Data** | Consumer A, Consumer B, Store Partner, Admin |
| **Steps** | 1. Gọi `GET /api/v1/orders/me?status=...&skip=0&limit=...` với Consumer A<br>2. Gọi `GET /api/v1/orders/{order_of_B}` với Consumer A<br>3. Gọi `GET /api/v1/orders/{order_id}` với Store Partner / Admin |
| **Expected Result** | - `GET /orders/me` lọc và phân trang đúng<br>- Consumer khác xem chi tiết bị HTTP 403 Forbidden<br>- `qr_token` bị ẩn với Store Partner, Admin và đơn `VNPAY` chưa thanh toán |
| **Actual Result** | ✅ PASS — phân trang, filter, RBAC 403/404 và ẩn `qr_token` hoạt động chính xác |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_consumer_gets_own_orders_with_pagination_and_status_filter`; `test_get_order_detail_rbac_and_404` |
| **Related Automated Test** | `test_consumer_gets_own_orders_with_pagination_and_status_filter`, `test_get_order_detail_rbac_and_404` (PASS) |
| **Bug ID** | — |

---

## 2. Use Case UC-10 — Verify Pickup QR & Complete Handover (7 cases)

**Feature lead:** Đàng Thế Tony  
**Reviewer UI:** Võ Ngọc Thịnh  

### UC10-04 — Chủ quán đúng quét QR còn hiệu lực

| Field | Value |
|---|---|
| **Test Case ID** | UC10-04 |
| **Use Case** | UC-10 |
| **Title/Objective** | Chủ quán sở hữu cửa hàng quét QR hợp lệ → `200 OK`, đơn chuyển `COMPLETED` và cộng Điểm Xanh 1 lần |
| **Priority** | Critical (Core Handover + Guardrail #3) |
| **Preconditions** | - Đơn `CONFIRMED`/`PAID` thuộc store của `STORE_PARTNER`<br>- Consumer có `qr_token` HMAC-SHA256 còn hiệu lực (`is_used = false`) |
| **Test Data** | `merchant.bui@ecobite.vn`, `qr_token` hợp lệ |
| **Steps** | 1. Đăng nhập `STORE_PARTNER` sở hữu store<br>2. Gửi `POST /api/v1/orders/verify-qr` với `{"qr_token": "<valid_token>"}`<br>3. Kiểm tra trạng thái đơn, `QRToken.is_used` và Điểm Xanh |
| **Expected Result** | - HTTP 200 OK<br>- `QRToken.is_used = true`, đơn chuyển `COMPLETED`<br>- Cộng Điểm Xanh đúng 1 lần; đơn `COD` chuyển `payment_status = PAID` |
| **Actual Result** | ✅ PASS — xác thực QR thành công, đơn hoàn tất và cộng Điểm Xanh đúng |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_success_as_store_owner` |
| **Related Automated Test** | `test_verify_qr_success_as_store_owner` (PASS) |
| **Bug ID** | — |

---

### UC10-05 — Sửa payload/chữ ký QR

| Field | Value |
|---|---|
| **Test Case ID** | UC10-05 |
| **Use Case** | UC-10 |
| **Title/Objective** | Token bị sửa chữ ký HMAC hoặc sửa payload bị từ chối với `400 Bad Request` |
| **Priority** | Critical (HMAC-SHA256 Integrity) |
| **Preconditions** | - Có `qr_token` hợp lệ |
| **Test Data** | `qr_token` bị thay đổi 1 ký tự ở `signature` hoặc `order_id` |
| **Steps** | 1. Sửa chữ ký/payload của `qr_token`<br>2. Gửi `POST /api/v1/orders/verify-qr` |
| **Expected Result** | - HTTP 400 Bad Request (`"Chữ ký mã QR không hợp lệ"`)<br>- Đơn hàng và token gốc không bị thay đổi |
| **Actual Result** | ✅ PASS — phát hiện và từ chối cả chữ ký giả lẫn payload bị chỉnh sửa |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_invalid_signature_rejected`; `test_verify_qr_tampered_payload_rejected` |
| **Related Automated Test** | `test_verify_qr_invalid_signature_rejected`, `test_verify_qr_tampered_payload_rejected` (PASS) |
| **Bug ID** | — |

---

### UC10-06 — Quét token hết hạn

| Field | Value |
|---|---|
| **Test Case ID** | UC10-06 |
| **Use Case** | UC-10 |
| **Title/Objective** | Token vượt quá `expires_at` bị từ chối với `400 Bad Request` |
| **Priority** | High (QR TTL Enforcement) |
| **Preconditions** | - Có `qr_token` có `expires_at < now` |
| **Test Data** | `qr_token` đã hết hạn |
| **Steps** | 1. Gửi `POST /api/v1/orders/verify-qr` với token đã hết hạn<br>2. Kiểm tra trạng thái đơn |
| **Expected Result** | - HTTP 400 Bad Request (`"Mã QR đã hết hạn sử dụng"`)<br>- Đơn không chuyển `COMPLETED` |
| **Actual Result** | ✅ PASS — token hết hạn bị từ chối chính xác |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_expired_token_rejected`; `tests/unit/test_qr_service.py::test_expired_token_is_rejected` |
| **Related Automated Test** | `test_verify_qr_expired_token_rejected`, `test_expired_token_is_rejected` (PASS) |
| **Bug ID** | — |

---

### UC10-07 — Quét lại token đã dùng (replay)

| Field | Value |
|---|---|
| **Test Case ID** | UC10-07 |
| **Use Case** | UC-10 |
| **Title/Objective** | Quét lại `qr_token` đã sử dụng (`is_used = true`) bị từ chối và không cộng điểm lần hai |
| **Priority** | Critical (Replay Attack Prevention) |
| **Preconditions** | - `qr_token` đã được quét thành công trước đó (`is_used = true`) |
| **Test Data** | Cùng `qr_token` đã dùng ở `UC10-04` |
| **Steps** | 1. Gửi lại `POST /api/v1/orders/verify-qr` với cùng `qr_token`<br>2. Kiểm tra Điểm Xanh và trạng thái đơn |
| **Expected Result** | - HTTP 400 Bad Request (`"Mã QR đã được sử dụng trước đó!"`)<br>- Không phát sinh hoàn tất đơn hay cộng Điểm Xanh lần hai |
| **Actual Result** | ✅ PASS — replay attack bị chặn triệt để |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_already_used_token_rejected`; `tests/unit/test_qr_service.py::test_atomic_mark_token_as_used_prevents_replay_attack` |
| **Related Automated Test** | `test_verify_qr_already_used_token_rejected`, `test_atomic_mark_token_as_used_prevents_replay_attack` (PASS) |
| **Bug ID** | — |

---

### UC10-08 — Quán khác, consumer hoặc guest gọi verify

| Field | Value |
|---|---|
| **Test Case ID** | UC10-08 |
| **Use Case** | UC-10 |
| **Title/Objective** | Chặn Guest (`401`), `CONSUMER` (`403`) và `STORE_PARTNER` của quán khác (`403`) khi gọi verify QR |
| **Priority** | Critical (Ownership & RBAC) |
| **Preconditions** | - Có `qr_token` hợp lệ thuộc Store A<br>- Có Guest, Consumer và Partner B (Store B) |
| **Test Data** | Guest, `consumer.an@ecobite.vn`, `merchant.huynhhoa@ecobite.vn` |
| **Steps** | 1. Gọi `POST /api/v1/orders/verify-qr` không token<br>2. Gọi với token `CONSUMER`<br>3. Gọi với token Partner B |
| **Expected Result** | - Guest → HTTP 401 Unauthorized<br>- `CONSUMER` và Partner B → HTTP 403 Forbidden<br>- Đơn vẫn chưa hoàn tất, `is_used = false` |
| **Actual Result** | ✅ PASS — phân quyền 401/403 hoạt động chính xác |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_wrong_store_partner_forbidden`; `test_verify_qr_unauthenticated_and_consumer_rejected` |
| **Related Automated Test** | `test_verify_qr_wrong_store_partner_forbidden`, `test_verify_qr_unauthenticated_and_consumer_rejected` (PASS) |
| **Bug ID** | — |

---

### UC10-09 — Token thuộc user/order khác hoặc order đã cancelled/không đúng trạng thái

| Field | Value |
|---|---|
| **Test Case ID** | UC10-09 |
| **Use Case** | UC-10 |
| **Title/Objective** | Từ chối QR nếu không khớp `user_id`/`order_id` (`400`) hoặc đơn đã `CANCELLED`/không hợp lệ (`409`) |
| **Priority** | High (State & Data Integrity) |
| **Preconditions** | - Có đơn đã `CANCELLED` (từng có `qr_token`) và case payload sai `user_id`/`order_id` |
| **Test Data** | `qr_token` của đơn `CANCELLED`, `qr_token` sai `user_id`/`order_id` |
| **Steps** | 1. Gửi `POST /api/v1/orders/verify-qr` với token của đơn `CANCELLED`<br>2. Gửi token có `user_id`/`order_id` không khớp |
| **Expected Result** | - Đơn `CANCELLED` → HTTP 409 Conflict<br>- Token sai `user_id`/`order_id` → HTTP 400 Bad Request (`"Mã QR không khớp với dữ liệu đơn hàng"`) |
| **Actual Result** | ✅ PASS — cả 2 trường hợp đều bị từ chối đúng mã lỗi |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_wrong_user_or_order`; `test_verify_qr_invalid_order_status_rejected` |
| **Related Automated Test** | `test_verify_qr_wrong_user_or_order`, `test_verify_qr_invalid_order_status_rejected` (PASS) |
| **Bug ID** | — |

---

### UC10-10 — Hai lần scan cùng token gần đồng thời

| Field | Value |
|---|---|
| **Test Case ID** | UC10-10 |
| **Use Case** | UC-10 |
| **Title/Objective** | Hai request verify cùng `qr_token` đồng thời → tối đa 1 lần thành công, không cộng điểm hai lần |
| **Priority** | Critical (Concurrency + Distributed Lock) |
| **Preconditions** | - Đơn `CONFIRMED`/`PAID` với 1 `qr_token` hợp lệ (`is_used = false`) |
| **Test Data** | 2 request đồng thời `POST /api/v1/orders/verify-qr` với cùng `qr_token` |
| **Steps** | 1. Gửi đồng thời 2 request `POST /api/v1/orders/verify-qr` cùng `qr_token`<br>2. Kiểm tra response của 2 request và Điểm Xanh của consumer |
| **Expected Result** | - Đúng 1 request trả HTTP 200 OK<br>- Request còn lại trả HTTP 400 Bad Request hoặc HTTP 409 Conflict<br>- Consumer chỉ được cộng Điểm Xanh đúng 1 lần |
| **Actual Result** | ✅ PASS — lock + atomic update đảm bảo chỉ 1 lần redeem thành công |
| **Execution Date/Time** | 2026-12-19 15:59:00+07:00 |
| **Status** | PASS |
| **Tester** | Đàng Thế Tony |
| **Evidence Link** | `tests/integration/test_api_orders.py::test_verify_qr_concurrent_double_redeem` |
| **Related Automated Test** | `test_verify_qr_concurrent_double_redeem` (PASS) |
| **Bug ID** | — |

---

## 3. Bug Report Lịch sử Đã Xác minh (`BUG-PA5-001`)

| Field bắt buộc | Nội dung |
|---|---|
| **Bug ID** | `BUG-PA5-001` |
| **Linked Test Case ID(s)** | `UC04-08`; Automated ref: `tests/integration/test_api_dishes.py::test_create_dish_grounds_menu_data_and_calculates_prices` |
| **Title / Description** | `DishService` từng ghi nhận `rescue_price = 13500.00` (`-70%`) thay vì `22500.00` (`-50%`) khi tạo món dư trong rush window |
| **Steps to Reproduce** | 1. Tạo `MenuItem` với `original_price = 45000.00`<br>2. Tạo surplus dish trong rush window không truyền `override_discounted_price`<br>3. Kiểm tra `rescue_price` và `rule_discount_price` *(ngày chạy & tester phát hiện ban đầu không còn lưu nguyên văn trong git log)* |
| **Expected vs Actual** | - **Expected**: `rescue_price = 22500.00` (`-50%`), `rule_discount_price = 13500.00` (`-70%`)<br>- **Actual (trước fix)**: `rescue_price = 13500.00` |
| **Severity / Priority** | High / P1 |
| **Status** | `CLOSED` |
| **Evidence / Fix / Retest** | Commit fix `ae55980` (`fix(dish): keep rescue_price at -50% and rule_discount_price at -70% regardless of rush window`, `2026-12-06`, `TrongPhuc61206`) trên `backend/app/services/dish_service.py`; rerun `test_create_dish_grounds_menu_data_and_calculates_prices` PASS (`45,000 VND -> rescue_price 22,500.00, rule_discount_price 13,500.00`). |

---

## 4. Tổng kết

| Use Case | Total | PASS | FAIL | BLOCKED | NOT RUN |
|---|---:|---:|---:|---:|---:|
| UC-08 (`UC08-01..06`) | 6 | 6 | 0 | 0 | 0 |
| UC-10 (`UC10-04..10`) | 7 | 7 | 0 | 0 | 0 |
| **Tổng** | **13** | **13** | **0** | **0** | **0** |

---

## 5. Evidence — Automated Regression Test Results (2026-12-19)

| Lệnh | Kết quả |
|---|---|
| `pytest tests/integration/test_api_orders.py tests/integration/test_order_concurrency.py tests/unit/test_qr_service.py -q` | **47 passed**, 0 failed, 1 warning, `8.90s` |

---

## 6. Blockers & Follow-ups

| ID | Blocker | Owner | Impact | Status |
|---|---|---|---|---|
| — | — | — | — | — |

---

*Note:*  
- Toàn bộ 13 ca trên được chạy xác thực ngày `2026-12-19` thông qua bộ integration/unit tests của backend (`47 passed, 0 failed`).  
- Không có `FAIL` hoặc `BLOCKED`.  
- Nếu cần bằng chứng thao tác trên trình duyệt thật (screenshot/video UI `/orders`, `/store/verify-qr`) cho đợt kiểm tra cuối của giảng viên, cần bổ sung screenshot tương ứng từ browser UAT.

---

**Đăng ký bởi:** Đàng Thế Tony  
**Xác nhận:** [ ] PM — Phùng Quốc Huy  
**Xác nhận:** [ ] Reviewer — Võ Ngọc Thịnh  
