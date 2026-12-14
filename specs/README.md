# Spec-Kit Master Index — EcoBite Platform (`001` – `009`)

> **Dự án**: EcoBite — Nền tảng Giải cứu Thực phẩm Thông minh & Kết nối Xanh (Group 05 — HCMUS)
> **Hiến chương kỹ thuật**: [`.specify/memory/constitution.md`](../.specify/memory/constitution.md) (v1.2.0) · **Quy tắc AI**: [`AGENTS.md`](../AGENTS.md)
> **Feature đang active**: xem [`.specify/feature.json`](../.specify/feature.json) *(hiện trỏ tới `specs/002-ai-quick-post-nlp`; các gói PA5 đã triển khai đồng bộ gồm `002-ai-quick-post-nlp`, `006`, `007`, `008`, `009`)*
> **Cập nhật**: `2026-12-14`

Thư mục `specs/` chứa toàn bộ đặc tả theo quy trình **Spec-Driven Development (Spec-Kit 1.2.1)** bao phủ **100% 8 Tính năng Cốt lõi (`F1`–`F8`), 2 Tính năng AI Gemini 2.5 Flash (`AI-1`, `AI-2`), và Giao diện AI + Kiểm thử + Go-Live Release 1.0 (`PA5`)**, bám sát phân công 1-1 trong [`docs/project_management/`](../docs/project_management/README.md).

---

## 1. Bảng Tổng hợp Toàn bộ 10 Bộ Spec-Kit

Các thư mục `001`, `003`–`007` đều có đủ **8 tài liệu chuẩn Spec-Kit** (`spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`, `tasks.md`, `checklists/requirements.md`, và `contracts/api-contracts.md`); `002-ai-quick-post-nlp`, `002-vnpay-checkout-order-lifecycle`, `008`, và `009` chứa các bộ đặc tả, hợp đồng và danh sách tác vụ chuyên biệt.

