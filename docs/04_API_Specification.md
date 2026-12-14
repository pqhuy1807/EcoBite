# 🔌 EcoBite Platform - RESTful API Specification (v1)

**Dự án**: EcoBite - Nền tảng Giải cứu Thực phẩm Thông minh & Kết nối Xanh (Food Rescue Platform)
**Nhóm thực hiện**: Group 5 - Lớp Kỹ nghệ Phần mềm / Computer Science (HCMUS)
- **Phùng Quốc Huy** (24127402) — *AI and Data Lead / Full-Stack Engineer*
- **Đặng Trọng Phúc** (24127495) — *Backend Lead & AI Engineer / Full-Stack Engineer*
- **Đàng Thế Tony** (24127561) — *QA/Tester Lead & Backend Engineer / Full-Stack Engineer*
- **Võ Ngọc Thịnh** (24127246) — *Frontend Lead / Full-Stack Engineer*

**Base URL**: `http://localhost:8000/api/v1` (Liveness probe: `GET http://localhost:8000/health`)
**Authentication**: Bearer Token (`Authorization: Bearer <jwt_access_token>`)
**Format**: `application/json` (`multipart/form-data` cho `POST /ml/parse-dish-nlp`)
**Phiên bản**: 2.3.0 (Đồng bộ thực tế 11 Routers v1, RBAC, VNPay IPN HMAC-SHA512 & AI-1/AI-2 Gemini 2.5 Flash)

---

## 1. Feature 1: Authentication & Merchant Onboarding (Xác thực & KYC Quán)

### 1.1. Đăng ký Tài khoản Người tiêu dùng (Consumer-Only Self-Signup)
- **Method & Path**: `POST /auth/register`
- **Quyền hạn (Role)**: Public — luôn tạo tài khoản vai trò **`CONSUMER`** (`UserCreate` cấu hình `extra="forbid"`, từ chối mọi trường không khai báo như `role` bằng `422 Unprocessable Entity`). Tài khoản `STORE_PARTNER` và `ADMIN` được vận hành cấp phát nội bộ.
- **Request Body**:
  ```json
  {
    "email": "user@example.com",
    "password": "StrongPassword123!",
    "full_name": "Nguyễn Văn A",
    "phone": "0901234567"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "id": "a5e8c1b2-9d3e-4b2a-8c1f-2e3d4c5b6a7b",
    "email": "user@example.com",
    "full_name": "Nguyễn Văn A",
    "role": "CONSUMER",
    "green_points_balance": 0,
    "created_at": "2026-10-14T22:30:00Z"
  }
  ```

### 1.2. Đăng nhập, Làm mới Token & Hồ sơ Người dùng
- **Đăng nhập**: `POST /auth/login` (Public — chấp nhận cả `application/json` và `application/x-www-form-urlencoded` OAuth2 Form). Trả **`403 Forbidden`** nếu tài khoản có `is_active = false`.
  - **Response (200 OK)**:
    ```json
    {
      "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
      "token_type": "bearer",
      "expires_in": 3600,
      "user": {
        "id": "a5e8c1b2-...",
        "email": "user@example.com",
        "role": "CONSUMER",
        "full_name": "Nguyễn Văn A"
      }
    }
    ```
  - `access_token` mặc định 60 phút (`ACCESS_TOKEN_EXPIRE_MINUTES=60`); `refresh_token` mặc định 7 ngày (`REFRESH_TOKEN_EXPIRE_DAYS=7`).
- **Làm mới Access Token**: `POST /auth/refresh` với body `{"refresh_token": "..."}` → trả cặp token mới (`200 OK`), hoặc `401 Unauthorized` nếu token hết hạn/không hợp lệ/tài khoản bị khóa.
- **Thông tin tài khoản hiện tại**: `GET /users/me` (Authenticated).
- **Hồ sơ Khẩu vị & Dị ứng (AI-2 Safety Profile)**:
  - `GET /users/me/preferences` & `PUT /users/me/preferences` (**chỉ `CONSUMER`** — `403` với vai trò khác).
  - Request Body (`PUT`, JSON `UserPreferenceUpdate`): `{"preferred_categories": ["RICE", "NOODLES"], "dietary_preference": "NONE", "excluded_allergens": ["PEANUTS", "CRUSTACEANS"], "max_budget": 45000}` (gửi `"max_budget": null` để xóa hạn mức ngân sách; mã dị ứng chuẩn hóa theo 14 nhóm EU FIC).

