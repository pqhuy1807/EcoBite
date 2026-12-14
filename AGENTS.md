# EcoBite Platform - AI Pair Programming Rules & Quality Workflow

> **Áp dụng cho**: Tất cả các AI Coding Agents (Antigravity, Cursor, Copilot, Claude Code, OpenCode) khi làm việc trên repository này.
> **Nguyên tắc cốt lõi**: "AI proposes, Toolchain validates, Tests pass before commit".
> **Độ tin cậy**: Bản này đã được đối chiếu trực tiếp với codebase (`pyproject.toml`, `requirements.txt`, `package.json`, `tests/conftest.py`, `docker-compose.yml`, `app/core/config.py`) — mọi đường dẫn, lệnh kiểm thử dưới đây đều chạy được đúng như đã ghi.

---

## 0. Công nghệ đã kiểm chứng trong Repo (Verified Tech Stack)

| Thành phần | Công cụ / Phiên bản | Ghi chú vận hành |
| --- | --- | --- |
| Backend runtime | Python 3.11 | `ruff` và `mypy` đều cấu hình target `py311` |
| Web framework | FastAPI 0.111.0 + Uvicorn 0.30.1 | Entry `app.main:app` (factory `create_app()`), port 8000, liveness probe `GET /health` |
| ORM & Migration | SQLAlchemy 2.0.30 (async) + Alembic 1.13.1 | App chạy `asyncpg`; Alembic chạy `psycopg2` qua `settings.sync_database_url`; toàn bộ quan hệ dùng `lazy="raise"` & `passive_deletes=True` |
| Database | PostgreSQL 16 + PostGIS 3.4 (`postgis/postgis:16-3.4-alpine`) | GeoAlchemy2 0.15.1 + Shapely (`Geometry(POINT, srid=4326)`, ép kiểu `Geography(srid=4326)` khi đo khoảng cách); dev/test fallback `sqlite+aiosqlite` |
| Cache & Lock | Redis 7 (`redis:7-alpine`) + redis-py 5.0.6 | `app/core/redis.py`: distributed locks (`SET NX EX` + Lua release cho đơn hàng, VNPay IPN, đổi voucher) + cache 300s cho lời bình AI-2; degrade an toàn về DB khi Redis không khả dụng |
| Auth | python-jose 3.3.0 + passlib[bcrypt] 1.7.4 (pin `bcrypt==4.0.1`) | JWT HS256 dual-token (`access_token` mặc định 60 phút, `refresh_token` 7 ngày, SPA `localStorage`); `POST /auth/register` chỉ tạo `CONSUMER` (`extra="forbid"`); chặn tài khoản `is_active=False` bằng `403` (`401` tại `/auth/refresh`) |
| GenAI | google-genai 1.3.0 (`gemini-2.5-flash`) | Structured Output (`app/schemas/nlp.py`, `app/schemas/recommendation.py`), Spec 008 `evidence_span` + `verification_status`, `GEMINI_QUICK_POST_THINKING_BUDGET=0` |
| ML runtime | torch 2.3.1 + torchvision 0.18.1 | Chỉ suy luận (inference); huấn luyện & đánh giá tách rời trong `ml/` (`ml/eval/`, `ml/requirements.txt`) |
| Backend quality | pytest 8.2.2 + pytest-asyncio 0.23.7, ruff 0.4.9, mypy 1.10 | Nguồn sự thật: `backend/pyproject.toml` (`asyncio_mode = "auto"`, line-length 100, rules `E/F/I/UP/B`, plugin `pydantic.mypy`) |
| Frontend | Next.js 14.2.35 (App Router), React 18.3, TypeScript 5.4 (`strict: true`), Tailwind CSS 3.4, TanStack React Query 5, Axios 1.7, Leaflet 1.9 + react-leaflet 4.2, html5-qrcode, qrcode.react, Vitest 5.1 + Testing Library + jsdom | Path alias `@/*` → `src/*`; ESLint: `eslint-config-next`; 13 routes & 12 services |
| Containerization | Docker Compose 4 dịch vụ (`postgres`, `redis`, `backend`, `frontend`) | Kèm `backend/.dockerignore` và `frontend/.dockerignore` |
| Git hooks | pre-commit 3.7.1 | Chặn `.env`/secrets và file > 5MB (không commit trọng số `.pt`) |

Hạ tầng khởi động bằng `docker-compose.yml` (**4 dịch vụ**: `postgres`, `redis`, `backend`, `frontend`). Khi phát triển cục bộ (chạy `uvicorn` / `next dev` trên máy), chỉ khởi chạy `docker compose up -d postgres redis` để tránh trùng cổng `8000`/`3000`. Cả hai file mẫu `.env.example` (root — cấp biến cho Docker Compose, backend và biến client `NEXT_PUBLIC_*`) và `backend/.env.example` (cấp biến riêng cho FastAPI) đều **đã đồng bộ tên field** với `backend/app/core/config.py` (`case_sensitive=True`, `extra="ignore"`), bao gồm `SECRET_KEY`, `APP_ENV`, `DEBUG`, `CORS_ORIGINS`, `DATABASE_URL`, `QR_SIGNATURE_SECRET`, `VNP_*`, `REDIS_URL`, `GEMINI_*`, và `GEMINI_QUICK_POST_THINKING_BUDGET=0`.

