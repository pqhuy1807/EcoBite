# PA5 — Test Cases dành cho Võ Ngọc Thịnh

> **Owner:** Võ Ngọc Thịnh (Frontend & UI/UX Lead)  
> **Mã SV:** 24127246  
> **Tasks được giao:** `UC04-01..10` (10 cases) + `UC10-01..03` (3 cases) = **13 cases** *(+ xác minh `TODO-04` & Frontend Coverage)*  
> **Execution date:** 2026-12-19  
> **Test environment:** Windows 11, Node.js `v24.x` / npm, Next.js `14.2.35`, Vitest `5.1.1` (`jsdom` + `@vitest/coverage-v8`) *(không có Python/PostgreSQL runtime cục bộ trên máy này để chạy lại `pytest` hay live Chrome UAT)*  
> **Baseline Commit SHA:** `7f08962` (`dev`, đã tích hợp `94f9fbb` nâng FE coverage lên `88.82%` / `90.07%`)

---

## 1. Use Case UC-04 — Manage Base Menu & Active Surplus Dishes (10 cases)

**Feature lead:** Võ Ngọc Thịnh  
**Reviewer:** Đặng Trọng Phúc  

### UC04-01 — Chủ quán đã duyệt tạo menu item hợp lệ

| Field | Value |
|---|---|
| **Test Case ID** | UC04-01 |
| **Use Case** | UC-04 |
| **Title/Objective** | Chủ quán có cửa hàng `APPROVED` tạo mới món trong Thực đơn gốc (`/store/menu`) và lưu thành công |
| **Priority** | High (Core Merchant Flow — F2) |
| **Preconditions** | - Tài khoản `STORE_PARTNER` đã đăng nhập và cửa hàng ở trạng thái `APPROVED`<br>- Đang mở trang `/store/menu` |
| **Test Data** | `name: "Phở bò đặc biệt"`, `category: "NOODLES"`, `original_price: 60000`, `image_url: "https://example.com/pho.jpg"`, `base_allergens: ["Fish (Cá/Nước mắm)"]` |
| **Steps** | 1. Đăng nhập `STORE_PARTNER` và truy cập `/store/menu`<br>2. Nhập tên món, danh mục, giá gốc, URL ảnh và chất gây dị ứng<br>3. Bấm **"Thêm vào Thực đơn gốc"** (`POST /api/v1/stores/{store_id}/menu-items`) |
| **Expected Result** | - API trả `201 Created`<br>- Món ăn hiển thị ngay trong danh sách thực đơn đang phục vụ với đúng tên, danh mục, giá gốc và dị ứng |
| **Actual Result** | PASS (FE Automated) — UI gọi `menuService.createMenuItem`, thêm `"Phở bò đặc biệt"` vào danh sách đang phục vụ và hiển thị toast thành công |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/StoreMenuAndVnpayReturnPages.test.tsx` (`StoreMenuPage (/store/menu)`) |
| **Related Automated Test** | `StoreMenuAndVnpayReturnPages.test.tsx`; Backend ref: `test_api_menu.py::test_create_and_list_menu_items` |
| **Bug ID** | — |

---

### UC04-02 — Tạo menu item với giá không hợp lệ (`0` hoặc âm)

| Field | Value |
|---|---|
| **Test Case ID** | UC04-02 |
| **Use Case** | UC-04 |
| **Title/Objective** | Hệ thống từ chối tạo món trong Thực đơn gốc khi `original_price <= 0` |
| **Priority** | Medium (Input Validation) |
| **Preconditions** | - Partner `APPROVED` đang ở form tạo món `/store/menu` |
| **Test Data** | `original_price = 0` hoặc `-10000` |
| **Steps** | 1. Nhập `original_price <= 0`<br>2. Gửi form **"Thêm vào Thực đơn gốc"** |
| **Expected Result** | - Client validation (`priceNum <= 0` trong `store/menu/page.tsx`) chặn gửi request và báo lỗi `"Giá gốc phải lớn hơn 0 VNĐ."`<br>- API trực tiếp trả `422 Unprocessable Entity` |
| **Actual Result** | PASS (Source & Guard Verified) — `store/menu/page.tsx` chặn `Number.isNaN(priceNum) \|\| priceNum <= 0` trước khi gọi `menuService.createMenuItem` |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/src/app/store/menu/page.tsx#L138-L141` |
| **Related Automated Test** | Backend ref: `test_api_menu.py::test_menu_rejects_nonpositive_price` |
| **Bug ID** | — |

