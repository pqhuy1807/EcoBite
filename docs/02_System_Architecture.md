# 🏗️ EcoBite Platform - System Architecture & Technical Design

**Dự án**: EcoBite - Nền tảng Giải cứu Thực phẩm Thông minh & Kết nối Xanh (Food Rescue Platform)
**Nhóm thực hiện**: Group 5 - Lớp Kỹ nghệ Phần mềm / Computer Science (HCMUS)
- **Phùng Quốc Huy** (24127402) — *AI and Data Lead / Full-Stack Engineer*
- **Đặng Trọng Phúc** (24127495) — *Backend Lead & AI Engineer / Full-Stack Engineer*
- **Đàng Thế Tony** (24127561) — *QA/Tester Lead & Backend Engineer / Full-Stack Engineer*
- **Võ Ngọc Thịnh** (24127246) — *Frontend Lead / Full-Stack Engineer*

**Phiên bản**: 2.3.0 (Đồng bộ thực tế PA5 — 11 Routers, VNPay IPN, SQL Hard Allergen Filter & Gemini 2.5 Flash)
**Trạng thái**: Implemented & Verified

---

## 1. Kiến trúc Hệ thống Tổng quan (High-Level Architecture)

Hệ thống EcoBite được thiết kế theo mô hình **Decoupled Three-Tier Architecture** mở rộng, kết hợp **Cổng thanh toán không tiền mặt VNPay (HMAC-SHA512)** và phân hệ **AI Intelligence Suite (Google Gemini 2.5 Flash)**.

```mermaid
flowchart TD
    subgraph ClientLayer ["Client Layer (Next.js 14 App Router - Responsive PWA)"]
        ConsumerApp["Consumer Web / Mobile PWA\n(Leaflet Radar Map, QR Viewer, Smart Recommendations, VNPay-QR)"]
        PartnerPortal["Store Partner Portal\n(Quick-Post Multimodal Audio, html5-qrcode Scanner)"]
        AdminDashboard["System Admin Dashboard\n(Store KYC Verification, System Metrics, CO2 Reports)"]
    end

    subgraph Gateway ["Edge & Security"]
        NginxGateway["Reverse Proxy / SSL / CORS\n(Port 80/443)"]
    end

    subgraph BackendLayer ["Backend Application (FastAPI 3-Tier Clean Architecture)"]
        APIEndpoints["Layer 1: 11 FastAPI Routers (/api/v1/endpoints)\n- /auth, /users, /stores, /menu-items, /dishes, /ml\n- /recommendations, /orders, /payments/vnpay, /reviews, /green-points & /vouchers"]
        CoreMiddleware["Layer 2: Domain Services (app/services) & Core Utilities (app/core)\n- JWT RBAC Guard (CurrentUser / fail-closed OptionalUser / StoreOwner)\n- Store KYC, Menu & Rule-based Time-Shift Discount Engine (Asia/Ho_Chi_Minh)\n- Dynamic HMAC-SHA256 QR Signer (SHA-256 hash + 60m rotation) & VNPay Handler\n- QuickPostService (AI-1 + Spec 008 Verifier) & RecommendationService (AI-2)"]
        DataRepos["Layer 3: 11 Data Repositories (app/repositories)\n- user, preference, store, menu, dish, order, qr_token, payment, review, gamification, recommendation\n- Atomic Inventory Decrement (Anti-Overselling)\n- PostGIS Geography(4326) & SQL WHERE NOT EXISTS Allergen Filter"]
        DBSession["Async SQLAlchemy 2.0 Engine\n(asyncpg / aiosqlite connection pool, lazy='raise')"]
    end

    subgraph DataLayer ["Data & Cache Layer (Docker Compose 4 Services)"]
        PostgreSQL["PostgreSQL 16 + PostGIS 3.4\n- 13 Tables, Spatial Geometry(Point, 4326)\n- Menu Items, Surplus Dishes, Orders, QR, Reviews, Gamification\n- User Preferences & SQL Allergen Invariants"]
        RedisStore["Redis 7 (Graceful DB Fallback)\n- Distributed Locks (Order, VNPay IPN, Voucher Redeem)\n- AI-2 Justification Cache (300s TTL)"]
    end

    subgraph ExternalServices ["External Services & Gateways"]
        VNPayGateway["VNPay Payment Gateway\n- VNPAY-QR Dynamic Generation\n- HMAC-SHA512 IPN Webhook Callback"]
        GeminiNLP["Google Gemini 2.5 Flash API (Google AI Studio)\n- Native Multimodal Audio Ingestion\n- Menu-Catalog Grounding & 2-Tier Allergen Guard\n- Generative AI Justification Generator"]
    end

    ClientLayer -->|HTTPS / REST / WSS| NginxGateway
    NginxGateway --> APIEndpoints
    APIEndpoints --> CoreMiddleware
    CoreMiddleware --> DataRepos
    DataRepos --> DBSession
    DBSession --> PostgreSQL
    APIEndpoints --> RedisStore
    CoreMiddleware -->|Google GenAI SDK| GeminiNLP
    APIEndpoints <-->|Redirect & IPN Webhook| VNPayGateway
```