> 💡 **Lưu ý biến môi trường**: `SYNC_DATABASE_URL` không cần khai báo vì Alembic dùng property `settings.sync_database_url` tự suy từ `DATABASE_URL`. Các biến roadmap hậu v1.0 trong `.env.example` gốc (như `GOOGLE_CLIENT_*`, `ML_*`, `REFRESH_TOKEN_EXPIRE_DAYS`) được ghi chú rõ ràng và bị `config.py` bỏ qua an toàn; khi thêm biến backend mới, luôn khai báo đồng thời trong `app/core/config.py`, `backend/.env.example` và `.env.example`.

---

## 1. Quy trình Phát triển Bắt buộc (Mandatory Development Loop)

Mỗi khi người dùng yêu cầu thêm tính năng, sửa bug hoặc tái cấu trúc (refactor), AI **bắt buộc** phải tuân thủ nghiêm ngặt chu trình 5 bước sau:

```text
[ 1. Analyze & Plan ] ──> [ 2. Write Test First ] ──> [ 3. Implement Code ]
                                                              │
                                                              ▼
[ 5. Propose Commit ] <── [ 4. Execute Verification Loop (Auto-Fix if Red) ]
```

### Bước 1: Phân tích & Lên Kế hoạch (Analyze & Plan)
- Đọc kỹ tài liệu nghiệp vụ liên quan trong `docs/`: `00_Project_Proposal_Section_B.md`, `01_PRD_and_User_Stories.md`, `02_System_Architecture.md`, `03_Database_Schema_ERD.md`, `04_API_Specification.md`, `05_Agile_Roadmap_and_Kanban.md`, `06_Environment_and_ML_Setup_Guide.md`, `07_AI_Development_Workflow_and_Quality_Gates.md` (4 Quality Gates).
- Xác định rõ vai trò truy cập (`UserRole` StrEnum trong `app/models/user.py`: `CONSUMER`, `STORE_PARTNER`, `ADMIN`) và các trường hợp biên (mạng lag, trùng đơn, toạ độ âm, tài khoản `is_active=False`, hết hàng → atomic update).
- Kiểm tra bề mặt API đã có sẵn trước khi tạo endpoint mới. Hiện tại có **11 router v1** (tại `app/api/v1/router.py`) + `GET /health` (tại `app/main.py`):
  - `auth`: `POST /auth/register` (chỉ `CONSUMER`, `extra="forbid"`), `POST /auth/login` (JSON hoặc OAuth2 Form; `403` nếu `is_active=False`), `POST /auth/refresh` (`401` nếu không hợp lệ/vô hiệu).
  - `users`: `GET /users/me`, `GET/PUT /users/me/preferences` (chỉ `CONSUMER` — `403`, mã dị ứng EU chuẩn như `PEANUTS`, `max_budget: null` xóa hạn mức).
  - `stores`: `POST /stores/onboard` (JSON `StoreOnboardRequest`, bắt buộc GPS & URL `http://`/`https://`; nộp lại khi `REJECTED` cập nhật trực tiếp bản ghi cũ về `PENDING`), `GET /stores/me`, Radar `GET /stores/nearby`, `GET /stores/{store_id}`, `GET /admin/stores/pending`, `PATCH /admin/stores/{store_id}/review` (từ chối bắt buộc `reject_reason` và chuyển món đang mở bán của quán sang `INACTIVE`).
  - `menu`: CRUD `menu-items` theo `store_id` (6 danh mục `ItemCategory`: `RICE`, `NOODLES`, `BAKERY`, `BEVERAGE`, `VEGETARIAN`, `OTHER` — không dùng `DRINKS`).
  - `dishes`: `POST /dishes`, `POST /dishes/batch` (`DishBatchItem` kế thừa `name` chuẩn & `base_allergens` từ `menu_item_id`, cửa sổ giờ chót mặc định **45 phút**), `GET /stores/{store_id}/dishes/active`, `PATCH /dishes/{dish_id}/quantity` (`DishStatus` gồm `ACTIVE`, `SOLD_OUT`, `EXPIRED`, `INACTIVE` — không dùng `HIDDEN`).
  - `ml`: `POST /ml/parse-dish-nlp` (`multipart/form-data` `audio_file` `.m4a/.mp3/.wav/.webm` ≤ 10 MB và/hoặc `raw_text`, `STORE_PARTNER` + KYC `APPROVED`, giờ máy chủ VN, Spec 008 `evidence_span` + `verification_status`, trả `503` khi Gemini gián đoạn).
  - `recommendations`: `GET /recommendations/personalized` (`top_k`, trả `{items, total, user_location, radius_km, is_fallback}`), `POST /dishes/search-semantic` (`lat`/`lng`/`radius_km`, trả `{items, total, extracted_filters, is_fallback}`, hỗ trợ khách vãng lai qua **fail-closed `OptionalUser`**: không có header → `200`, token lỗi/hết hạn → `401`).
  - `orders`: `POST /orders` (`CONSUMER`), `GET /orders/me`, `GET /orders/store/{store_id}`, `GET /orders/{order_id}` (`has_reviewed`, ẩn `qr_token` với `STORE_PARTNER`, `ADMIN` và đơn `VNPAY` chưa thanh toán), `POST /orders/{order_id}/qr`, `POST /orders/verify-qr`, `PATCH /orders/{order_id}/cancel` (**chặn đơn `payment_status == PAID` bằng `409 Conflict`**).
  - `payments`: `POST /payments/vnpay/create-url` (query params `order_id`, `bank_code`; `410` hết hạn, `503` thiếu cấu hình), `GET /payments/vnpay/ipn` (webhook HMAC-SHA512 idempotent), `GET /payments/vnpay/return`.
  - `reviews`: `POST /orders/{order_id}/review` (`CONSUMER`, đơn `COMPLETED`), `GET /stores/{store_id}/reviews`.
  - `gamification`: `GET /green-points/me`, `GET /vouchers`, `GET /vouchers/me`, `POST /vouchers/{voucher_id}/redeem` (`+25` Điểm Xanh/suất = `10 điểm/kg CO₂`; `CO2_KG_TO_SCORE_FACTOR = 20` cho hạng Eco-Rank).