### 1.3. Đăng ký Cửa hàng & Nộp Chứng nhận ATVSTP (Store KYC Onboarding)
- **Method & Path**: `POST /stores/onboard`
- **Quyền hạn**: `STORE_PARTNER`
- **Ghi chú nghiệp vụ**: Bắt buộc tọa độ GPS (`latitude`/`longitude`) và URL hợp lệ `http://`/`https://` cho `kyc_license_url`/`avatar_url`. Nếu cửa hàng trước đó bị `REJECTED`, gọi lại `POST /stores/onboard` sẽ **cập nhật trực tiếp tại chỗ bản ghi cũ** về trạng thái `PENDING` (giữ nguyên `store_id`).
- **Endpoint liên quan**: `GET /stores/me` (`STORE_PARTNER`), `GET /stores/{store_id}` (Public, chỉ quán `APPROVED`), `GET /admin/stores/pending` (`ADMIN`).
- **Request Body**:
  ```json
  {
    "name": "Tiệm Bánh Mì & Cơm Trưa Sài Gòn",
    "description": "Chuyên các món cơm văn phòng và bánh nướng tươi ngon trong ngày",
    "address": "123 Đường Nguyễn Huệ, Phường Bến Nghé, Quận 1, TP.HCM",
    "latitude": 10.776889,
    "longitude": 106.700806,
    "phone": "02838123456",
    "kyc_license_url": "https://cdn.ecobite.vn/kyc/atvstp_license1.pdf"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "id": "e4f8d2a1-3c4b-5a6d-7e8f-9a0b1c2d3e4f",
    "name": "Tiệm Bánh Mì & Cơm Trưa Sài Gòn",
    "kyc_status": "PENDING"
  }
  ```

### 1.4. Admin Duyệt Hồ sơ Đối tác (Admin KYC Verification)
- **Method & Path**: `PATCH /admin/stores/{store_id}/review`
- **Quyền hạn**: `ADMIN`
- **Quy tắc ràng buộc**: Khi `decision == "REJECTED"`, trường `reject_reason` **bắt buộc không rỗng** (`422` nếu thiếu/chỉ khoảng trắng), đồng thời hệ thống tự động chuyển toàn bộ món đang `ACTIVE` của cửa hàng đó sang `INACTIVE`.
- **Request Body**:
  ```json
  {
    "decision": "APPROVED",
    "reject_reason": null
  }
  ```
- **Response (200 OK)**: Trả về đối tượng `StoreResponse` đã cập nhật `kyc_status` và `kyc_reject_reason`.

---

## 2. Feature 2 & 3: Base Menu Catalog, Surplus Dishes & Rule-Based Discounting

### 2.1. Thêm Món vào Thực đơn Chuẩn của Quán (Menu Catalog)
- **Method & Path**: `POST /stores/{store_id}/menu-items`
- **Quyền hạn**: Chủ cửa hàng (`STORE_PARTNER`), cửa hàng đã được duyệt KYC.
- **Request Body**:
  ```json
  {
    "name": "Cơm sườn bì chả",
    "description": "Cơm tấm truyền thống sườn nướng mật ong, bì thơm và chả trứng",
    "category": "RICE",
    "original_price": 45000.0,
    "image_url": "https://cdn.ecobite.vn/menu/com_suon_bi_cha.jpg",
    "standard_ingredients": ["gạo tấm", "sườn heo", "bì", "chả trứng", "mỡ hành", "dưa chua", "nước mắm"],
    "base_allergens": ["Eggs (Trứng)", "Fish (Cá/Nước mắm)"],
    "dietary_type": "NON_VEGAN"
  }
  ```