### 1.1. Kiến trúc Phân tầng Backend (`Router ➔ Service ➔ Repository`)

Để đảm bảo nguyên tắc **Single Responsibility Principle (SRP)** và dễ dàng kiểm thử độc lập (Unit Test / Integration Test), toàn bộ mã nguồn Backend trong `backend/app/` được phân tách nghiêm ngặt thành 3 tầng:

| Tầng (Layer) | Thư mục | Trách nhiệm cốt lõi |
| :--- | :--- | :--- |
| **1. Presentation / Router Layer** | `backend/app/api/v1/endpoints/` | 11 router HTTP tiếp nhận Request, xác thực phân quyền RBAC (`require_roles`, `StoreOwner`, `CurrentUser`, fail-closed `OptionalUser`), chuẩn hóa DTO qua Pydantic v2 Schemas và gọi xuống tầng Service. |
| **2. Business / Service Layer** | `backend/app/services/` | Chứa toàn bộ quy tắc nghiệp vụ: Auth/User, Store KYC & Discovery, Menu & Rule-based Discounting (`DishService`), Order/QR/VNPay (`OrderService`, `QRService`, `PaymentService`), Reviews, Gamification (`+25 pts/suất`, `CO2_KG_TO_SCORE_FACTOR=20`), AI-1 (`QuickPostService` + Spec 008 Verifier), và AI-2 (`RecommendationService`). |
| **3. Data Access / Repository Layer** | `backend/app/repositories/` | 11 module `*_repo.py` làm việc trực tiếp với `AsyncSession` (SQLAlchemy 2.0, `lazy="raise"`), đóng gói truy vấn CRUD, PostGIS `Geography(srid=4326)`, Layer 1 SQL `WHERE NOT EXISTS` lọc dị ứng và cập nhật tồn kho nguyên tử (`dish_repo.atomic_decrement_quantity`). *(Ghi chú nợ kỹ thuật Release 1.1: tách `PreferenceService` khỏi `users.py`, đẩy toàn bộ query còn lại trong `dish_service.py` về `dish_repo.py`, và bổ sung Alembic migration chỉ mục `GIST`/`GIN`/compound).* |

---

## 2. Luồng Dữ liệu Nghiệp vụ Chính (Data Flow Sequences)

### 2.1. Luồng Trợ lý AI Bóc tách Hàng loạt Món ăn & Khớp Thực đơn Gốc (AI Feature 1)

1. **Frontend**: Nhân viên hoặc chủ quán (đã duyệt KYC `APPROVED`) gửi file ghi âm ngắn (`.m4a/.mp3/.wav/.webm` ≤ 10 MB) và/hoặc văn bản: *"Còn 5 cơm sườn chả, 3 bún thịt nướng xả từ giờ đến 3h chiều nhé"*.
2. **FastAPI (`POST /api/v1/ml/parse-dish-nlp`)**: Truy vấn Danh mục Thực đơn Cơ bản (`menu_items`) của quán từ PostgreSQL và lấy mốc thời gian chuẩn từ **đồng hồ máy chủ Việt Nam (`Asia/Ho_Chi_Minh`)** (bỏ qua đồng hồ client).
3. **Gemini 2.5 Flash (Native Audio & Structured Outputs) + Spec 008 Deterministic Verifier**:
   - Nhận trực tiếp file âm thanh thô (với `GEMINI_QUICK_POST_THINKING_BUDGET=0`), hiểu chuẩn xác phương ngữ và tiếng lóng ẩm thực Việt (*"bốn lăm cành"*, *"bì chả"*).
   - So khớp tên món với thực đơn gốc để gán `matched_menu_id`, tự động kế thừa **Tên chuẩn, Ảnh chuẩn, Giá gốc và `base_allergens`**.
   - **Rà soát dị ứng 2 tầng (Two-Tier Allergen Guard) & Spec 008 Evidence Verifier**:
     - `EXPLICIT`: Thành phần chủ quán đọc rõ.
     - `INFERRED`: Suy luận tri thức ẩm thực truyền thống theo 14 chuẩn EU FIC (`app/core/allergens.py`).
     - Mỗi nhãn dị ứng đi kèm `evidence_span` và `verification_status` (`VERIFIED_EXPLICIT` / `VERIFIED_INFERRED` / `UNVERIFIED_FLAGGED`), cùng `dietary_notes`.
   - Quy đổi thời gian tương đối (*"từ giờ đến 3h chiều"*) thành `pickup_start_time` / `pickup_end_time` (`HH:MM`). Nếu Gemini gián đoạn/timeout, API trả `503` để UI chuyển mượt sang tab nhập thủ công.