- Với yêu cầu mơ hồ/nhiều bước: dùng skill `goal` để chốt **Goal Contract** (outcome, acceptance criteria đo được, verification, stop conditions) trước khi viết test. Với công việc có thể chia nhánh: dùng skill `teamwork` để điều phối subagent theo lane, mỗi file chỉ có một người ghi.

### Bước 2: Viết Kiểm thử Song song hoặc Trước (Test-First / TDD)
- Mọi thao tác dữ liệu trong `backend/app/repositories/`, hàm nghiệp vụ trong `backend/app/services/` hoặc endpoint trong `backend/app/api/` **bắt buộc** phải có file test tương ứng trong `backend/tests/` (`unit/` cho logic & atomic queries, `integration/` cho từng endpoint, `property/` cho property-based test với Hypothesis — ví dụ `tests/property/test_auth_preservation.py`).
- pytest đã bật `asyncio_mode = "auto"` — test và fixture async **không** cần `@pytest.mark.asyncio`. CSDL test là SQLite in-memory (`aiosqlite`) dựng từ `backend/tests/conftest.py`; kiểu PostGIS/JSONB phải giữ dạng "portable" (xem Bước 3) để test xanh mà không cần Postgres thật.
- Mọi component có logic quan trọng hoặc hook trong `frontend/src/` phải có test trong `frontend/__tests__/components/` hoặc `frontend/__tests__/hooks/`.
  - ✅ Test runner frontend đã cấu hình đầy đủ: Vitest 5.1 + Testing Library + jsdom, script `test` (`vitest run`) và `test:coverage` (`vitest run --coverage`) trong `frontend/package.json`. Chạy `npm run test` từ thư mục `frontend/`.

### Bước 3: Viết Mã Nguồn Tinh gọn (Clean Code Implementation)
- **Backend (Kiến trúc 3 tầng `Router -> Service -> Repository`)**:
  - `backend/app/api/v1/endpoints/`: Tầng HTTP Router (xử lý request/response, RBAC `require_roles`, `StoreOwner`, `CurrentUser`, `OptionalUser`, **không chứa câu lệnh SQL**; dependencies dùng chung đặt tại `backend/app/api/deps.py`).
  - `backend/app/services/`: Tầng Nghiệp vụ (logic tính giá giờ chót theo giờ VN `app/core/time.py`, kiểm tra quyền sở hữu, điều phối giao dịch, gọi Gemini async, gọi xuống Repository; không tự thao tác SQL trực tiếp khi đã có repo).
  - `backend/app/repositories/`: Tầng Truy xuất Dữ liệu (`*_repo.py`, chỉ chứa câu lệnh SQLAlchemy 2.0 trên `AsyncSession`, Layer 1 SQL `WHERE NOT EXISTS` lọc dị ứng, PostGIS `Geography(srid=4326)` và Atomic Update — mẫu chuẩn: `dish_repo.atomic_decrement_quantity`).
  - Tuân thủ FastAPI async/await, Pydantic v2 validation, SQLAlchemy 2.0 type annotations (`Mapped[T]`, `lazy="raise"`, `passive_deletes=True`); **không dùng blocking I/O trong async router** (psycopg2 chỉ dùng cho Alembic).
  - Kiểu dữ liệu "portable" bắt buộc ở model: JSON dùng `JSON_TYPE` (JSONB trên PostgreSQL, JSON trên SQLite) và toạ độ dùng `LOCATION_TYPE` (`Geometry(POINT, srid=4326)` trên PostgreSQL, `String(255)` trên SQLite) — xem `app/models/user.py` và `app/models/store.py`.