- **Quản lý danh mục**:
  - `GET /stores/{store_id}/menu-items`: Liệt kê các món đang hoạt động.
  - `PUT /menu-items/{item_id}`: Cập nhật các trường được gửi lên.
  - `DELETE /menu-items/{item_id}`: Xóa mềm món khỏi danh sách đang hoạt động.
  - Các thao tác yêu cầu JWT của chính chủ cửa hàng; truy cập cửa hàng khác trả về `403`.

### 2.2. Đăng Bán Món Dư Cuối Ca Thủ Công (Create Surplus Dish)
- **Method & Path**: `POST /dishes`
- **Quyền hạn**: Chủ cửa hàng (`STORE_PARTNER`) có KYC đã duyệt.
- **Request Body**:
  ```json
  {
    "menu_item_id": "m1a2b3c4-...",
    "total_quantity": 5,
    "pickup_start_time": "14:00:00",
    "pickup_end_time": "15:00:00",
    "override_discounted_price": null,
    "allergens": [
      {"allergen": "Sesame (Mè)", "risk_level": "HIGH", "source": "EXPLICIT", "reason": "Có mè rang"}
    ],
    "dietary_notes": ["Có mỡ hành (Allium)", "Có dưa chua"]
  }
  ```
- Tên, mô tả, danh mục, ảnh, giá gốc, thành phần, chế độ ăn và dị ứng cơ sở được kế thừa từ `menu_item_id`; giá đăng bán được tính tự động (giảm 50% chuẩn, 70% trong 45 phút cuối). `pickup_end_time` phải sau `pickup_start_time` và số lượng phải lớn hơn 0.
- **Quản lý suất ăn**:
  - `GET /stores/{store_id}/dishes/active`: Liệt kê suất đang mở bán.
  - `PATCH /dishes/{dish_id}/quantity` với `{"quantity": 0}`: Cập nhật số lượng còn lại; không nhận số âm hoặc vượt số lượng ban đầu.
  - Các thao tác yêu cầu JWT của chính chủ cửa hàng.

### 2.3. Đăng Hàng Loạt Món Dư sau khi Duyệt Draft Cards (1-Tap Batch Post)
- **Method & Path**: `POST /dishes/batch`
- **Quyền hạn**: Chủ cửa hàng (`STORE_PARTNER`) có KYC đã duyệt; các món phải thuộc cùng một cửa hàng.
- **Request Body**:
  ```json
  {
    "pickup_start_time": "13:55:00",
    "pickup_end_time": "15:00:00",
    "dishes": [
      {
        "menu_item_id": "m1a2b3c4-...",
        "name": "Cơm sườn bì chả",
        "quantity": 5,
        "override_discounted_price": null,
        "allergens": [
          {"allergen": "Eggs (Trứng)", "risk_level": "HIGH", "source": "INFERRED", "reason": "Chả chưng có trứng"},
          {"allergen": "Fish (Cá/Nước mắm)", "risk_level": "HIGH", "source": "INFERRED", "reason": "Nước mắm từ cá"}
        ],
        "dietary_notes": ["Có mỡ hành (Allium)", "Có dưa chua"]
      },
      {
        "menu_item_id": "b5c6d7e8-...",
        "name": "Bún thịt nướng",
        "quantity": 3,
        "override_discounted_price": 20000.0,
        "allergens": [
          {"allergen": "Peanuts (Đậu phộng)", "risk_level": "HIGH", "source": "INFERRED", "reason": "Đậu phộng rang"}
        ],
        "dietary_notes": ["Có hành phi", "Có đậu phộng"]
      }
    ]
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "created_count": 2,
    "dishes": [
      {"id": "d7a1...", "name": "Cơm sườn bì chả", "remaining_quantity": 5},
      {"id": "c2b3...", "name": "Bún thịt nướng", "remaining_quantity": 3}
    ]
  }
  ```