4. **Draft Cards & 1-Tap Batch Post**: Chủ quán xem lại danh sách thẻ món ăn, chỉnh sửa nếu cần rồi bấm **"Đăng tất cả"** gọi `POST /api/v1/dishes/batch` để lưu hàng loạt vào bảng `dishes`.

```mermaid
sequenceDiagram
    autonumber
    actor Partner as Chủ cửa hàng
    participant Frontend as Partner Portal (Next.js)
    participant Backend as FastAPI Server
    participant DB as PostgreSQL (menu_items & dishes)
    participant Gemini as Google Gemini 2.5 Flash API

    Partner->>Frontend: Ghi âm giọng nói: "Còn 5 cơm sườn, 3 bún thịt nướng từ giờ đến 3h chiều"
    Frontend->>Backend: POST /api/v1/ml/parse-dish-nlp (audio_file / multipart)
    Backend->>DB: SELECT * FROM menu_items WHERE store_id = :store_id
    DB-->>Backend: Danh mục thực đơn gốc (Tên, Ảnh chuẩn, Giá gốc, Thành phần)
    Backend->>Gemini: generate_content(model="gemini-2.5-flash", contents=[Audio, MenuContext, current_server_time], schema=QuickPostExtractionResponse)
    Gemini-->>Backend: JSON: {pickup_start, pickup_end, items: [SurplusDishItem, ...]}
    Backend-->>Frontend: 200 OK (Danh sách món đã khớp Menu ID, ảnh, giá và dị ứng 2 tầng)
    Frontend-->>Partner: Hiển thị Draft Cards (Có ảnh gốc + Tag dị ứng Explicit/Inferred)
    Partner->>Frontend: Bấm "Đăng tất cả (1-Tap Batch Post)"
    Frontend->>Backend: POST /api/v1/dishes/batch
    Backend->>DB: INSERT INTO dishes (menu_item_id, name, original_price, qty, allergens...)
    Backend-->>Frontend: 201 Created (Các món ăn xuất hiện tức thì trên Radar PostGIS)
```

---

### 2.2. Luồng Hệ thống Gợi ý Món ăn Thông minh & Tìm kiếm Ngữ nghĩa (AI Feature 2)

Hệ thống hoạt động theo mô hình **Hybrid 3 Lớp**:

1. **Layer 1 - Hard Safety Invariant (SQL & PostGIS tại `recommendation_repo.py`)**:
   - Truy vấn PostGIS (`ST_DWithin` / `ST_Distance` trên `Geography(srid=4326)`): Lọc các món khả dụng (`status = ACTIVE`, `remaining_quantity > 0`, quán `APPROVED`, còn hạn trong ngày) trong bán kính 1–10 km (mặc định 3 km).
   - **Bảo đảm an toàn dị ứng tuyệt đối**: Thực thi bộ lọc SQL `WHERE NOT EXISTS` trên đồng thời cả `dishes.allergens` và `menu_items.base_allergens` (mở rộng token chuẩn hóa qua `app/core/allergens.py`) theo `user_preferences.excluded_allergens`. Tuyệt đối không giao phó an toàn sức khỏe cho AI xác suất.