- **Frontend**: Next.js 14.2.35 App Router (`src/app/`). Client Component chỉ đánh dấu `'use client'` khi có tương tác (state, hook, browser API), còn lại ưu tiên Server Components. Gọi API bắt buộc đi qua axios client `@/lib/api-client` (base URL từ `NEXT_PUBLIC_API_BASE_URL`, tự gắn Bearer token từ `localStorage`, tự refresh khi 401); state phía client dùng TanStack React Query (`providers/QueryProvider.tsx`). Khóa đặt món theo khung giờ nhận (Method A): trước `pickup_start_time`, nút giải cứu tự động vô hiệu với nhãn `"Mở đón từ HH:MM"`.
- **Machine Learning**: Tuyệt đối không load model `.pt` trong request body. Model cục bộ (nếu dùng) chỉ nạp đúng một lần trong lifespan (`app.main` lifespan hook), lưu Singleton `app.state.ml_model`, suy luận bọc `torch.no_grad()`. Trọng số nằm ngoài git tại `../ml/weights`, naming `.pt` theo `ml/README.md`.

### Bước 4: Tự Chạy Kiểm thử trong Terminal (The Automated Verification Loop)
**Trước khi thông báo "Đã xong" cho người dùng, AI phải tự chạy các lệnh kiểm tra sau bằng Terminal:**

#### Kiểm tra Backend (Python 3.11):
```bash
cd backend
.venv\Scripts\activate             # Windows CMD
# hoặc: .\.venv\Scripts\Activate.ps1   (Windows PowerShell)
# hoặc: source .venv/bin/activate      (Linux / macOS / Git Bash)

# 1. Kiểm tra Linter & Format (ruff theo pyproject.toml)
ruff check app/
ruff format --check app/

# 2. Kiểm tra Kiểu dữ liệu tĩnh (mypy + plugin pydantic.mypy)
mypy app/

# 3. Chạy toàn bộ Unit Tests, Integration Tests & Property Tests
pytest tests/ -v
```

> Virtualenv chuẩn của dự án tên `.venv`, đặt trong thư mục `backend/` (hướng dẫn tại `backend/SETUP.md`).

#### Kiểm tra Frontend (Next.js 14 & TypeScript):
```bash
cd frontend

# 1. Kiểm tra Linter (next lint + eslint-config-next)
npm run lint

# 2. Bắt buộc Type-Check (tsc --noEmit, strict: true — không được có bất kỳ lỗi đỏ nào)
npm run type-check

# 3. Chạy toàn bộ Unit Tests Frontend (Vitest + Testing Library)
npm run test
```

#### Cổng bổ trợ — Pre-commit hooks:
```bash
pre-commit run --all-files
```

> ⚠️ **Quy tắc Tự sửa lỗi (Auto-Fix Rule)**: Nếu lệnh chạy test hoặc type-check trả về lỗi đỏ (Exit code != 0), AI **phải tự động đọc log lỗi Terminal, phân tích nguyên nhân và sửa lại code ngay lập tức**, sau đó chạy lại lệnh test cho đến khi XANH 100%.

### Bước 5: Báo cáo & Đề xuất Commit
- Chỉ khi toàn bộ test đã PASS (Xanh 100%), AI mới được thông báo hoàn thành nhiệm vụ.
- Đề xuất câu lệnh Git Commit chuẩn định dạng **Conventional Commits** (ví dụ: `feat(order): add dynamic hmac qr signature verification and unit tests`).

---

## 2. 8 Ranh giới Bất khả Xâm phạm (Inviolable Guardrails)