- Các món được đối chiếu từ danh mục gốc; toàn bộ batch được ghi trong một giao dịch và phải thuộc cùng một cửa hàng.

---

## 3. Feature 4: Location-Based Search & PostGIS Radar Discovery

### 3.1. Tìm kiếm Radar Quán & Món ăn Xung quanh theo Tọa độ GPS
- **Method & Path**: `GET /stores/nearby`
- **Quyền hạn**: Public
- **Query Parameters**:
  - `lat`: Tọa độ vĩ độ người dùng (Ví dụ: `10.7769`)
  - `lng`: Tọa độ kinh độ người dùng (Ví dụ: `106.7009`)
  - `radius_km`: Bán kính tìm kiếm (Mặc định: `3.0`, hỗ trợ 1.0 đến 10.0)
  - `category`: Lọc danh mục (`RICE`, `NOODLES`, `BAKERY`, `VEGETARIAN`...)
- **Response (200 OK)**:
  ```json
  {
    "total": 1,
    "results": [
      {
        "id": "e4f8d2a1-...",
        "name": "Tiệm Bánh Mì & Cơm Trưa Sài Gòn",
        "address": "123 Đường Nguyễn Huệ, Quận 1",
        "distance_meters": 320.5,
        "rating_avg": 4.9,
        "total_co2_saved_kg": 145.2,
        "dishes": [
          {
            "id": "d7a1b3c9-...",
            "name": "Cơm sườn bì chả",
            "current_price": 22000.0,
            "original_price": 45000.0,
            "pickup_window": "13:55 - 15:00",
            "is_rule_discount_active": false,
            "remaining_quantity": 5,
            "allergens": ["Eggs (Trứng)", "Fish (Cá/Nước mắm)"]
          }
        ]
      }
    ]
  }
  ```

---

## 4. AI Features: AI Intelligence Suite (Powered by Google Gemini 2.5 Flash)

### 4.1. AI Feature 1: Trợ lý Bóc tách Đa phương thức & Rà soát Dị ứng 2 Tầng (Batch Quick-Post NLP)
- **Method & Path**: `POST /ml/parse-dish-nlp`
- **Quyền hạn**: `STORE_PARTNER` có cửa hàng KYC **`APPROVED`** (`403` nếu chưa duyệt).
- **Content-Type**: `multipart/form-data`
- **Form Fields**:
  - `audio_file`: *(Tùy chọn)* File ghi âm giọng nói định dạng `.m4a`, `.mp3`, `.wav`, `.webm` (tối đa **10 MB**; các định dạng ngoài danh sách như `.ogg` trả `415`).
  - `raw_text`: *(Tùy chọn)* Đoạn hội thoại tự do: *"Còn 5 cơm sườn chả, 3 bún thịt nướng xả từ giờ đến 3h chiều nhé"*. (Bắt buộc cung cấp ít nhất `audio_file` hoặc `raw_text`).
  - *Mốc thời gian*: Hệ thống tự động lấy **đồng hồ máy chủ Việt Nam (`Asia/Ho_Chi_Minh`)**, bỏ qua đồng hồ phía client. Khi Gemini gián đoạn/timeout hoặc thiếu API key, endpoint trả **`503 Service Unavailable`** để UI chuyển mượt sang tab nhập tay.
- **Response (200 OK - Pydantic `QuickPostExtractionResponse`, kèm Spec 008 Deterministic Verifier)**:
  ```json
  {
    "pickup_start": "13:55:00",
    "pickup_end": "15:00:00",
    "items": [
      {
        "matched_menu_id": "m1a2b3c4-...",
        "dish_name": "Cơm sườn bì chả",
        "quantity": 5,
        "original_price": 45000,
        "override_discounted_price": null,
        "allergens": [
          {
            "allergen": "Eggs (Trứng)",
            "risk_level": "HIGH",
            "source": "INFERRED",
            "reason": "Chả chưng có chứa trứng theo công thức truyền thống Việt",
            "evidence_span": "cơm sườn chả",
            "verification_status": "VERIFIED_INFERRED"
          },
          {
            "allergen": "Fish (Cá/Nước mắm)",
            "risk_level": "HIGH",
            "source": "INFERRED",
            "reason": "Nước mắm ăn kèm có nguồn gốc từ cá",
            "evidence_span": "cơm sườn chả",
            "verification_status": "VERIFIED_INFERRED"
          }
        ],
        "dietary_notes": ["Có mỡ hành (Allium)", "Có dưa chua"],
        "missing_fields_warning": []
      }
    ]
  }
  ```