2. **Layer 2 - Multi-Factor Heuristic Scoring**:
   - Xếp hạng các món ứng viên an toàn dựa trên công thức tổng hợp trọng số:
     $$\text{Score} = (0.40 \times \text{Proximity}) + (0.30 \times \text{Discount Depth \& Time Urgency}) + (0.30 \times \text{Taste Profile Match})$$
   - Ưu tiên các **Giao dịch Giải cứu Cấp bách (Urgent Rescue Deals)** bước vào **45 phút cuối** áp dụng luật giảm giá sâu 70%.
3. **Layer 3 - Generative AI Personalization & Cache**:
   - Gửi hồ sơ khẩu vị tóm tắt và các ứng viên Top `top_k` (kèm giá giải cứu thực tế `current_price` và tên quán) sang Gemini 2.5 Flash để sinh lời bình ngắn gọn (20–30 từ), lưu cache Redis TTL 300 giây.
   - Khi Gemini lỗi hoặc timeout, hệ thống trả lời bình fallback tất định và bật cờ `is_fallback: true` trong response (`{items, total, user_location, radius_km, is_fallback}`).
4. **Semantic Search (`POST /api/v1/dishes/search-semantic`)**: Hỗ trợ cả người dùng đăng nhập và khách vãng lai qua **fail-closed `OptionalUser`** (không có header `Authorization` → `200`; có header nhưng token hết hạn/lỗi → `401`; user bị vô hiệu → `403`).

```mermaid
sequenceDiagram
    autonumber
    actor Consumer as Khách hàng
    participant Frontend as Consumer App (Next.js)
    participant Backend as FastAPI Server
    participant PostGIS as PostgreSQL (Dishes + Preferences)
    participant Gemini as Google Gemini 2.5 Flash API

    Consumer->>Frontend: Mở trang chủ EcoBite (bật GPS)
    Frontend->>Backend: GET /api/v1/recommendations/personalized?lat=10.77&lng=106.70
    Backend->>PostGIS: 1. Lấy user_preferences (excluded_allergens, budget, categories)\n2. SQL Hard Filter: Lọc bán kính 1-3km & loại trừ 100% dị ứng
    PostGIS-->>Backend: Danh sách món ăn an toàn
    Backend->>Backend: Tính điểm Heuristic Score Top 3 (Proximity 40%, Discount/Urgency 30%, Taste 30%)
    Backend->>Gemini: Yêu cầu sinh lời bình ngắn gọn (20-30 từ) cho Top 3 món
    Gemini-->>Backend: Lời giải thích tự nhiên ("Bạn thích súp mì trưa, quán cách 350m đang giảm 67%...")
    Backend-->>Frontend: 200 OK + Top 3 Recommendations kèm ai_justification
    Frontend-->>Consumer: Hiển thị mục "Gợi ý giải cứu thông minh cho bạn"
```

---

### 2.3. Luồng Giảm giá theo Khung giờ Tất định (Feature 3)

Hệ thống EcoBite sử dụng **Luật Thời gian Xác định (Deterministic Business Rules)**, không dùng AI đoán giá:
- Mỗi món ăn có 3 mức giá:
  1. `original_price`: Giá niêm yết ban đầu trên thực đơn.
  2. `rescue_price`: Giá giải cứu tiêu chuẩn (giảm 40% – 50%) trong suốt khung giờ mở bán.
  3. `rule_discount_price`: Giá giờ chót giảm sâu tới 70% trong **45 phút cuối mặc định** trước `pickup_end_time` (có thể tùy chỉnh `rule_discount_start_time`, tính theo đồng hồ chuẩn `Asia/Ho_Chi_Minh`). Trên giao diện áp dụng khóa **Phương án A** trước `pickup_start_time` (`"Mở đón từ HH:MM"`).
- **Công thức tính giá tại thời điểm $T_{\text{current}}$**:
  $$\text{Current Price} = \begin{cases}
  \text{rule\_discount\_price} & \text{nếu } T_{\text{current}} \ge \text{rule\_discount\_start\_time} \\
  \text{rescue\_price} & \text{nếu } \text{pickup\_start\_time} \le T_{\text{current}} < \text{rule\_discount\_start\_time} \\
  \text{original\_price} & \text{trường hợp khác}
  \end{cases}$$

---

### 2.4. Luồng Thanh toán Không Tiền mặt Liền mạch qua VNPay (Feature 6)