1. ❌ **CẤM COMMIT SECRETS**: Tuyệt đối không đọc, ghi hoặc commit file `.env`, token, key bảo mật vào git staging. Mọi cấu hình nạp qua `pydantic-settings` tại `app/core/config.py`; template giá trị chỉ nằm trong `.env.example` (root và `backend/`). Pre-commit hook `forbid-env-files` sẽ chặn commit `.env` thật.
2. ❌ **CẤM HARDCODE TOẠ ĐỘ & QUYỀN**: Mọi logic vị trí địa lý trên PostgreSQL phải thông qua hàm PostGIS `ST_DWithin` và `ST_Distance` trên `Geography(srid=4326)` (thực thi trong `store_repo.py` và `recommendation_repo.py`, SQLite chỉ dùng Haversine fallback cho test). Mọi API nhạy cảm phải bọc dependency phân quyền `require_roles(...)`, `require_store_owner`, `CurrentUser` hoặc fail-closed `OptionalUser` từ `app/api/deps.py` (bán kính Radar/Gợi ý chuẩn hoá `1–10 km`).
3. ❌ **BẢO MẬT MÃ QR & THANH TOÁN VNPAY**: Mã QR xác nhận đơn hàng (`POST /orders/{order_id}/qr`) ký bằng HMAC-SHA256 (`QR_SIGNATURE_SECRET`), lưu trong `qr_tokens.token_hash` dưới dạng **`SHA-256(HMAC-SHA256(...))`**, có thời hạn hiệu lực bị chặn trần bởi `min(pickup_deadline, now + QR_TOKEN_VALIDITY_MINUTES)` (60 phút, tự xoay vòng tại chỗ khi hết hạn mà chưa dùng) và kiểm tra nguyên tử cờ `is_used` trong DB để chống Replay Attack; ẩn `qr_token` khỏi `STORE_PARTNER`, `ADMIN` và đơn `VNPAY` chưa thanh toán. Webhook VNPay IPN bắt buộc xác thực chữ ký HMAC-SHA512 (`VNP_HASH_SECRET`), kiểm tra `vnp_TmnCode`, `vnp_Amount`, `vnp_TransactionStatus`, khóa phân tán Redis và chuyển trạng thái DB nguyên tử idempotent.
4. ❌ **CHỐNG OVER-SELLING (TRANH CHẤP TỒN KHO MÓN ĂN)**: Khi trừ số lượng món ăn `remaining_quantity` trong bảng `dishes`, bắt buộc dùng `dish_repo.atomic_decrement_quantity` (`UPDATE dishes SET remaining_quantity = remaining_quantity - :qty WHERE id = :dish_id AND remaining_quantity >= :qty` trong một DB Transaction) kết hợp Redis Distributed Lock (`app/core/redis.py`, cấu hình qua biến môi trường `REDIS_URL`, degrade an toàn về DB khi Redis gián đoạn).
5. ❌ **GIẢM GIÁ THEO KHUNG GIỜ LÀ RULE-BASED**: Tuyệt đối không dùng mô hình AI phỏng đoán giá gây bất định. Luôn tính giá theo luật thời gian xác định bằng đồng hồ chuẩn Việt Nam `Asia/Ho_Chi_Minh` (`app/core/time.py`): giờ giải cứu tiêu chuẩn giảm 50%, giờ chót mặc định **45 phút cuối** giảm 70% (cho phép chủ quán tùy chỉnh `rule_discount_start_time` hoặc ấn định `override_discounted_price`).
6. ❌ **AI GENAI BẢO MẬT & CẤU TRÚC (MENU GROUNDING & 2-TIER ALLERGENS)**: Khi gọi Google Gemini 2.5 Flash, bắt buộc sử dụng Pydantic Schema Structured Output (`QuickPostExtractionResponse` tại `app/schemas/nlp.py`, đối chiếu 14 nhóm dị ứng EU FIC chuẩn hóa tại `app/core/allergens.py` qua enum `EUAllergen`). Rà soát dị ứng phải chia rõ 2 nguồn: `EXPLICIT` (chủ quán đọc trực tiếp) và `INFERRED` (AI suy luận tri thức món Việt) qua `DetectionSource`, kèm trường kiểm chứng tất định Spec 008 (`evidence_span`, `verification_status`). Bắt buộc đối chiếu Thực đơn gốc (`menu_items`) để kế thừa ảnh và giá gốc chuẩn xác; dùng giờ máy chủ VN thay cho đồng hồ client.
7. ❌ **AN TOÀN DỊ ỨNG TRONG GỢI Ý MÓN ĂN (ALLERGEN HARD INVARIANT)**: Engine gợi ý món (`RecommendationService` + `recommendation_repo.py`) thực thi bộ lọc loại trừ dị ứng (`excluded_allergens` trong `UserPreference`) **100% ở tầng Database SQL bằng `WHERE NOT EXISTS`** trên đồng thời cả `dishes.allergens` và `menu_items.base_allergens` (mở rộng từ khóa chuẩn hóa qua `app/core/allergens.py`, không dùng lớp lọc Python thay thế SQL). Gemini 2.5 Flash chỉ nhận các ứng viên đã lọc sạch dị ứng để sinh lời bình `ai_justification` (cache Redis 300s, fallback tất định khi Gemini lỗi/timeout), tuyệt đối không phó thác an toàn sức khỏe cho AI phỏng đoán.
8. ❌ **DECOUPLED ML**: Không cài đặt thư viện đào tạo nặng (`ultralytics`, `jupyterlab`, `matplotlib`) vào `backend/requirements.txt` — toàn bộ nằm trong `ml/requirements.txt` (workspace huấn luyện & đánh giá độc lập `ml/eval/`). Backend chỉ phục vụ suy luận (`torch` runtime + `google-genai` SDK). Pre-commit chặn mọi file > 5MB để tránh commit trọng số `.pt`.

---

## 3. Quy chuẩn Đặt tên File & Cấu trúc Thư mục

### 3.1 Backend (`backend/`)