| # | Thư mục Spec-Kit | Phạm vi Tính năng | Mốc PA / Sprint | Phụ trách chính (Jira IDs) | Trạng thái Triển khai (PA5) |
| :---: | :--- | :--- | :---: | :--- | :---: |
| **001** | [`001-rescue-discovery-order-qr/`](./001-rescue-discovery-order-qr/spec.md) | **F4, F5, F7 Core** — PostGIS Radar Discovery (`ST_DWithin` + Leaflet), Đặt đơn chống bán quá tồn kho (Atomic Lock + Redis + Cancel, chặn hủy đơn `PAID` `409`), Mã QR động HMAC-SHA256 (`SHA-256` hash + 60m rotation) & Web Scanner | **PA3 → PA5** | Đặng Trọng Phúc · Đàng Thế Tony · Võ Ngọc Thịnh | `DONE` (`24 / 24` + PA5 hardening) |
| **002a** | [`002-ai-quick-post-nlp/`](./002-ai-quick-post-nlp/spec.md) | **AI-1 Backend Core (`POST /ml/parse-dish-nlp`)** — Native Multimodal Audio (`.m4a/.mp3/.wav/.webm` ≤ 10 MB) + Raw Text, Menu-Catalog Grounding, 2-Tier Allergens (14 EU FIC), giờ server VN (`Asia/Ho_Chi_Minh`), `503` manual fallback (mở rộng bởi Spec `008`) | **PA5** *(Release `v1.0`)* | **Phùng Quốc Huy** (`EC5-01`) | `DONE` (Merged `bdf068e` + `008`) |
| **002b** | [`002-vnpay-checkout-order-lifecycle/`](./002-vnpay-checkout-order-lifecycle/spec.md) | **F6 + F7 Payment Guard (`SCRUM-42`)** — VNPay Sandbox Checkout (`OrderModal`, `payments.py`, canonical `/orders/vnpay-return` + alias `/payment/vnpay-return`), HMAC-SHA512 Return & IPN (`RspCode` `"01"`/`"02"`/`"99"`), Payment↔QR `409` Guard & `/store/verify-qr` | **PA4 → PA5** | **Võ Ngọc Thịnh** (`SCRUM-42`) | `DONE` *(còn video demo cuối)* |
| **003** | [`003-auth-kyc-menu-pricing/`](./003-auth-kyc-menu-pricing/spec.md) | **F1, F2, F3** — JWT Dual-Token Auth (`CONSUMER`-only `extra="forbid"`, `403` inactive), Store KYC Onboarding & `REJECTED` in-place resubmit, Admin KYC (`/admin`, bắt buộc `reject_reason` & tự ẩn món `INACTIVE`), Base Menu (`BEVERAGE`), Surplus Dishes (`base_allergens` inheritance) & Time-Shift Discounting (`-50%`/`-70%` 45m cuối + Phương án A) | **PA2 → PA5** | **Phúc** (`EC4-02`) · **Tony** (`EC4-05`) · **Thịnh** (`EC4-10`, `EC4-11`, `EC4-13`) | `DONE` (PA5 verified) |
| **004** | [`004-vnpay-payment-qr-guard/`](./004-vnpay-payment-qr-guard/spec.md) | **F6 + F7 Payment Guard** — VNPay HMAC-SHA512 Create-URL (`410`/`503`), Idempotent IPN (`"01"`/`"02"`/`"99"`, `vnp_TmnCode`, `vnp_TransactionStatus`) + Redis Lock, Return URL, Khóa QR khi `VNPAY` chưa `PAID`, `COD` tự `PAID`, FE `/orders/vnpay-return` & `/store/verify-qr` | **PA4 → PA5** | **Phúc** (`EC4-01`, `EC4-03`, `EC4-04`, `EC4-16`) · **Tony** (`EC4-06`, `EC4-15`) · **Thịnh** (`EC4-12`, `EC4-13`, `EC4-14`) | `DONE` (PA5 verified) |
| **005** | [`005-reviews-gamification-vouchers/`](./005-reviews-gamification-vouchers/spec.md) | **F8** — Verified Reviews (`POST /orders/{id}/review`, `has_reviewed`), Ví Điểm Xanh (`+25 pts/suất = 10 pts/kg CO₂`, Eco-Rank `CO2_KG_TO_SCORE_FACTOR=20`, nhãn `ORDER_RESCUE`/`SYSTEM_BONUS`), Đổi Voucher nguyên tử (`POST /vouchers/{id}/redeem`), Seed dữ liệu, FE `/green-points` & `ReviewModal.tsx` gắn vào `/orders` | **PA4 → PA5** | **Huy** (`EC4-08`, `EC4-09`) · **Tony** (`EC4-07`, `EC4-13`, `EC4-14`, `EC4-15`) | `DONE` (PA5 verified) |
| **006** | [`006-ai-smart-recommendation-search/`](./006-ai-smart-recommendation-search/spec.md) | **AI-2 Backend & Eval** — `UserPreference` CRUD (`/users/me/preferences`, `CONSUMER`-only, `max_budget: null`), **Layer 1 SQL `WHERE NOT EXISTS`** (`recommendation_repo.py`, `0.0%` leakage), **Layer 2 Heuristic (`0.40/0.30/0.30`)**, **Layer 3 Gemini 2.5 Flash + Redis 300s Cache + `is_fallback`**, Semantic Search (`fail-closed OptionalUser` `401`), Eval `ml/eval/` | **PA5** *(Release `v1.0`)* | **Phúc** (`EC5-02`, `EC5-03`) · **Huy** (`EC5-03`) · **Tony** (`EC5-06`) | `DONE` (PA5 verified) |
| **007** | [`007-ai-frontend-suite-and-golive/`](./007-ai-frontend-suite-and-golive/spec.md) | **FE AI Suite, AI Safety QA & Go-Live** — `MediaRecorder` Voice Quick-Post + 2-Tier Draft Cards Editor (`/store/dishes`), Top 3 AI Carousel (`is_fallback`) + Semantic Search Bar (`/`), `/profile/preferences` 14 EU FIC, QA Allergen Invariant + Coverage, 4-Service Docker Compose & Release `v1.0.0` | **PA5** *(Release `v1.0`)* | **Thịnh** (`EC5-04`, `EC5-05`) · **Tony** (`EC5-06`) · **Cả nhóm / Huy PM** (`EC5-07`) | `DONE` (code & QA; báo cáo/video cuối) |
| **008** | [`008-ai1-evidence-verification-ablation/`](./008-ai1-evidence-verification-ablation/spec.md) | ***(Personal Research Track — Non-Blocking)*** **AI-1 Evidence-Grounded Verification & Controlled Ablation** — `evidence_span` + Deterministic Evidence Verifier, Prompt v2 + `thinking_budget=0`, Catalog Allergen Safety Backstop, 60-Case Benchmark + 5-Way Ablation (`A0`–`A4`), Cascaded ASR+LLM Harness | **PA5+** *(Personal)* | **Phùng Quốc Huy** *(đã merge `main` `4e0fd42`)* | `DONE` (`15 / 15`) |
| **009** | [`009-week8-golive-uat-coverage-release/`](./009-week8-golive-uat-coverage-release/spec.md) | **Week 8 Go-Live, Coverage Closure, Live UAT & Release `v1.0.0`** — Docker 4-service E2E, BE `>= 94%` (`0` module `< 80%`), FE Vitest + `@vitest/coverage-v8`, 2-phase Live PostgreSQL 18.3 / PostGIS 3.6 + Chrome UAT, Drift Alignment, Báo cáo `PA5.md`/`.pdf` & Tag `v1.0.0` | **PA5 W8** *(Release `v1.0`)* | **Cả nhóm** *(Huy PM · Phúc · Thịnh · Tony)* | `IN PROGRESS` (code/UAT/docs xong; chờ chốt báo cáo & tag) |