1. **Khách bấm Đặt hàng (`POST /api/v1/orders`)**: Backend thực hiện câu lệnh Atomic Lock cập nhật tồn kho `WHERE id = :dish_id AND remaining_quantity >= :qty` kết hợp Redis Distributed Lock (degrade an toàn về DB khi Redis không khả dụng).
2. **Khởi tạo Giao dịch VNPay (`POST /api/v1/payments/vnpay/create-url?order_id=...`)**: Backend kiểm tra đơn chưa hết hạn (`410` nếu hết hạn) và sinh URL thanh toán có chữ ký HMAC-SHA512 (`vnp_SecureHash`, trả `503` nếu thiếu cấu hình VNPay).
3. **Thanh toán VNPAY-QR**: Khách hàng mở ứng dụng Mobile Banking hoặc Ví điện tử quét mã VNPAY-QR và thanh toán.
4. **Xử lý Webhook IPN Idempotent (`GET /api/v1/payments/vnpay/ipn`)**:
   - Backend đối soát chữ ký HMAC-SHA512, kiểm tra `vnp_TmnCode`, `vnp_Amount`, `vnp_TransactionStatus` và khóa phân tán Redis (trả `RspCode="99"` nếu khóa đang bận).
   - Xử lý idempotent: đơn không tồn tại → `"01"`, đã cập nhật trước đó → `"02"`, thành công → cập nhật `orders.payment_status = 'PAID'` và trả `{"RspCode": "00", "Message": "Confirm Success"}`.
   - Sau khi đơn đã `PAID`, API `PATCH /api/v1/orders/{order_id}/cancel` từ chối hủy bằng `409 Conflict`. Trang trả về chuẩn ở frontend là `/orders/vnpay-return` (kèm alias `/payment/vnpay-return`).

```mermaid
sequenceDiagram
    autonumber
    actor Consumer as Khách mua hàng
    participant Frontend as App Khách (Next.js)
    participant Backend as FastAPI Server
    participant RedisDB as PostgreSQL & Redis
    participant VNPay as Cổng thanh toán VNPay

    Consumer->>Frontend: Chọn món & Phương thức thanh toán VNPay
    Frontend->>Backend: POST /api/v1/orders {dish_id, qty, payment_method: "VNPAY"}
    Backend->>RedisDB: UPDATE dishes SET remaining_quantity = remaining_quantity - 1 WHERE remaining_quantity >= 1
    RedisDB-->>Backend: 1 row affected (Atomic lock thành công)
    Backend->>Backend: Tạo VNPay Payment URL (Ký chữ ký HMAC-SHA512)
    Backend-->>Frontend: Trả về payment_url
    Frontend->>VNPay: Điều hướng khách sang cổng VNPay (Hiển thị VNPAY-QR)
    Consumer->>VNPay: Quét mã QR bằng App Ngân hàng & xác nhận thanh toán
    VNPay->>Backend: Server-to-Server IPN Webhook (HMAC-SHA512 verify)
    Backend->>Backend: Xác thực chữ ký & kiểm tra idempotent (chống xử lý 2 lần)
    Backend->>RedisDB: UPDATE orders SET payment_status = 'PAID', status = 'CONFIRMED'
    Backend->>RedisDB: Sinh mã QR nhận món HMAC-SHA256
    Backend-->>VNPay: RspCode 00: Confirm Success
    VNPay-->>Frontend: Redirect khách về Return URL
    Frontend-->>Consumer: Hiển thị "Thanh toán thành công! Mã QR nhận món đã sẵn sàng"
```

---

### 2.5. Luồng Quét Mã QR Xác nhận Đơn hàng tại Cửa hàng (Feature 7)

