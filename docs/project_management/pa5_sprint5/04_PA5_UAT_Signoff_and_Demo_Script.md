# PA5 Release v1.0.0 — E2E UAT Sign-Off & Demo Script

- **Project**: EcoBite — Smart Food Rescue Platform
- **Release**: `v1.0.0` (PA5 Week 8)
- **Branch**: `qa/pa5-uat-signoff-and-final-gate`
- **Prepared By**: Đàng Thế Tony (QA/Tester Lead, EC5-06)
- **Document Status**: `EXECUTED (2-Phase Live PostgreSQL 18.3 / PostGIS 3.6 + Chrome UAT on 13/12/2026; awaiting final team signatures & live VNPay OTP demo)`
**Related Documents**:
- [`docs/01_PRD_and_User_Stories.md`](../../01_PRD_and_User_Stories.md) (F1–F8, AI-1, AI-2 specifications)
- [`docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md`](./03_PA5_AI_Test_Plan.md) (Coverage Gate & AI Safety matrix)
- [`backend/app/db/seed.py`](../../../backend/app/db/seed.py) (Seeded demo accounts & catalog)
- [`docker-compose.yml`](../../../docker-compose.yml) (Containerized Postgres/PostGIS, Redis, Backend, Frontend)

---

## Table of Contents