### 4.2. AI Feature 2: Gợi ý Món ăn Thông minh Cá nhân hóa (Smart Food Recommendation)
- **Method & Path**: `GET /recommendations/personalized`
- **Quyền hạn**: `CONSUMER`
- **Query Parameters**: `lat`, `lng`, `radius_km` (mặc định `3.0`, hỗ trợ `1.0`–`10.0`), `top_k` (mặc định `3`, tối đa `10`).
- **Thuật toán**: Layer 1 SQL `WHERE NOT EXISTS` tại `recommendation_repo.py` loại trừ 100% dị ứng trên cả `dishes.allergens` và `menu_items.base_allergens` $\rightarrow$ Layer 2 Multi-Factor Heuristic Scoring (`0.40 Proximity + 0.30 Discount/Urgency (ưu tiên 45 phút cuối) + 0.30 Taste`) $\rightarrow$ Layer 3 Gemini 2.5 Flash sinh `ai_justification` (cache Redis 300s, fallback tất định bật cờ `is_fallback: true` khi Gemini gián đoạn).
- **Response (200 OK - `PersonalizedRecommendationResponse`)**:
  ```json
  {
    "items": [
      {
        "dish_id": "d7a1b3c9-...",
        "dish_name": "Phở gà ta đùi xé",
        "store_id": "e4f8d2a1-...",
        "store_name": "Quán Phở Bắc 1985",
        "distance_meters": 350.0,
        "current_price": 18000.0,
        "original_price": 55000.0,
        "discount_percent": 67,
        "is_urgent_deal": true,
        "ai_justification": "Phù hợp khẩu vị món nước của bạn, quán cách 350m đang giảm 67% chỉ còn 18.000đ và an toàn với hồ sơ dị ứng."
      }
    ],
    "total": 1,
    "user_location": {"lat": 10.7769, "lng": 106.7009},
    "radius_km": 3.0,
    "is_fallback": false
  }
  ```

### 4.3. Tìm kiếm Ngữ nghĩa Hội thoại (Conversational Semantic Search)
- **Method & Path**: `POST /dishes/search-semantic`
- **Quyền hạn**: **Fail-closed `OptionalUser`** — không gửi header `Authorization` cho phép khách vãng lai tìm kiếm ẩn danh (`200 OK`); nếu có header `Authorization` nhưng token hết hạn/sai định dạng → trả **`401 Unauthorized`** (để FE refresh, không bao giờ lặng lẽ bỏ qua hồ sơ dị ứng); tài khoản bị khóa → **`403 Forbidden`**.
- **Request Body**:
  ```json
  {
    "query": "Tìm cho tôi một món súp ấm áp dễ chịu dưới 30k ở gần đây",
    "lat": 10.7769,
    "lng": 106.7009,
    "radius_km": 3.0,
    "top_k": 10
  }
  ```
- **Response (200 OK - `SemanticSearchResponse`)**: `{ "items": [...], "total": ..., "extracted_filters": {...}, "is_fallback": false }`.

---

## 5. Feature 5: Inventory Anti-Overselling Lock & Order Management

### 5.1. Đặt Mua Món Dư Thừa với Khóa Tồn Kho Nguyên Tử (Place Order)
- **Method & Path**: `POST /orders`
- **Quyền hạn**: `CONSUMER`
- **Request Body**:
  ```json
  {
    "dish_id": "d7a1b3c9-...",
    "quantity": 1,
    "payment_method": "VNPAY"
  }
  ```