- **Application Layers (`Router -> Service -> Repository`)**:
  - `backend/app/api/v1/endpoints/<domain>.py` — Tầng HTTP Router & RBAC (**11 router** đăng ký tại `backend/app/api/v1/router.py`): `auth.py`, `users.py`, `gamification.py`, `recommendations.py`, `stores.py`, `menu.py`, `dishes.py`, `orders.py`, `payments.py`, `reviews.py`, `ml.py` (cộng thêm `GET /health` tại `app/main.py`).
  - `backend/app/services/<domain>_service.py` — Tầng Business Logic dạng class `XxxService(db: AsyncSession)`: `dish_service.py`, `gamification_service.py`, `menu_service.py`, `order_service.py`, `payment_service.py`, `qr_service.py`, `quick_post_service.py`, `recommendation_service.py`, `review_service.py`, `store_service.py`. ⚠️ Ba mô-đun cũ đang dùng tên ngắn `auth.py`, `discovery.py`, `user.py` — giữ nguyên đường dẫn import, **không đổi tên riêng lẻ**; dịch vụ mới bắt buộc theo chuẩn `<domain>_service.py`.
  - `backend/app/repositories/<domain>_repo.py` — Tầng Data Access / SQLAlchemy 2.0 `AsyncSession` (11 repo): `dish_repo.py`, `gamification_repo.py`, `menu_repo.py`, `order_repo.py`, `payment_repo.py`, `preference_repo.py`, `qr_token_repo.py`, `recommendation_repo.py`, `review_repo.py`, `store_repo.py`, `user_repo.py`. Mỗi file thống nhất một phong cách (hàm module hoặc 1 class `XxxRepository`), không trộn.
  - `backend/app/models/<domain>.py` — 7 file ORM Models (`Mapped[T]`, UUID PK, `lazy="raise"`, `passive_deletes=True`) định nghĩa **13 bảng CSDL**: `user.py` (`users`, `user_preferences`), `store.py` (`stores`), `menu_item.py` (`menu_items`), `dish.py` (`dishes`), `order.py` (`orders`, `qr_tokens`, `payment_transactions`), `interaction.py` (`reviews`, `notifications`), `gamification.py` (`green_points_ledger`, `vouchers`, `user_vouchers`).
  - `backend/app/schemas/<domain>.py` — 12 file Pydantic v2 DTOs: `user`, `token`, `user_preference`, `store`, `menu_item`, `dish`, `order`, `payment`, `nlp`, `recommendation`, `gamification`, `interaction`.
- **Hạ tầng nội bộ backend**:
  - `backend/app/core/` — `config.py` (`pydantic-settings`), `security.py` (JWT/passlib), `logging.py`, `redis.py` (async Redis client lười + `distributed_lock`: `SET NX EX` + Lua compare-and-delete + cache 300s AI-2), `time.py` (`Asia/Ho_Chi_Minh` UTC+7 chuẩn hóa cho khung giờ nhận món & VNPay), `allergens.py` (14 nhóm EU FIC chuẩn hóa song ngữ Anh-Việt & mở rộng token lọc SQL).
  - `backend/app/db/` — `base.py` (Metadata), `session.py` (`get_db`), `seed.py` (seed dữ liệu demo).
  - `backend/alembic/` — các migration nằm trong `versions/` (migration khởi tạo dựng schema đầy đủ **13 bảng**; các chỉ mục hiệu năng PostGIS `GIST`/JSONB `GIN`/compound được theo dõi cho migration tiếp theo; luôn giữ tính portable trên SQLite).
  - `backend/.dockerignore` & `backend/Dockerfile` — đóng gói container FastAPI sạch, loại trừ `.venv`, `.env`, caches và dữ liệu test.
- **Backend Tests**:
  - `backend/tests/unit/` — unit test dịch vụ, repo, schema, security, redis lock, time/allergens helpers, AI-1 & AI-2.
  - `backend/tests/integration/` — integration test cho toàn bộ 11 router v1 (kèm `test_order_concurrency.py` kiểm tra anti-overselling đồng thời).
  - `backend/tests/property/` — property-based test với Hypothesis.
  - `backend/tests/conftest.py` — fixtures chuẩn: SQLite in-memory (`db_engine`, `db_session`), override `get_db`, HTTP client (ASGI), giả lập JWT qua headers `Authorization`.
- **Cấu hình công cụ** tập trung tại `backend/pyproject.toml` và `backend/requirements.txt`. Không thêm cấu hình pytest/ruff/mypy ở file khác.

### 3.2 Frontend (`frontend/`)

- `frontend/src/app/` — Next.js 14.2.35 App Router với **13 routes**:
  - Consumer & Public: `/` (Radar PostGIS + Gợi ý AI-2 + Tìm kiếm ngữ nghĩa + Order modal), `/login`, `/register`, `/orders` (lịch sử đơn, QR modal, hủy đơn, đánh giá xác thực), `/orders/vnpay-return` (trang kết quả VNPay chuẩn), `/payment/vnpay-return` (alias tương thích), `/profile/preferences` (hồ sơ dị ứng & khẩu vị), `/green-points` (Điểm Xanh, CO₂, Eco-Rank, đổi voucher).
  - Store Partner: `/store/onboard` (KYC + GPS + nộp lại khi bị từ chối), `/store/menu` (thực đơn chuẩn), `/store/dishes` (đăng món thủ công & AI-1 Voice/Text Quick-Post + quản lý tồn kho), `/store/verify-qr` (quét camera `html5-qrcode` xác thực QR).
  - Admin: `/admin` (duyệt hồ sơ KYC quán).