---

### UC04-03 — Cập nhật menu item rồi tải lại danh sách

| Field | Value |
|---|---|
| **Test Case ID** | UC04-03 |
| **Use Case** | UC-04 |
| **Title/Objective** | Chủ quán chỉnh sửa thông tin món ăn trong Thực đơn gốc và thấy dữ liệu mới được cập nhật |
| **Priority** | High (F2 CRUD) |
| **Preconditions** | - Có sẵn món `"Phở bò đặc biệt"` (`m1`) trong Thực đơn gốc |
| **Test Data** | `name: "Phở bò tái gầu"` |
| **Steps** | 1. Bấm nút **"Chỉnh sửa"** trên thẻ món ăn<br>2. Đổi tên món thành `"Phở bò tái gầu"`<br>3. Bấm **"Lưu thay đổi"** (`PUT /api/v1/menu-items/{id}`) |
| **Expected Result** | - UI cập nhật món thành `"Phở bò tái gầu"` và reset form về chế độ thêm mới |
| **Actual Result** | PASS (FE Automated) — `menuService.updateMenuItem` được gọi, danh sách hiển thị `"Phở bò tái gầu"`, nút **"Hủy sửa"** hoạt động đúng |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/StoreMenuAndVnpayReturnPages.test.tsx` (`StoreMenuPage (/store/menu)`) |
| **Related Automated Test** | `StoreMenuAndVnpayReturnPages.test.tsx`; Backend ref: `test_api_menu.py::test_menu_item_update_and_soft_delete` |
| **Bug ID** | — |

---

### UC04-04 — Xóa mềm menu item

| Field | Value |
|---|---|
| **Test Case ID** | UC04-04 |
| **Use Case** | UC-04 |
| **Title/Objective** | Chủ quán xác nhận xóa món khỏi Thực đơn đang phục vụ |
| **Priority** | Medium (F2 CRUD) |
| **Preconditions** | - Có món `"Phở bò tái gầu"` (`m1`) trong danh sách |
| **Test Data** | `item.id = "m1"`, confirm dialog = `true` |
| **Steps** | 1. Bấm nút **"Xóa món"** trên thẻ món<br>2. Xác nhận hộp thoại `window.confirm`<br>3. Kiểm tra danh sách thực đơn |
| **Expected Result** | - Gọi `DELETE /api/v1/menu-items/m1`<br>- Món bị loại khỏi danh sách thực đơn đang phục vụ |
| **Actual Result** | PASS (FE Automated) — `menuService.deleteMenuItem('m1')` được gọi và `"Phở bò tái gầu"` biến mất khỏi DOM |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/StoreMenuAndVnpayReturnPages.test.tsx` (`StoreMenuPage (/store/menu)`) |
| **Related Automated Test** | `StoreMenuAndVnpayReturnPages.test.tsx`; Backend ref: `test_api_menu.py::test_menu_item_update_and_soft_delete` |
| **Bug ID** | — |

---

### UC04-05 — Truy cập menu item không tồn tại

| Field | Value |
|---|---|
| **Test Case ID** | UC04-05 |
| **Use Case** | UC-04 |
| **Title/Objective** | API trả `404` với `menu_item_id` không tồn tại; UI hiển thị thông báo lỗi và không báo thành công |
| **Priority** | Medium (Error Handling) |
| **Preconditions** | - `menu_item_id` không tồn tại trong DB |
| **Test Data** | `item_id = "00000000-0000-0000-0000-000000000000"` |
| **Steps** | 1. Gọi `PUT` hoặc `DELETE /api/v1/menu-items/{missing_id}`<br>2. Quan sát HTTP status và Toast lỗi trên UI |
| **Expected Result** | - Backend trả `404 Not Found`<br>- Frontend bắt exception qua `extractApiErrorMessage` và hiển thị Toast `type="error"` |
| **Actual Result** | BLOCKED — Không có Python/PostgreSQL runtime cục bộ trên máy để chạy live `test_api_menu.py::test_missing_menu_item_returns_404` hoặc test trực tiếp với API backend |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | BLOCKED |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | Blocker: thiếu `backend/.venv` / PostgreSQL trên máy |
| **Related Automated Test** | Backend ref: `test_api_menu.py::test_missing_menu_item_returns_404` |
| **Bug ID** | — |