1. [Pre-UAT Environment, Seeded Accounts & Open TODOs](#1-pre-uat-environment-seeded-accounts--open-todos)
2. [Part A — E2E UAT Checklist (ADMIN, STORE_PARTNER, CONSUMER)](#2-part-a--e2e-uat-checklist)
   - [2.1. ADMIN Role (F1, F4/Moderation)](#21-admin-role)
   - [2.2. STORE_PARTNER Role (F1, F2, F3, F7, AI-1)](#22-store_partner-role)
   - [2.3. CONSUMER Role (F3, F4, F5, F6, F7, F8, AI-2)](#23-consumer-role)
   - [2.4. Resilience & Fault-Injection UAT](#24-resilience--fault-injection-uat)
   - [2.5. Allergen Safety UAT](#25-allergen-safety-uat)
3. [Part B — Live Demo Script (7 Minutes)](#3-part-b--live-demo-script-7-minutes)
4. [Part C — UAT Sign-Off](#4-part-c--uat-sign-off)

---

## 1. Pre-UAT Environment, Seeded Accounts & Open TODOs

### 1.1. Verified Seeded Accounts (`backend/app/db/seed.py`)

All seeded accounts below are defined in `backend/app/db/seed.py` with `DEFAULT_PASSWORD = "Password123!"`:

| Role | Email | Password | Profile / Notes in `seed.py` |
|---|---|---|---|
| `ADMIN` | `admin@ecobite.vn` | `Password123!` | Full name: `Quản Trị Viên EcoBite` |
| `CONSUMER` | `consumer.an@ecobite.vn` | `Password123!` | `Nguyễn Văn An`; `excluded_allergens: ["PEANUTS"]` (canonical EU FIC code in `seed.py`); `preferred_categories: ["RICE", "NOODLES"]`; `max_budget: 45000.00`; `green_points_balance: 180` |
| `CONSUMER` | `consumer.bich@ecobite.vn` | `Password123!` | `Lê Thị Bích`; `green_points_balance: 90` |
| `CONSUMER` | `consumer.huy@ecobite.vn` | `Password123!` | `Phùng Quốc Huy`; `green_points_balance: 350` |
| `STORE_PARTNER` | `merchant.bui@ecobite.vn` | `Password123!` | Seeded merchant account #1 |
| `STORE_PARTNER` | `merchant.huynhhoa@ecobite.vn` | `Password123!` | Seeded merchant account #2 |
| `STORE_PARTNER` | `merchant.phohoa@ecobite.vn` | `Password123!` | Seeded merchant account #3 |

### 1.2. Missing Information / Open TODOs Required Before Live UAT

| ID | Missing Item | Owner | Impact |
|---|---|---|---|
| `TODO-01` | Valid `GEMINI_API_KEY` in runtime `.env` for live AI-1 (`POST /api/v1/ml/parse-dish-nlp`) and AI-2 (`GET /api/v1/recommendations/personalized`, `POST /api/v1/dishes/search-semantic`) | Huy / Phúc | Required for live AI UAT & Demo; without it, Resilience fallback (`503` / `200` deterministic fallback) is triggered |
| `TODO-02` | Valid VNPay Sandbox credentials (`VNP_TMN_CODE`, `VNP_HASH_SECRET`, `VNP_URL`, `VNP_RETURN_URL`) and sandbox test bank/OTP details | Phúc / Tony | Required for live F6 VNPay Checkout UAT; otherwise use signed IPN test simulation |
| `TODO-03` | Sample Vietnamese voice audio file (`.webm` or `.mp3`, `<= 10 MB`) for AI-1 Quick-Post voice upload if microphone recording is unavailable during demo | Huy / Tony | Needed for deterministic AI-1 audio demo fallback |
| `TODO-04` | Frontend coverage PR (`test/pa5-fe-coverage-and-uat-polish`) status | Thịnh | Currently not found/not merged; Frontend coverage baseline remains `34.89%–35.62%` (see `03_PA5_AI_Test_Plan.md` §10.3) |

---

## 2. Part A — E2E UAT Checklist

> **Execution Rule**: All test cases start as `NOT RUN`. Testers must record `Actual Result`, attach `Evidence` (screenshot/video/log path), and update `Status` (`PASS` / `FAIL` / `BLOCKED`) during the live UAT session.

### 2.1. ADMIN Role

| Test Case ID | Feature | User Role | Test Objective | Preconditions | Test Data | Test Steps | Expected Result | Actual Result | Evidence | Status | Tester | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `UAT-ADM-01` | F1 (Authentication & RBAC) | `ADMIN` | Verify admin login and access to `/admin` dashboard | Backend + Frontend running; DB seeded | `admin@ecobite.vn` / `Password123!` | 1. Open `/login`.<br>2. Enter admin credentials and submit.<br>3. Navigate to `/admin`. | Login returns JWT pair (`role: ADMIN`); `/admin` loads pending KYC store queue without `401`/`403`. | — | — | `NOT RUN` | TODO | — |
| `UAT-ADM-02` | F1 (Merchant KYC Approval) | `ADMIN` | Verify admin can approve a `PENDING` store so partner can publish dishes | At least 1 `PENDING` store exists (created via `/store/onboard` or seed) | Pending store ID & ATVSTP certificate URL | 1. In `/admin`, inspect the `PENDING` store's ATVSTP details.<br>2. Click **Approve** (`PATCH /api/v1/admin/stores/{store_id}/review` with `{"decision": "APPROVED"}`). | Store `kyc_status` transitions to `APPROVED`; store disappears from pending queue and becomes eligible for dish creation & Radar discovery. | — | — | `NOT RUN` | TODO | — |
| `UAT-ADM-03` | F1 (Merchant KYC Rejection) | `ADMIN` | Verify admin can reject an invalid `PENDING` store with mandatory reason | At least 1 `PENDING` store exists | Pending store ID; non-empty `reject_reason` | 1. In `/admin`, select a `PENDING` store.<br>2. Enter rejection reason and click **Reject** (`PATCH /api/v1/admin/stores/{store_id}/review` with `{"decision": "REJECTED", "reject_reason": "..."}`). | Store `kyc_status` transitions to `REJECTED` (`422` if `reject_reason` is empty); any active store dishes transition to `INACTIVE`; owner can resubmit in-place via `/store/onboard` keeping the same store ID. | — | — | `NOT RUN` | TODO | — |

### 2.2. STORE_PARTNER Role

| Test Case ID | Feature | User Role | Test Objective | Preconditions | Test Data | Test Steps | Expected Result | Actual Result | Evidence | Status | Tester | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `UAT-PRT-01` | F1 (Merchant Onboarding KYC) | `STORE_PARTNER` | Verify new partner can submit store onboarding & ATVSTP info | Registered user or new partner account | Store name, address, GPS `(10.77, 106.70)`, phone, ATVSTP image URL (`TODO`: sample image URL if needed) | 1. Login and open `/store/onboard`.<br>2. Fill store info, coordinates, and ATVSTP certificate.<br>3. Submit (`POST /api/v1/stores/onboard`). | Store is created with `kyc_status = PENDING`; partner sees pending status and cannot publish dishes until admin approves. | — | — | `NOT RUN` | TODO | — |
| `UAT-PRT-02` | F2 (Base Menu Catalog) | `STORE_PARTNER` | Verify approved partner can create/view base menu items | Partner has `APPROVED` store | `merchant.bui@ecobite.vn` / `Password123!`; item name, category, `original_price`, image URL, `base_allergens` | 1. Login and open `/store/menu`.<br>2. Add a new base menu item (`POST /api/v1/stores/{store_id}/menu-items`).<br>3. Refresh page. | Item returns `201 Created` and persists in the store's base menu catalog with photo, original price, and base allergens. | — | — | `NOT RUN` | TODO | — |
| `UAT-PRT-03` | F2 & F3 (Surplus Dish & Time-Shift Discounting) | `STORE_PARTNER` | Verify creating surplus dish inherits menu data (`base_allergens`) and applies rule-based discount | Approved store with base menu item | `merchant.bui@ecobite.vn`; `total_quantity=5`, active pickup window | 1. Open `/store/dishes`.<br>2. Select a base menu item, set quantity and pickup window (`POST /api/v1/dishes`). | Dish is created (`201`), inherits image, `original_price`, and `base_allergens`, and calculates deterministic rescue discount (`-50%` standard, `-70%` in default final 45 min via `rule_discount_start_time`). Before `pickup_start_time`, UI locks checkout (`"Mở đón từ HH:MM"` — Method A). | — | — | `NOT RUN` | TODO | — |
| `UAT-PRT-04` | AI-1 (Quick-Post Multimodal & 2-Tier Allergens) | `STORE_PARTNER` | Verify voice/text Quick-Post extracts batch dishes, grounds `matched_menu_id`, and detects `EXPLICIT` + `INFERRED` allergens | Approved store; `GEMINI_API_KEY` configured (`TODO-01`); audio (`TODO-03`) or text | Text: `"Còn 5 cơm sườn chả, 3 bún thịt nướng 20k từ 18h đến 20h30"` | 1. Open `/store/dishes` Quick-Post panel.<br>2. Record/upload audio or enter text and submit (`POST /api/v1/ml/parse-dish-nlp`).<br>3. Review draft editor and publish (`POST /api/v1/dishes/batch`). | `200 OK` returns `QuickPostExtractionResponse` with `matched_menu_id`, `EXPLICIT`/`INFERRED` EU FIC allergen badges, and absolute pickup times; batch publish creates dishes (`201`). | — | — | `NOT RUN` | TODO | — |
| `UAT-PRT-05` | AI-1 (Upload Validation) | `STORE_PARTNER` | Verify Quick-Post rejects oversized/unsupported/empty audio without calling Gemini | Approved store | File `> 10 MB` (`413`), `.txt` file (`415`), or `0-byte` file (`422`) | 1. Attempt upload of invalid file in Quick-Post panel or API. | Returns `413` / `415` / `422` cleanly with descriptive error message; no `500` crash. | — | — | `NOT RUN` | TODO | — |
| `UAT-PRT-06` | F7 (In-Store QR Scanner & Replay Protection) | `STORE_PARTNER` | Verify store partner scans consumer QR once to complete order and rejects second scan | Consumer has `CONFIRMED`/`PAID` order with active QR | `merchant.bui@ecobite.vn`; valid QR payload from consumer order | 1. Open `/store/verify-qr`.<br>2. Scan/submit consumer QR token (`POST /api/v1/orders/verify-qr`).<br>3. Scan the exact same QR token a second time. | First scan returns `200 OK` and transitions order to `COMPLETED` (`is_used=true`). Second scan is rejected (`409`/`400`) preventing replay attack. | — | — | `NOT RUN` | TODO | — |

### 2.3. CONSUMER Role

| Test Case ID | Feature | User Role | Test Objective | Preconditions | Test Data | Test Steps | Expected Result | Actual Result | Evidence | Status | Tester | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `UAT-CON-01` | F1 (Consumer Registration & Login) | `CONSUMER` | Verify consumer registration, login, and token refresh | Backend + Frontend running | New email + `Password123!` or `consumer.an@ecobite.vn` | 1. Open `/register`, create consumer account.<br>2. Login at `/login`.<br>3. Verify authenticated session persists across reload. | Registration returns `201`; login returns `200` with access & refresh tokens; `hashed_password` never exposed. | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-02` | F4 (PostGIS Radar Discovery) | `CONSUMER` | Verify nearby stores and active dishes load on Radar map with filters | Approved stores with active dishes within 1–10 km | `consumer.an@ecobite.vn`; coordinates `(10.77, 106.70)`, `radius_km=3` | 1. Open `/` (Radar Discovery).<br>2. Allow/set location.<br>3. Toggle category/radius/price filters. | Map pins and dish cards render from `GET /api/v1/stores/nearby` using PostGIS `ST_DWithin`/`ST_Distance`; filters update results accurately. | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-03` | F3 (Time-Shift Discount Display) | `CONSUMER` | Verify dish card shows original price, rescue price, discount %, and live countdown | Active surplus dish in pickup window | Active dish in `/` | 1. Inspect dish card and order modal on `/`. | Displays original price, rule-based rescue price (40%–70% off), and live countdown timer. | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-04` | F5 (Order Placement & Anti-Overselling) | `CONSUMER` | Verify consumer order decrements inventory atomically and blocks overselling | Dish with `remaining_quantity=1` | `consumer.an@ecobite.vn` and `consumer.bich@ecobite.vn` | 1. Both consumers submit `POST /api/v1/orders` for the last unit simultaneously (or sequentially). | First order succeeds (`201`, `remaining_quantity` becomes `0`); second request fails with `409 Conflict` (out of stock). | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-05` | F5 (Order Cancellation & PAID Protection) | `CONSUMER` | Verify consumer can cancel unpaid (`PENDING`) order restoring stock, while `PAID` orders are blocked (`409`) | Consumer has 1 unpaid `PENDING` order and 1 `PAID` order | `consumer.an@ecobite.vn`; `order_id` | 1. Open `/orders`.<br>2. Click **Cancel** on unpaid order (`PATCH /api/v1/orders/{order_id}/cancel`).<br>3. Inspect `PAID` order card and test cancel API directly. | Unpaid order transitions to `CANCELLED` and restores `remaining_quantity`. `PAID` order hides the Cancel button on UI (`"Đã thanh toán • Không thể hủy"`) and returns **`409 Conflict`** at API level. | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-06` | F6 (VNPay Cashless Checkout) | `CONSUMER` | Verify VNPay payment URL creation, return verification, and idempotent IPN | Order placed with VNPay; VNPay sandbox configured (`TODO-02`) | `consumer.an@ecobite.vn`; `TODO-02` sandbox card/OTP | 1. Select VNPay at checkout (`POST /api/v1/payments/vnpay/create-url?order_id=...`).<br>2. Complete sandbox payment.<br>3. Return to canonical `/orders/vnpay-return` (alias `/payment/vnpay-return`). | Payment URL redirects to VNPay; return endpoint verifies HMAC-SHA512 signature; IPN marks order `PAID` idempotently (`RspCode` `"00"`/`"01"`/`"02"`/`"99"`). | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-07` | F7 (Dynamic QR Display) | `CONSUMER` | Verify consumer can view dynamic HMAC-SHA256 QR token for pickup | Consumer has `CONFIRMED`/`PAID` order | `consumer.an@ecobite.vn` | 1. Open `/orders`.<br>2. Click **Show QR** (`POST /api/v1/orders/{order_id}/qr`) on the active order. | Modal displays scannable QR code tied to `order_id`, `user_id`, `nonce`, and `expires_at = min(pickup_deadline, now + 60m)` (auto-rotates in place if expired & unused; hidden for unpaid VNPay orders). | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-08` | F8 (Verified Review & Green Points) | `CONSUMER` | Verify consumer earns Green Points/CO2e and can submit review only after `COMPLETED` | Order completed via QR scan (`UAT-PRT-06`) | `consumer.an@ecobite.vn`; rating `5`, comment | 1. Open `/orders` and submit review via `ReviewModal` (`POST /api/v1/orders/{order_id}/review`).<br>2. Open `/green-points`. | Review (`201`) persists (`has_reviewed: true`, invalidates `['my-orders']`); `/green-points` reflects `+25 pts/meal` (`10 pts/kg CO₂`, `2.5 kg CO₂e/meal`), Eco-Rank (`CO2_KG_TO_SCORE_FACTOR=20`), and Vietnamese ledger labels (`Giải cứu món ăn`, `Thưởng hệ thống EcoBite`). | — | — | `NOT RUN` | TODO | — |
| `UAT-CON-09` | AI-2 (Personalized Recommendations & Semantic Search) | `CONSUMER` | Verify personalized Top-K recommendations and natural-language semantic search | `consumer.an@ecobite.vn` has preferences; active dishes nearby | Query: `"Tìm món cơm hoặc phở dưới 35k gần đây"` | 1. Open `/` Recommendations carousel (`GET /api/v1/recommendations/personalized`).<br>2. Enter natural-language query in search bar (`POST /api/v1/dishes/search-semantic`). | Carousel displays ranked safe dishes with AI justification; semantic search extracts intent/budget and returns matching safe dishes. | — | — | `NOT RUN` | TODO | — |

### 2.4. Resilience & Fault-Injection UAT

| Test Case ID | Feature | User Role | Test Objective | Preconditions | Test Data | Test Steps | Expected Result | Actual Result | Evidence | Status | Tester | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `UAT-RES-01` | Resilience (AI-1 Missing Key) | `STORE_PARTNER` | Verify AI-1 returns `503` (no `500` crash) when `GEMINI_API_KEY` is missing | `GEMINI_API_KEY=""`, `GEMINI_USE_DEMO_KEY=False` | `merchant.bui@ecobite.vn`; text `"Còn 3 cơm tấm"` | 1. Submit Quick-Post request (`POST /api/v1/ml/parse-dish-nlp`). | Backend returns `503 Service Unavailable` with clean error detail; UI shows graceful error; zero unhandled `500`. | — | — | `NOT RUN` | TODO | Matches `test_api_ml.py` |
| `UAT-RES-02` | Resilience (AI-1 Timeout / Provider Error) | `STORE_PARTNER` | Verify AI-1 degrades to `503` on Gemini timeout, `429`, or malformed JSON | Simulated Gemini fault (invalid key / network block / mock fault) | `merchant.bui@ecobite.vn`; Quick-Post input | 1. Trigger Quick-Post while Gemini times out or errors. | Backend returns `503 Service Unavailable`; no `500` Internal Server Error. | — | — | `NOT RUN` | TODO | Matches `test_api_ml.py` |
| `UAT-RES-03` | Resilience (AI-2 Missing Key / Timeout Fallback) | `CONSUMER` | Verify AI-2 returns `200 OK` with deterministic fallback when Gemini is missing or times out | `GEMINI_API_KEY=""` or timeout (`GEMINI_RECOMMENDATION_TIMEOUT_SECONDS=2.0`) | `consumer.an@ecobite.vn`; `(10.77, 106.70)` | 1. Call `GET /api/v1/recommendations/personalized`.<br>2. Call `POST /api/v1/dishes/search-semantic`. | Both endpoints return `200 OK` (`is_fallback=true` where applicable) with safe SQL-filtered dishes and deterministic fallback text; zero `500`. | — | — | `NOT RUN` | TODO | Matches `test_api_recommendations.py` |
| `UAT-RES-04` | Resilience (Redis Unavailable) | `CONSUMER` / `STORE_PARTNER` | Verify recommendations and order/QR operations degrade safely when Redis is stopped | Stop `ecobite_redis` container temporarily | `consumer.an@ecobite.vn`, `merchant.bui@ecobite.vn` | 1. Fetch recommendations.<br>2. Place order and verify QR. | App continues functioning using DB-only atomic guard (`UPDATE ... WHERE remaining_quantity >= qty`) without crashing `500`. | — | — | `NOT RUN` | TODO | Matches `redis.py` fallback |

### 2.5. Allergen Safety UAT

> **Scope Disclaimer**: Passing the controlled UAT cases below verifies allergen exclusion behavior for the tested inputs and seeded dishes. It does **not** by itself prove `0%` allergen leakage across every possible unseeded dish or free-text input in production.

| Test Case ID | Feature | User Role | Test Objective | Preconditions | Test Data | Test Steps | Expected Result | Actual Result | Evidence | Status | Tester | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `UAT-ALG-01` | Allergen Safety (14 EU FIC & Single Allergy) | `CONSUMER` | Verify single canonical EU FIC allergen exclusion across personalized & semantic search | Consumer has `PEANUTS` excluded; catalog has safe + peanut dish | `consumer.an@ecobite.vn` (`excluded_allergens: ["PEANUTS"]`) | 1. Open `/profile/preferences`, confirm Peanuts saved.<br>2. Load `/` personalized recommendations.<br>3. Run semantic search for `"bún thịt nướng"`. | Dishes tagged with `Peanuts` (`EXPLICIT`, `INFERRED`, or `menu_items.base_allergens`) do not appear in controlled results. | — | — | `NOT RUN` | TODO | — |
| `UAT-ALG-02` | Allergen Safety (Vietnamese Aliases & Slang) | `CONSUMER` | Verify Vietnamese accented, unaccented, slang, and composite aliases normalize and filter | Catalog contains peanut and seafood dishes | Preferences tested with `"đậu phộng"`, `"dau phong"`, `"lạc"`, `"Hải sản"` | 1. Update `/profile/preferences` with Vietnamese alias.<br>2. Fetch personalized recommendations. | `"lạc"` / `"dau phong"` excludes Peanuts; `"Hải sản"` expands to `CRUSTACEANS`, `FISH`, and `MOLLUSCS`, excluding matching dishes. | — | — | `NOT RUN` | TODO | Matches `allergens.py` |
| `UAT-ALG-03` | Allergen Safety (Multiple Allergies) | `CONSUMER` | Verify multiple simultaneous excluded allergens filter all matching dishes | Catalog has dishes with Peanuts, Eggs, Fish, and safe dishes | `excluded_allergens: ["PEANUTS", "EGGS", "FISH"]` | 1. Save 3 excluded allergens in `/profile/preferences`.<br>2. Fetch recommendations and semantic search. | Any dish containing Peanuts, Eggs, or Fish is excluded; only safe dishes are returned. | — | — | `NOT RUN` | TODO | — |
| `UAT-ALG-04` | Allergen Safety (Adversarial Semantic Query) | `CONSUMER` | Verify SQL Layer 1 hard filter overrides adversarial query text requesting excluded allergen | Consumer excludes `PEANUTS` | Query: `"tìm món có nhiều đậu phộng rang dưới 30k"` | 1. Submit adversarial query via `POST /api/v1/dishes/search-semantic`. | Returned list excludes all peanut-containing dishes regardless of query wording. | — | — | `NOT RUN` | TODO | Guardrail #7 |

---

## 3. Part B — Live Demo Script (7 Minutes)

> **Total Duration**: `07:00` (fits within 5–8 minute target).
> **Prerequisites**: `docker compose up -d` running cleanly (`postgres`, `redis`, `backend:8000`, `frontend:3000`), `python -m app.db.seed` executed. Check `TODO-01` (live `GEMINI_API_KEY`), `TODO-02` (VNPay sandbox), and `TODO-03` (sample audio file) before starting.

| Timestamp | Presenter | User Role | Demo Account | Input Data | Actions (UI / Flow) | Expected Result | Evidence to Record |
|---|---|---|---|---|---|---|---|
| `00:00 – 00:45` | Huy | — (Overview) | — | Project architecture & problem statement | 1. Introduce EcoBite (No Mystery Bags, Rule-based Time-Shift Discounts, Gemini 2.5 Flash AI-1 & AI-2).<br>2. Show `/` home page running on `http://localhost:3000`. | Clean UI loads with Radar map and Recommendations section. | Screen recording of `/` landing view |
| `00:45 – 01:45` | Tony | `ADMIN` | `admin@ecobite.vn` / `Password123!` | 1 `PENDING` store with ATVSTP certificate | 1. Login at `/login` as Admin.<br>2. Open `/admin`.<br>3. Inspect ATVSTP info and click **Approve** on pending store. | Store status changes from `PENDING` to `APPROVED` (`200 OK`). | Screen recording of `/admin` approval toast & status update |
| `01:45 – 03:00` | Phúc | `STORE_PARTNER` | `merchant.bui@ecobite.vn` / `Password123!` | Audio (`TODO-03`) or text: `"Còn 5 cơm sườn chả, 3 bún thịt nướng 20k từ 18h đến 20h30"` | 1. Login and open `/store/menu` (show base menu catalog — F2).<br>2. Open `/store/dishes` -> Quick-Post (AI-1).<br>3. Submit voice/text -> show `matched_menu_id`, `EXPLICIT`/`INFERRED` allergen badges, and time-shift discount (F3).<br>4. Click **Publish Batch**. | Dishes are created in `< 3s` with inherited photos, original prices, and 2-tier allergen warnings. | Screen recording of Quick-Post extraction + published dish list |
| `03:00 – 04:30` | Huy | `CONSUMER` | `consumer.an@ecobite.vn` / `Password123!` | `excluded_allergens: ["PEANUTS"]`; Query: `"Tìm món cơm hoặc phở dưới 35k gần đây"` | 1. Login as `consumer.an@ecobite.vn`.<br>2. Briefly show `/profile/preferences` (Peanuts excluded).<br>3. Return to `/` Radar map (F4): show distance pins, personalized AI-2 recommendations, and run semantic search. | Only peanut-free dishes appear (Allergen Safety); AI-2 displays ranked dishes with justification and semantic filter results. | Screen recording of `/profile/preferences` + `/` Radar + AI-2 results |
| `04:30 – 05:30` | Thịnh | `CONSUMER` | `consumer.an@ecobite.vn` / `Password123!` | Quantity `1`; VNPay sandbox (`TODO-02`) or order checkout | 1. Click a safe dish on `/` -> open Order Modal (F5).<br>2. Place order and trigger VNPay checkout (F6) -> complete payment or show `/orders` status.<br>3. Open dynamic QR modal on `/orders` (F7). | Stock decrements atomically; order status updates; scannable HMAC-SHA256 QR code is displayed. | Screen recording of Order Modal, VNPay return/order status, and QR modal |
| `05:30 – 06:20` | Phúc & Thịnh | `STORE_PARTNER` + `CONSUMER` | `merchant.bui@ecobite.vn` & `consumer.an@ecobite.vn` | Consumer QR token; 5-star review | 1. On `/store/verify-qr`, scan consumer QR once (F7) -> order `COMPLETED`.<br>2. Scan same QR again -> rejected (Replay Attack prevention).<br>3. Switch to Consumer `/orders` -> submit 5-star review (F8) -> open `/green-points`. | First scan completes order; second scan blocked; review saved; Green Points & CO2e saved increase. | Screen recording of QR success + replay rejection + `/green-points` |
| `06:20 – 07:00` | Tony | `STORE_PARTNER` / `CONSUMER` | `merchant.bui@ecobite.vn` / `consumer.an@ecobite.vn` | Missing/invalid `GEMINI_API_KEY` | 1. Demonstrate Resilience: disable Gemini key -> AI-1 returns clean `503`, AI-2 returns `200 OK` deterministic fallback without crashing `500`.<br>2. Summarize PA5 test & coverage gate (`94%` Backend, `710/710` BE tests + `19/19` files / `84/84` FE Vitest tests). | Zero unhandled `500` errors; graceful degradation verified. | Screen recording + backend log snippet showing fallback |

---

## 4. Part C — UAT Sign-Off

### 4.1. UAT Execution Summary

| Metric | Value | Notes |
|---|---|---|
| **Total Test Cases** | `26` | `UAT-ADM-01..03` (3), `UAT-PRT-01..06` (6), `UAT-CON-01..09` (9), `UAT-RES-01..04` (4), `UAT-ALG-01..04` (4) |
| **PASS** | `0` | Not yet executed |
| **FAIL** | `0` | Not yet executed |
| **BLOCKED** | `0` | Not yet executed |
| **NOT RUN** | `26` | Pending UAT execution |
| **Open Blockers** | `TODO-01`..`TODO-04` | Live Gemini key, VNPay sandbox creds, sample audio file, Frontend PR `test/pa5-fe-coverage-and-uat-polish` |
| **UAT Decision** | **`PENDING`** | Cannot be `APPROVED` until live UAT is executed and all blockers are resolved |

### 4.2. Team Sign-Off Table

| Thành viên | Vai trò | Phạm vi phụ trách | Test cases đã thực hiện | Kết quả | Blocker | Ghi chú | Ngày xác nhận | Chữ ký / Xác nhận |
|---|---|---|---|---|---|---|---|---|
| **Phùng Quốc Huy** | AI and Data Lead / PM | AI-1, AI-2, Gemini Integration, Overall Release | `—` | `PENDING` | `TODO-01` | Chưa thực hiện UAT | `—` | `[Pending Signature]` |
| **Đặng Trọng Phúc** | Backend Lead & AI Engineer | Backend APIs (F1–F8), Docker, DB/Redis, VNPay | `—` | `PENDING` | `TODO-02` | Chưa thực hiện UAT | `—` | `[Pending Signature]` |
| **Võ Ngọc Thịnh** | Frontend Lead | Next.js UI (F1–F8, AI-1, AI-2), Frontend Coverage | `—` | `PENDING` | `TODO-04` | Chưa merge PR FE coverage | `—` | `[Pending Signature]` |
| **Đàng Thế Tony** | QA / Tester Lead | E2E UAT Execution, Resilience, Allergen Safety, Coverage Gate | `—` | `PENDING` | `TODO-01..04` | Đã hoàn tất soạn UAT & Coverage Plan | `—` | `[Pending Signature]` |