- `frontend/src/components/` — `ui/` (Button, Card, Input, Modal, Toast, Navbar, Badge, BottomNavigation), `radar/` (`RadarMap.tsx` Leaflet + `DynamicRadarMap.tsx`), `auth/AuthGuard.tsx`, `quick-post/` (`VoiceQuickPostPanel`, `QuickPostDraftEditor`, `AllergenBadge`), `recommendations/` (`SmartRecommendationsCarousel`), `search/` (`SemanticSearchBar`), `preferences/` (`AllergenPreferencesForm`), `CountdownTimer.tsx`, `DishCard.tsx`, `OrderModal.tsx`, `ReviewModal.tsx`. Đặt `'use client'` ngay trên file khi component có state/hook/browser API.
- `frontend/src/services/<domain>.service.ts` — **12 service** gọi REST API backend qua `@/lib/api-client`: `auth`, `discovery`, `dish`, `gamification`, `menu`, `ml`, `order`, `payment`, `preference`, `recommendation`, `review`, `store` (không dùng `radar.service.ts`).
- `frontend/src/hooks/` — `useGeolocation.ts`, `useVoiceRecorder.ts`.
- `frontend/src/lib/` — `api-client.ts` (Axios: `NEXT_PUBLIC_API_BASE_URL`, Bearer token từ `localStorage`, auto-refresh khi 401), `utils.ts` (`cn`, `formatVND`, `formatDistance`, `formatDateTime`).
- `frontend/src/types/api.ts` — DTO TypeScript dùng chung cho mọi service.
- `frontend/src/providers/QueryProvider.tsx` — TanStack React Query provider (bọc trong root layout).
- **Frontend Tests**:
  - `frontend/__tests__/components/<ComponentName>.test.tsx` và `frontend/__tests__/hooks/<hookName>.test.ts`.
  - ✅ Test runner Vitest 5.1 + Testing Library + jsdom đã cấu hình đầy đủ (`npm run test`, `npm run test:coverage`).
- Cấu hình: alias `@/*` → `src/*` trong `tsconfig.json`; ESLint `eslint-config-next` (`.eslintrc.json`); `tailwind.config.js`; `next.config.mjs`; `frontend/.dockerignore` & `frontend/Dockerfile`. Scripts `package.json`: `dev`, `build`, `start` (port 3000), `lint`, `type-check`, `test` (`vitest run`), `test:coverage`.

### 3.3 Máy học (`ml/`)

- `ml/` là workspace độc lập phục vụ huấn luyện và đánh giá AI: `eval/` (bộ benchmark đánh giá AI-1 Quick-Post, Cascaded ASR & AI-2 Recommendation kèm golden datasets), `notebooks/`, `datasets/` (gitignore), `weights/` (gitignore), `requirements.txt` riêng. Backend chỉ gọi suy luận, không huấn luyện trong `backend/`.
- Quy tắc naming file trọng số `<task>_<backbone>_<version>_<metric>.pt` + tên alias production `food_quality_yolov8.pt` — chi tiết đọc tại `ml/README.md`.

### 3.4 Tài liệu (`docs/`)

| File | Nội dung nghiệp vụ |
| --- | --- |
| `00_Project_Proposal_Section_B.md` | Tổng quan đề xuất dự án (Proposal) |
| `01_PRD_and_User_Stories.md` | PRD & User Stories |
| `02_System_Architecture.md` | Kiến trúc hệ thống 3 tầng & Sequence Diagrams |
| `03_Database_Schema_ERD.md` | ERD 13 bảng & Schema CSDL |
| `04_API_Specification.md` | Spec API v1 (11 routers + `/health`) |
| `05_Agile_Roadmap_and_Kanban.md` | Roadmap & Kanban Agile |
| `06_Environment_and_ML_Setup_Guide.md` | Hướng dẫn môi trường, Docker 4 dịch vụ & AI/ML setup |
| `07_AI_Development_Workflow_and_Quality_Gates.md` | Quy trình AI & 4 Quality Gates |

### 3.5 Spec-Driven Development (Spec-Kit) & Agent Skills

- `.specify/` (root) — khung Spec-Kit **duy nhất** (speckit 1.2.1, integration `agy`): `templates/`, `scripts/powershell/`, `workflows/`, `integrations/` (manifest có hash file — **không sửa tay** templates/scripts vì sẽ lệch hash trong `integrations/*.manifest.json`), `memory/constitution.md`, `feature.json`.
- `.specify/memory/constitution.md` — Hiến chương kỹ thuật: các nguyên tắc bắt buộc, bổ sung cho `AGENTS.md`.
- `.specify/feature.json` — con trỏ feature đang hoạt động cho Spec-Kit CLI (repo hiện chứa các đặc tả `specs/001-*` đến `specs/009-*`; cập nhật `feature.json` khi chuyển sang làm việc trên feature khác).
- `specs/` — chứa đặc tả SDD đầy đủ của từng feature (`001`–`009`): `spec.md`, `plan.md`, `tasks.md` (đánh dấu `[X]` khi hoàn thành), `research.md`, `data-model.md`, `contracts/`. Khi làm feature mới, chạy workflow speckit (`speckit.specify` → `plan` → `tasks` → `implement`) và cập nhật checkbox trong `tasks.md`.
- `.agents/skills/` — skills được OpenCode/Antigravity **tự động discover** (không cần trỏ đường dẫn): 10 skill `speckit-*`, `goal`, `teamwork`.
- Prefix `speckit-` là **namespace của integration `agy`** (`integrations/agy.manifest.json` hash theo đúng đường dẫn `.agents/skills/speckit-*`) — **không đổi tên các thư mục này**. Chỉ `goal` và `teamwork` là skill tùy biến, ID trùng tên thư mục.
- Quy ước frontmatter: `name` phải trùng **chính xác** tên thư mục skill, chỉ gồm lowercase letters/numbers/hyphens.