---

### UC04-06 — Partner khác thao tác menu/dish của cửa hàng không sở hữu

| Field | Value |
|---|---|
| **Test Case ID** | UC04-06 |
| **Use Case** | UC-04 |
| **Title/Objective** | Chặn `STORE_PARTNER` B sửa/xóa món hoặc đăng bán món dư của cửa hàng A (`403 Forbidden`) |
| **Priority** | High (RBAC & Ownership Isolation) |
| **Preconditions** | - Hai tài khoản `STORE_PARTNER` thuộc 2 cửa hàng khác nhau |
| **Test Data** | Token Partner B thao tác trên `store_id` / `menu_item_id` của Partner A |
| **Steps** | 1. Partner B gọi `POST /stores/{storeA}/menu-items` hoặc `PUT /menu-items/{itemA}`<br>2. Kiểm tra response và dữ liệu gốc của Partner A |
| **Expected Result** | - HTTP `403 Forbidden`; dữ liệu cửa hàng A không đổi |
| **Actual Result** | BLOCKED — Đây là kiểm tra phân quyền backend/cross-store; không có Python/PostgreSQL runtime trên máy để thực thi lại |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | BLOCKED |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | Blocker: thiếu `backend/.venv` / PostgreSQL trên máy |
| **Related Automated Test** | Backend ref: `test_api_menu.py::test_menu_mutations_require_owner_and_authentication`, `test_api_dishes.py::test_dish_mutations_require_store_owner` |
| **Bug ID** | — |

---

### UC04-07 — Tạo surplus dish từ menu item đã chọn