- **Response (201 Created - `OrderResponse`)**:
  ```json
  {
    "id": "8b7e2c14-...",
    "order_code": "EB-20261016-9981",
    "total_amount": "22000.00",
    "status": "CONFIRMED",
    "payment_method": "VNPAY",
    "payment_status": "PENDING",
    "co2_saved_kg": "2.50",
    "green_points_earned": 25,
    "has_reviewed": false,
    "pickup_deadline": "2026-10-16T15:00:00Z"
  }
  ```
- **Các Endpoint quản lý đơn hàng khác**:
  - `GET /orders/me` (`CONSUMER`): Danh sách đơn của tôi (kèm `has_reviewed`).
  - `GET /orders/store/{store_id}` (`STORE_PARTNER` chính chủ): Danh sách đơn của cửa hàng (`qr_token` luôn bị ẩn).
  - `GET /orders/{order_id}` (`CONSUMER` chính chủ / `STORE_PARTNER` chính chủ / `ADMIN`): Chi tiết đơn (`qr_token` ẩn khỏi `STORE_PARTNER`, `ADMIN` và đơn `VNPAY` chưa `PAID`).
  - `PATCH /orders/{order_id}/cancel` (`CONSUMER` chính chủ): Hủy đơn và hoàn trả tồn kho. **Chặn hủy đơn đã thanh toán (`payment_status == PAID`) bằng `409 Conflict`**.

---

## 6. Feature 6: Seamless Cashless Checkout (VNPay Payment Gateway)

### 6.1. Khởi tạo URL Thanh toán VNPay (Generate VNPay Payment URL)
- **Method & Path**: `POST /payments/vnpay/create-url`
- **Quyền hạn**: `CONSUMER` (chính chủ đơn hàng `VNPAY` đang `PENDING`)
- **Query Parameters**: `order_id` (UUID bắt buộc), `bank_code` (tùy chọn: `VNPAYQR`, `NCB`...). Trả **`410 Gone`** nếu đơn đã quá `pickup_deadline`, **`503 Service Unavailable`** nếu thiếu cấu hình VNPay.
- **Response (200 OK)**:
  ```json
  {
    "payment_url": "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html?vnp_Amount=2200000&...",
    "txn_ref": "EB-20261016-9981"
  }
  ```

### 6.2. Webhook IPN & Return URL từ VNPay
- **IPN Webhook**: `GET /payments/vnpay/ipn` (Public, bảo vệ bởi HMAC-SHA512 `vnp_SecureHash`)
  - Xác thực HMAC-SHA512 (`"97"` nếu sai), kiểm tra `vnp_TmnCode`, tìm đơn (`"01"` nếu không tồn tại), đối soát `vnp_Amount` (`"04"` nếu sai lệch), kiểm tra `vnp_TransactionStatus`, khóa phân tán Redis (`"99"` nếu khóa đang bận), xử lý idempotent (`"02"` nếu đơn đã `PAID`), cập nhật `orders.payment_status = 'PAID'` và trả `{"RspCode": "00", "Message": "Confirm Success"}`.
- **Return Verification**: `GET /payments/vnpay/return` (xác thực chữ ký cho trang kết quả frontend `/orders/vnpay-return` — kèm alias `/payment/vnpay-return`).

---

## 7. Feature 7: Dynamic HMAC-SHA256 Single-Use QR Token & In-Store Web Scanner

### 7.1. Cấp / Xoay vòng Mã QR Nhận Món Động (Dynamic HMAC-SHA256 Token)
- **Method & Path**: `POST /orders/{order_id}/qr`
- **Quyền hạn**: `CONSUMER` (chính chủ đơn `CONFIRMED`/`READY_FOR_PICKUP`; yêu cầu `payment_status == PAID` đối với đơn `VNPAY`).
- **Cơ chế bảo mật**: Hạn hiệu lực chặn trần `min(pickup_deadline, now + 60m)` (tự xoay vòng tại chỗ nếu token cũ đã hết hạn mà chưa dùng); CSDL chỉ lưu `SHA-256(HMAC)` tại `qr_tokens.token_hash`.
- **Response (200 OK)**:
  ```json
  {
    "order_id": "8b7e2c14-...",
    "order_code": "EB-20261016-9981",
    "qr_payload": "ecobite:v1:8b7e2c14-...:...",
    "expires_at": "2026-10-16T15:00:00Z"
  }
  ```