### 3.6 Git Commit Message Format (Conventional Commits)

- `feat(...)`: Tính năng mới
- `fix(...)`: Sửa lỗi
- `test(...)`: Bổ sung hoặc cập nhật test
- `refactor(...)`: Tái cấu trúc code nhưng không thay đổi hành vi
- `docs(...)`: Cập nhật tài liệu
- `chore(...)`: Công việc phụ trợ (cấu hình, CI, dependency) — không thay đổi hành vi nghiệp vụ

---

## 4. Ghi chú Trạng thái Repo (Snapshot — cập nhật 2026-12-13)

- **Backend**: Hoàn thiện đầy đủ **11 router v1** + `GET /health`, **13 bảng CSDL**, kiến trúc `Router -> Service -> Repository`, và `app/core/{config,security,logging,redis,time,allergens}.py`:
  - Auth & Users (`POST /auth/register` consumer-only `extra="forbid"`, `POST /auth/login` JSON/Form với `403` inactive, `POST /auth/refresh`, `GET /users/me`, `GET/PUT /users/me/preferences` chuẩn 14 mã EU FIC).
  - Stores, KYC, Menu & Dishes (GPS bắt buộc, URL `http://`/`https://`, nộp lại KYC cập nhật tại chỗ, từ chối KYC yêu cầu `reject_reason` & chuyển món sang `INACTIVE`, 6 `ItemCategory` gồm `BEVERAGE`, `DishStatus.INACTIVE`, batch kế thừa `name` & `base_allergens`, giờ chót 45 phút mặc định, PostGIS `Geography(srid=4326)` Radar lọc ngày cũ/hết hạn).
  - Orders, VNPay & QR (`POST/GET /orders/*`, hủy đơn chặn `PAID` bằng `409`, `POST /orders/{order_id}/qr` với `token_hash = SHA-256(HMAC-SHA256(...))`, TTL `min(pickup_deadline, now + 60m)` xoay vòng tại chỗ, `POST /orders/verify-qr`; VNPay `create-url`, IPN HMAC-SHA512 idempotent với `vnp_TmnCode` & `vnp_TransactionStatus`, `return`).
  - Reviews & Gamification (`POST /orders/{id}/review`, `GET /stores/{id}/reviews`, `GET /green-points/me`, `GET /vouchers`, `GET /vouchers/me`, `POST /vouchers/{id}/redeem`; `+25` Điểm Xanh/suất = `10 điểm/kg CO₂`; `CO2_KG_TO_SCORE_FACTOR = 20`).
  - AI-1 Quick-Post (`QuickPostService`, `POST /ml/parse-dish-nlp`, `.m4a/.mp3/.wav/.webm` ≤ 10 MB &/or text, Spec 008 `evidence_span` + `verification_status`, `GEMINI_QUICK_POST_THINKING_BUDGET=0`, trả `503` khi Gemini lỗi) và AI-2 Recommendations (`RecommendationService`, Layer 1 100% SQL `WHERE NOT EXISTS` trong `recommendation_repo.py` trên cả `dishes.allergens` & `menu_items.base_allergens`, Layer 2 heuristic scoring, Layer 3 Gemini justification cache 300s Redis + fallback, `GET /recommendations/personalized`, `POST /dishes/search-semantic` với fail-closed `OptionalUser`).
- **Frontend**: Hoàn thiện **13 routes** Next.js `14.2.35` và **12 services** (không còn `radar.service.ts`), bao gồm bản đồ Radar Leaflet, AI-1 Voice Quick-Post, AI-2 Smart Recommendations & Semantic Search, hồ sơ dị ứng, VNPay return (`/orders/vnpay-return` + alias `/payment/vnpay-return`), Method A pickup lock (`"Mở đón từ HH:MM"`), QR scanner/viewer, Đánh giá xác thực, Điểm Xanh & Voucher, Admin KYC. Vitest (`npm run test`, `npm run test:coverage`), `npm run lint`, `npm run type-check` đã cấu hình đầy đủ.
- **Hạ tầng & Đánh giá**: `docker-compose.yml` 4 dịch vụ (`postgres`, `redis`, `backend`, `frontend`) + `backend/.dockerignore`; bộ đánh giá AI tại `ml/eval/`; đặc tả SDD `specs/001`–`009`.
- Bất kỳ thay đổi nào làm lệch cấu trúc/lệnh trong file này phải **cập nhật lại `AGENTS.md`** ngay trong cùng commit.

---

*Bản hữu hiệu nhất của quy trình này luôn nằm trên `main`. Phát hiện sai lệch giữa `AGENTS.md` và thực tế codebase → cập nhật ngay, không để tồn tại hai chuẩn.*