**Tổng cộng toàn dự án**: **10 bộ Spec-Kit** *(9 bộ nhóm + 1 bộ nghiên cứu nâng cao cá nhân `008`)*.

---

## 2. Phân bổ Spec-Kit Theo Thành viên (Tra cứu Nhanh)

| Thành viên | Vai trò | Các bộ Spec-Kit phụ trách chính |
| :--- | :--- | :--- |
| **Phùng Quốc Huy** (`24127402`) | PM · AI & Data Lead · BE | [`005`](./005-reviews-gamification-vouchers/tasks.md) *(BE Gamification/Seed — đã xong)* · [`006`](./006-ai-smart-recommendation-search/tasks.md) *(`EC5-03` Scoring/Justification/Search)* · [`007`](./007-ai-frontend-suite-and-golive/tasks.md) *(`EC5-07` PM/Go-Live & AI-1 UI)* |
| **Đặng Trọng Phúc** (`24127495`) | Backend & Architecture Lead | [`003`](./003-auth-kyc-menu-pricing/tasks.md) *(`EC4-02` `/stores/me` + fix `DishService._build_dish`)* · [`004`](./004-vnpay-payment-qr-guard/tasks.md) *(VNPay Core + 4 Sandbox fixes + `EC4-16`)* · [`006`](./006-ai-smart-recommendation-search/tasks.md) *(chủ trì W6 AI-2 Baseline, `EC5-02` SQL Hard Filter & Eval)* |
| **Đàng Thế Tony** (`24127561`) | QA Lead · Backend / FE Support | [`003`](./003-auth-kyc-menu-pricing/tasks.md) *(`EC4-05` Backend QA Gate)* · [`004`](./004-vnpay-payment-qr-guard/tasks.md) *(`EC4-06` QR Guard + `EC4-15` IPN/QR Benchmark)* · [`005`](./005-reviews-gamification-vouchers/tasks.md) *(`EC4-07` Reviews BE + `EC4-13`/`EC4-14` F8 FE & Vitest)* · [`006`](./006-ai-smart-recommendation-search/tasks.md) & [`007`](./007-ai-frontend-suite-and-golive/tasks.md) *(`EC5-06` Allergen Invariant & Coverage `>= 80%`)* |
| **Võ Ngọc Thịnh** (`24127246`) | Frontend & UI/UX Lead | [`001`](./001-rescue-discovery-order-qr/tasks.md) *(PA3 FE — xong)* · [`002`](./002-vnpay-checkout-order-lifecycle/tasks.md) *(`SCRUM-42` VNPay)* · [`003`](./003-auth-kyc-menu-pricing/tasks.md) *(`EC4-10`/`EC4-11` Portals & cleanup)* · [`004`](./004-vnpay-payment-qr-guard/tasks.md) *(`EC4-12` VNPay UI, `/store/verify-qr` bảng đơn, Vitest P1)* · [`007`](./007-ai-frontend-suite-and-golive/tasks.md) *(chủ trì `EC5-04`, `EC5-05` AI Frontend Suite)* |