```mermaid
sequenceDiagram
    autonumber
    actor Consumer as Khách mua hàng
    actor Partner as Chủ cửa hàng
    participant FrontendCust as App Khách (qrcode.react)
    participant FrontendPart as App Chủ quán (html5-qrcode)
    participant Backend as FastAPI Server
    participant DB as PostgreSQL + Redis

    Consumer->>FrontendCust: Bấm xem mã nhận món #EB-1024
    FrontendCust->>Backend: POST /api/v1/orders/{order_id}/qr
    Backend->>Backend: Sinh Token: HMAC_SHA256(order_id|user_id|expires_at|nonce, SECRET)\nTTL = min(pickup_deadline, now + 60m), lưu SHA-256(HMAC) vào qr_tokens.token_hash
    Backend-->>FrontendCust: Trả về QR payload signed token (tự xoay vòng nếu hết hạn chưa dùng)
    FrontendCust-->>Consumer: Hiển thị mã QR động (ẩn với Partner/Admin/VNPay chưa PAID)

    Partner->>FrontendPart: Bật camera quét mã QR của khách
    FrontendPart->>Backend: POST /api/v1/orders/verify-qr { qr_payload: "..." }
    Backend->>Backend: 1. Đối soát chữ ký HMAC-SHA256 & SHA-256 hash trong DB\n2. Kiểm tra hạn hiệu lực & quyền sở hữu cửa hàng\n3. Chống Replay Attack qua cập nhật nguyên tử qr_tokens.is_used
    Backend->>DB: UPDATE orders SET status = 'COMPLETED', payment_status = 'PAID', completed_at = NOW()
    Backend->>DB: Đánh dấu qr_tokens.is_used = true
    Backend->>DB: Cộng +25 Điểm Xanh/suất (10 điểm/kg CO2, 2.5 kg CO2e/suất) vào green_points_ledger
    Backend-->>FrontendPart: 200 OK - Xác nhận giao hàng thành công!
    Backend-->>FrontendCust: Thông báo & mở form Đánh giá (ReviewModal) trên /orders
```

---

## 3. Kiến trúc Bảo mật & Toàn vẹn Dữ liệu (Security & Data Integrity)

1. **JWT Dual-Token & RBAC**:
   - `Access Token`: Thời hạn mặc định **60 phút** (`ACCESS_TOKEN_EXPIRE_MINUTES=60`), mang thông tin `sub` (`user_id`), `role`, `type="access"`.
   - `Refresh Token`: Thời hạn **7 ngày** (`REFRESH_TOKEN_EXPIRE_DAYS=7`), stateless JWT HS256 lưu trên SPA `localStorage`, khi đổi mới (`POST /auth/refresh`) xác minh chữ ký và trạng thái `is_active=True` trong DB (trả `401` nếu không hợp lệ hoặc bị khóa).
   - `POST /auth/register` chỉ cấp vai trò `CONSUMER` (`extra="forbid"`). Tài khoản bị vô hiệu hóa (`is_active=False`) bị chặn bằng `403` tại `POST /auth/login` và mọi protected endpoints.
   - Phân quyền RBAC chặt chẽ qua FastAPI Dependencies (`app/api/deps.py`): `require_roles(...)`, `StoreOwner`, `CurrentUser`, và **fail-closed `OptionalUser`**.
2. **Khóa Tồn kho Chống Bán Vượt (Zero Over-selling) & Bảo vệ Đơn PAID**:
   - Thực thi cập nhật SQL nguyên tử `WHERE id = :dish_id AND remaining_quantity >= :qty` kết hợp Redis Distributed Lock (`SET NX EX` + Lua compare-and-delete, degrade an toàn về DB khi Redis không khả dụng).
   - Chặn tự hủy đơn đã thanh toán (`payment_status == PAID`) bằng `409 Conflict`.
3. **Bảo mật Thanh toán VNPay (HMAC-SHA512 & Idempotency)**:
   - Toàn bộ tham số gửi sang VNPay và nhận về từ IPN Webhook đều được kiểm tra chữ ký HMAC-SHA512 bằng `VNP_HASH_SECRET`, đồng thời đối soát `vnp_TmnCode`, `vnp_Amount`, `vnp_TransactionStatus`.
   - Khóa phân tán Redis và kiểm tra trạng thái nguyên tử DB ngăn chặn xử lý trùng lặp khi VNPay gọi lại IPN.
4. **Mã QR Dùng Một Lần (Single-Use Dynamic HMAC-SHA256)**:
   - Chứa `order_id`, `user_id`, `expires_at` (chặn trần `min(pickup_deadline, now + 60m)`), và chuỗi ngẫu nhiên `nonce`.
   - Lưu `SHA-256(HMAC)` trong `qr_tokens.token_hash`, ẩn `qr_token` khỏi `STORE_PARTNER`/`ADMIN`/đơn `VNPAY` chưa thanh toán, và cập nhật nguyên tử cờ `is_used = true` trong DB để chống Replay Attack.
5. **Bảo đảm An toàn Dị ứng Cứng (Allergen Hard Invariant)**:
   - Các chất dị ứng trong `user_preferences.excluded_allergens` được lọc cứng 100% ở tầng SQL (`WHERE NOT EXISTS` trên `dishes.allergens` và `menu_items.base_allergens` trong `recommendation_repo.py`), không bao giờ phụ thuộc vào kết quả AI xác suất.