| Field | Value |
|---|---|
| **Test Case ID** | UC04-07 |
| **Use Case** | UC-04 |
| **Title/Objective** | Partner `APPROVED` mở bán món dư trên `/store/dishes` kế thừa từ Thực đơn gốc |
| **Priority** | High (Core F2/F3 Merchant Flow) |
| **Preconditions** | - Store `APPROVED` có ít nhất 1 món trong Thực đơn gốc |
| **Test Data** | `menu_item_id: "menu-1"`, `total_quantity: 5`, `pickup_start_time: "17:00"`, `pickup_end_time: "21:00"` |
| **Steps** | 1. Truy cập `/store/dishes`, chuyển sang tab **"Nhập thủ công"**<br>2. Chọn món gốc, nhập số lượng `5`, giờ nhận `17:00–21:00`<br>3. Bấm **"Phát lên Radar Giải Cứu"** (`POST /api/v1/dishes`) |
| **Expected Result** | - API trả `201 Created`<br>- Món mới xuất hiện trong danh sách **Món dư đang hiển thị trên Radar**, kế thừa tên/giá gốc và giữ nguyên dữ liệu form khi đổi món trong dropdown |
| **Actual Result** | PASS (FE Automated) — `StoreSurplusDishesPage` gọi `dishService.createSurplusDish`, hiển thị Toast `"Đã mở bán 5 suất \"Bánh mì pate\" lên Radar!"` và không reset form khi chuyển dropdown |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/StoreDishesAndVerifyQr.test.tsx` (`StoreSurplusDishesPage`) |
| **Related Automated Test** | `StoreDishesAndVerifyQr.test.tsx`; Backend ref: `test_api_dishes.py::test_create_dish_grounds_menu_data_and_calculates_prices` |
| **Bug ID** | — |

---

### UC04-08 — Xác minh giá rescue và giá deep-clearance theo rule

| Field | Value |
|---|---|
| **Test Case ID** | UC04-08 |
| **Use Case** | UC-04 |
| **Title/Objective** | Với `original_price = 45,000 VND`, backend tính `rescue_price = 22,500` (`-50%`) và `rule_discount_price = 13,500` (`-70%`) |
| **Priority** | Critical (Deterministic Pricing — F3, liên quan `BUG-PA5-001`) |
| **Preconditions** | - Menu item có `original_price = 45000.00` |
| **Test Data** | `original_price = 45000.00`, `pickup_start_time`, `pickup_end_time` |
| **Steps** | 1. Gọi `POST /api/v1/dishes` với món `45,000 VND`<br>2. Kiểm tra `rescue_price` và `rule_discount_price` trả về (kể cả trong rush window) |
| **Expected Result** | - `rescue_price == 22500.00`, `rule_discount_price == 13500.00` |
| **Actual Result** | BLOCKED — Logic tính giá nằm ở backend `DishService`; máy hiện không có Python `venv`/PostgreSQL để chạy lại `pytest` |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | BLOCKED |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | Blocker: thiếu `backend/.venv` trên máy (xem `BUG-PA5-001` đã đóng trong `08_PA5_Functional_Test_Cases_Tony.md`) |
| **Related Automated Test** | Backend ref: `test_api_dishes.py::test_create_dish_grounds_menu_data_and_calculates_prices` |
| **Bug ID** | `BUG-PA5-001` *(Historical CLOSED)* |

---

### UC04-09 — Số lượng `0`/âm, `remaining > total` hoặc `pickup_window` sai

| Field | Value |
|---|---|
| **Test Case ID** | UC04-09 |
| **Use Case** | UC-04 |
| **Title/Objective** | UI & API từ chối số lượng `<= 0` hoặc `pickup_end_time <= pickup_start_time` |
| **Priority** | High (Boundary Validation) |
| **Preconditions** | - Đang ở form `/store/dishes` (Draft Editor hoặc Manual) |
| **Test Data** | `pickup_start: "17:30"`, `pickup_end: "16:00"`, hoặc `rule_discount_start_time: "22:00"` ngoài khung giờ |
| **Steps** | 1. Nhập `pickup_end < pickup_start` hoặc `rule_discount_start_time` nằm ngoài khung nhận món<br>2. Bấm **"Đăng toàn bộ lên Radar"** |
| **Expected Result** | - Client validation chặn submit và hiện cảnh báo đỏ (`role="alert"`): `"Giờ kết thúc nhận món phải sau giờ bắt đầu nhận món."` / `"...phải nằm trong khung giờ nhận món."` |
| **Actual Result** | PASS (FE Automated) — `QuickPostDraftEditor` chặn cả 2 trường hợp sai giờ nhận và hiển thị cảnh báo hợp lệ, không gọi `batchCreateSurplusDishes` |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/QuickPostDraftEditor.test.tsx` (`QuickPostDraftEditor xử lý lỗi validate giờ nhận...`) |
| **Related Automated Test** | `QuickPostDraftEditor.test.tsx`; Backend ref: `test_api_dishes.py::test_dish_rejects_invalid_quantity_and_pickup_window` |
| **Bug ID** | — |

---

### UC04-10 — Đăng nhiều món từ danh sách menu (Batch Publish)