### 7.2. Chủ Quán Dùng Camera Web Quét Xác Nhận Đơn (In-Store Camera Scanner)
- **Method & Path**: `POST /orders/verify-qr`
- **Quyền hạn**: `STORE_PARTNER` (chính chủ cửa hàng của đơn hàng)
- **Request Body**:
  ```json
  {
    "qr_payload": "ecobite:v1:8b7e2c14-...:..."
  }
  ```
- **Response (200 OK)**: Trả về đơn hàng đã hoàn tất (`status: "COMPLETED"`, `payment_status: "PAID"`), đánh dấu nguyên tử `qr_tokens.is_used = true` và tự động cộng **`+25 Điểm Xanh / suất`** (`10 điểm/kg CO₂`) cho người mua.

---

## 8. Feature 8: Verified Reviews, Green Points & Environmental Impact Tracker

### 8.1. Đánh giá Món ăn Sau Khi Nhận (Verified Reviews)
- **Tạo đánh giá**: `POST /orders/{order_id}/review` (`CONSUMER`, đơn hàng phải ở trạng thái `COMPLETED`, mỗi đơn tối đa 1 đánh giá — trùng trả `409`).
- **Xem đánh giá của quán**: `GET /stores/{store_id}/reviews` (Public).
- **Request Body (`POST`)**:
  ```json
  {
    "rating": 5,
    "comment": "Cơm sườn mềm thơm, còn nóng hổi, chả rất ngon!",
    "tags": ["Tươi ngon", "Đóng gói kỹ", "Nóng sốt"],
    "photo_urls": ["https://cdn.ecobite.vn/reviews/com_suon_real.jpg"]
  }
  ```

### 8.2. Tra cứu Số Dư Điểm Xanh & Lượng Phát Thải $CO_2$ Cắt Giảm
- **Method & Path**: `GET /green-points/me`
- **Quyền hạn**: `CONSUMER`
- **Công thức**: Thưởng **`+25 Điểm Xanh / suất`** (`10 điểm/kg CO₂`, mỗi suất cứu `2.5 kg CO₂e`); danh hiệu Eco-Rank tính độc lập từ tổng CO₂ với hệ số `CO2_KG_TO_SCORE_FACTOR = 20`.
- **Response (200 OK)**:
  ```json
  {
    "balance_points": 350,
    "total_co2_saved_kg": "17.50",
    "total_meals_saved": 7,
    "rank_title": "Chiến Binh Xanh (Eco Hero)",
    "recent_ledger": [
      {
        "points_change": 25,
        "balance_after": 350,
        "action_type": "ORDER_RESCUE",
        "co2_saved_kg": "2.50",
        "created_at": "2026-10-16T14:30:00Z"
      }
    ]
  }
  ```

### 8.3. Danh mục & Đổi Điểm Xanh Lấy Voucher Giảm Giá
- `GET /vouchers` (Public/Authenticated): Danh sách voucher đang mở đổi.
- `GET /vouchers/me` (`CONSUMER`): Kho voucher đã đổi của tôi.
- `POST /vouchers/{voucher_id}/redeem` (`CONSUMER`): Trừ điểm nguyên tử (kèm Redis lock) và cấp mã voucher.
- **Response (200 OK)**:
  ```json
  {
    "user_voucher_id": "uv-123...",
    "voucher_id": "v-123...",
    "voucher_code": "GREENHERO20K",
    "title": "Giảm 20.000đ",
    "discount_amount": "20000.00",
    "points_deducted": 200,
    "remaining_balance": 150,
    "claimed_at": "2026-10-16T14:35:00Z"
  }
  ```