---

## 3. Lưu ý Kiểm kê Codebase (Toàn bộ điểm PA4 đã được xử lý trong PA5)

Các điểm tồn đọng từng được khoanh vùng tại mốc đối chiếu `28/11/2026` **đều đã được khắc phục hoàn toàn và kiểm chứng trong PA5 (`13–14/12/2026`)**:

1. **Trong [`003-auth-kyc-menu-pricing`](./003-auth-kyc-menu-pricing/research.md) — ✅ Đã xử lý**:
   - `DishService._build_dish()` đã giữ `rescue_price` ở `-50%` và `rule_discount_price` ở `-70%` (`ae55980`), tự kế thừa `menu_items.base_allergens`.
   - `/store/onboard` gọi thẳng `POST /api/v1/stores/onboard` (hỗ trợ nộp lại tại chỗ khi `REJECTED`), `/register` chỉ tạo `CONSUMER` (`extra="forbid"`), enum frontend đã đồng bộ `BEVERAGE` & `INACTIVE`, và `StoreKycReview` bắt buộc `reject_reason` khi từ chối.
2. **Trong [`004-vnpay-payment-qr-guard`](./004-vnpay-payment-qr-guard/research.md) — ✅ Đã xử lý**:
   - Đã hoàn tất 4 bản vá VNPay Sandbox (`quote_plus`, `VNP_URL`, `Asia/Ho_Chi_Minh`, client IP + `CONSUMER`), chuẩn hóa IPN `RspCode="01"`/`"02"`/`"99"`, chặn hủy đơn `PAID` (`409`), và `SHA-256(HMAC)` + xoay vòng QR 60 phút.
3. **Trong [`006-ai-smart-recommendation-search`](./006-ai-smart-recommendation-search/research.md) — ✅ Đã xử lý**:
   - Layer 1 lọc dị ứng chạy 100% SQL `WHERE NOT EXISTS` tại `recommendation_repo.py` trên cả `dishes.allergens` và `menu_items.base_allergens` (`0.0%` leakage), `recommendations.router` đăng ký trước `stores.router`, `OptionalUser` hoạt động fail-closed (`401` khi token lỗi/hết hạn), `is_fallback` được trả đầy đủ, và trùng lặp `backend/ml/eval/` đã được dọn gọn về duy nhất root `ml/eval/`.

---

## 4. Cách Sử dụng Spec-Kit Cho Từng Thành viên

1. **Chuyển feature đang làm**: Cập nhật `.specify/feature.json` trỏ tới thư mục của bạn (ví dụ `"feature_directory": "specs/004-vnpay-payment-qr-guard"`).
2. **Làm đúng vòng lặp TDD**: Đọc `spec.md` → `contracts/api-contracts.md` → `data-model.md` → mở `tasks.md`, viết test trước (Red) rồi code (Green), tích `[X]` ngay khi task hoàn tất và chạy xanh toàn bộ **Final Verification Gate** trước khi tạo PR.
3. **Bảo vệ nhánh phát hành**: Nhánh `feat/ai-*` (`002`, `006`, `007`) phát triển tách biệt khỏi nhánh Release 0.3 PA4 (`v0.3.0-pa4`).