| Field | Value |
|---|---|
| **Test Case ID** | UC04-10 |
| **Use Case** | UC-04 |
| **Title/Objective** | Đăng hàng loạt nhiều món đã khớp với Thực đơn gốc qua `POST /api/v1/dishes/batch` |
| **Priority** | High (Batch Publishing) |
| **Preconditions** | - Có nhiều Draft Cards trên `/store/dishes` đều đã chọn `matched_menu_id` |
| **Test Data** | 2 món (`menu-1` SL `8` giá `25,000`, `menu-2` SL `3` giá `15,000`), khung giờ `17:30–21:00` |
| **Steps** | 1. Khớp món chưa gán vào Thực đơn gốc<br>2. Sửa số lượng và giá xả<br>3. Bấm **"Đăng toàn bộ lên Radar"** |
| **Expected Result** | - Gọi `dishService.batchCreateSurplusDishes` với đúng `DishBatchPublishPayload` gồm 2 món<br>- Danh sách `activeDishes` được làm mới |
| **Actual Result** | PASS (FE Automated) — `batchCreateSurplusDishes` nhận chính xác payload 2 món và cập nhật `activeDishes` |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/QuickPostDraftEditor.test.tsx`, `StoreDishesAndVerifyQr.test.tsx` |
| **Related Automated Test** | `QuickPostDraftEditor.test.tsx`; Backend ref: `test_api_dishes.py::test_batch_dishes_are_persisted_from_menu_items` |
| **Bug ID** | — |

---

## 2. Use Case UC-10 — Verify Pickup QR & Complete Handover (3 cases)

**Feature lead:** Đàng Thế Tony  
**Owner UI/Review:** Võ Ngọc Thịnh  

### UC10-01 — Consumer mở QR của order đủ điều kiện

| Field | Value |
|---|---|
| **Test Case ID** | UC10-01 |
| **Use Case** | UC-10 |
| **Title/Objective** | Consumer mở modal QR trên `/orders` cho đơn `COD` hoặc `VNPAY` đã `PAID`, xem chuỗi payload và sao chép được |
| **Priority** | High (Core QR Pickup — F7) |
| **Preconditions** | - Consumer có đơn `CONFIRMED` (`COD`) hoặc `READY_FOR_PICKUP` (`VNPAY` đã `PAID`) |
| **Test Data** | `order_id: "ord-paid-lock"`, `qr_payload: "ecobite://pickup?order_id=ord-paid-lock&sig=hmac"` |
| **Steps** | 1. Mở `/orders`<br>2. Bấm **"Xem mã QR"** (`POST /api/v1/orders/{id}/qr`)<br>3. Bấm **"Sao chép"** chuỗi QR payload |
| **Expected Result** | - Modal hiển thị SVG QR, chuỗi payload `ecobite://pickup?...` và nút sao chép chuyển trạng thái **"Đã copy"** |
| **Actual Result** | PASS (FE Automated) — `MyOrdersPage` gọi `orderService.issueOrderQr`, hiển thị chuỗi QR payload và sao chép thành công vào clipboard |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/OrdersPage.test.tsx` (`hỗ trợ lọc tab trạng thái, hủy đơn chưa thanh toán, mở QR modal...`) |
| **Related Automated Test** | `OrdersPage.test.tsx`; Backend ref: `test_api_orders.py` |
| **Bug ID** | — |

---

### UC10-02 — QR expiry tại `pickup_deadline` và TTL tối đa `60 phút`

| Field | Value |
|---|---|
| **Test Case ID** | UC10-02 |
| **Use Case** | UC-10 |
| **Title/Objective** | `expires_at` của QR token không vượt quá `min(pickup_deadline, now + 60 min)` và tự rotate nếu hết hạn nhưng chưa dùng |
| **Priority** | High (QR Security — Guardrail #3) |
| **Preconditions** | - Backend `QRService` chạy với cấu hình `QR_TOKEN_VALIDITY_MINUTES = 60` |
| **Test Data** | Đơn có `pickup_deadline` > 60 phút và < 60 phút |
| **Steps** | 1. Cấp QR cho đơn hàng còn hạn > 60 phút<br>2. Cấp lại QR sau khi token cũ quá hạn mà chưa `is_used` |
| **Expected Result** | - `expires_at <= min(pickup_deadline, now + 60m)` và tạo `nonce` mới khi rotate |
| **Actual Result** | BLOCKED — Logic TTL & rotate nằm ở backend `QRService`; máy hiện không có Python `venv` để chạy lại `test_qr_service.py` |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | BLOCKED |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | Blocker: thiếu `backend/.venv` trên máy |
| **Related Automated Test** | Backend ref: `test_qr_service.py`, `test_api_orders.py` |
| **Bug ID** | — |

---

### UC10-03 — Order VNPay chưa trả tiền yêu cầu/hiển thị QR

| Field | Value |
|---|---|
| **Test Case ID** | UC10-03 |
| **Use Case** | UC-10 |
| **Title/Objective** | Ẩn/khóa nút **"Xem mã QR"** và hiển thị **"Thanh toán VNPay ngay"** với đơn `VNPAY` còn `PENDING` |
| **Priority** | Critical (Payment-to-QR Guard) |
| **Preconditions** | - Consumer có đơn `payment_method = VNPAY`, `payment_status = PENDING`, `status = CONFIRMED` |
| **Test Data** | `order_code: "EB-20261128-VNP1"` |
| **Steps** | 1. Mở `/orders`<br>2. Kiểm tra các nút hành động trên thẻ đơn `VNPAY PENDING`<br>3. So sánh với đơn `VNPAY PAID` |
| **Expected Result** | - Đơn `VNPAY PENDING` hiển thị badge `"Chờ thanh toán VNPay"`, nút `"Thanh toán VNPay ngay"`, **không** hiển thị nút `"Xem mã QR"`<br>- Đơn `VNPAY PAID` mở lại nút `"Xem mã QR"` |
| **Actual Result** | PASS (FE Automated) — Cả 2 kịch bản khóa QR khi `PENDING` và mở QR khi `PAID` đều đạt chính xác |
| **Execution Date/Time** | 2026-12-19 23:25:00+07:00 |
| **Status** | PASS |
| **Tester** | Võ Ngọc Thịnh |
| **Evidence Link** | `frontend/__tests__/components/OrdersPage.test.tsx` (`khóa nút Xem mã QR...`, `mở nút Xem mã QR...`) |
| **Related Automated Test** | `OrdersPage.test.tsx`; Backend ref: `test_api_orders.py` |
| **Bug ID** | — |

---

## 3. Tổng kết Thực thi (13 cases)

| Use Case | Total | PASS | FAIL | BLOCKED | NOT RUN | Ghi chú phạm vi |
|---|---:|---:|---:|---:|---:|---|
| UC-04 (`UC04-01..10`) | 10 | 7 | 0 | 3 | 0 | 7 ca PASS qua Vitest/UI & guard (`UC04-01..04, 07, 09, 10`); 3 ca backend-only (`UC04-05, 06, 08`) `BLOCKED` do thiếu Python/PostgreSQL cục bộ |
| UC-10 (`UC10-01..03`) | 3 | 2 | 0 | 1 | 0 | 2 ca PASS qua Vitest/UI (`UC10-01, 03`); `UC10-02` `BLOCKED` do thiếu Python `venv` |
| **Tổng** | **13** | **9** | **0** | **4** | **0** | Chưa kèm ảnh chụp live Chrome E2E |

---

## 4. Evidence — Frontend Quality Gates & Coverage (`TODO-04` Closure)

Xác minh trực tiếp trên nhánh `dev` (`7f08962`, đã hợp nhất `94f9fbb`) ngày **2026-12-19**:

| Lệnh (`frontend/`) | Kết quả thực tế | Ghi chú |
|---|---|---|
| `npm run lint` | **PASS** (exit `0`) | `✔ No ESLint warnings or errors` |
| `npm run type-check` | **PASS** (exit `0`) | `tsc --noEmit` 0 lỗi TypeScript |
| `npm run test:coverage` | **PASS** (exit `0`) | **24 test files passed (24), 118 tests passed (118)** — **Statements: `88.82%`, Branches: `79.98%`, Functions: `87.57%`, Lines: `90.07%`** |
| `npm run build` | **PASS** (exit `0`) | Next.js production build **17/17 routes** thành công |

### Đề xuất cập nhật `03_PA5_AI_Test_Plan.md` & `04_PA5_UAT_Signoff_and_Demo_Script.md`
- **`TODO-04` đã đóng**: `@vitest/coverage-v8` và các test Vitest mới (`94f9fbb`) đã được hợp nhất lên `dev`, nâng tổng Frontend Coverage từ `34.89%–35.62%` (mốc `0f7a4f0`) lên **`88.82%` Statements / `90.07%` Lines** (`24/24` files, `118/118` tests PASS).

---

**Đăng ký bởi:** Võ Ngọc Thịnh (`24127246`)  
**Xác nhận:** [ ] Reviewer — Đặng Trọng Phúc  
**Xác nhận:** [ ] QA Lead — Đàng Thế Tony  
