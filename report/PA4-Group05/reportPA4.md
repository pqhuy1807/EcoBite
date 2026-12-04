# Project Assignment 4 (PA4) — Group 05 Report

**Course:** CS300 — CSC13002 Introduction to Software Engineering  
**Institution:** Faculty of Information Technology, VNU-HCM University of Science (HCMUS)  
**Team:** Group 05  
**Project:** EcoBite — Food Rescue & Zero-Waste Platform  
**Reporting Period:** 15/11/2026 – 28/11/2026 (Sprint 4 — PA4)

| Student ID | Member | Primary Role |
| ---------- | ------ | ------------ |
| 24127402 | Phùng Quốc Huy | AI & Data Lead — Project Manager (Scrum Master) |
| 24127495 | Đặng Trọng Phúc | Backend & Architecture Lead |
| 24127246 | Võ Ngọc Thịnh | Frontend & UI/UX Lead — Scrum Coordinator |
| 24127561 | Đàng Thế Tony | QA / Testing Lead — Backend Engineer |

---

## Table of Contents

1. [A - Revised Use-Case Specification - 2nd submission](#a---revised-use-case-specification---2nd-submission)
2. [B - Software Architecture: System Context Diagram](#b---software-architecture-system-context-diagram)
3. [C - Software Architecture: Container Diagram and Component Diagram](#c---software-architecture-container-diagram-and-component-diagram)
4. [D - Deployment Diagram](#d---deployment-diagram)
5. [E - Implement 2 Functional Groups using Spec Kit](#e---implement-2-functional-groups-using-spec-kit)
6. [F - AI Usage Report and Weekly Report](#f---ai-usage-report-and-weekly-report)

---

## A - Revised Use-Case Specification - 2nd submission
> **Performed by:** Võ Ngọc Thịnh | **Reviewed by:** Đặng Trọng Phúc, Đàng Thế Tony | **Edited by:** Phùng Quốc Huy

### A.1 Summary of PA3 Feedback Resolution & ID Alignment

#### A.1.1 Why This Revision Was Required

In the PA3 submission (`report/PA3-Group05/reportPA3.md`), **Section C (Use-Case Model)** defined **14 cohesive system-level Use Cases (`UC-01` – `UC-14`)** covering all 63 functional requirements (`FR-01.1` – `FR-10.6`) of the Vision Document, whereas **Section D (Use-Case Specification)** specified only **5 screen-level workflows** (`D.1` – `D.5`) and introduced an **ID drift** relative to Section C:

1. **Split of `UC-01`**: Section D separated registration and login into `D.1 UC-01` (User Registration) and `D.2 UC-02` (User Authentication / Login), shifting subsequent IDs (`UC-02` Radar became `D.4 UC-04`, and `UC-08` Rescue Order became `D.5 UC-05`).
2. **Incomplete Coverage (4/14 System UCs)**: Only `UC-01`, `UC-02`, `UC-03`, and `UC-08` were specified in detail, leaving 10 system use cases (`UC-04`, `UC-05`, `UC-06`, `UC-07`, `UC-09`, `UC-10`, `UC-11`, `UC-12`, `UC-13`, `UC-14`) without formal specifications.
3. **Sprint 4 Feature Synchronization**: During Sprint 4 (PA4), the team completed end-to-end full-stack implementation for **VNPay Sandbox Checkout & IPN** (`/orders/vnpay-return` with compatibility alias `/payment/vnpay-return`), **Payment-to-QR Reconciliation** (locking QR display on unpaid `VNPAY` orders both in UI and API), **Order Lifecycle & Cancellation**, **Store Partner Order Table alongside QR Verification** (`/store/verify-qr`), **Verified Reviews**, **Green Points & Voucher Redemption**, **Store Menu & Surplus Portals**, **Admin KYC Moderation**, and **early AI-1 / AI-2 backend baselines**.

This 2nd submission (`v2.0`) eliminates the ID drift completely, aligns **1-to-1** with all **14 Use Cases (`UC-01` – `UC-14`)** from PA3 Section C, provides all six mandatory subsections (*Brief Description*, *Flow of Events [Basic + Alternative Flows]*, *Special Requirements*, *Preconditions*, *Postconditions*, *Extension Points*) for every use case, and documents exact source-code behavior verified on the PA4 release branch. Every itemized change from PA3 (`v1.1`) to PA4 (`v2.0`) is recorded in the companion **`Changes.md`** (Part A: `CHG-UC-01` – `CHG-UC-16`).

#### A.1.2 PA3 to PA4 Use-Case ID Reconciliation & Complete Index

| Revised ID (PA4 §A) | Canonical Use-Case Name (1-1 Match with PA3 §C) | PA3 §D Reference | Primary Actor(s) | Current Codebase Status (Sprint 4 / PA4) |
| :--- | :--- | :--- | :--- | :--- |
| **UC-01** | User Registration, Authentication & Session Management | Merged `D.1 UC-01` + `D.2 UC-02` | Guest; `{abstract}` Authenticated User | **Implemented** (`/register`, `/login`, `/api/v1/auth/*`, `AuthGuard`, `Navbar`, `api-client.ts`; Google OAuth 2.0 planned) |
| **UC-02** | Discover Nearby Stores & View Surplus Dish Details | Restored from `D.4 UC-04` | `{abstract}` Catalog Browser *(Guest or Consumer)* | **Implemented** (`/`, `RadarMap.tsx`, `useGeolocation.ts`, `GET /api/v1/stores/nearby`, `GET /api/v1/stores/{id}`, `GET /api/v1/stores/{id}/reviews`) |
| **UC-03** | Store KYC Onboarding | Kept `D.3 UC-03` | Store Partner | **Implemented** (`/store/onboard`, `POST /api/v1/stores/onboard`, `GET /api/v1/stores/me`) |
| **UC-04** | Manage Base Menu & Active Surplus Dishes | *(Missing in PA3 §D — Added)* | Store Partner | **Implemented** (`/store/menu`, `/store/dishes`, `/api/v1/stores/{id}/menu-items`, `/api/v1/menu-items/{id}`, `/api/v1/dishes/*`) |
| **UC-05** | AI Voice Quick-Post Surplus Batch | *(Missing in PA3 §D — Added)* | Store Partner *(extends UC-04)*; Google Gemini 2.5 Flash | **Backend Baseline** (`POST /api/v1/quick-post/extract`, `QuickPostService`, `QuickPostExtractionResponse`; Voice audio & Store UI planned PA5) |
| **UC-06** | Manage Dietary & Allergen Preferences | *(Missing in PA3 §D — Added)* | Consumer | **Backend Implemented** (`GET/PUT /api/v1/users/me/preferences`, `UserPreference`; Consumer UI planned PA5) |
| **UC-07** | AI Semantic Search & Personalized Recommendations | *(Missing in PA3 §D — Added)* | Consumer *(extends UC-02)*; Google Gemini 2.5 Flash | **Backend Baseline** (`GET /api/v1/recommendations/personalized`, `POST /api/v1/dishes/search-semantic`, `RecommendationService`; UI planned PA5) |
| **UC-08** | Place Rescue Order & Pay via VNPay | Restored from `D.5 UC-05` | Consumer; VNPay Gateway | **Implemented** (`OrderModal.tsx`, `POST /api/v1/orders`, `POST /api/v1/payments/vnpay/create-url`, `GET /api/v1/payments/vnpay/ipn`, `GET /api/v1/payments/vnpay/return`, `/orders/vnpay-return` & `/payment/vnpay-return`, `/orders`) |
| **UC-09** | View & Cancel Rescue Orders | *(Missing in PA3 §D — Added)* | `{abstract}` Order Participant *(Consumer or Store Partner)* | **Implemented** (`/orders`, `/store/verify-qr` Store Orders table, `GET /api/v1/orders/me`, `GET /api/v1/orders/store/{id}`, `GET /api/v1/orders/{id}`, `PATCH /api/v1/orders/{id}/cancel`) |
| **UC-10** | Verify Pickup QR & Complete Handover | *(Missing in PA3 §D — Added)* | Store Partner; Consumer *(notification)* | **Implemented** (`POST /api/v1/orders/{id}/qr`, `/orders` QR Guard, `/store/verify-qr`, `POST /api/v1/orders/verify-qr`, `QRService`) |
| **UC-11** | Submit Verified Review & Redeem Green Vouchers | *(Missing in PA3 §D — Added)* | Consumer *(extends UC-09)* | **Implemented** (`/orders` Review modal, `/green-points`, `POST /api/v1/orders/{id}/review`, `GET /api/v1/green-points/me`, `GET /api/v1/vouchers*`, `POST /api/v1/vouchers/{id}/redeem`) |
| **UC-12** | Review & Moderate Store KYC Applications | *(Missing in PA3 §D — Added)* | System Admin; Store Partner | **Implemented** (`/admin`, `GET /api/v1/admin/stores/pending`, `PATCH /api/v1/admin/stores/{id}/review`) |
| **UC-13** | Supervise Transactions, Disputes & Accounts | *(Missing in PA3 §D — Added)* | System Admin | **Partial Backend** (`ADMIN` visibility on `GET /api/v1/orders/{id}`, `PaymentTransaction` logs, `User.is_active`; Admin UI & dispute endpoints planned PA5) |
| **UC-14** | Monitor Platform Green Impact Dashboard | *(Missing in PA3 §D — Added)* | System Admin | **Data Layer Ready** (`Store.total_co2_saved_kg`, `Order.co2_saved_kg`, `GreenPointsLedger`, `GamificationRepository`; Admin ESG UI planned PA5) |

#### A.1.3 Synchronized System Use-Case Overview Diagram

```mermaid
flowchart LR
    Guest(["Guest / Unauthenticated User"])
    CatalogBrowser(["{abstract} Catalog Browser"])
    AuthUser(["{abstract} Authenticated User"])
    OrderParticipant(["{abstract} Order Participant"])
    Consumer(["Consumer"])
    StorePartner(["Store Partner"])
    Admin(["System Admin"])

    Guest -->|"generalizes"| CatalogBrowser
    Consumer -->|"generalizes"| CatalogBrowser
    Consumer -->|"generalizes"| OrderParticipant
    StorePartner -->|"generalizes"| OrderParticipant
    OrderParticipant -->|"generalizes"| AuthUser
    Admin -->|"generalizes"| AuthUser

    subgraph ECOBITE["EcoBite Platform System Boundary"]
        subgraph IDN["Identity & Governance"]
            UC01("UC-01 User Registration, Authentication & Session Management")
            UC03("UC-03 Store KYC Onboarding")
            UC12("UC-12 Review & Moderate Store KYC Applications")
            UC13("UC-13 Supervise Transactions, Disputes & Accounts")
            UC14("UC-14 Monitor Platform Green Impact Dashboard")
        end

        subgraph SUP["Supply & AI Quick-Post"]
            UC04("UC-04 Manage Base Menu & Active Surplus Dishes")
            UC05("UC-05 AI Voice Quick-Post Surplus Batch")
        end

        subgraph DSC["Discovery & Dietary Safety"]
            UC02("UC-02 Discover Nearby Stores & View Surplus Dish Details")
            UC06("UC-06 Manage Dietary & Allergen Preferences")
            UC07("UC-07 AI Semantic Search & Personalized Recommendations")
        end

        subgraph ORD["Order, VNPay, QR & Green Impact"]
            UC08("UC-08 Place Rescue Order & Pay via VNPay")
            UC09("UC-09 View & Cancel Rescue Orders")
            UC10("UC-10 Verify Pickup QR & Complete Handover")
            UC11("UC-11 Submit Verified Review & Redeem Green Vouchers")
        end
    end

    OAuth(["Google OAuth 2.0"])
    Gemini(["Google Gemini 2.5 Flash"])
    VNPay(["VNPay Gateway"])

    Guest --- UC01
    AuthUser --- UC01
    CatalogBrowser --- UC02
    Consumer --- UC06
    Consumer --- UC08
    OrderParticipant --- UC09
    StorePartner --- UC03
    StorePartner --- UC04
    StorePartner --- UC10
    Admin --- UC12
    Admin --- UC13
    Admin --- UC14

    UC01 --- OAuth
    UC05 --- Gemini
    UC07 --- Gemini
    UC08 --- VNPay
    UC09 --- VNPay

    UC05 -.->|"«extend»"| UC04
    UC07 -.->|"«extend»"| UC02
    UC11 -.->|"«extend»"| UC09

    classDef actor fill:#e8f0fe,stroke:#1a56db,stroke-width:2px,color:#0b3d91
    classDef abstractActor fill:#f3e8ff,stroke:#6b21a8,stroke-width:2px,stroke-dasharray: 4 4,color:#4c1d95
    classDef usecase fill:#fff7e6,stroke:#b45309,stroke-width:1px,color:#7c2d12
    class Guest,Consumer,StorePartner,Admin,OAuth,Gemini,VNPay actor
    class CatalogBrowser,AuthUser,OrderParticipant abstractActor
    class UC01,UC02,UC03,UC04,UC05,UC06,UC07,UC08,UC09,UC10,UC11,UC12,UC13,UC14 usecase
```

### A.2 Detailed Use-Case Specifications (`UC-01` – `UC-14`)

#### UC-01: User Registration, Authentication & Session Management

##### 1. Brief Description

This use case enables a **Guest / Unauthenticated User** to register a new EcoBite account or authenticate with existing credentials, and enables any **`{abstract}` Authenticated User** (`CONSUMER`, `STORE_PARTNER`, `ADMIN`) to maintain, refresh, and terminate a JWT-backed session across role-protected routes.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-01` — User Registration, Authentication & Session Management |
| **Primary Actor** | Guest / Unauthenticated User; `{abstract}` Authenticated User (`CONSUMER`, `STORE_PARTNER`, `ADMIN`) |
| **Secondary Actor** | Identity & Access Management Service (`backend/app/api/v1/endpoints/auth.py`, `users.py`); Google OAuth 2.0 *(planned)* |
| **Vision Traceability** | `FR-01.1`, `FR-01.2`, `FR-01.3`, `FR-01.4`, `FR-01.7` |

##### 2. Flow of Events

###### Basic Flow — Registration, Dual-Token Sign-In & Session Lifecycle

1. **Registration (`/register`)**: A Guest navigates to `/register` (`frontend/src/app/register/page.tsx`), chooses the account role (`customer` or `store-partner`), enters `Username` (`full_name`), `Email Address`, and `Password`, and clicks **Sign Up**.
2. The frontend dispatches `POST /api/v1/auth/register` (`backend/app/api/v1/endpoints/auth.py`).
3. The backend validates uniqueness (`409 Conflict` if `email` exists) and password bounds (`8–128` characters in `UserCreate`), hashes the password with `bcrypt` (`4.0.1`), persists the `User` row in PostgreSQL (`is_active=True`, `green_points_balance=0`), and returns HTTP `201 Created` (`UserResponse`).
4. **Authentication (`/login`)**: The user navigates to `/login` (`frontend/src/app/login/page.tsx`), enters `email` and `password`, and clicks **Sign in**.
5. The frontend sends `POST /api/v1/auth/login` (supporting both JSON `{ email, password }` and OAuth2 form data).
6. `auth_service.login_for_user` verifies the bcrypt hash and `User.is_active`, issues an **HS256** JWT `access_token` (`60` minutes default TTL) and a `refresh_token` (`type = "refresh"`, `7`-day TTL), and returns `200 OK` (`Token` schema with embedded `user`).
7. The client persists `access_token`, `refresh_token` (via `authService`), and `user` in `localStorage`, triggers `Navbar` role synchronization (`ecobite-auth-change`), and redirects according to role (`CONSUMER` → `/`, `STORE_PARTNER` → `/store/onboard`, `ADMIN` → `/admin`).
8. **Session Refresh & Protected Navigation**: On protected routes wrapped in `<AuthGuard allowedRoles="{...}">`, `frontend/src/lib/api-client.ts` injects `Authorization: Bearer <access_token>`. When a `401` occurs and a `refresh_token` exists, the Axios response interceptor transparently calls `POST /api/v1/auth/refresh` to rotate the token pair and retry the request.
9. **Sign Out**: Clicking **Đăng xuất** in `Navbar.tsx` invokes `authService.logout()`, clears browser storage, emits `ecobite-auth-change`, and routes back to `/login`.

###### Alternative Flows

- **AF-1: Store Partner Registration (Manager vs. Member UI Branch)**
  1. On `/register`, selecting `store-partner` toggles sub-role options (`Manager` or `Member`, where `Member` prompts for `Workspace ID` and `Workspace Password`).
  2. *Implementation alignment note*: On the current backend (`UserCreate` in `backend/app/schemas/user.py`), `model_config = ConfigDict(extra="forbid")` restricts public self-registration payloads to `email`, `full_name`, `phone`, `password` and defaults new public accounts to `UserRole.CONSUMER`, preventing privilege escalation (`ADMIN` cannot be self-assigned). Store Partner accounts used in demos/onboarding are provisioned or elevated safely without exposing open role self-assignment.
- **AF-2: Duplicate Email (`HTTP 409 Conflict`)**
  1. At Step 3, `user_service.get_user_by_email` detects an existing email and raises `409 Conflict` (`"Email already registered"`).
  2. The UI displays an error banner and prompts the user to sign in instead.
- **AF-3: Invalid Credentials or Inactive Account (`HTTP 401 Unauthorized`)**
  1. At Step 6, unknown email, mismatched password, or `is_active = False` returns `401 Unauthorized` with `WWW-Authenticate: Bearer` (`"Incorrect email or password"`) without disclosing whether the email exists.
  2. The login form highlights the password input in red and displays an alert banner.
- **AF-4: Unauthenticated or Unauthorized Route Access**
  1. When an unauthenticated visitor opens a protected page (`/orders`, `/green-points`, `/store/menu`, `/store/dishes`, `/store/verify-qr`, `/store/onboard`, `/admin`), `AuthGuard` redirects to `/login`.
  2. When an authenticated user lacks the required role (`allowedRoles`), `AuthGuard` redirects to `/` on the client, while backend endpoints return `403 Forbidden` via `require_roles(...)`.
- **AF-5: Expired or Tampered Refresh Token (`HTTP 401`)**
  1. At Step 8, if `POST /api/v1/auth/refresh` returns `401`, the Axios interceptor clears `access_token`, `refresh_token`, and `user` from `localStorage` and emits `ecobite-auth-change`.

##### 3. Special Requirements

- **Cryptographic & Secret Hygiene**: Passwords must be hashed via `passlib[bcrypt]` with `bcrypt==4.0.1` pinned; JWTs must be signed with `HS256` using `settings.SECRET_KEY` loaded from environment (`pydantic-settings`). Plaintext passwords or hashes never appear in `UserResponse` or logs.
- **Role-Based Access Control (RBAC)**: Backend routes enforce `require_roles(UserRole.CONSUMER | STORE_PARTNER | ADMIN)` and `require_store_owner` in `backend/app/api/deps.py`.
- **Input Validation**: Client validates non-empty fields and minimum length before submit; backend enforces `EmailStr`, `8 <= len(password) <= 128`, and strict Pydantic v2 validation (`422` on malformed JSON or missing fields).

##### 4. Preconditions

- The user has network access to the EcoBite Next.js frontend and FastAPI `/api/v1/auth/*` service.
- For sign-in or refresh, the user holds an active (`is_active=True`) account in PostgreSQL (`users` table).

##### 5. Postconditions

- **Success (Registration)**: A new `User` row with a `bcrypt` hash is persisted in `users`; `green_points_balance = 0`.
- **Success (Login / Refresh)**: Valid `access_token` and `refresh_token` are issued and stored on the client; `Navbar` renders role-specific navigation (`CONSUMER`, `STORE_PARTNER`, or `ADMIN`).
- **Failure**: No session token is stored (or stale tokens are cleared on failed refresh); unauthorized calls remain blocked with `401` / `403`.

##### 6. Extension Points

- **EP-1**: Successful authentication as `STORE_PARTNER` without an approved store extends to **UC-03 (Store KYC Onboarding)**.
- **EP-2**: Successful authentication as `CONSUMER` extends to **UC-02 (Discover Nearby Stores)**, **UC-06 (Manage Dietary & Allergen Preferences)**, or **UC-08 (Place Rescue Order & Pay via VNPay)**.
- **EP-3**: Federated Google OAuth 2.0 login (`FR-01.4`) is reserved as an optional extension point for Sprint 5.

#### UC-02: Discover Nearby Stores & View Surplus Dish Details

##### 1. Brief Description

This use case allows a **`{abstract}` Catalog Browser** (either an unauthenticated **Guest** or a signed-in **Consumer**) to search for nearby approved partner stores on a split-screen interactive Leaflet radar map and dish feed, filter by search radius (`1–10 km`), food category, and keywords, inspect live time-shifted discounts and pickup countdowns, and view store details and verified reviews.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-02` — Discover Nearby Stores & View Surplus Dish Details |
| **Primary Actor** | `{abstract}` Catalog Browser *(Guest / Unauthenticated User or Consumer)* |
| **Secondary Actor** | Browser Geolocation API; OpenStreetMap Tile Server; PostGIS Spatial Engine (`DiscoveryService`, `store_repo.list_nearby_stores`) |
| **Vision Traceability** | `FR-02.2`, `FR-02.5`, `FR-03.4`, `FR-03.5`, `FR-04.1`, `FR-04.2`, `FR-04.3`, `FR-04.4`, `FR-04.5`, `FR-04.6`, `FR-10.1`, `FR-10.6` |

##### 2. Flow of Events

###### Basic Flow

1. The Catalog Browser opens the home radar screen (`/`, `frontend/src/app/page.tsx`).
2. `useGeolocation()` requests the browser's GPS position (`enableHighAccuracy: true`, `8 s` timeout, `60 s` cache).
3. The frontend invokes `discoveryService.getNearbyStores({ lat, lng, radius_km })` (`GET /api/v1/stores/nearby`, default `radius_km=5` on the home UI; backend default `3.0`, clamped `[1.0, 10.0]`).
4. `DiscoveryService` delegates to `store_repo.list_nearby_stores`, which executes PostGIS `ST_DWithin` and `ST_Distance` over the GIST-indexed `stores.location` column (`Geometry(POINT, 4326)`) on PostgreSQL (or spherical Haversine fallback on SQLite), filters for `DishStatus.ACTIVE` dishes with `remaining_quantity > 0`, applies `DishService.calculate_time_shifted_discount` using authoritative `Asia/Ho_Chi_Minh` server time, and sorts stores by ascending `distance_meters`.
5. The UI renders the split-screen discovery workspace:
   - **Toolbar**: GPS coordinate chip with manual refresh (`↻`), radius selector buttons (`1 km`, `3 km`, `5 km`, `10 km`), search keyword input, and category filter pills (`ALL`, `RICE`, `NOODLES`, `BAKERY`, `VEGETARIAN`).
   - **Left Dish Feed**: `DishCard` items showing discount badge (`-50%` or `-70%`), remaining portions (`Còn X suất`), store name/address, distance, live `CountdownTimer`, crossed-out `original_price`, active `discountedPrice`, and **"Cứu món ngay"** button.
   - **Right Interactive Map**: `DynamicRadarMap` / `RadarMap` renders OpenStreetMap tiles, user marker, search radius circle, and store/dish price markers.
6. The user adjusts radius (`1–10 km`), selects a category chip, types a keyword, or clicks a store marker on the map; the list and selected store highlight synchronize immediately.
7. When viewing store details (`GET /api/v1/stores/{store_id}`) or verified customer feedback (`GET /api/v1/stores/{store_id}/reviews`), the backend returns store metadata (`rating_avg`, `total_co2_saved_kg`, address) and verified reviews newest first.

###### Alternative Flows

- **AF-1: Browser Geolocation Denied or Unavailable**
  1. At Step 2, the user denies GPS permission or hardware geolocation fails.
  2. `useGeolocation` automatically falls back to District 1, Ho Chi Minh City coordinates (`10.7769, 106.7009`) and sets `isFallback = true` so discovery completes without blocking.
- **AF-2: No Dishes Found Within Selected Radius or Category**
  1. At Step 5 or Step 6, `filteredDishes.length === 0`.
  2. The UI displays an empty-state panel (*"Không tìm thấy món ăn nào trong bán kính X km"*) with a one-click **"Mở rộng bán kính lên 10 km"** button that resets `radiusKm` to `10`, clears `category` to `ALL`, and clears `searchQuery`.
- **AF-3: Invalid Radius or Category Query (`HTTP 422`)**
  1. If a client calls `GET /api/v1/stores/nearby` with `radius_km < 1.0`, `radius_km > 10.0`, invalid `lat`/`lng`, or an unsupported `category` outside `ItemCategory`, FastAPI / `DiscoveryService` rejects the request with `422 Unprocessable Entity`.
- **AF-4: Backend Discovery API Unreachable**
  1. If `GET /api/v1/stores/nearby` fails due to server outage, `page.tsx` displays an amber warning banner (*"Không kết nối được API máy chủ cục bộ — đang hiển thị dữ liệu mẫu minh họa"*) and loads `FALLBACK_DEMO_DISHES` so the UI remains inspectable.

##### 3. Special Requirements

- **Spatial Query Mandate (Guardrail #2)**: Distance filtering and sorting on PostgreSQL must use PostGIS `ST_DWithin` / `ST_Distance` on `Geometry(POINT, 4326)`, never manual Python geometry loops.
- **Deterministic Pricing (Guardrail #5)**: Active prices are always computed server-side by `DishService.calculate_time_shifted_discount` (`-50%` standard, `-70%` in final 45-minute rush window or explicit `rule_discount_start_time`, or validated `override_discounted_price`) using `Asia/Ho_Chi_Minh` server time.
- **Dish-Level Transparency**: Every card exposes real dish name, image, original price, rescue price, remaining stock, and pickup window without mystery-bag ambiguity.

##### 4. Preconditions

- The user has opened `/` (authentication is **not** required to browse).
- For live spatial results, PostgreSQL/PostGIS (or SQLite fallback) contains stores and `ACTIVE` dishes with `remaining_quantity > 0`.

##### 5. Postconditions

- Nearby stores and active surplus dishes matching the selected coordinates, radius, and category are rendered in ascending distance order.
- Selecting a dish prepares it for order confirmation (`OrderModal`) without mutating database stock.

##### 6. Extension Points

- **EP-1**: Clicking **"Cứu món ngay"** on any `DishCard` extends to **UC-08 (Place Rescue Order & Pay via VNPay)** (authenticated `CONSUMER` required).
- **EP-2**: Signed-in Consumers may invoke **UC-07 (AI Semantic Search & Personalized Recommendations)** (`<<extend>>`) to rank dishes with personal taste scoring and natural-language queries.

#### UC-03: Store KYC Onboarding

##### 1. Brief Description

This use case allows a **Store Partner** (`STORE_PARTNER`) to register their physical F&B establishment, capture geographic coordinates for PostGIS indexing, and submit their Food Hygiene & Safety Certificate (ATVSTP) so an administrator can verify compliance before the store is permitted to list menu items or surplus dishes.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-03` — Store KYC Onboarding |
| **Primary Actor** | Store Partner (`STORE_PARTNER`, or `ADMIN` on `/stores/onboard`) |
| **Secondary Actor** | Browser Geolocation API; Store Management Backend (`stores.py`, `StoreService`) |
| **Vision Traceability** | `FR-01.5`, `FR-01.7` |

##### 2. Flow of Events

###### Basic Flow

1. An authenticated `STORE_PARTNER` navigates to `/store/onboard` (`frontend/src/app/store/onboard/page.tsx`), gated by `AuthGuard`.
2. The screen displays a 3-step onboarding progress stepper (`1. Tạo tài khoản ✓` → `2. Xác minh KYC` → `3. Bắt đầu cứu trợ`).
3. The Store Partner fills in **Store Name**, **Contact Phone**, **Business Address**, clicks **"Lấy tọa độ GPS hiện tại"** (or manually enters `Latitude` and `Longitude`), enters the **ATVSTP License Number**, and attaches the certificate file (PDF/image `<= 5 MB`).
4. On submission, the application dispatches the store onboarding payload to the backend (`POST /api/v1/stores/onboard`, guarded by `require_roles(UserRole.STORE_PARTNER, UserRole.ADMIN)`).
5. `StoreService.onboard_store` validates non-empty `name` and `address`, enforces `-90 <= latitude <= 90` and `-180 <= longitude <= 180`, formats `POINT(longitude latitude)` for `SRID 4326`, persists the `Store` row with `kyc_status = PENDING`, and returns `201 Created` (`id`, `name`, `kyc_status: "PENDING"`, confirmation message).
6. The UI transitions to the **Pending Review** view (*"Hồ sơ KYC đang chờ xét duyệt — Trạng thái: Đang chờ duyệt (PENDING)"*).
7. Subsequent visits by the Store Partner to `/store/menu`, `/store/dishes`, or `/store/verify-qr` call `GET /api/v1/stores/me` (`StoreService.get_store_by_owner_id`) to inspect live `kyc_status` and store ownership.

###### Alternative Flows

- **AF-1: Certificate File Exceeds 5 MB**
  1. At Step 3, selecting a file larger than `5 * 1024 * 1024` bytes triggers client-side rejection with `"Kích thước tệp vượt quá 5MB. Vui lòng chọn tệp nhỏ hơn."`
- **AF-2: Missing Required Fields**
  1. Submitting with empty `storeName`, `phone`, `address`, `licenseNumber`, or missing file blocks submission and displays `"Vui lòng điền đầy đủ thông tin và tải lên giấy chứng nhận ATVSTP."`
- **AF-3: Invalid Coordinates or Empty Name/Address (`HTTP 400 Bad Request`)**
  1. Calling `POST /api/v1/stores/onboard` with blank name/address or out-of-range coordinates causes `StoreService.onboard_store` to raise `400 Bad Request`.
- **AF-4: Browser GPS Permission Denied**
  1. `useGeolocation` falls back to default Ho Chi Minh City coordinates while allowing manual coordinate entry.
- **AF-5: UI Multipart Alignment Note**
  1. `storeService.onboardStore` targets `POST /api/v1/stores/onboard` (JSON `StoreOnboardRequest`), while `storeService.submitKyc` in `frontend/src/services/store.service.ts` posts `FormData` to `/stores/kyc` with an offline demo fallback in `onboard/page.tsx` (`catch { setIsSubmittedPending(true); }`). Production/API integration uses `POST /api/v1/stores/onboard` with `kyc_license_url`.

##### 3. Special Requirements

- **KYC Before Selling Invariant**: Stores created via onboarding default strictly to `KycStatus.PENDING`; `MenuService` and `DishService` block menu creation and dish publishing with `403 Forbidden` until an Admin sets `APPROVED` (`UC-12`).
- **Spatial Format**: Coordinates are stored in `POINT(longitude latitude)` WGS84 format (`SRID 4326`).

##### 4. Preconditions

- The user is authenticated with role `STORE_PARTNER` (or `ADMIN`).
- The user possesses store address, valid coordinates, and ATVSTP license details.

##### 5. Postconditions

- A `Store` record exists in PostgreSQL linked to `owner_id` with `kyc_status = PENDING` and spatial `location`.
- `GET /api/v1/stores/me` returns the store profile and live KYC state (`PENDING`, `APPROVED`, or `REJECTED`).

##### 6. Extension Points

- **EP-1**: Pending applications enter the Admin moderation queue handled by **UC-12 (Review & Moderate Store KYC Applications)**.
- **EP-2**: Once `kyc_status == APPROVED`, the Store Partner unlocks **UC-04 (Manage Base Menu & Active Surplus Dishes)**.

#### UC-04: Manage Base Menu & Active Surplus Dishes

##### 1. Brief Description

This use case enables an approved **Store Partner** (`STORE_PARTNER`) to maintain their canonical **Base Menu Catalog** (`menu_items`) and publish end-of-shift **Surplus Dishes** (`dishes`) either individually or in an atomic batch, inheriting verified photos, ingredients, and original prices (*Menu Grounding*) while applying deterministic time-shift discounts and real-time stock adjustments.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-04` — Manage Base Menu & Active Surplus Dishes |
| **Primary Actor** | Store Partner (`STORE_PARTNER`) |
| **Secondary Actor** | Menu & Dish Backend Services (`menu.py`, `dishes.py`, `MenuService`, `DishService`) |
| **Vision Traceability** | `FR-02.1`, `FR-02.2`, `FR-02.3`, `FR-02.4`, `FR-02.5`, `FR-02.6`, `FR-02.7`, `FR-02.8`, `FR-03.1`, `FR-03.2`, `FR-03.3`, `FR-03.5`, `FR-05.1`, `FR-05.6` |

##### 2. Flow of Events

###### Basic Flow — Base Menu CRUD & Surplus Dish Publishing

1. **Base Menu Management (`/store/menu`)**: The Store Partner opens `/store/menu` (`frontend/src/app/store/menu/page.tsx`). The page calls `GET /api/v1/stores/me` to verify store ownership and checks `kyc_status === 'APPROVED'`, then loads existing items via `GET /api/v1/stores/{store_id}/menu-items`.
2. To add a dish, the partner fills in `name`, `category` (`RICE`, `NOODLES`, `BAKERY`, `VEGETARIAN`, `DRINKS`, `OTHER`), `original_price` (`> 0`), `dietary_type`, `image_url`, `standard_ingredients`, `base_allergens`, and `description`, then submits `POST /api/v1/stores/{store_id}/menu-items` (`201 Created`).
3. The partner may also edit an item (`PUT /api/v1/menu-items/{item_id}`) or soft-delete it (`DELETE /api/v1/menu-items/{item_id}`, setting `is_active = False` while preserving historical order links).
4. **Publish Surplus Batch (`/store/dishes`)**: The partner navigates to `/store/dishes` (`frontend/src/app/store/dishes/page.tsx`), which loads `menuItems` (`GET /stores/{store_id}/menu-items`) and active surplus listings (`GET /api/v1/stores/{store_id}/dishes/active`).
5. The partner selects a canonical `menu_item_id`, enters `total_quantity` (`1–200` on UI), `pickup_start_time`, `pickup_end_time`, optional `rule_discount_start_time` (`-70%`), optional `override_discounted_price`, and `dietary_notes`, previewing the automatic `-50%` rescue price.
6. Submitting dispatches `POST /api/v1/dishes` (or `POST /api/v1/dishes/batch` for multi-item publishing via API).
7. `DishService` verifies `store.kyc_status == APPROVED`, validates `pickup_end_time > pickup_start_time`, inherits canonical `name`, `category`, `image_url`, `original_price`, `ingredients`, and `dietary_type` from `MenuItem` (*Menu Grounding*), computes `rescue_price` (`50%`) and `rule_discount_price` (`30%`, defaulting rush start to `max(pickup_start_time, pickup_end_time - 45 min)`), persists `Dish` (`status = ACTIVE`), and returns `201 Created`.
8. **Live Inventory Adjustment**: On `/store/dishes`, the partner clicks `-` or `+` next to an active dish, invoking `PATCH /api/v1/dishes/{dish_id}/quantity` (`{ quantity }`). The backend executes a conditional update (`WHERE total_quantity >= :quantity`) and flips status to `SOLD_OUT` when `remaining_quantity == 0` (or back to `ACTIVE` when `> 0`).

###### Alternative Flows

- **AF-1: Store Not Onboarded or KYC Not Approved (`403 Forbidden` / Gate Banner)**
  1. If `GET /api/v1/stores/me` returns `404`, `/store/menu` and `/store/dishes` prompt the user to visit `/store/onboard`.
  2. If `kyc_status` is `PENDING` or `REJECTED`, the UI locks publishing forms and displays the KYC status card (with `kyc_reject_reason` and link to update KYC); direct API calls return `403 Forbidden`.
- **AF-2: Cross-Store Ownership Violation (`HTTP 403 Forbidden`)**
  1. `StoreOwner` dependency (`require_store_owner`) rejects attempts to read/modify another partner's store, menu item, or dish with `403`.
- **AF-3: Invalid Time Window, Override Price, or Excess Stock (`HTTP 422` / `HTTP 409`)**
  1. Setting `pickup_end_time <= pickup_start_time`, `override_discounted_price <= 0` or `> original_price`, or setting `quantity > total_quantity` returns `422 Unprocessable Entity`.
  2. Concurrent quantity update conflict returns `409 Conflict`.
- **AF-4: Mixed-Store Batch Creation (`HTTP 422`)**
  1. Calling `POST /api/v1/dishes/batch` with `menu_item_id`s from different stores fails atomically with `422` (`"All menu items in a batch must belong to the same store"`).

##### 3. Special Requirements

- **Menu Grounding & Deterministic Pricing (Guardrails #5 & #6)**: Surplus dishes must inherit `original_price` and `image_url` from an active `MenuItem` to prevent fake price inflation; discounts follow deterministic server time rules.
- **Database Integrity**: `remaining_quantity` is guarded by `ck_dishes_remaining_qty_non_negative` and atomic conditional SQL updates.

##### 4. Preconditions

- The user is authenticated as `STORE_PARTNER` (or `ADMIN` in UI), owns a `Store`, and the store's `kyc_status == APPROVED`.
- At least one active `MenuItem` exists before publishing a surplus `Dish`.

##### 5. Postconditions

- Base menu changes are persisted in `menu_items` (with soft delete preserving historical FK integrity).
- Published `dishes` are immediately discoverable on the PostGIS Radar (`UC-02`) and purchasable (`UC-08`).

##### 6. Extension Points

- **EP-1**: Extended by **UC-05 (AI Voice Quick-Post Surplus Batch)** (`<<extend>>`) to convert natural-language/voice kitchen notes into grounded surplus batch drafts.

#### UC-05: AI Voice Quick-Post Surplus Batch *(extends UC-04)*

##### 1. Brief Description

This extending use case uses **Google Gemini 2.5 Flash** Structured Output (`QuickPostExtractionResponse`) to parse natural Vietnamese text/voice descriptions of leftover dishes into structured batch items with **2-tier EU FIC allergen classification** (`EXPLICIT` vs. `INFERRED`), menu grounding hooks, and hard allergen filtering, while degrading gracefully to manual entry if Gemini is unavailable.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-05` — AI Voice Quick-Post Surplus Batch *(extends UC-04)* |
| **Primary Actor** | Store Partner *(target portal actor)*; Authenticated Consumer *(current `quick_post.py` API guard)* |
| **Secondary Actor** | Google Gemini 2.5 Flash (`QuickPostService`, `AllergenHardFilterService`, `nlp.py`) |
| **Vision Traceability** | `FR-09.1`, `FR-09.2`, `FR-09.3`, `FR-09.4`, `FR-09.5`, `FR-09.6`, `FR-09.7` |

##### 2. Flow of Events

###### Basic Flow

1. While managing surplus dishes (`UC-04`), the user submits free-text/voice-transcribed surplus notes (`text_input`) to `POST /api/v1/quick-post/extract` (`backend/app/api/v1/endpoints/quick_post.py`).
2. `QuickPostService.extract_quick_post` sends a structured prompt to `gemini-2.5-flash` enforcing Pydantic schema `QuickPostExtractionResponse` (`pickup_start`, `pickup_end` formatted `HH:MM:SS`, and non-empty `items: list[SurplusDishItem]`).
3. Gemini extracts `dish_name`, `quantity`, `original_price`/`override_discounted_price`, `side_components`, `dietary_notes`, `missing_fields_warning`, and `allergens: list[NLPAllergenWarning]` categorized against the **14 EU FIC groups (`EUAllergen`)** with provenance `DetectionSource.EXPLICIT` or `DetectionSource.INFERRED`.
4. `AllergenHardFilterService.filter_dishes_by_allergens` deterministically strips items matching `user_preference.excluded_allergens` (case- and Vietnamese-accent-insensitive normalization) and returns the structured payload with `allergen_filter_applied` and `filtered_out_count`.
5. Once reviewed/confirmed, the structured items are submitted via `POST /api/v1/dishes/batch` (`UC-04`) to ground prices/images against `menu_items` and publish live surplus stock.

###### Alternative Flows

- **AF-1: Gemini Client Unconfigured, Timed Out, or Malformed JSON**
  1. In `QuickPostService._call_gemini`, if `self.gemini_client is None`, network/quota fails, or Pydantic `ValidationError` triggers, the service logs a warning and returns `_fallback_response` (`pickup_start: "00:00:00"`, `pickup_end: "23:59:00"`, `items: []`) without crashing.
  2. The user proceeds using the manual surplus publishing form on `/store/dishes` (`UC-04`).
- **AF-2: Incomplete Information Extracted**
  1. Missing quantities or ambiguous fields are flagged in `missing_fields_warning` for manual confirmation before calling `/dishes/batch`.
- **AF-3: Current Baseline Role Constraint (`HTTP 403 Forbidden`)**
  1. *Implementation note*: In the current PA5 head-start baseline (`backend/app/api/v1/endpoints/quick_post.py`), `POST /api/v1/quick-post/extract` checks `current_user.role != UserRole.CONSUMER` and returns `403 Forbidden` for non-consumers; Store Partner voice-audio upload (`multipart/form-data`) and frontend draft-card review UI are scheduled for Sprint 5 (PA5).

##### 3. Special Requirements

- **Structured Output & Allergen Provenance (Guardrail #6)**: Gemini calls must enforce `QuickPostExtractionResponse` (`EUAllergen`, `DetectionSource.EXPLICIT | INFERRED`, `AllergenRiskLevel.HIGH | MEDIUM | LOW`). Inferred warnings must never be represented as medical guarantees.
- **Deterministic Time & Price Authority**: Pickup times normalize to `HH:MM:SS` against server time; final prices remain rule-based in `DishService`.

##### 4. Preconditions

- The caller holds a valid JWT session and submits non-empty `text_input`.
- Gemini service or deterministic fallback handler is reachable.

##### 5. Postconditions

- Schema-validated extraction JSON (`pickup_start`, `pickup_end`, `items`, `allergen_filter_applied`, `filtered_out_count`) is returned without server crashes.
- No excluded allergen leaks past `AllergenHardFilterService`.

##### 6. Extension Points

- **EP-1**: Feeds confirmed `matched_menu_id` batches into **UC-04 (`POST /api/v1/dishes/batch`)**.

#### UC-06: Manage Dietary & Allergen Preferences

##### 1. Brief Description

This use case allows a **Consumer** (`CONSUMER`) to view and update their personal dietary preference (`NONE`, `VEGAN`, `VEGETARIAN`), preferred cuisine categories, maximum meal budget, and **14-group EU FIC medical allergen exclusions** (`excluded_allergens`) persisted in `user_preferences` for deterministic safety filtering.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-06` — Manage Dietary & Allergen Preferences |
| **Primary Actor** | Consumer (`CONSUMER`) |
| **Secondary Actor** | User Preference Repository (`backend/app/api/v1/endpoints/users.py`, `preference_repo.py`, `UserPreference`) |
| **Vision Traceability** | `FR-01.8`, `FR-10.1` |

##### 2. Flow of Events

###### Basic Flow

1. An authenticated user requests their current preference profile via `GET /api/v1/users/me/preferences` (authenticated via `CurrentUser` JWT dependency).
2. If no `UserPreference` row exists yet, the endpoint returns safe defaults (`preferred_categories: []`, `dietary_preference: "NONE"`, `excluded_allergens: []`, `max_budget: null`).
3. To configure or update preferences, the user submits `PUT /api/v1/users/me/preferences` with optional query parameters: `preferred_categories`, `dietary_preference`, `excluded_allergens`, and `max_budget` (`>= 0`).
4. `users.py` validates `dietary_preference` against `DietaryPreference` (`NONE`, `VEGAN`, `VEGETARIAN`), delegates to `preference_repo.create_or_update`, normalizes `excluded_allergens` to canonical `EUAllergen` keys, persists the `UserPreference` row, and returns `200 OK` with the updated profile.

###### Alternative Flows

- **AF-1: Invalid Dietary Preference (`HTTP 422`)**
  1. Supplying a `dietary_preference` outside `{NONE, VEGAN, VEGETARIAN}` raises `422 Unprocessable Entity` (`"Invalid dietary_preference: ..."`).
- **AF-2: Negative Budget (`HTTP 422`)**
  1. Supplying `max_budget < 0` is rejected by FastAPI `Query(ge=0)` validation (`422`).
- **AF-3: Unauthenticated Call (`HTTP 401`)**
  1. Requests without a valid Bearer token fail with `401 Unauthorized`.
- **AF-4: Frontend Profile Screen Status**
  1. *Implementation note*: Backend `GET/PUT /api/v1/users/me/preferences` is fully implemented and tested; the dedicated Consumer Preference UI page is scheduled for Sprint 5 (PA5).

##### 3. Special Requirements

- **Allergen Hard Invariant (Guardrail #7)**: `excluded_allergens` is normalized to canonical `EUAllergen` keys before persistence and serves as the authoritative exclusion source for SQL/deterministic filtering in `UC-07`.

##### 4. Preconditions

- The user has an active account and valid JWT access token.

##### 5. Postconditions

- `user_preferences` stores the up-to-date dietary preference, preferred categories, normalized `excluded_allergens`, and `max_budget`.

##### 6. Extension Points

- **EP-1**: Stored preferences immediately govern candidate filtering and ranking in **UC-07 (AI Semantic Search & Personalized Recommendations)**.

#### UC-07: AI Semantic Search & Personalized Recommendations *(extends UC-02)*

##### 1. Brief Description

This extending use case provides a **Consumer** (`CONSUMER`) with **Top-K personalized recommendations** and **Vietnamese natural-language semantic dish search**, combining a strict **Layer 1 SQL/deterministic Allergen Hard Filter**, a **Layer 2 multi-factor heuristic ranker**, and **Layer 3 Gemini 2.5 Flash explanations** with deterministic template fallback.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-07` — AI Semantic Search & Personalized Recommendations *(extends UC-02)* |
| **Primary Actor** | Consumer (`CONSUMER`) |
| **Secondary Actor** | Google Gemini 2.5 Flash; Recommendation Engine (`recommendations.py`, `RecommendationService`, `recommendation_repo.py`) |
| **Vision Traceability** | `FR-10.1`, `FR-10.2`, `FR-10.3`, `FR-10.4`, `FR-10.5`, `FR-10.6` |

##### 2. Flow of Events

###### Basic Flow — Personalized Recommendations & Semantic Search

1. **Personalized Recommendations**: An authenticated `CONSUMER` triggers `GET /api/v1/recommendations/personalized?lat=...&lng=...&radius_km=3.0&top_k=3`.
2. `RecommendationService.get_personalized` loads the user's `UserPreference` (`excluded_allergens`, `preferred_categories`, `dietary_preference`, `max_budget`).
3. **Layer 1 (Hard Safety Filter)**: `recommendation_repo.list_candidate_dishes` queries active dishes (`Dish.status == ACTIVE`, `remaining_quantity > 0`, `pickup_end_time >= now` in `Asia/Ho_Chi_Minh`) within `radius_km` (via PostGIS `ST_DWithin`/`ST_Distance` on PostgreSQL or Haversine on SQLite), then applies `AllergenHardFilterService` so **0%** of dishes matching `excluded_allergens` remain.
4. **Layer 2 (Deterministic Heuristic Scoring)**: `RecommendationService._score_dish` computes `Score = 0.40 * S_proximity + 0.30 * S_discount_urgency + 0.30 * S_taste_match` and sorts descending to pick `top_k` candidates.
5. **Layer 3 (AI Justification)**: Gemini 2.5 Flash receives only the pre-filtered top candidates to generate concise Vietnamese `ai_justification` strings (falling back deterministically when unconfigured/unavailable) and returns `200 OK` (`PersonalizedRecommendationResponse`).
6. **Semantic Search**: Alternatively, the user sends a Vietnamese query (e.g., *"món chay dưới 30k gần đây"*) via `POST /api/v1/dishes/search-semantic` (`SemanticSearchRequest`). Gemini extracts `SemanticSearchFilter` (`max_price`, `categories`, `dietary`, `keywords`), enforces the consumer's `excluded_allergens` via `AllergenHardFilterService`, applies extracted filters, ranks via Layer 2 scoring, and returns `SemanticSearchResponse`.

###### Alternative Flows

- **AF-1: Non-Consumer Caller on Personalized Endpoint (`HTTP 403`)**
  1. If a `STORE_PARTNER` or `ADMIN` calls `GET /api/v1/recommendations/personalized`, `recommendations.py` returns `403 Forbidden`.
- **AF-2: Gemini Client Unconfigured, Timeout, or Malformed Output**
  1. In both `get_personalized` and `search_semantic_dishes`, any Gemini error falls back silently to deterministic template justifications (`_fallback_justification`) or empty `SemanticSearchFilter()` without losing Layer 1 allergen safety.
- **AF-3: Consumer UI Status**
  1. *Implementation note*: Backend AI-2 baseline endpoints and tests (`test_recommendation_service.py`, `test_api_recommendations.py`) are live on the repository; frontend recommendation cards and semantic search bar UI are scheduled for Sprint 5 (PA5).

##### 3. Special Requirements

- **Allergen Hard Invariant (Guardrail #7)**: Gemini **never** acts as the allergen filter; `AllergenHardFilterService` executes on SQL-filtered candidates before any AI explanation runs.
- **Deterministic Weighting**: Heuristic weights remain fixed (`0.40` proximity, `0.30` discount/urgency, `0.30` taste match).

##### 4. Preconditions

- The user is authenticated (`CONSUMER` for personalized recommendations; valid `CurrentUser` for semantic search) and supplies valid `lat`/`lng` coordinates.

##### 5. Postconditions

- Ranked, allergen-safe dish recommendations (`items`, `total`, `user_location`, `radius_km`) are returned with score breakdowns and Vietnamese justifications.

##### 6. Extension Points

- **EP-1**: Clicking a recommended dish transitions to **UC-08 (Place Rescue Order & Pay via VNPay)**.

#### UC-08: Place Rescue Order & Pay via VNPay

##### 1. Brief Description

This use case enables a **Consumer** (`CONSUMER`) to reserve surplus meal portions with **atomic anti-overselling inventory protection**, choose either **Cash on Delivery (`COD`)** or **VNPay Sandbox (`VNPAY`)**, redirect to the **VNPay Gateway** to complete cashless payment, verify the client return signature at `/orders/vnpay-return` (with backward-compatible alias `/payment/vnpay-return`), and process server-to-server **HMAC-SHA512 IPN webhooks** idempotently (including automatic stock restoration on payment failure).

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-08` — Place Rescue Order & Pay via VNPay |
| **Primary Actor** | Consumer (`CONSUMER`) |
| **Secondary Actor** | VNPay Gateway *(external active/passive actor)*; Order & Payment Services (`OrderService`, `PaymentService`, Redis 7) |
| **Vision Traceability** | `FR-03.1`, `FR-03.2`, `FR-03.5`, `FR-05.1`, `FR-05.2`, `FR-05.3`, `FR-05.5`, `FR-05.6`, `FR-06.1`, `FR-06.2`, `FR-06.3`, `FR-06.5`, `FR-07.1`, `FR-07.2`, `FR-08.2`, `FR-08.3`, `FR-08.4` |

##### 2. Flow of Events

###### Basic Flow — Atomic Order Creation & VNPay Sandbox Payment Loop

1. From the Discovery Radar (`/`), the Consumer clicks **"Cứu món ngay"** on a `DishCard`, opening `OrderModal` (`frontend/src/components/OrderModal.tsx`).
2. `OrderModal` displays dish name, store name, rescue unit price, `remainingQuantity`, a `-`/`+` quantity stepper (`1 .. remainingQuantity`), live ecological preview (`quantity * 2.5 kg CO₂e` and `+25 Green Points` per portion), and payment selector: **Tiền mặt (COD)** or **VNPay Sandbox**.
3. The Consumer selects **VNPay Sandbox** (or **COD**) and clicks **"Đặt & Thanh toán VNPay"** (or **"Xác nhận cứu món"**).
4. Frontend calls `orderService.createRescueOrder({ dish_id, quantity, payment_method })` (`POST /api/v1/orders`).
5. `OrderService.create_rescue_order` verifies `CONSUMER` role, `DishStatus.ACTIVE`, and active pickup window (`Asia/Ho_Chi_Minh`), computes rule-based `unit_price`, acquires Redis distributed lock `lock:dish:{dish_id}`, executes `dish_repo.atomic_decrement_quantity` (`WHERE id = :dish_id AND remaining_quantity >= :qty AND status = 'ACTIVE'`), calculates `co2_saved_kg` and `green_points_earned` (`int(co2_saved_kg * 10)`), inserts `Order` (`EB-YYYYMMDD-XXXXXXXX`, `status = CONFIRMED`, `payment_status = PENDING`) inside the same DB transaction, updates UI stock (`onOrderSuccess`), and returns `201 Created`.
6. **COD Branch**: If `payment_method === 'COD'`, `OrderModal` immediately shows **"Đặt đơn giải cứu thành công!"** with the `order_code`, ecological summary, and **"Xem đơn & Mã QR"** button linking to `/orders?highlight={id}`.
7. **VNPay Redirect Branch**: If `payment_method === 'VNPAY'`, `OrderModal` calls `paymentService.createVnpayUrl(res.id)` (`POST /api/v1/payments/vnpay/create-url?order_id=...`).
8. `PaymentService.create_vnpay_payment_url` verifies consumer ownership, `payment_method == VNPAY`, `payment_status == PENDING`, and non-cancelled/expired/completed status, extracts the client IP via `X-Forwarded-For` / `request.client.host`, builds VNPay v2.1.0 params (`vnp_Amount = int(total_amount * 100)`, `vnp_CreateDate` in UTC+7, `vnp_TxnRef = order.order_code`, `vnp_ReturnUrl = settings.VNP_RETURN_URL`), signs sorted URL-encoded parameters with **HMAC-SHA512** (`settings.VNP_HASH_SECRET`), and returns `{ payment_url, txn_ref }`. Frontend redirects the browser via `window.location.href = payment_url`.
9. **VNPay IPN Webhook (Server-to-Server)**: VNPay calls `GET /api/v1/payments/vnpay/ipn`. `PaymentService.process_vnpay_ipn` checks `vnp_TxnRef` (`"01"` if missing), verifies **HMAC-SHA512** in constant time using `hmac.compare_digest` (`"97"` if invalid), verifies order existence (`"09"`) and exact VND amount (`"04"`), acquires Redis lock `lock:payment:ipn:{txn_ref}`, enforces idempotency via verified `PaymentTransaction` (`"02"` if already verified), and on `vnp_ResponseCode == "00"` persists verified `PaymentTransaction` (`is_verified=True`), sets `order.payment_status = PAID` + VNPay metadata, and returns `{"RspCode": "00", "Message": "Success"}`.
10. **VNPay Return Page (`/orders/vnpay-return`)**: After checkout on VNPay Sandbox, the browser returns to `/orders/vnpay-return` (`frontend/src/app/orders/vnpay-return/page.tsx`, also accessible via compatibility alias `/payment/vnpay-return`), which wraps `useSearchParams()` in `<Suspense>` and forwards all `vnp_*` query parameters to `GET /api/v1/payments/vnpay/return`. `PaymentService.verify_vnpay_return` verifies the HMAC-SHA512 signature statelessly and renders the verification badge, `txn_ref`, amount, bank code, response code, and a direct button to `/orders`.

###### Alternative Flows

- **AF-1: Insufficient Stock / Concurrent Sell-Out (`HTTP 409 Conflict`)**
  1. At Step 5, `atomic_decrement_quantity` matches 0 rows (another user bought the remaining stock first) and raises `409 Conflict`.
  2. `OrderModal` switches to the Out-of-Stock Alert card (*"Rất tiếc, món ăn vừa hết suất!"*) without deducting stock or creating an order.
- **AF-2: VNPay Payment Failed or Cancelled by User (`vnp_ResponseCode != "00"`)**
  1. At Step 9, `PaymentService._process_failed_payment` verifies the order is still `PENDING` and cancellable, records an unverified `PaymentTransaction` for audit, atomically restores dish inventory via `dish_repo.atomic_increment_quantity`, transitions `order.payment_status = FAILED` and `order.status = CANCELLED`, and returns `{"RspCode": "00", "Message": "Payment failed"}`.
  2. On `/orders/vnpay-return`, the UI displays the failure badge, informs the user that stock is restored upon cancellation, and provides links to `/orders` and `/`.
- **AF-3: Invalid IPN Signature (`RspCode: "97"`) or Duplicate IPN (`RspCode: "02"`)**
  1. Tampered `vnp_SecureHash` is rejected immediately with `RspCode: "97"` without modifying database state.
  2. Repeated valid IPNs for an already-verified `txn_ref` return `RspCode: "02"` without double-recording payment or double-restoring stock.
- **AF-4: VNPay URL Creation Fails After Order Creation**
  1. At Step 7, if `POST /api/v1/payments/vnpay/create-url` fails (e.g., network error), `OrderModal` catches the error and displays the created `order_code` with an amber warning banner instructing the user to retry payment from `/orders` (where the **"Thanh toán VNPay ngay"** button remains available for `VNPAY` + `PENDING` orders).
- **AF-5: Unauthenticated User, Non-Consumer Role (`401`/`403`), or Outside Pickup Window (`400`)**
  1. Calling `POST /api/v1/orders` without consumer authentication shows an inline consumer-login prompt (`401`/`403`); ordering outside `[pickup_start_time, pickup_end_time]` returns `400 Bad Request`.
- **AF-6: Order Code Collision Retry & Savepoint Rollback**
  1. `OrderService` retries `EB-YYYYMMDD-XXXXXXXX` collisions up to `3` times inside transaction rollback guards (`test_create_rescue_order_retries_when_code_collides`); persistent failure returns `409` cleanly without orphaned stock deductions.

##### 3. Special Requirements

- **Anti-Overselling Guarantee (Guardrail #4)**: Stock is decremented exclusively via atomic SQL `UPDATE ... WHERE remaining_quantity >= :qty` (backed by DB `CHECK (remaining_quantity >= 0)` and Redis `SET NX EX` lock with Lua release). Redis failure degrades safely to the DB atomic guard.
- **VNPay Security & Idempotency (Guardrail #3)**: All VNPay signatures use `HMAC-SHA512` over sorted, `quote_plus`-encoded parameters excluding `vnp_SecureHash`/`vnp_SecureHashType`, compared via `hmac.compare_digest`. IPN uses Redis lock + `is_verified` idempotency.

##### 4. Preconditions

- The user is signed in as `CONSUMER`.
- The selected dish is `ACTIVE`, has `remaining_quantity >= 1`, and current Vietnam time falls inside its pickup window.
- For VNPay URL generation/verification, `VNP_TMN_CODE`, `VNP_HASH_SECRET`, and `VNP_RETURN_URL` are configured in backend settings.

##### 5. Postconditions

- **COD Order Placed**: `Order` created (`CONFIRMED`, `PENDING`); `dishes.remaining_quantity` atomically decremented (flipping to `SOLD_OUT` if `0`).
- **VNPay Paid**: `PaymentTransaction` (`is_verified=True`) persisted; `Order.payment_status = PAID` with VNPay metadata; pickup QR issuance unlocked (`UC-10`).
- **VNPay Failed**: `Order` marked `FAILED`/`CANCELLED`; reserved stock atomically restored to `dishes.remaining_quantity`.

##### 6. Extension Points

- **EP-1**: Consumer proceeds to **UC-09 (View & Cancel Rescue Orders)** to inspect, cancel, or retry VNPay payment, or **UC-10 (Verify Pickup QR & Complete Handover)** once paid / COD.

#### UC-09: View & Cancel Rescue Orders

##### 1. Brief Description

This use case enables an **`{abstract}` Order Participant** (the owning **Consumer** or owning **Store Partner**) to list and inspect order history/details (including active QR visibility rules and the Store Partner's pickup queue) and to cancel eligible orders (`CONFIRMED` or `READY_FOR_PICKUP`) before `pickup_deadline`, atomically restoring dish stock.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-09` — View & Cancel Rescue Orders |
| **Primary Actor** | `{abstract}` Order Participant *(Consumer or Store Partner)* |
| **Secondary Actor** | Order Service & Repository (`orders.py`, `OrderService`, `OrderRepository`); VNPay Gateway *(refund extension)* |
| **Vision Traceability** | `FR-05.3`, `FR-05.4`, `FR-06.4` |

##### 2. Flow of Events

###### Basic Flow — Order History Inspection & Cancellation

1. **Consumer Order History (`/orders`)**: The Consumer opens `/orders` (`frontend/src/app/orders/page.tsx`), gated by `AuthGuard allowedRoles={['CONSUMER', 'ADMIN']}`.
2. Frontend calls `orderService.getMyOrders(status)` (`GET /api/v1/orders/me?status=...&skip=0&limit=20`), displaying status filter tabs (`ALL`, `CONFIRMED`, `READY_FOR_PICKUP`, `COMPLETED`, `CANCELLED`).
3. Each order card shows `dish_name`, `store_name`, `store_address`, `order_code`, `quantity`, `total_amount`, `co2_saved_kg`, `green_points_earned`, `pickup_deadline`, order status badge, and payment badge (`VNPAY • PENDING/PAID/FAILED` or `COD • PENDING/PAID`).
4. **Store Orders Table & Single-Order Inspection**: Store Partners view their live pickup queue directly on `/store/verify-qr` (`storeService.getMyStore()` → `orderService.getStoreOrders(storeId)` calling `GET /api/v1/orders/store/{store_id}` with `Chờ giao`, `Đã hoàn thành`, and `Tất cả` tabs), and owning Consumers, Store Owners, or Admins can inspect details via `GET /api/v1/orders/{order_id}` (`OrderDetailResponse`, which hides `qr_token` if missing, used, or expired).
5. **Cancellation**: For an active order (`CONFIRMED` or `READY_FOR_PICKUP`), the Consumer clicks **"Hủy đơn"** on `/orders` (or an owning Store Partner calls `PATCH /api/v1/orders/{order_id}/cancel`).
6. `OrderService.cancel_order` verifies ownership (`order.consumer_id == user_id` or `order.store.owner_id == user_id`), ensures `now <= order.pickup_deadline` (`Asia/Ho_Chi_Minh` normalized to UTC), acquires `lock:dish:{dish_id}`, atomically executes `orders.cancel_if_allowed` (`status IN ('CONFIRMED', 'READY_FOR_PICKUP')`) + `dish_repo.atomic_increment_quantity` (restoring `SOLD_OUT` → `ACTIVE` if needed), commits both in one DB transaction, and returns `200 OK`.
7. Frontend shows a confirmation toast and invalidates `['my-orders']` and `['nearby-stores']` queries.

###### Alternative Flows

- **AF-1: Unauthorized User (`HTTP 403 Forbidden`)**
  1. A user who is neither the order's consumer nor the store's owner is rejected with `403 Forbidden`.
- **AF-2: Already Completed, Cancelled, or Past Pickup Deadline (`HTTP 409 Conflict`)**
  1. Attempting to cancel an order in `COMPLETED`, `CANCELLED`, or `EXPIRED` state, or after `pickup_deadline`, returns `409 Conflict` without touching dish inventory (`cancel_if_allowed` ensures double-cancellation can never double-restore stock).
- **AF-3: Retry Pending VNPay Payment & Locked QR State**
  1. For active `VNPAY` orders with `payment_status == PENDING`, `/orders` displays a **"Chờ thanh toán VNPay"** badge, hides/locks the **"Xem mã QR"** button, and presents a **"Thanh toán VNPay ngay"** button triggering `paymentService.createVnpayUrl(order.id)` (`UC-08`).
- **AF-4: VNPay Refund Scope Note (`FR-06.4`)**
  1. Automated bank-side VNPay refund API dispatch for already-`PAID` cancelled orders is tracked as a gateway extension; current cancellation atomically cancels the order and restores inventory in PostgreSQL.

##### 3. Special Requirements

- **Double-Restoration Prevention**: Cancellation status flip and stock restoration execute in the same transaction under `lock:dish:{dish_id}` using conditional `WHERE status IN (...)` updates.
- **Role-Based Visibility**: `get_order_detail` omits `qr_token` whenever the token is expired or already redeemed.

##### 4. Preconditions

- The caller is authenticated as `CONSUMER` (order owner) or `STORE_PARTNER` (store owner), or `ADMIN` for `GET /orders/{order_id}`.
- For cancellation, the order exists in `CONFIRMED` or `READY_FOR_PICKUP` and `now <= pickup_deadline`.

##### 5. Postconditions

- **Order Viewed**: Paginated `OrderResponse[]` or `OrderDetailResponse` returned accurately for both Consumer and Store Partner portals.
- **Order Cancelled**: `order.status == CANCELLED`, `dishes.remaining_quantity` incremented by `order.quantity`, and `SOLD_OUT` dishes automatically restored to `ACTIVE`.

##### 6. Extension Points

- **EP-1**: Active eligible orders extend to **UC-10 (Verify Pickup QR & Complete Handover)**.
- **EP-2**: `COMPLETED` orders extend to **UC-11 (Submit Verified Review & Redeem Green Vouchers)** (`<<extend>>`).

#### UC-10: Verify Pickup QR & Complete Handover

##### 1. Brief Description

This use case covers **single-use dynamic QR issuance** by the owning **Consumer** (`POST /api/v1/orders/{order_id}/qr`) and **counter verification & handover completion** by the **Store Partner** (`/store/verify-qr`, `POST /api/v1/orders/verify-qr`), enforcing **Payment-to-QR readiness** on both frontend and backend, **HMAC-SHA256 integrity**, **atomic anti-replay (`is_used`)**, `COD` payment settlement, automatic store-order table refresh, and real **Green Points & CO₂e rewards**.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-10` — Verify Pickup QR & Complete Handover |
| **Primary Actor** | Store Partner (`STORE_PARTNER`) |
| **Secondary Actor** | Consumer (`CONSUMER` — QR generator & recipient of completion/points); `QRService`, `OrderService` |
| **Vision Traceability** | `FR-07.1`, `FR-07.2`, `FR-07.3`, `FR-07.4`, `FR-07.5`, `FR-07.6` |

##### 2. Flow of Events

###### Basic Flow

1. **Consumer Issues/Opens Pickup QR (`/orders`)**: On `/orders`, the **"Xem mã QR"** button is rendered exclusively for eligible active orders (`CONFIRMED`/`READY_FOR_PICKUP`) where `payment_method === 'COD'` or `payment_status === 'PAID'` (verified by `OrdersPage.test.tsx`). The Consumer clicks **"Xem mã QR"**.
2. Frontend calls `POST /api/v1/orders/{order_id}/qr` (`OrderService.issue_or_get_qr_payload`).
3. `OrderService` verifies consumer ownership, enforces `_validate_payment_ready_for_qr(order)`, validates active status and `pickup_deadline`, and idempotently returns an existing valid unused token or generates a new `QRToken` (`16`-byte `secrets.token_hex(16)` nonce, HMAC-SHA256 signature over `order_id:user_id:nonce:expires_at` using `settings.qr_signing_key`).
4. `/orders` renders `<QRCodeSVG value="{qr_payload}"/>` inside a modal alongside expiry time and a one-click **"Sao chép"** payload button.
5. **Store Partner Scans/Submits QR (`/store/verify-qr`)**: The Store Partner opens `/store/verify-qr` (`frontend/src/app/store/verify-qr/page.tsx`, guarded by `AuthGuard allowedRoles={['STORE_PARTNER', 'ADMIN']}`), inspects incoming orders in the side-by-side Store Orders table (`GET /api/v1/orders/store/{store_id}`), activates the browser camera scanner (`html5-qrcode`) or pastes the QR payload (`ecobite://pickup?...`), and submits `POST /api/v1/orders/verify-qr`.
6. `OrderService.verify_and_complete_order`:
   - Parses `ecobite://pickup?...` and validates HMAC-SHA256 signature via constant-time `hmac.compare_digest`;
   - Verifies expiration against `Asia/Ho_Chi_Minh`/UTC server time and matches DB `QRToken` row;
   - Verifies `order.consumer_id == parsed.user_id`, store ownership (`order.store.owner_id == current_user.id`), `_validate_payment_ready_for_qr(order)`, and cancellable order status;
   - Acquires Redis lock `lock:order:redeem:{order_id}`, atomically runs `qr_tokens.mark_token_as_used` (`UPDATE qr_tokens SET is_used = TRUE, used_at = :ts WHERE id = :id AND is_used IS FALSE`), transitions order via `orders.complete_if_allowed` (`status = COMPLETED`, `completed_at`), sets `payment_status = PAID` if `COD`, credits `consumer.green_points_balance` + appends `GreenPointsLedger` (`ORDER_RESCUE`), and adds `order.co2_saved_kg` to `store.total_co2_saved_kg` — all committed atomically.
7. `/store/verify-qr` renders the green confirmation card showing `order_code`, `status: COMPLETED`, `points_awarded`, and `co2_saved_kg`, and automatically invalidates `['store-orders']` so the Store Orders table moves the order to **Đã hoàn thành**.

###### Alternative Flows

- **AF-1: Replay Attack — Already-Used QR Token (`HTTP 400 Bad Request`)**
  1. Re-submitting a previously redeemed QR payload fails `qr_token.is_used` / `mark_token_as_used` (0 rows matched) with `400 Bad Request` (`"Mã QR đã được sử dụng trước đó!"`).
- **AF-2: Unpaid VNPay Order Blocked from QR (UI Lock + `HTTP 409 Conflict`)**
  1. On `/orders`, unpaid `VNPAY` orders (`payment_status == PENDING`) hide the **"Xem mã QR"** button and display the **"Chờ thanh toán VNPay"** badge with **"Thanh toán VNPay ngay"**.
  2. Direct API calls to `POST /orders/{id}/qr` or `POST /orders/verify-qr` when `payment_method == VNPAY` and `payment_status != PAID` are rejected server-side with `409 Conflict` (`"Đơn hàng VNPAY chưa hoàn tất thanh toán"`).
- **AF-3: Invalid/Tampered Signature, Malformed URI, or Expired Token (`HTTP 400`)**
  1. Tampered parameters/signatures fail `hmac.compare_digest` (`"Chữ ký mã QR không hợp lệ"`); expired tokens return `"Mã QR đã hết hạn sử dụng"`.
- **AF-4: Wrong Store Partner (`HTTP 403 Forbidden`)**
  1. If a Store Partner scans a QR belonging to another partner's store, `OrderService` returns `403 Forbidden`.
- **AF-5: Camera Permission Denied in Browser**
  1. `StoreVerifyQrPage` catches `Html5Qrcode.start` failure, surfaces an inline warning in `cameraError`, and leaves the manual payload textarea fully operational.

##### 3. Special Requirements

- **Anti-Replay & Constant-Time Crypto (Guardrail #3)**: QR verification must use `hmac.compare_digest`, 128-bit cryptographic nonces (`secrets.token_hex(16)`), and atomic `WHERE is_used IS FALSE` updates inside a single DB transaction.
- **Reward Consistency**: Consumer points ledger (`GreenPointsLedger`) and `Store.total_co2_saved_kg` only update upon verified QR completion (`COMPLETED`).

##### 4. Preconditions

- The order is in `CONFIRMED` or `READY_FOR_PICKUP`, before `pickup_deadline`, and payment is settled (`COD` or `VNPAY` `PAID`).
- The verifier is logged in as the `STORE_PARTNER` owning the order's store.

##### 5. Postconditions

- `QRToken.is_used = True` and `used_at` recorded; subsequent scans fail cleanly.
- `Order.status = COMPLETED`, `completed_at` set, `COD` `payment_status = PAID`.
- Consumer `green_points_balance` incremented, `GreenPointsLedger` (`ORDER_RESCUE`) appended, and `Store.total_co2_saved_kg` updated.

##### 6. Extension Points

- **EP-1**: Completion unlocks **UC-11 (Submit Verified Review & Redeem Green Vouchers)** on `/orders` and `/green-points`.

#### UC-11: Submit Verified Review & Redeem Green Vouchers *(extends UC-09)*

##### 1. Brief Description

This extending use case allows a **Consumer** (`CONSUMER`) to submit a **verified 1–5 star review** (with quick tags and optional comment) strictly for their own **`COMPLETED`** orders—automatically recalculating the store's rating average—and to inspect their **Green Points balance, Eco Rank, CO₂ savings, point ledger, and redeem vouchers** atomically on `/green-points`.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-11` — Submit Verified Review & Redeem Green Vouchers *(extends UC-09)* |
| **Primary Actor** | Consumer (`CONSUMER`) |
| **Secondary Actor** | Review & Gamification Services (`reviews.py`, `gamification.py`, `ReviewService`, `GamificationService`, Redis 7) |
| **Vision Traceability** | `FR-08.1`, `FR-08.3`, `FR-08.4`, `FR-08.5` |

##### 2. Flow of Events

###### Basic Flow — Verified Review Submission & Voucher Redemption

1. **Verified Order Review (`/orders`)**: For any order with `status === 'COMPLETED'`, `/orders` displays an **"Đánh giá quán"** button.
2. Clicking it opens the **Verified Review Modal**, allowing the Consumer to select `1–5` stars (default `5`), toggle quick tags (`Ngon`, `Đúng giờ`, `Đóng gói sạch sẽ`, `Giá hời`, `Phục vụ thân thiện`), enter an optional comment, and submit.
3. Frontend calls `reviewService.createOrderReview(orderId, { rating, comment, tags, photo_urls })` (`POST /api/v1/orders/{order_id}/review`).
4. `ReviewService.create_review` validates `CONSUMER` role, order existence (`404`), consumer ownership (`403`), `order.status == OrderStatus.COMPLETED` (`409` otherwise), and uniqueness (`one review per order_id`), then inserts `Review` and atomically updates `Store.rating_avg` and `Store.rating_count` via `ReviewRepository.update_store_rating`, returning `201 Created`.
5. **Green Points & Voucher Redemption (`/green-points`)**: The Consumer navigates to `/green-points` (`frontend/src/app/green-points/page.tsx`), which loads:
   - `GET /api/v1/green-points/me` → returns `balance_points`, `total_co2_saved_kg`, `total_meals_saved`, deterministic `rank_title` (`Mầm Xanh` `0+`, `Người Giải Cứu` `100+`, `Chiến Binh Xanh` `300+`, `Đại Sứ Xanh` `1000+`), and `recent_ledger`;
   - `GET /api/v1/vouchers` → active, unexpired voucher catalog;
   - `GET /api/v1/vouchers/me` → claimed `UserVoucher` items.
6. On the **Đổi Voucher** tab, the Consumer clicks **"Đổi ngay"** on an affordable voucher and confirms.
7. Frontend calls `gamificationService.redeemVoucher(voucher.id)` (`POST /api/v1/vouchers/{voucher_id}/redeem`).
8. `GamificationService.redeem_voucher` acquires Redis lock `lock:green_points:user:{user_id}`, verifies the voucher exists (`404`), is active and unexpired (`400`), executes `GamificationRepository.atomic_deduct_points` (`UPDATE users SET green_points_balance = green_points_balance - :cost WHERE id = :id AND green_points_balance >= :cost RETURNING green_points_balance`), appends a negative `GreenPointsLedger` entry (`PointActionType.VOUCHER_REDEEM`), creates `UserVoucher`, commits atomically, and returns `200 OK` (`VoucherRedeemResponse`).
9. Frontend refreshes queries, switches to **Voucher của tôi**, and lets the user copy the voucher code.

###### Alternative Flows

- **AF-1: Order Not `COMPLETED` or Duplicate Review (`HTTP 409 Conflict`)**
  1. Reviewing a `CONFIRMED` or `CANCELLED` order returns `409` (`"Chỉ đơn hàng ở trạng thái COMPLETED mới có thể đánh giá"`).
  2. Submitting a second review for the same `order_id` is blocked by both service pre-check and DB `UNIQUE(order_id)` `IntegrityError` handling (`409`).
- **AF-2: Insufficient Green Points for Voucher (`HTTP 409 Conflict` / Disabled Button)**
  1. In `/green-points`, vouchers costing more than `balance_points` disable **"Đổi ngay"** (*"Chưa đủ điểm"*).
  2. Concurrent or direct API attempts when `green_points_balance < points_required` fail `atomic_deduct_points` and return `409 Conflict` without creating a `UserVoucher` or negative balance.
- **AF-3: Inactive or Expired Voucher (`HTTP 400 Bad Request`)**
  1. Redeeming an inactive or expired voucher returns `400 Bad Request`.
- **AF-4: Non-Consumer Caller (`HTTP 403`) or Invalid Rating (`HTTP 422`)**
  1. `STORE_PARTNER` / `ADMIN` callers receive `403 Forbidden`; ratings outside `1–5` fail `ReviewCreate` Pydantic validation (`422`) and DB `ck_reviews_rating_range_1_to_5`.

##### 3. Special Requirements

- **Verified-Purchase Integrity**: Only `COMPLETED` orders (verified via QR handover `UC-10`) can generate a review; `order_id` is strictly `UNIQUE` on `reviews`.
- **Atomic Points Deduction**: Voucher redemption must use conditional SQL `WHERE green_points_balance >= :point_cost` inside `distributed_lock` and append to `green_points_ledger` in the same transaction so balances can never turn negative.

##### 4. Preconditions

- The user is authenticated as `CONSUMER`.
- For reviews, the user owns a `COMPLETED` order with no existing review.
- For voucher redemption, an active, unexpired `Voucher` exists and `user.green_points_balance >= voucher.points_required`.

##### 5. Postconditions

- **Review Submitted**: `Review` row persisted; `Store.rating_avg` & `rating_count` updated atomically; visible publicly at `GET /api/v1/stores/{store_id}/reviews`.
- **Voucher Redeemed**: `User.green_points_balance` decremented atomically; `VOUCHER_REDEEM` ledger entry and `UserVoucher` created.

##### 6. Extension Points

- None (leaf consumer value loop; redeemed voucher codes are persisted in `user_vouchers` for order-checkout discount application in future increments).

#### UC-12: Review & Moderate Store KYC Applications

##### 1. Brief Description

This use case enables a **System Admin** (`ADMIN`) to inspect pending Store Partner KYC applications (`PENDING`), review business details and Food Hygiene & Safety Certificate (ATVSTP) links, and either **approve (`APPROVED`)** a store to unlock catalog/surplus selling or **reject (`REJECTED`)** with a mandatory rationale.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-12` — Review & Moderate Store KYC Applications |
| **Primary Actor** | System Admin (`ADMIN`) |
| **Secondary Actor** | Store Partner *(application owner notified via store status)*; `stores.py`, `StoreService` |
| **Vision Traceability** | `FR-01.6`, `FR-01.7` |

##### 2. Flow of Events

###### Basic Flow

1. An authenticated `ADMIN` navigates to `/admin` (`frontend/src/app/admin/page.tsx`), guarded by `AuthGuard allowedRoles={['ADMIN']}`.
2. Frontend calls `storeService.getPendingStores()` (`GET /api/v1/admin/stores/pending`), protected by `require_roles(UserRole.ADMIN)`.
3. `StoreService.get_pending_stores` retrieves stores where `kyc_status == PENDING` ordered newest first and returns `{ total, items }`.
4. The Admin reviews each store's name, address, phone, description, and clicks **"Xem giấy chứng nhận ATVSTP ↗"** (`kyc_license_url`) to inspect the permit.
5. **Approve Branch**: The Admin clicks **"Phê duyệt (APPROVED)"**. Frontend calls `storeService.reviewStoreKyc(store.id, 'APPROVED')` (`PATCH /api/v1/admin/stores/{store_id}/review` with `{ decision: "APPROVED", reject_reason: null }`).
6. `StoreService.review_store_kyc` sets `kyc_status = APPROVED`, clears `kyc_reject_reason`, commits, and returns `{ store_id, kyc_status, reject_reason, reviewed_at }`.
7. Frontend removes the reviewed store from the pending list and displays a success banner.

###### Alternative Flows

- **AF-1: Reject KYC Application with Reason**
  1. At Step 5, the Admin clicks **"Từ chối"**, opening an inline rejection form, types `rejectReason`, and confirms.
  2. Frontend calls `PATCH /api/v1/admin/stores/{store_id}/review` with `{ decision: "REJECTED", reject_reason }`.
  3. `StoreService` stores `kyc_status = REJECTED` and `kyc_reject_reason`; when the partner checks `/store/menu` (`GET /api/v1/stores/me`), the rejection reason and re-submission link appear.
- **AF-2: Empty Pending Queue**
  1. When `stores.length === 0`, `/admin` displays *"Không có hồ sơ cửa hàng nào đang chờ duyệt"*.
- **AF-3: Non-Admin Access (`HTTP 403 Forbidden`)**
  1. Calling `/admin/stores/pending` or `/admin/stores/{id}/review` as `CONSUMER` or `STORE_PARTNER` is rejected with `403 Forbidden`; `/admin` client route redirects non-admin users to `/`.
- **AF-4: Invalid Decision (`HTTP 422` / `400`) or Unknown Store (`HTTP 404`)**
  1. `StoreKycReview` restricts `decision` to `Literal["APPROVED", "REJECTED"]` (`422` otherwise); unknown `store_id` returns `404 Not Found`.

##### 3. Special Requirements

- **Strict Admin Isolation**: Both `GET /api/v1/admin/stores/pending` and `PATCH /api/v1/admin/stores/{store_id}/review` require `UserRole.ADMIN` via `require_roles`.
- **Auditability**: `reviewed_at` timestamp and `kyc_reject_reason` are persisted/returned on decision.

##### 4. Preconditions

- The user is authenticated with `UserRole.ADMIN`.
- At least one `Store` record exists in `KycStatus.PENDING` (created via `UC-03`).

##### 5. Postconditions

- Target store transitions from `PENDING` to `APPROVED` (unlocking `UC-04` menu/dish publishing) or `REJECTED` (preserving `kyc_reject_reason` and keeping publishing locked).

##### 6. Extension Points

- **EP-1**: Approval enables the Store Partner to execute **UC-04 (Manage Base Menu & Active Surplus Dishes)**.

#### UC-13: Supervise Transactions, Disputes & Accounts

##### 1. Brief Description

This use case provides a **System Admin** (`ADMIN`) with oversight over platform rescue orders, VNPay payment transaction records (`payment_transactions`), review/dispute records, and user account activation states (`User.is_active`), ensuring operational compliance and fraud supervision.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-13` — Supervise Transactions, Disputes & Accounts |
| **Primary Actor** | System Admin (`ADMIN`) |
| **Secondary Actor** | Order & Auth Infrastructure (`orders.py`, `OrderService`, `PaymentTransaction`, `User`) |
| **Vision Traceability** | `FR-01.7`, `FR-05.3`, `FR-08.6` |

##### 2. Flow of Events

###### Basic Flow

1. An authenticated `ADMIN` inspects an individual order record by ID via `GET /api/v1/orders/{order_id}` (`require_roles(UserRole.CONSUMER, UserRole.STORE_PARTNER, UserRole.ADMIN)`).
2. `OrderService._can_view_order` explicitly authorizes `UserRole.ADMIN` to inspect cross-tenant order state (`order_code`, `payment_method`, `payment_status`, `vnpay_transaction_no`, `vnpay_bank_code`, `vnpay_pay_date`, `status`, `pickup_deadline`, `completed_at`, and valid `qr_token`).
3. At the database and audit layer, `PaymentTransaction` logs (`txn_ref`, `amount`, `vnp_response_code`, `is_verified`, `raw_ipn_payload`) provide an immutable trail for reconciling VNPay payment disputes, while `User.is_active` governs account login and token refresh eligibility (`auth_service`).
4. *(PA5 Admin Console Scope)* Dedicated administrative endpoints and UI views for bulk transaction listing, dispute resolution, and toggling user `is_active` flags are planned on top of existing `Order`, `PaymentTransaction`, `Review`, and `User` tables in Sprint 5 (PA5).

###### Alternative Flows

- **AF-1: Non-Admin Cross-Tenant Order Lookup (`HTTP 403 Forbidden`)**
  1. If a non-admin user requests `GET /api/v1/orders/{order_id}` for an order they neither placed nor own the store for, `OrderService` returns `403 Forbidden`.
- **AF-2: Deactivated Account Login/Refresh Blocked (`HTTP 401`)**
  1. When `user.is_active == False`, `auth_service.login_for_user` and `refresh_user_token` deny token issuance (`401 Unauthorized`).
- **AF-3: Order Not Found (`HTTP 404 Not Found`)**
  1. Looking up a non-existent `order_id` returns `404 Not Found`.

##### 3. Special Requirements

- **Audit Trail Preservation**: `PaymentTransaction.raw_ipn_payload` and `is_verified` capture raw gateway responses for dispute verification without logging secrets (`VNP_HASH_SECRET`) in application logs.
- **Strict RBAC**: Cross-tenant inspection is restricted exclusively to `UserRole.ADMIN`.

##### 4. Preconditions

- The user is authenticated with `UserRole.ADMIN`.
- Orders, `PaymentTransaction` logs, and `User` records exist in PostgreSQL.

##### 5. Postconditions

- Authorized Admins retrieve accurate, cross-tenant order and payment audit details; deactivated users cannot obtain or refresh JWT sessions.

##### 6. Extension Points

- **EP-1**: Connects to **UC-14 (Monitor Platform Green Impact Dashboard)** for aggregate platform reporting in Sprint 5 (PA5).

#### UC-14: Monitor Platform Green Impact Dashboard

##### 1. Brief Description

This use case enables a **System Admin** (`ADMIN`) to track platform-wide environmental sustainability metrics—total surplus meals rescued, total **CO₂e avoided** (`2.5 kg` per rescued portion), store-level sustainability rankings (`stores.total_co2_saved_kg`), and Green Points circulation (`green_points_ledger`)—for ESG reporting and partner evaluation.

| Attribute | Value |
| :--- | :--- |
| **Use-Case ID & Name** | `UC-14` — Monitor Platform Green Impact Dashboard |
| **Primary Actor** | System Admin (`ADMIN`) |
| **Secondary Actor** | Gamification & Order Persistence Layer (`OrderService`, `GamificationRepository`, `Store`, `GreenPointsLedger`) |
| **Vision Traceability** | `FR-08.2`, `FR-08.4`, `FR-08.6` |

##### 2. Flow of Events

###### Basic Flow

1. Every time a rescue order is placed (`UC-08`), `OrderService` computes `co2_saved_kg = quantity * dish.estimated_co2_kg_per_dish` (`2.50 kg` default per portion) and `green_points_earned = int(co2_saved_kg * 10)`.
2. Every time a Store Partner completes handover via QR verification (`UC-10`), `OrderService.verify_and_complete_order` atomically:
   - Transitions `Order.status = COMPLETED` (`completed_at` recorded);
   - Appends an `ORDER_RESCUE` entry to `green_points_ledger` with `co2_saved_kg` and `points_change`;
   - Increments `Store.total_co2_saved_kg` on the fulfilling store.
3. `GamificationRepository.get_completed_rescue_stats` aggregates `SUM(Order.co2_saved_kg)` and `SUM(Order.quantity)` across `COMPLETED` orders for individual metrics and summary endpoints (`GET /api/v1/green-points/me`).
4. *(PA5 Admin Dashboard Scope)* A dedicated Admin aggregation endpoint and Green Leaderboard UI (`/admin/impact`) presenting platform-wide CO₂ totals and store ESG rankings on top of these live persisted columns are scheduled for Sprint 5 (PA5).

###### Alternative Flows

- **AF-1: Cancelled or Uncompleted Orders Excluded from Completed Impact**
  1. `CONFIRMED`, `CANCELLED`, or `EXPIRED` orders are excluded by `GamificationRepository.get_completed_rescue_stats` (`Order.status == OrderStatus.COMPLETED`) and never increment `Store.total_co2_saved_kg` or `green_points_ledger`, preventing inflated environmental metrics.
- **AF-2: No Completed Orders Yet**
  1. Aggregation returns `Decimal("0.00")` kg CO₂e and `0` meals rescued cleanly via `coalesce`.

##### 3. Special Requirements

- **Auditability & Deterministic Conversion**: Impact conversion (`2.50 kg CO₂e` per rescued portion, stored per dish in `estimated_co2_kg_per_dish`) is immutable per historical order and reconciled against `green_points_ledger`.
- **Single Source of Truth**: Only PostgreSQL `COMPLETED` orders and `Store.total_co2_saved_kg` written during atomic QR redemption count toward realized green impact.

##### 4. Preconditions

- The user is authenticated as `ADMIN`.
- Orders, stores, and `green_points_ledger` tables are populated in PostgreSQL.

##### 5. Postconditions

- Realized CO₂ savings, rescued meal counts, and ledger balances remain reconciled across `orders`, `stores`, `users`, and `green_points_ledger` without double-counting cancelled or unredeemed orders.

##### 6. Extension Points

- None (terminal governance & ESG reporting capability).

---

## B - Software Architecture: System Context Diagram
> **Performed by:** Đàng Thế Tony | **Reviewed by:** Phùng Quốc Huy, Đặng Trọng Phúc | **Edited by:** Võ Ngọc Thịnh

### 1. Purpose and Scope

This document describes EcoBite's high-level software architecture, technology stack, system boundary, users, and external dependencies. It covers the platform capabilities and architectural decisions described across PA1–PA4, while distinguishing delivered/implemented scope from items planned for the PA4 milestone or later release.

EcoBite is an Online-to-Offline (O2O) food-rescue platform that connects food businesses with consumers who purchase specific surplus dishes at discounted prices and collect them in-store. It supports transparent dish-level listings, time-based discounts, nearby discovery, order and inventory management, online payment, QR-based pickup verification, and supporting AI-assisted workflows.

The System Context diagram is a C4 Level 1 view. It treats EcoBite as one system and shows the people and external systems that interact with it; it is not a component, deployment, or database diagram.

### 2. System Overview

EcoBite is a web-based Progressive Web Application (PWA) composed of three user-facing areas that share a backend API and data infrastructure:

- **Consumer Web App:** browse nearby surplus dishes, inspect dish details and allergen information, search/filter, place orders, pay, present pickup QR codes, and submit reviews for eligible completed orders.
- **Store Partner Portal:** submit merchant onboarding/KYC information, manage base menus and surplus listings, manage orders, and scan/verify pickup QR codes.
- **Admin Dashboard:** review merchant KYC, supervise transactions, manage accounts and disputes, and monitor platform impact metrics.

The platform follows a self-pickup operating model. Store certification/approval is required before merchants may publish food for sale. PostgreSQL is the authoritative source of business data; Redis provides supporting cache and locking capabilities, not a replacement for database transactional integrity.

### 3. Technology Stack

#### 3.1 Frontend

| Technology | Role |
|---|---|
| Next.js 14 (App Router) | Web application framework for the Consumer PWA, Store Partner Portal, and Admin Dashboard. |
| React | Component-based user interface. |
| Tailwind CSS | Styling and responsive interface design. |
| Progressive Web App (PWA) | Browser-based, responsive cross-platform experience; installation is optional. |
| Leaflet | Interactive map and store/dish radar presentation. |
| Browser Geolocation API | Obtains location coordinates with user permission for nearby discovery. |
| html5-qrcode | Browser-camera QR scanning interface for store-side pickup verification. |
| Browser microphone/media APIs | Capture Vietnamese voice input for the AI-assisted batch-post workflow, with permission. |

#### 3.2 Backend

| Technology | Role |
|---|---|
| FastAPI | HTTP API framework for platform endpoints. |
| Python 3.11 | Backend runtime. |
| Asynchronous I/O | Supports I/O-bound API and service operations. |
| Pydantic v2 | Schema validation and structured data exchange. |
| SQLAlchemy 2.0 (async) | Asynchronous ORM/data-access layer. |
| asyncpg | PostgreSQL asynchronous driver in the production configuration described in PA2. |
| JWT access/refresh tokens | Authentication session mechanism; authorization is enforced through role-based access control (RBAC). |
| HMAC-SHA512 verification | Validates VNPay IPN authenticity. |
| HMAC-SHA256 QR signing | Signs pickup-token data and supports verification of the single-use QR token. |

The backend is organized in layers as documented in PA3: API/router → service → repository/data-access. Business rules and authorization checks remain server-side.

#### 3.3 Database and Cache

| Technology | Role |
|---|---|
| PostgreSQL 16 | Primary relational database and authoritative source for business data, including menus, dishes, stock, orders, and transaction-related state. |
| PostGIS | Spatial extension used for proximity/radius queries, including `ST_DWithin` and `ST_Distance`. |
| Redis 7 | Supporting cache and distributed-lock coordination, including inventory reservation support. It does not replace PostgreSQL transaction integrity. |
| Alembic | Database schema migration tooling, as included in the project foundation and repository tooling. |

The architecture must preserve PostgreSQL as the source of truth. Inventory safety relies on database transaction/atomic update logic, with Redis locking as supporting coordination where used.

#### 3.4 External Services and Browser Interfaces

| Service / interface | Type | Purpose and interaction |
|---|---|---|
| Google OAuth 2.0 | External identity service | Optional Google sign-in. The platform also supports email/password authentication. |
| VNPay Gateway | External payment system | Payment checkout and signed IPN notifications; payment state is committed only after a valid notification, with idempotent handling of duplicate notifications. PA4 integration is a milestone scope. |
| Google Gemini 2.5 Flash API | External AI service | AI-assisted batch voice extraction, allergen inference support, recommendation explanations and natural-language search. AI outputs do not override server-side business rules or the allergen hard filter. |
| Browser Geolocation API | Browser capability | Provides device location after permission for proximity discovery; manual-location fallback is described in project requirements. |
| Browser camera | Browser capability | Used by the store portal to scan customer pickup QR codes. |
| Browser microphone | Browser capability | Used to record voice input for AI Quick-Post, subject to permission. |

#### 3.5 Development, Testing and Delivery Tooling

| Technology/tool | Role |
|---|---|
| Docker / Docker Compose | Local containerized development environment for supporting services. |
| Git / GitHub | Version control and collaboration. |
| GitHub Actions | CI/CD automation described in project planning. |
| pytest / pytest-asyncio | Backend unit and asynchronous integration testing. |
| Playwright | Browser/UI automation in the project testing plan. |
| Ruff / mypy | Python linting, formatting checks and static type checking. |
| Jira | Sprint planning, task tracking and project monitoring. |

These are engineering/development tools, not external runtime actors in the C4 System Context diagram.

### 4. C4 Model – Level 1: System Context

#### 4.1 System Boundary

The central system is **EcoBite – Food Rescue & Zero-Waste Platform**. It includes its three web application areas, shared API/backend business logic, and data infrastructure as one system boundary at this diagram level.

#### 4.2 Actors

- **Consumer:** discovers surplus food, manages preferences, places orders, completes payment, presents pickup QR, and submits eligible reviews.
- **Store Partner:** completes merchant onboarding, manages menu and surplus food, processes orders, and verifies pickup QR codes.
- **System Administrator:** approves merchant onboarding and food-safety credentials, supervises platform activity, and handles moderation/disputes and impact oversight.

#### 4.3 External Systems

- **Google OAuth 2.0:** provides the external Google sign-in identity flow.
- **VNPay Gateway:** handles online payment and sends IPN payment-status notifications to EcoBite.
- **Google Gemini 2.5 Flash:** provides AI inference for supported assistant/search/recommendation workflows.

The browser's geolocation, camera, and microphone are client-device capabilities rather than independent business systems. They are documented in the stack and interaction descriptions, but not drawn as external software systems in the System Context diagram.

#### 4.4 System Context Diagram

```mermaid
flowchart TB
    subgraph USERS["Users"]
        direction LR
        consumer["<b>Consumer</b><br/>[Person]<br/>Discovers surplus food, orders, pays,<br/>presents pickup QR, reviews completed orders"]
        storePartner["<b>Store Partner</b><br/>[Person]<br/>Submits KYC, manages menu and surplus dishes,<br/>processes orders, verifies pickup QR"]
        admin["<b>System Administrator</b><br/>[Person]<br/>Approves KYC, moderates platform,<br/>supervises transactions and disputes, monitors impact"]
    end

    ecobite["<b>EcoBite – Food Rescue & Zero-Waste Platform</b><br/>[Software System]<br/>Web-based PWA with Consumer,<br/>Store Partner, and Admin interfaces"]

    subgraph EXT["External Services"]
        direction LR
        googleOAuth["<b>Google OAuth 2.0</b><br/>[External System]<br/>Identity provider for Google sign-in"]
        vnpay["<b>VNPay Gateway</b><br/>[External System]<br/>Checkout and signed IPN notifications"]
        gemini["<b>Google Gemini 2.5 Flash</b><br/>[External System]<br/>Voice, allergen assistance,<br/>recommendations, semantic search"]
    end

    consumer -->|"Browses, orders, pays<br/>HTTPS / PWA"| ecobite
    storePartner -->|"Onboards, manages listings & orders<br/>HTTPS / PWA"| ecobite
    admin -->|"Reviews KYC, supervises platform<br/>HTTPS / PWA"| ecobite

    ecobite -->|"Delegates Google sign-in<br/>OAuth 2.0"| googleOAuth
    ecobite -->|"Creates payment requests<br/>VNPay API"| vnpay
    vnpay -.->|"Signed IPN callback<br/>HTTPS"| ecobite
    ecobite -->|"Requests AI extraction and inference<br/>Google GenAI API"| gemini

    classDef person fill:#08427b,stroke:#052e56,color:#fff
    classDef system fill:#1168bd,stroke:#0b4884,color:#fff
    classDef external fill:#999,stroke:#6b6b6b,color:#fff
    class consumer,storePartner,admin person
    class ecobite system
    class googleOAuth,vnpay,gemini external
```

#### 4.5 Explanation of the Diagram

The three human actors interact with EcoBite through its web/PWA interfaces. Although the platform presents separate Consumer, Store Partner, and Admin interfaces, they belong to one EcoBite system boundary and use the shared backend and data layer.

1. **Consumer → EcoBite:** the consumer searches for surplus dishes, uses nearby discovery, views dish and allergen information, places an order, completes the payment flow, and presents the pickup QR at the store. Reviews and reward-related flows are associated with eligible completed orders in the planned platform scope.
2. **Store Partner → EcoBite:** a merchant submits KYC credentials, manages menu/catalog data and surplus listings, processes orders, and uses the browser QR scanner to verify pickup. Publishing requires the applicable merchant approval.
3. **Administrator → EcoBite:** the administrator reviews store and food-safety credentials, moderates platform activity, supervises transactions, handles disputes/accounts, and monitors platform-level impact.
4. **EcoBite ↔ Google OAuth 2.0:** Google sign-in is delegated to the external identity provider. Email/password authentication remains a platform-supported alternative.
5. **EcoBite ↔ VNPay:** EcoBite creates payment requests and processes gateway notifications. Payment state must not be treated as confirmed solely from the client redirect; the backend verifies the signed IPN and handles duplicate notifications idempotently.
6. **EcoBite ↔ Google Gemini 2.5 Flash:** EcoBite calls the AI service for supported AI-assisted workflows. Critical business facts and safety constraints remain enforced by the platform rather than trusted solely to generated output.

#### 4.6 Browser Capabilities (Not External Software Systems in C4 Level 1)

- **Geolocation:** the consumer browser/device can provide coordinates after permission; EcoBite uses spatial queries to find nearby stores/dishes. A manual-location fallback is also part of the requirements.
- **Camera:** the Store Partner portal uses browser camera access through `html5-qrcode` to scan pickup QR codes.
- **Microphone:** the store-side voice Quick-Post flow can record audio after permission.

These capabilities are intentionally not shown as independent external software systems in the Level 1 diagram because they are device/browser interfaces used by the web application.

### 5. High-Level Architecture and Responsibilities

At the System Context level, EcoBite is one system. Internally, its documented architecture can be summarized as the following responsibilities (this is explanatory and is not a C4 Level 1 diagram):

- **Presentation layer:** Consumer PWA, Store Partner Portal, Admin Dashboard.
- **API layer:** FastAPI routes and request/response schemas.
- **Business/service layer:** authentication and RBAC, KYC, menu/dish, discounting, geospatial discovery, order/inventory, payment, pickup QR, and other platform services.
- **Repository/data-access layer:** SQLAlchemy-based access to PostgreSQL.
- **Primary data infrastructure:** PostgreSQL 16/PostGIS; Redis 7 for supporting cache/lock coordination.
- **External integration adapters:** Google OAuth, VNPay, and Gemini API.

```mermaid
flowchart TD
    UI[Consumer PWA<br/>Store Partner Portal<br/>Admin Dashboard] --> API[FastAPI API Layer]
    API --> SVC[Business / Service Layer]
    SVC --> DAL[Repository / Data Access Layer]
    DAL --> DB[(PostgreSQL 16 + PostGIS)]
    SVC -. supporting cache / lock coordination .-> REDIS[(Redis 7)]
    SVC --> OAUTH[Google OAuth 2.0]
    SVC --> PAY[VNPay Gateway]
    SVC --> AI[Google Gemini 2.5 Flash]
```

This internal overview is supplementary and does not replace the required C4 Level 1 System Context diagram.

### 6. Cross-Feature Architectural Rules

1. **Authentication and authorization:** role-based authorization is enforced by the backend; roles include Consumer, Store Partner, and Admin.
2. **Merchant approval:** required KYC/food-safety approval precedes publishing food for sale.
3. **Deterministic pricing:** discounts follow predefined time-based rules; AI is not the authority for selling prices.
4. **Geospatial discovery:** proximity filtering is supported by PostGIS spatial operations and the consumer map interface.
5. **Inventory integrity:** PostgreSQL is the source of truth. Redis lock support does not replace database transactions or atomic inventory operations.
6. **Payment integrity:** VNPay IPN signature verification and idempotent handling are required; payment is not confirmed by an unverified client response.
7. **Pickup QR security:** QR verification uses signed, time-bound token data and single-use enforcement. A successfully consumed token cannot be redeemed again. A QR screenshot may still be shared before its first successful redemption; single-use verification primarily prevents replay/duplicate redemption after consumption.
8. **Allergen hard-filter invariant:** declared allergen exclusions must be enforced in the data/query layer, not delegated solely to AI-generated output. Incomplete information must not be presented as verified safe.
9. **AI boundaries:** AI assists with extraction, inference, semantic search, and explanatory text. Critical facts and business state are authoritative only when validated by EcoBite's server and data.
10. **Reviews and rewards:** reviews and Green Points are tied to qualifying order/handover rules; the planned reward and impact scope must not be mistaken for completed PA4 delivery.

### 7. PA1–PA4 Coverage and Delivery Status

The architecture is designed to cover the project scope across milestones. This table reflects the roadmap and status described in the submitted reports, not a new claim of implementation verification.

| Milestone | Scope represented in the architecture | Status in PA reports |
|---|---|---|
| PA1 – Foundation | Project proposal, requirements, architecture foundation, database/infra planning, initial Docker Compose setup | Foundation milestone reported as delivered |
| PA2 – Identity & Menu | Authentication/RBAC, KYC workflow, base menu, surplus listings, deterministic discounts | Reported as delivered in the PA roadmap |
| PA3 – Radar & Stock Safety | PostGIS radar, map interface, order core, inventory atomicity/Redis lock support, pickup QR backend | Internal alpha scope reported as delivered in PA3 |
| PA4 – Payment & QR Pickup | VNPay sandbox, HMAC-SHA512 idempotent IPN, QR pickup verification, browser scanner and frontend closure/testing | PA4 milestone planned for 28/11/2026 in PA3 roadmap; implementation completion is not independently verified by this architecture document |
| PA5 – AI & Go-live | AI Quick-Post, allergen guard, recommendation suite, verified reviews, Green Points and CO2e tracker, UAT and release packaging | Planned beyond PA4; included here only to describe full-system dependencies and future scope where relevant |

### 8. Architecture Limitations and Assumptions

- The architecture describes the system and integrations documented in PA1–PA3 and the PA4 roadmap. It does not independently validate the live deployment or every implementation detail.
- The PA4 report/delivery evidence was not available as a separate source when this document was drafted. Therefore, PA4 completion claims are deliberately qualified.
- Cloud hosting provider, production deployment topology, CDN, object-storage provider, and production observability stack are not named here unless supported by the reports; no provider is invented.
- Google OAuth, VNPay, and Gemini are external software systems in the System Context diagram. Browser camera, microphone, and geolocation are browser/device capabilities documented separately.
- The Level 1 diagram does not expose internal services, tables, containers, or infrastructure nodes; these belong to lower C4 levels or supplementary architecture views.

### 9. References and Source Basis

- EcoBite PA1 Report – project proposal, target users, platform context, feature scope, and initial stack.
- EcoBite PA2 Report – product perspective, three web modules, external interfaces, technology constraints, browser media interfaces, data infrastructure, and dependencies.
- EcoBite PA3 Report – functional scope, platform/NFR constraints, architecture roadmap, QR/payment scope, and milestone status.

---

## C - Software Architecture: Container Diagram and Component Diagram
> **Performed by:** Đặng Trọng Phúc | **Reviewed by:** Phùng Quốc Huy, Đàng Thế Tony | **Edited by:** Võ Ngọc Thịnh

### C4 Level 2 - Container Diagram

```mermaid
flowchart TD
    %% Containers (Level 2)
    subgraph Client["Client Tier (Browser / PWA)"]
        FE["Frontend<br/>[Container: Next.js 14 + React 18]<br/>Port 3000"]
    end

    subgraph App["Application Tier (FastAPI)"]
        BE["Backend API<br/>[Container: FastAPI + Uvicorn]<br/>Port 8000"]
    end

    subgraph Data["Data & Cache Tier (docker-compose)"]
        DB["PostgreSQL 16 + PostGIS 3.4<br/>[Container: postgis/postgis:16-3.4-alpine]<br/>Port 5432"]
        CACHE["Redis 7<br/>[Container: redis:7-alpine]<br/>Port 6379"]
    end

    subgraph External["External Services (SaaS / APIs)"]
        VNPay["VNPay Payment Gateway<br/>[External: Sandbox API]<br/>HMAC-SHA512 IPN"]
        Gemini["Google Gemini 2.5 Flash<br/>[External: Google AI Studio API]<br/>GenAI Structured Output"]
        OSM["OpenStreetMap Tile Server<br/>tile.openstreetmap.org + unpkg.com Leaflet CSS<br/>External"]
    end

    %% Protocol-labeled arrows
    FE -->|HTTPS / REST / JSON<br/>Axios + Bearer JWT| BE
    FE -->|"Leaflet map tiles + CSS<br/>HTTPS (tile.openstreetmap.org, unpkg.com)"| OSM
    FE -->|Browser redirect + callback<br/>sandbox.vnpayment.vn + /orders/vnpay-return| VNPay
    BE -->|asyncpg / SQLAlchemy 2.0| DB
    BE -->|"Redis client (SET NX EX / Lua)"| CACHE
    BE -->|google-genai SDK<br/>REST over HTTPS| Gemini
    BE <-->|Redirect & IPN Webhook<br/>HMAC-SHA512 verify| VNPay
```

#### Container Descriptions

**Frontend (Next.js 14 + React 18)** — Port 3000
- Next.js 14 App Router PWA; server components by default, `'use client'` only where interactive state, hooks, or browser APIs are needed.
- Owns routing/navigation (`Navbar`, `BottomNavigation`), session state (TanStack React Query), and domain UI (Radar map, `DishCard`, `OrderModal`, QR viewer).
- Calls backend exclusively via `@/lib/api-client` (axios with base URL `NEXT_PUBLIC_API_BASE_URL`, auto Bearer token, 401 refresh retry); redirects browser to VNPay sandbox and fetches map tiles directly from OpenStreetMap.

**Backend API (FastAPI + Uvicorn)** — Port 8000
- Factory `create_app()` in `backend/app/main.py`; 3-tier Clean Architecture: Router → Service → Repository.
- Registers all v1 routers in `backend/app/api/v1/router.py` (`auth`, `users`, `stores`, `menu`, `dishes`, `orders`, `payments`, `reviews`, `gamification`, `quick_post`, `recommendations`).
- JWT dual-token auth + RBAC (`require_roles`), CORS, global exception handlers, `/health` liveness probe.

**PostgreSQL 16 + PostGIS 3.4** — Port 5432 (`docker-compose` service `postgres`)
- Relational store for all domain entities (`users`, `stores`, `menu_items`, `dishes`, `orders`, `reviews`, `gamification`, `interactions`).
- Spatial data via `Geometry(POINT, srid=4326)` + GIST index for Radar `ST_DWithin` queries; portable `JSON_TYPE` for SQLite test fallback.

**Redis 7** — Port 6379 (`docker-compose` service `redis`)
- Distributed inventory lock (`SET NX EX` + Lua compare-and-delete) and single-use QR nonce tracking (24h TTL).
- Safe degradation: if Redis is unavailable, DB atomic update remains the backstop (Guardrail #4).

**VNPay Payment Gateway** — External (sandbox)
- Browser redirects to `sandbox.vnpayment.vn` for checkout and returns to `/orders/vnpay-return` (with backward-compatible alias `/payment/vnpay-return`).
- Backend generates signed payment URLs with HMAC-SHA512 and processes idempotent IPN webhook callbacks at `GET /api/v1/payments/vnpay/ipn` via Redis/DB duplicate guards.

**Google Gemini 2.5 Flash** — External (Google AI Studio)
- GenAI client via `google-genai` SDK with Pydantic Structured Output (`QuickPostExtractionResponse`).
- Used for Quick-Post dish extraction and recommendation justification; allergen safety enforced by hard SQL filter before AI sees data (Guardrail #7).

**OpenStreetMap Tile Server** — External (`tile.openstreetmap.org` & `unpkg.com`)
- Serves raster map tiles (`tile.openstreetmap.org`) and Leaflet stylesheet assets (`unpkg.com`) directly to the Frontend browser over HTTPS to render the interactive Radar discovery map.

### C4 Level 3 - Frontend Component Diagram

```mermaid
flowchart TD
    %% Level 3 Frontend Components
    subgraph Router["Routing & Navigation"]
        R1["Next.js App Router<br/>src/app/ (leaf routes: /, /login, /register, /orders, /orders/vnpay-return, /payment, /payment/vnpay-return, /store/onboard, /store/verify-qr, /admin, /green-points, /store/menu, /store/dishes)"]
        R2["Navbar + BottomNavigation<br/>src/components/ui/"]
    end

    subgraph Auth["Auth & Session Provider"]
        A1["QueryProvider (TanStack React Query)<br/>src/providers/QueryProvider.tsx"]
        A2["api-client (axios + JWT interceptors)<br/>src/lib/api-client.ts"]
        A3["Auth guards / login & register pages<br/>src/app/login, src/app/register"]
    end

    subgraph API["API Client Layer (Services)"]
        S1["Domain service modules<br/>src/services/* (discovery, order, payment, store, dish, review, menu...)"]
        S2["Shared DTO types<br/>src/types/api.ts"]
    end

    subgraph State["State Store"]
        ST1["TanStack React Query cache<br/>server state (stores, dishes, orders)"]
        ST2["React local state + hooks<br/>src/hooks/useGeolocation.ts, useState/useCallback"]
    end

    subgraph Radar["Radar & Discovery Module"]
        M1["Home page (Radar view)<br/>src/app/page.tsx"]
        M2["DynamicRadarMap (Leaflet)<br/>src/components/radar/DynamicRadarMap.tsx"]
        M3["DishCard + OrderModal<br/>src/components/DishCard.tsx, OrderModal.tsx"]
    end

    subgraph Orders["Order & Payment Module"]
        O1["Order flow (place, cancel, history)<br/>src/app/orders, src/app/payment"]
        O2["QR viewer & verification<br/>src/app/store/verify-qr, qrcode.react"]
        O3["VNPay redirect + return<br/>src/app/payment, NEXT_PUBLIC_* env"]
    end

    %% Intra-component relationships
    R1 --> R2
    A1 --> A2
    S1 --> S2
    ST1 --> ST2
    M1 --> M2
    M1 --> M3
    O1 --> O2

    %% Cross-component relationships
    R1 -->|route guards / session| A1
    A2 -->|base client| S1
    S1 -->|REST + React Query| ST1
    M1 -->|geolocation + nearby dishes| S1
    M3 -->|place order / pay| O1
    O1 -->|VNPay QR / verify-qr| O2
```

#### Frontend Component Descriptions

**Routing & Navigation** — `src/app/`, `src/components/ui/`
- Next.js 14 App Router with leaf routes directly under `src/app/` (`/`, `/login`, `/register`, `/orders`, `/payment`, `/payment/vnpay-return`, `/store/onboard`, `/store/verify-qr`, `/store/menu`, `/store/dishes`, `/admin`, `/green-points`).
- `Navbar` and `BottomNavigation` provide shell navigation; `RootLayout` wraps everything in `QueryProvider`.

**Auth & Session Provider** — `src/providers/QueryProvider.tsx`, `src/lib/api-client.ts`, `src/app/login`, `src/app/register`
- `QueryProvider` (TanStack React Query v5) sits at root layout and manages server-state cache.
- `api-client` axios instance attaches Bearer token from `localStorage` and auto-retries 401s via `/auth/refresh`; login/register pages handle credential submission.

**API Client Layer (Services)** — `src/services/*`, `src/types/api.ts`
- Thin domain service modules (`discovery.service.ts`, `order.service.ts`, `payment.service.ts`, `store.service.ts`, `dish.service.ts`, `review.service.ts`, `gamification.service.ts`, `radar.service.ts`, `auth.service.ts`, `menu.service.ts`) wrap axios calls.
- Shared TypeScript DTOs in `src/types/api.ts` keep request/response shapes in sync with backend Pydantic schemas.

**State Store** — TanStack React Query + `src/hooks/useGeolocation.ts`
- React Query caches stores/dishes/orders with background refetch; local React state (`useState`, `useCallback`, `useMemo`) handles UI filters (radius, category, search).
- `useGeolocation` is the shared hook for GPS coordinates driving Radar queries.

**Radar & Discovery Module** — `src/app/page.tsx`, `src/components/radar/DynamicRadarMap.tsx`, `src/components/DishCard.tsx`, `src/components/OrderModal.tsx`
- Home page fetches nearby stores via `discoveryService.getNearbyStores`, maps to dishes, renders a split list/map view with category/radius/search filters.
- `DynamicRadarMap` is a lazy-loaded Leaflet map (`react-leaflet`) showing dish markers; `OrderModal` opens the place-order flow.

**Order & Payment Module** — `src/app/orders`, `src/app/payment`, `src/app/store/verify-qr`
- Handles order placement, order history, cancellation, and VNPay payment redirect/return.
- QR viewer (`qrcode.react`) for consumer pickup token; store-side verification page (`html5-qrcode`) scans customer QR.

### C4 Level 3 - Backend Component Diagram

ML/GenAI inference executes within the FastAPI backend process (calling Google Gemini 2.5 Flash via the `google-genai` SDK) rather than running as a separate standalone container, so it is modeled as an internal component below.

```mermaid
flowchart TD
    %% Level 3 Backend Components
    subgraph Router["API Router / Gateway Layer"]
        R1["FastAPI app factory + CORS + exception handlers<br/>backend/app/main.py"]
        R2["v1 Router aggregation<br/>backend/app/api/v1/router.py"]
    end

    subgraph Auth["Auth Middleware & Security"]
        A1["JWT dual-token (access/refresh) + passlib bcrypt<br/>backend/app/core/security.py"]
        A2["RBAC dependencies (require_roles)<br/>backend/app/api/deps.py"]
    end

    subgraph Services["Core Business Services"]
        S1["Order, Payment, QR, Discovery, Dish, Menu, Store<br/>backend/app/services/*_service.py"]
        S2["Review, Gamification, QuickPost, AllergenHardFilter<br/>backend/app/services/*_service.py"]
    end

    subgraph ML["ML Inference / GenAI Client"]
        M1["google-genai SDK → Gemini 2.5 Flash (external)<br/>backend/app/services/quick_post_service.py, recommendation_service.py"]
        M2["Pydantic Structured Output + Allergen Hard Filter (SQL)<br/>backend/app/schemas/nlp.py, allergen_filter_service.py"]
    end

    subgraph Data["Data Access / ORM Layer"]
        D1["SQLAlchemy 2.0 AsyncSession + engine<br/>backend/app/db/session.py"]
        D2["Repositories (CRUD + atomic update + PostGIS)<br/>backend/app/repositories/*_repo.py"]
    end

    subgraph External["External Integrations"]
        E1["Redis distributed lock + QR nonce (24h TTL)<br/>backend/app/core/redis.py"]
        E2["VNPay HMAC-SHA512 IPN webhook<br/>backend/app/api/v1/endpoints/payments.py"]
    end

    %% Intra-component relationships
    R1 --> R2
    A1 --> A2
    S1 --> S2
    M1 --> M2
    D1 --> D2

    %% Cross-component relationships
    R2 -->|auth guard| A2
    R2 -->|delegates business logic| S1
    S1 -->|queries & atomic updates| D2
    S1 -->|GenAI / recommendations| M1
    M1 -->|"hard allergen filter (SQL)"| D2
    S1 -->|Redis lock / VNPay webhook| E1
    S1 -->|VNPay IPN verify| E2
    D2 -->|PostgreSQL + PostGIS| DB_Cache["PostgreSQL + Redis Containers"]
```

#### Backend Component Descriptions

**API Router / Gateway Layer** — `backend/app/main.py`, `backend/app/api/v1/router.py`
- `create_app()` factory registers CORS, global exception handlers, `/health` probe, and lifespan hook; aggregates all v1 endpoint routers under `/api/v1`.
- Pure HTTP concerns only: request/response, RBAC via dependencies, Pydantic v2 validation — no SQL here.

**Auth Middleware & Security** — `backend/app/core/security.py`, `backend/app/api/deps.py`
- JWT HS256 dual-token (access + refresh) with `python-jose` and `passlib[bcrypt]` password hashing.
- Role-based access control dependencies (`require_roles(["CONSUMER"])` / `["STORE_PARTNER"]` / `["ADMIN"]`) and current-user resolvers.

**Core Business Services** — `backend/app/services/*_service.py`
- Class-based services (`OrderService`, `PaymentService`, `QRService`, `DiscoveryService`, `DishService`, `MenuService`, `StoreService`, `ReviewService`, `GamificationService`, `QuickPostService`) coordinate business rules.
- Rule-based time-shift discount engine (Original price / Rescue price / Clearance price), HMAC-SHA256 QR signing with anti-replay, VNPay payment orchestration.

**ML Inference / GenAI Client** — `backend/app/services/quick_post_service.py`, `recommendation_service.py`, `backend/app/schemas/nlp.py`
- Calls Google Gemini 2.5 Flash via `google-genai` SDK with Structured Output; runs inside the FastAPI process (not a separate container).
- Allergen Hard Filter (`AllergenHardFilterService`) excludes user allergens at SQL level before AI output is returned (Guardrail #7).

**Data Access / ORM Layer** — `backend/app/db/session.py`, `backend/app/repositories/*_repo.py`
- SQLAlchemy 2.0 `AsyncSession` engine (`asyncpg` for Postgres, `aiosqlite` for SQLite test fallback).
- Repositories encapsulate all SQL, including PostGIS `ST_DWithin` spatial queries and `atomic_decrement_quantity` anti-overselling updates.

**External Integrations** — `backend/app/core/redis.py`, `backend/app/api/v1/endpoints/payments.py`
- Redis async client with distributed lock (`SET NX EX` + Lua compare-and-delete); degrades safely if Redis is down.
- VNPay IPN webhook with HMAC-SHA512 signature verification and idempotent duplicate-guard.

---

## D - Deployment Diagram
> **Performed by:** Phùng Quốc Huy | **Reviewed by:** Đặng Trọng Phúc | **Edited by:** Võ Ngọc Thịnh

### 1. Deployment Overview

At the PA4 milestone, the **EcoBite Platform** runs in a **local containerized hybrid environment**:

- The **Frontend** (Next.js 14 + React 18) and **Backend API** (FastAPI + Uvicorn) run as separate local host processes (logical nodes) so developers and evaluators can inspect logs, use hot-reload, and run full-stack test suites directly. The backend also includes a production-ready container specification (`backend/Dockerfile`, based on `python:3.11-slim`).
- The **Database Server** (PostgreSQL 16 + PostGIS 3.4) and **Cache Server** (Redis 7) run as isolated Docker containers orchestrated via `docker-compose.yml` on a dedicated bridge network (`ecobite_network`) with named persistent volumes.
- Following the PA4 deployment guidelines, each container defined in **Section C (C4 Level 2)** is mapped onto its own dedicated logical, containerized, or external cloud infrastructure node below.

**Test Fallback Note:** Automated backend tests (`pytest`) use an in-memory `sqlite+aiosqlite` database configured in `backend/tests/conftest.py`. All runtime spatial queries (`ST_DWithin`, `ST_Distance`) and demo persistence target the Dockerized PostgreSQL 16 + PostGIS 3.4 node.

### 2. Deployment Diagram (Mermaid)

```mermaid
flowchart TB
    subgraph ClientNode["«device» Client Device (Desktop / Mobile Web Browser)"]
        Browser["<b>EcoBite Web / PWA Client</b><br/>React 18 UI, Leaflet 1.9, qrcode.react, html5-qrcode<br/>Browser Geolocation, Camera & Mic APIs<br/>JWT Session Storage (localStorage)"]
    end

    subgraph LocalHost["«host» Local Machine (Development & Demo Runtime)"]
        subgraph WebNode["«execution environment» Web Server Node (Node.js >= 18)"]
            FE["<b>Frontend</b><br/>[Container: Next.js 14 + React 18]<br/>Port 3000 (next dev / next start)"]
        end
        subgraph AppNode["«execution environment» Application Server Node (Python 3.11 / Uvicorn)"]
            BE["<b>Backend API</b><br/>[Container: FastAPI + Uvicorn]<br/>Port 8000 (containerizable via backend/Dockerfile)<br/>In-process google-genai SDK & Alembic CLI"]
        end
        subgraph DockerEngine["«container runtime» Docker Engine (docker-compose.yml — ecobite_network)"]
            subgraph DBNode["«docker container» Database Server Node (ecobite_postgres)"]
                DB[("<b>PostgreSQL 16 + PostGIS 3.4</b><br/>[Image: postgis/postgis:16-3.4-alpine]<br/>Port 5432")]
                PGVol[("Volume:<br/>ecobite_postgres_data")]
                DB --- PGVol
            end
            subgraph CacheNode["«docker container» Cache Server Node (ecobite_redis)"]
                CACHE[("<b>Redis 7</b><br/>[Image: redis:7-alpine, AOF enabled]<br/>Port 6379")]
                RedisVol[("Volume:<br/>ecobite_redis_data")]
                CACHE --- RedisVol
            end
        end
    end

    subgraph ExternalCloud["«cloud service» External Cloud Services (Third-Party APIs)"]
        VNPay["<b>VNPay Payment Gateway</b><br/>[Cloud: sandbox.vnpayment.vn]<br/>Checkout Redirect & HMAC-SHA512 IPN"]
        Gemini["<b>Google Gemini 2.5 Flash</b><br/>[Cloud: Google AI Studio API]<br/>Structured Output & Multimodal Audio"]
        OSM["<b>OpenStreetMap Tile Server</b><br/>[Cloud: tile.openstreetmap.org]<br/>Map Tiles & Leaflet CSS (unpkg.com)"]
    end

    Browser -->|"HTTP / HTTPS (Port 3000)<br/>SSR HTML & JS/CSS Bundles"| FE
    Browser -->|"HTTP / HTTPS REST + JSON (Port 8000)<br/>Axios (@/lib/api-client) + Bearer JWT"| BE
    Browser -->|"HTTPS (Port 443)<br/>Payment Checkout & Return URL"| VNPay
    Browser -->|"HTTPS (Port 443)<br/>Map Tiles & Stylesheet"| OSM
    BE -->|"TCP / PostgreSQL Wire (Port 5432)<br/>SQLAlchemy 2.0 asyncpg / Alembic psycopg2"| DB
    BE -->|"TCP / RESP (Port 6379)<br/>redis.asyncio SET NX EX + Lua Lock"| CACHE
    BE -->|"HTTPS / REST (Port 443)<br/>google-genai SDK (JSON + Audio)"| Gemini
    VNPay -.->|"HTTPS Callback (IPN Webhook)<br/>GET /api/v1/payments/vnpay/ipn (HMAC-SHA512)"| BE

    classDef client fill:#08427b,stroke:#052e56,color:#fff
    classDef app fill:#1168bd,stroke:#0b4884,color:#fff
    classDef data fill:#1f6f50,stroke:#144d37,color:#fff
    classDef vol fill:#eef7f3,stroke:#1f6f50,color:#144d37
    classDef external fill:#666666,stroke:#444444,color:#fff
    class Browser client
    class FE,BE app
    class DB,CACHE data
    class PGVol,RedisVol vol
    class VNPay,Gemini,OSM external
```

### 3. Infrastructure Node Descriptions

#### 3.1 Client Device Node (`«device»` Desktop / Mobile Web Browser)

- **Hardware / Cloud Service Used:** End-user desktop computer or mobile device running a modern Chromium/WebKit/Gecko web browser with PWA support.
- **Containers / Components Running:** Hydrated React 18 client application served by Next.js, TanStack React Query v5 client cache, Leaflet 1.9 interactive radar map (`RadarMap.tsx`), consumer pickup QR renderer (`qrcode.react`), store-side camera QR scanner (`html5-qrcode`), browser native APIs (Geolocation, Camera, Microphone), and JWT access/refresh token storage (`localStorage`).
- **Communication Protocols:**
  - HTTP/HTTPS (Port 3000) to the **Web Server Node** to load App Router pages and static assets.
  - HTTP/HTTPS (REST / JSON, Port 8000) directly to the **Application Server Node** via Axios (`@/lib/api-client`) with `Authorization: Bearer <JWT>` headers and automatic 401 token refresh.
  - HTTPS (Port 443) to **VNPay Payment Gateway** (`sandbox.vnpayment.vn`) for checkout redirection and return to `/payment/vnpay-return`.
  - HTTPS (Port 443) to **OpenStreetMap Tile Server** (`https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`) and `unpkg.com` for map tiles and Leaflet CSS.

#### 3.2 Web Server Node (`«execution environment»` Local Host — Node.js)

- **Hardware / Cloud Service Used:** Local machine running Node.js (`>= 18.17.0`, `npm >= 9.0.0`) via `npm run dev` (`next dev -p 3000`) or `npm run start` (`next start -p 3000`).
- **Containers / Components Running:** **Frontend** container (Next.js 14 + React 18, TypeScript strict mode, Tailwind CSS) hosting App Router routes (`/`, `/login`, `/register`, `/orders`, `/orders/vnpay-return`, `/payment/vnpay-return`, `/green-points`, `/store/onboard`, `/store/menu`, `/store/dishes`, `/store/verify-qr`, `/admin`).
- **Communication Protocols:** Serves SSR HTML, React Server Component payloads, and static JS/CSS bundles over HTTP/HTTPS on **TCP Port 3000** to the Client Device Node. Backend API endpoints are configured via `NEXT_PUBLIC_API_BASE_URL` (default `http://localhost:8000/api/v1`).

#### 3.3 Application Server Node (`«execution environment»` Local Host — Python 3.11 / Uvicorn)

- **Hardware / Cloud Service Used:** Local machine running Python 3.11 virtual environment with Uvicorn ASGI server (`uvicorn app.main:app --port 8000`). A container image specification is also provided in `backend/Dockerfile` (`python:3.11-slim`, exposing port 8000) for containerized deployment.
- **Containers / Components Running:** **Backend API** container (FastAPI 0.111 + Uvicorn 0.30) structured in 3 layers (Router → Service → Repository), including JWT HS256 / RBAC middleware, CORS middleware (`CORS_ORIGINS`), deterministic time-shift discount engine, HMAC-SHA256 dynamic QR signer, VNPay HMAC-SHA512 handler, **in-process GenAI client (`google-genai` SDK)** with SQL-level Allergen Hard Filter, and **Alembic** migration tooling.
- **Communication Protocols:**
  - Accepts HTTP/HTTPS (REST / JSON and `multipart/form-data` for audio upload) on **TCP Port 8000** under `/api/v1/*` and `/health`.
  - Connects to the **Database Server Node** over TCP (Port 5432, PostgreSQL wire protocol via `asyncpg` at runtime and `psycopg2` for Alembic migrations).
  - Connects to the **Cache Server Node** over TCP (Port 6379, Redis RESP protocol via `redis.asyncio`).
  - Calls **Google Gemini 2.5 Flash** over outbound HTTPS (Port 443) using the `google-genai` SDK.
  - Receives HTTPS IPN callbacks from **VNPay** at `GET /api/v1/payments/vnpay/ipn` (in local development, requires a public tunnel or simulated IPN call; client return verification is handled via `GET /api/v1/payments/vnpay/return`).

#### 3.4 Database Server Node (`«docker container»` Docker Compose — `ecobite_postgres`)

- **Hardware / Cloud Service Used:** Local Docker Engine container managed by `docker-compose.yml` (service: `postgres`, `container_name: ecobite_postgres`, `restart: unless-stopped`), attached to Docker bridge network `ecobite_network` with persistent named volume `ecobite_postgres_data` mounted at `/var/lib/postgresql/data` and `pg_isready` healthchecks.
- **Containers / Components Running:** **PostgreSQL 16 + PostGIS 3.4** (image: `postgis/postgis:16-3.4-alpine`), storing all 13 domain tables (`users`, `user_preferences`, `stores`, `menu_items`, `dishes`, `orders`, `qr_tokens`, `payment_transactions`, `reviews`, `notifications`, `green_points_ledger`, `vouchers`, `user_vouchers`), spatial `Geometry(POINT, srid=4326)` columns with GIST indexes for Radar `ST_DWithin` / `ST_Distance` queries, and atomic inventory update transactions (`atomic_decrement_quantity`).
- **Communication Protocols:** Listens on **TCP Port 5432** (PostgreSQL wire protocol), accessed exclusively by the **Application Server Node** via `DATABASE_URL` (`postgresql+asyncpg://...`).

#### 3.5 Cache Server Node (`«docker container»` Docker Compose — `ecobite_redis`)

- **Hardware / Cloud Service Used:** Local Docker Engine container managed by `docker-compose.yml` (service: `redis`, `container_name: ecobite_redis`, `restart: unless-stopped`), attached to Docker bridge network `ecobite_network` with append-only persistence (`--appendonly yes`), named volume `ecobite_redis_data` mounted at `/data`, and `redis-cli ping` healthchecks.
- **Containers / Components Running:** **Redis 7** (image: `redis:7-alpine`), providing distributed inventory locks (`SET NX EX` with atomic Lua compare-and-delete release), VNPay IPN idempotency coordination, and single-use QR nonce tracking (24-hour TTL).
- **Communication Protocols:** Listens on **TCP Port 6379** (Redis RESP protocol), accessed by the **Application Server Node** via `REDIS_URL`. If Redis is unreachable, `backend/app/core/redis.py` degrades gracefully and falls back to PostgreSQL atomic row updates as the correctness backstop.

#### 3.6 External Cloud Services (`«cloud service»` Third-Party Managed APIs)

- **Hardware / Cloud Service Used:** Managed third-party cloud infrastructure hosted externally outside EcoBite's local host and Docker network:
  1. **VNPay Sandbox Cloud** (`https://sandbox.vnpayment.vn/paymentv2/vpcpay.html`)
  2. **Google AI Studio / Google Cloud** (Gemini API — model `gemini-2.5-flash`)
  3. **OpenStreetMap Tile Infrastructure** (`https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png`) and `unpkg.com` CDN
- **Containers / Components Running:** External SaaS endpoints for VNPay checkout & IPN notifications, Google Gemini 2.5 Flash multimodal/structured inference, and public raster map tile serving.
- **Communication Protocols:** All interactions occur over **HTTPS (TLS over TCP Port 443)**:
  - **VNPay:** Browser redirect for checkout + HMAC-SHA512 signed query parameters for return URL and server-to-server IPN webhook (`GET /api/v1/payments/vnpay/ipn`).
  - **Google Gemini 2.5 Flash:** Authenticated REST API calls (`google-genai` SDK with `GEMINI_TEST_API` / `GEMINI_DEMO_API` and 15-second timeout) exchanging JSON schemas and multimodal audio.
  - **OpenStreetMap:** Public HTTPS GET requests from the browser's Leaflet instance for map tiles.

### 4. Inter-Node Communication Summary

| Source Node | Target Node | Protocol & Port | Purpose & Security Controls |
| :--- | :--- | :--- | :--- |
| Client Device | Web Server Node | HTTP/HTTPS, TCP 3000 | Next.js App Router pages, static JS/CSS bundles |
| Client Device | Application Server Node | HTTP/HTTPS (REST/JSON), TCP 8000 | Platform API (`/api/v1/*`); Bearer JWT (HS256), CORS whitelist, RBAC |
| Client Device | VNPay Cloud | HTTPS, TCP 443 | Checkout redirect (VNPAY-QR) and return callback to `/orders/vnpay-return` (`/payment/vnpay-return`) |
| Client Device | OpenStreetMap Tile Server | HTTPS, TCP 443 | Radar base map tiles (Leaflet 1.9) |
| Application Server Node | Database Server Node | TCP (PostgreSQL wire), Port 5432 | Async ORM (`asyncpg`), PostGIS spatial queries, atomic stock updates, Alembic (`psycopg2`) |
| Application Server Node | Cache Server Node | TCP (RESP), Port 6379 | Distributed lock (`SET NX EX` + Lua), QR nonce TTL; graceful fallback to DB |
| Application Server Node | Google Gemini Cloud | HTTPS (REST/JSON + Audio), TCP 443 | Quick-Post NLP & recommendation justifications; SQL allergen hard-filter runs prior to AI call |
| VNPay Cloud | Application Server Node | HTTPS (GET webhook), TCP 443/8000 | Server-to-server IPN (`GET /api/v1/payments/vnpay/ipn`); HMAC-SHA512 signature + idempotency |

---

## E - Implement 2 Functional Groups using Spec Kit
> **Performed by:** Phùng Quốc Huy (Functional Group 1), Võ Ngọc Thịnh (Functional Group 2) | **Reviewed by:** Đặng Trọng Phúc, Đàng Thế Tony | **Edited by:** Phùng Quốc Huy

- **Project:** EcoBite Platform — Surplus Food Rescue & Sustainability Marketplace
- **Branch:** `dev` (Release `v0.3` / PA4)
- **Spec-Driven Workflow:** Spec Kit (`1.2.1`) governed by `.specify/memory/constitution.md` (`v1.2.0`)

### E1. Functional Group 1: Verified Reviews, Green Points Wallet & Atomic Voucher Redemption (`005-reviews-gamification-vouchers`)

#### 1.1 Overview & End-to-End Business Flow

Building on the PA3 baseline (`001-rescue-discovery-order-qr`), this functional group delivers **Feature 8** end-to-end across Database (PostgreSQL 16 + SQLAlchemy 2.0), Backend (FastAPI 3-Tier Router → Service → Repository), and Frontend (Next.js 14 App Router + TanStack React Query) using the complete **Spec Kit** workflow:

**QR Pickup Completion (`COMPLETED`) → Automatic Green Points & CO₂ Accrual → Verified 1–5 Star Review & Store Rating Aggregation → Green Points Wallet & Rule-Based Eco Rank → Atomic Point-to-Voucher Redemption & Ledger Audit**

#### 1.2 Full-Stack Implementation Breakdown

| Capability | Database Layer (PostgreSQL / ORM) | Backend API & Service Layer (FastAPI) | Frontend UI & Service Layer (Next.js 14) | Key Invariants & Security |
| :--- | :--- | :--- | :--- | :--- |
| **Verified Post-Pickup Reviews (F8A)** | `reviews` (`UNIQUE(order_id)`, `CHECK` rating 1..5), `stores.rating_avg` & `stores.rating_count` (`app/models/interaction.py`, `store.py`) | `POST /api/v1/orders/{order_id}/review` (`201 Created`, `CONSUMER`), `GET /api/v1/stores/{store_id}/reviews` (public paginated) in `reviews.py`, `ReviewService`, `ReviewRepository` | `ReviewModal` inside `/orders` (`frontend/src/app/orders/page.tsx`) with 1–5 star selector, quick feedback tags, comment input, and `reviewService` (`src/services/review.service.ts`) | Strictly restricted to `CONSUMER` owners of `COMPLETED` orders; single-transaction store rating recalculation; DB + service `409 Conflict` duplicate guard |
| **Green Points Wallet & CO₂ Impact (F8B)** | `users.green_points_balance`, `green_points_ledger` (`PointActionType`: `ORDER_RESCUE`, `VOUCHER_REDEEM`, `SYSTEM_BONUS`), `orders` (`app/models/gamification.py`) | `GET /api/v1/green-points/me` (`CONSUMER`, newest-first ledger) in `gamification.py`, `GamificationService`, `GamificationRepository` | Dedicated `/green-points` Consumer dashboard (`frontend/src/app/green-points/page.tsx`) with 4 KPI cards (Points Balance, Eco Rank, CO₂ Saved, Meals Rescued) and **Lịch sử điểm** tab via `gamificationService` | Aggregates `total_co2_saved_kg` and `total_meals_saved` exclusively from `COMPLETED` orders; deterministic 4-tier Eco Rank preserved via lifetime rescued CO₂ even after spending points |
| **Voucher Catalog & Atomic Redemption (F8B)** | `vouchers` (`code`, `discount_amount`, `points_required`, `min_order_amount`, `expires_at`, `is_active`), `user_vouchers` (`is_used`, `claimed_at`) | `GET /api/v1/vouchers` (public, active & unexpired), `GET /api/v1/vouchers/me` (`CONSUMER`), `POST /api/v1/vouchers/{voucher_id}/redeem` (`CONSUMER`, `200 OK`) | **Đổi Voucher** catalog tab (auto-disables unaffordable vouchers) & **Voucher của tôi** tab (one-click code copy + usage status) with React Query auto-invalidation | Atomic SQL deduction (`WHERE green_points_balance >= :cost RETURNING green_points_balance`) + Redis `distributed_lock` (safe DB fallback); single-transaction ledger + `UserVoucher` creation with full rollback on error; `409` on insufficient points and `400` on expired/inactive vouchers |
| **Deterministic Demo Seed Data** | Consistent seeded consumers, completed orders, verified reviews, active vouchers (`ECOBITE10K`, `GREENHERO20K`, `ECO25K`, `ECO50K`), and ledger entries | `python -m app.db.seed` (`backend/app/db/seed.py`) | Immediately playable across `/orders` and `/green-points` with `consumer.huy@ecobite.vn`, `consumer.an@ecobite.vn`, and `consumer.bich@ecobite.vn` | Seeded `balance_after` ledger snapshots match live `User.green_points_balance` (verified by automated integration test) |

#### 1.3 Spec Kit Artifacts (`specs/005-reviews-gamification-vouchers/`)

- **Project Constitution:** `.specify/memory/constitution.md`
- **Specification & Requirements Checklist:** `specs/005-reviews-gamification-vouchers/spec.md`, `specs/005-reviews-gamification-vouchers/checklists/requirements.md`
- **Technical Plan & Research:** `specs/005-reviews-gamification-vouchers/plan.md`, `specs/005-reviews-gamification-vouchers/research.md`
- **Data Model & API Contracts:** `specs/005-reviews-gamification-vouchers/data-model.md`, `specs/005-reviews-gamification-vouchers/contracts/api-contracts.md`
- **Task Plan & Validation Quickstart:** `specs/005-reviews-gamification-vouchers/tasks.md`, `specs/005-reviews-gamification-vouchers/quickstart.md`

#### 1.4 Generated Automated Tests & Verification (Functional Group 1)

| Scope | Test Files / Command | Verified Result |
| :--- | :--- | :--- |
| Backend Unit — Reviews | `backend/tests/unit/test_review_repo.py`, `backend/tests/unit/test_review_service.py` | Passed (RBAC, ownership, `COMPLETED`-only, `UNIQUE(order_id)` & `409` race guard, store rating avg) |
| Backend Integration — Reviews | `backend/tests/integration/test_api_reviews.py` | Passed (`POST /orders/{id}/review`, `GET /stores/{id}/reviews`) |
| Backend Unit — Gamification & Vouchers | `backend/tests/unit/test_gamification_service.py` | Passed (4-tier Eco Rank, CO₂ rank preservation, atomic deduction, expiry boundary, rollback, Redis lock) |
| Backend Integration — Gamification & Seed | `backend/tests/integration/test_api_gamification.py` | Passed (E2E `/green-points/me`, `/vouchers`, `/vouchers/me`, `/vouchers/{id}/redeem`, `400`/`401`/`403`/`404`/`409`, `seed_data()` consistency) |
| **Total Group 1 Backend Pytest** | `pytest tests/unit/test_review_*.py tests/integration/test_api_reviews.py tests/unit/test_gamification_service.py tests/integration/test_api_gamification.py -q` | **54 passed**, 0 failed |
| Backend Lint & Format | `ruff check app/` & `ruff format --check app/` | Passed (0 findings; 75 files formatted) |
| Frontend ESLint | `npm run lint` (`next lint`) | Passed (0 warnings or errors) |
| Frontend Generated Vitest Suites | `frontend/__tests__/services/gamification.service.test.ts` (3 cases), `frontend/__tests__/services/review.service.test.ts` (2 cases) | **5 dedicated service unit test cases** generated |

#### 1.5 Video Demo — Functional Group 1 (YouTube)

- **YouTube Demo Link:** [Watch Demo Video — Functional Group 1 (YouTube)](https://youtu.be/DcoSvH6oAkw)
- **Demo Accounts Used (Password: `Password123!`):** `consumer.huy@ecobite.vn` (350 pts, unreviewed `COMPLETED` order), `consumer.an@ecobite.vn` (180 pts, already-reviewed `COMPLETED` order), `consumer.bich@ecobite.vn` (90 pts, insufficient-points guard).

**Narrated Demo Walkthrough Outline:**
1. **Verified Review Submission (`/orders`):** Sign in as `consumer.huy@ecobite.vn`, filter orders to **Hoàn thành** (`COMPLETED`), click **Đánh giá**, select 5 stars + quick tags (*Ngon*, *Đúng giờ*) + comment, submit (`201 Created`), and confirm the toast notifying that store rating has been updated.
2. **Duplicate-Review Prevention (`409 Conflict`):** Attempt to review an already-reviewed completed order (or sign in as `consumer.an@ecobite.vn`) and demonstrate the graceful duplicate-review guard blocking multiple reviews per order.
3. **Green Points Wallet & CO₂ Impact (`/green-points`):** Open **Điểm Xanh & Kho Voucher** to showcase the 4 live KPI cards: **Số dư Điểm Xanh** (`350`), **Danh hiệu hiện tại** (`Chiến Binh Xanh (Eco Hero)`), **CO₂ đã cắt giảm** (`17.50 kg CO₂e`), and **Suất ăn đã giải cứu** (`7`).
4. **Voucher Catalog & Insufficient-Points Guard (Đổi Voucher tab):** Show the 4 active unexpired vouchers sorted by point cost (`ECOBITE10K` 100 pts → `GREENHERO20K` 180 pts → `ECO25K` 250 pts → `ECO50K` 500 pts) and point out that `ECO50K` is automatically disabled (`Chưa đủ điểm`).
5. **Atomic 1-Tap Voucher Redemption & Live Refresh:** Redeem `ECOBITE10K` (`-100 pts`), observe the balance drop immediately from `350` to `250` while retaining the `Chiến Binh Xanh (Eco Hero)` rank, view the newly claimed voucher under **Voucher của tôi** (copy code), and inspect the `-100 điểm` (`VOUCHER_REDEEM`) audit entry under **Lịch sử điểm**.

#### 1.6 Source Code & Submission Repository

- **GitHub Repository:** <https://github.com/pqhuy1807/EcoBite> (Branch: `dev`)
- **Access Note:** The repository is currently set to **private**. Please share your GitHub username or request access so we can grant collaborator permission for grading.
- **Included Spec Kit Artifacts (Group 1):** `.specify/memory/constitution.md`, `specs/005-reviews-gamification-vouchers/*`.
- **Excluded Build / Environment Directories (in `PA4-Group05.zip`):** `frontend/node_modules/`, `frontend/.next/`, `backend/.venv/`, `backend/venv_backend/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.env`, and `ml/weights/*.pt`.

### E2. Functional Group 2: Full-Stack Store KYC Moderation, Base Menu Grounding, Surplus Dish Management & Live PostGIS Radar

#### E2.1 Feature Group Overview & End-to-End Scope

Implemented under the **Spec-Driven Development (Spec Kit)** workflow, Functional Group 2 delivers the complete supply-side onboarding, catalog governance, end-of-shift surplus publishing, and live geospatial discovery pipeline across **Next.js 14 (App Router)**, **FastAPI**, and **PostgreSQL 16 + PostGIS**:

| Component | End-to-End Scope (UI + API/Service + Persistence) | Key Engineering Invariants |
| :--- | :--- | :--- |
| **1. Admin KYC Moderation & Store Access Gate** | • **`/admin`** (`frontend/src/app/admin/page.tsx`): Authenticated `ADMIN` dashboard fetching pending store applications via `GET /api/v1/admin/stores/pending`, opening the attached ATVSTP Food Safety Certificate (`kyc_license_url`), and approving (`APPROVED`) or rejecting (`REJECTED` with mandatory `reject_reason`) via `PATCH /api/v1/admin/stores/{store_id}/review`.<br>• **Live KYC Unlock Gate**: Unapproved stores (`PENDING` / `REJECTED`) are visibly locked on `/store/menu` and `/store/dishes`; once approved by Admin, refreshing the partner portal immediately unlocks catalog management. | • Strict `require_roles(UserRole.ADMIN)` enforcement (`403 Forbidden` for non-admin callers).<br>• Enforces the *KYC Before Selling* invariant across both UI gates and backend services. |
| **2. Store Partner Base Menu Catalog (Menu Grounding)** | • **`/store/menu`** (`frontend/src/app/store/menu/page.tsx`): Authenticates `STORE_PARTNER`, invokes `GET /api/v1/stores/me` to verify `kyc_status === 'APPROVED'`, and provides full CRUD over canonical `menu_items` (`GET /api/v1/stores/{store_id}/menu-items`, `POST /api/v1/stores/{store_id}/menu-items`, `PUT /api/v1/menu-items/{item_id}`, `DELETE /api/v1/menu-items/{item_id}`). | • Enforces `require_store_owner` (`403` on cross-store access) and positive list pricing (`original_price > 0`, `422` otherwise).<br>• Soft deletion (`is_active = false`) preserves historical dish and order references. |
| **3. Surplus Dish Publishing & Live Stock Adjustment** | • **`/store/dishes`** (`frontend/src/app/store/dishes/page.tsx`): Allows approved partners to select canonical items from `menu_items`, specify portion counts, pickup start/end windows, and late-shift clearance windows (`-50%` standard / `-70%` final rush), then publish via `POST /api/v1/dishes` (`GET /api/v1/stores/{store_id}/dishes/active`).<br>• **Direct Inventory Controls**: Clicking `-` / `+` updates `remaining_quantity` in real time via `PATCH /api/v1/dishes/{id}/quantity`. | • **Menu Grounding**: Surplus dishes inherit verified photos, ingredients, and `original_price` from `menu_items`.<br>• Deterministic server-side time-shift pricing (`Asia/Ho_Chi_Minh`, UTC+7) and safe partner stock adjustment (`PATCH /dishes/{id}/quantity`: `422` if `quantity > total_quantity`, conditional SQL `WHERE id = :dish_id AND total_quantity >= :qty` with `409` concurrency conflict guard, and auto-flip to `SOLD_OUT` at `0`). |
| **4. Live PostGIS Radar Synchronization** | • **`/`** (`frontend/src/app/page.tsx`): Connects the interactive Leaflet Radar Map (`DynamicRadarMap` / `RadarMap`) and dish feed directly to `GET /api/v1/stores/nearby`, replacing earlier static mock fixtures.<br>• Supports live radius switching (`1 km`, `3 km`, `5 km`, `10 km`), keyword search, and 5 UI category tabs (`ALL`, `RICE`, `NOODLES`, `BAKERY`, `VEGETARIAN`) so newly published surplus dishes appear immediately on both the map and feed. | • PostGIS `ST_DWithin` / `ST_Distance` spatial filtering and ascending distance sorting over GIST-indexed `stores.location` (`SRID 4326`), with portable SQLite Haversine fallback for automated tests.<br>• Filters strictly for `DishStatus.ACTIVE` dishes (excluding `SOLD_OUT`, `EXPIRED`, and `INACTIVE`) with `remaining_quantity > 0`. |

#### E2.2 Spec Kit (SDD) Artifacts Inventory

All Spec Kit governance files and feature specifications for Functional Group 2 are committed to the repository and packaged inside `PA4-Group05.zip`:

- **Project Constitution (`v1.2.0`, amended 2026-11-20):** `.specify/memory/constitution.md`
- **Spec Kit Templates & Workflow Definitions:** `.specify/templates/`, `.specify/workflows/`
- **Feature Spec Kit Package (`specs/003-auth-kyc-menu-pricing/` & `specs/001-rescue-discovery-order-qr/`):**
  - `specs/003-auth-kyc-menu-pricing/` (`spec.md`, `plan.md`, `tasks.md`, `contracts/api-contracts.md`, `data-model.md`, `research.md`, `quickstart.md`, `checklists/requirements.md`) — covers Admin KYC review (`/admin`), Base Menu Grounding (`/store/menu`), Surplus Dishes & live stock adjustment (`/store/dishes`), and deterministic time-shift pricing.
  - `specs/001-rescue-discovery-order-qr/` (`spec.md`, `plan.md`, `tasks.md`, `contracts/api-contracts.md`, `data-model.md`, `research.md`, `quickstart.md`, `checklists/requirements.md`) — covers Live PostGIS Radar discovery (`/`, `GET /api/v1/stores/nearby`).

#### E2.3 Automated Test & Quality Gate Verification Summary

##### 1. Frontend Quality Gates (`frontend/`)

| Gate Command | Result | Functional Group 2 Coverage & Regression Scope |
| :--- | :--- | :--- |
| `npm test` (`vitest run`) | **PASS** (`exit 0`) | Covers role-based route protection (`AuthGuard.test.tsx` — 3 tests) and role-aware navigation (`/admin`, `/store/menu`, `/store/dishes`, `/` in `Navbar.test.tsx` — 4 tests) within the full workspace suite (`9 test files passed, 35 tests passed`) |
| `npm run lint` (`next lint`) | **PASS** (`exit 0`) | `0` ESLint warnings or errors across `admin/page.tsx`, `store/menu/page.tsx`, `store/dishes/page.tsx`, `page.tsx`, and service modules |
| `npm run type-check` (`tsc --noEmit`) | **PASS** (`exit 0`) | `0` TypeScript strict-mode errors across pages, `store.service.ts`, `menu.service.ts`, `dish.service.ts`, `discovery.service.ts`, and `src/types/api.ts` |
| `npm run build` (`next build`) | **PASS** (`exit 0`) | `15/15` production App Router routes built cleanly, including `/admin`, `/store/menu`, `/store/dishes`, and `/` |

##### 2. Backend Quality Gates (`backend/`)

| Gate Command | Result | Functional Group 2 Coverage & Verification Details |
| :--- | :--- | :--- |
| `ruff check app/` | **PASS** (`exit 0`) | `0` lint findings across 75 backend source files (including `stores.py`, `menu.py`, `dishes.py`, `store_service.py`, `menu_service.py`, `dish_service.py`, and `discovery.py`) |
| `ruff format --check app/` | **PASS** (`exit 0`) | `75` files already formatted (100% compliant) |
| `mypy app/` | **PASS** (`exit 0`) | `Success: no issues found in 75 source files` (verified in Python 3.11 `ecobite` virtual environment) |
| `pytest tests/ -v` | **PASS** (`exit 0`) | **Functional Group 2 Automated Suites (`63 passed` across the 8 files below; `348 passed` across full `pytest tests/ -v` suite):**<br>• `tests/integration/test_api_stores.py` & `tests/unit/test_store_service.py` (Store onboarding, `GET /stores/me`, Admin `PENDING` queue, `APPROVED`/`REJECTED` KYC review & RBAC `403` checks)<br>• `tests/integration/test_api_menu.py` & `tests/unit/test_menu_service.py` (Base menu CRUD, KYC `APPROVED` gate, `require_store_owner` isolation, positive price `422`, soft delete)<br>• `tests/integration/test_api_dishes.py` & `tests/unit/test_dish_service.py` (Menu-grounded surplus publishing, `-50%`/`-70%` time-shift pricing boundaries, conditional quantity updates)<br>• `tests/integration/test_api_discovery.py` & `tests/unit/test_discovery_service.py` (PostGIS/Haversine radius `1–10 km` bounds, ascending distance sorting, backend category filtering, exclusion of `SOLD_OUT` / `EXPIRED`-status items) |

#### E2.4 Video Demo (on YouTube) & Walkthrough Outline

- **YouTube Video Demo Link (Functional Group 2):** <https://youtu.be/NILywFWzqB0>

**Demo Walkthrough Outline (Narrated Full-Stack Walkthrough):**
1. **Admin KYC Review & Store Unlock (`/admin` — `admin/page.tsx`):** Sign in as System Admin (`admin@ecobite.vn`), inspect pending merchant applications (`GET /api/v1/admin/stores/pending`) along with their ATVSTP food-safety certificate links (`kyc_license_url`), and demonstrate rejecting (`REJECTED` with reason) or approving (`APPROVED`) via `PATCH /api/v1/admin/stores/{store_id}/review` — confirming that a previously locked store on `/store/menu` unlocks immediately upon page refresh after approval.
2. **Store Partner Base Menu Management (`/store/menu` — `store/menu/page.tsx`):** Sign in as an approved Store Partner (`merchant.bui@ecobite.vn` or the newly approved partner), verify live store approval via `GET /api/v1/stores/me` (`kyc_status === 'APPROVED'`), and perform Create, Update, and Soft-Delete operations on `menu_items` to establish canonical base prices and imagery (*Menu Grounding*).
3. **Surplus Dish Publishing & Live Inventory Updates (`/store/dishes` — `store/dishes/page.tsx`):** Select a canonical dish from the base menu, configure total surplus portions, pickup window, and automatic `-50%` / `-70%` clearance schedule, publish via `POST /api/v1/dishes`, and click `-` / `+` to adjust `remaining_quantity` live via `PATCH /api/v1/dishes/{id}/quantity`.
4. **Live PostGIS Radar Verification (`/` — `page.tsx`):** Return to the consumer home screen (`GET /api/v1/stores/nearby`), switch search radii (`1 km`, `3 km`, `5 km`, `10 km`) and apply category filters to confirm that the newly published surplus dish renders live on both the interactive Leaflet Radar Map and the dish feed, replacing static mock data.

#### E2.5 Source Code & Packaging Summary (Group 2)

- **Frontend Files:** `frontend/src/app/admin/page.tsx`, `frontend/src/app/store/menu/page.tsx`, `frontend/src/app/store/dishes/page.tsx`, `frontend/src/app/page.tsx`, `frontend/src/services/store.service.ts`, `frontend/src/services/menu.service.ts`, `frontend/src/services/dish.service.ts`, `frontend/src/services/discovery.service.ts`.
- **Backend Files:** `backend/app/api/v1/endpoints/stores.py`, `menu.py`, `dishes.py`; `backend/app/services/store_service.py`, `menu_service.py`, `dish_service.py`, `discovery.py`; `backend/app/repositories/store_repo.py`, `menu_repo.py`, `dish_repo.py`.
- **Included Spec Kit & Automated Test Files:** `.specify/memory/constitution.md`, `.specify/templates/*`, `.specify/workflows/*`, `specs/003-auth-kyc-menu-pricing/*`, `specs/001-rescue-discovery-order-qr/*`, `frontend/__tests__/components/{AuthGuard,Navbar}.test.tsx`, `backend/tests/unit/{test_store_repo,test_store_service,test_menu_service,test_dish_service,test_discovery_service}.py`, and `backend/tests/integration/test_api_{stores,menu,dishes,discovery}.py`.
- **Excluded Build / Environment Directories (in `PA4-Group05.zip`):** `frontend/node_modules/`, `frontend/.next/`, `backend/.venv/`, `backend/venv_backend/`, `backend/ecobite.db`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.hypothesis/`, `.env`, `.env.local`, and `ml/weights/*.pt`.

---

## F - AI Usage Report and Weekly Report
> **Performed by:** Đặng Trọng Phúc, Đàng Thế Tony | **Reviewed by:** Phùng Quốc Huy | **Edited by:** Võ Ngọc Thịnh

### F.1 AI Usage Declaration & Detailed Log

#### F.1.1 Declaration for the PA4 sprint (15/11/2026 – 28/11/2026)

Following the course AI-usage guidelines and the EcoBite Constitution (Principle VIII — *Verifiable Quality & Human Accountability*), **Group 05 declares that AI tools were used during Sprint 4 (PA4)**. Every AI-assisted artefact listed below was reviewed, corrected and reconciled against the actual repository and the course requirements before being adopted. **Each member remains solely responsible for the accuracy, the suitability and the final content of the work attributed to them.** No AI-generated code was merged without a human pull-request review, and no command was reported as passing unless it was actually executed.

The team used two primary AI development environments alongside the product's internal runtime AI:

| Category | Tools & Models used in Sprint 4 | Role in the workflow |
| :--- | :--- | :--- |
| **Antigravity Agentic IDE** *(used by Huy, Thịnh, Tony)* | **Gemini Argon**, **Codex**, **Claude Code** | Spec Kit SDD workflow authoring, full-stack feature implementation (VNPay Checkout, Order Lifecycle, Verified Reviews, Admin/Store Portals), Vitest/Pytest automation and sprint documentation. |
| **OpenCode CLI Agent** *(used by Phúc)* | **GLM 5.3 Flash**, **MiniMax M3.1 Flash**, **DeepSeek V4.1 Flash** | Repository architecture auditing, generating C4 Level 2 Container & Level 3 Component Mermaid diagrams, implementing VNPay payment/IPN backend endpoints and consolidating Sprint 4 AI/Jira reports. |
| **Product-internal AI** | **Google Gemini 2.5 Flash** (`google-genai` SDK) | The product's own runtime AI — powering structured dish extraction (`QuickPostExtractionResponse`) and personalized recommendation justifications with SQL-level allergen hard filtering. |

#### F.1.2 AI Usage Report — Phùng Quốc Huy (24127402)

- **Full name:** Phùng Quốc Huy
- **Student ID:** 24127402
- **Role:** AI & Data Lead — Project Manager (Scrum Master)
- **Reporting period:** 15/11/2026 – 28/11/2026
- **Assigned Sprint 4 Jira issues:** SCRUM-41, SCRUM-43, SCRUM-58, SCRUM-59, SCRUM-60, SCRUM-71

**AI tools and models used:**

| AI tool | Model | Purpose |
| :--- | :--- | :--- |
| Antigravity | Claude Code | Driving Spec Kit workflows (`002`/`003`), expanding seed datasets for vouchers/KYC/ledgers and generating the C4 Deployment Diagram. |
| Antigravity | Codex | Verifying seed data idempotency across new relational tables and auditing pull-request diffs during Sprint 4 merges. |
| Antigravity | Gemini Argon | Drafting Spec Kit specifications/plans, structuring the narrated video demo script and consolidating Sprint 4 documentation. |
| Google Gemini 2.5 Flash (product runtime, `google-genai` SDK) | gemini-2.5-flash | Runtime verification of structured-output extraction and recommendation justification pipelines. |

**AI-assisted work mapped to each Jira issue:**

| Jira issue | AI-assisted work content | Verification performed by the member |
| :--- | :--- | :--- |
| SCRUM-41 — `[PA4-E]` Spec Kit, Full-Stack Store KYC, Menu, Surplus Dishes and Demo Video | Assisted with drafting Spec Kit artifacts (`spec.md`, `plan.md`, `tasks.md`), verifying end-to-end Store KYC/Menu/Surplus flows and structuring the video demo script. | Executed the complete Store KYC, Menu CRUD and Surplus Dish publishing flow end-to-end locally and recorded the narrated walkthrough video personally. |
| SCRUM-43 — `[PA4-D]` Deployment Diagram in Mermaid | Generated the Mermaid Deployment Diagram mapping Frontend, Backend API, PostgreSQL + PostGIS, Redis and external SaaS nodes along with communication protocols. | Audited every container, port and protocol against `docker-compose.yml` and `.env.example`, and rendered the Mermaid diagram to ensure zero syntax errors. |
| SCRUM-58 & SCRUM-60 — `[BE][Data]` Update Seed Data for Vouchers, Store KYC & Ledger | Extended `backend/app/db/seed.py` with realistic fixtures for vouchers, multi-status Store KYC applications and green-point/payment ledger entries. | Executed the seed pipeline multiple times on a clean database to confirm idempotency and referential integrity across all seeded entities. |
| SCRUM-59 & SCRUM-71 — `[PM]` Sprint 4 Management, Spec Kit 002/003, PR Reviews & Documentation | Drafted Spec Kit 002/003 specification packages, PR review checklists and Sprint 4 documentation updates across `dev` branch merges. | Reviewed every pull request line-by-line against the EcoBite Constitution quality gates before merging into `dev` and updating the master PA4 report. |

**Verification and member accountability.** All AI-proposed code, seed scripts and documentation were reviewed line by line, corrected where they diverged from the repository state, and validated through `ruff check app/`, `ruff format --check app/`, `mypy app/` and `pytest tests/ -v`. Every pull request was peer-reviewed before merging into `dev`. The member remains solely responsible for the accuracy and completeness of all assigned deliverables.

#### F.1.3 AI Usage Report — Đặng Trọng Phúc (24127495)

- **Full name:** Đặng Trọng Phúc
- **Student ID:** 24127495
- **Role:** Backend & Architecture Lead
- **Reporting period:** 15/11/2026 – 28/11/2026
- **Assigned Sprint 4 Jira issues:** SCRUM-45, SCRUM-46, SCRUM-49, SCRUM-50, SCRUM-51, SCRUM-52, SCRUM-53, SCRUM-64, SCRUM-65, SCRUM-66

**AI tools and models used:**

| AI tool | Model | Purpose |
| :--- | :--- | :--- |
| OpenCode | GLM 5.3 Flash | Drafting C4 Level 2 & Level 3 architectural descriptions and consolidating the Sprint 4 AI Usage & Jira/Git evidence report. |
| OpenCode | MiniMax M3.1 Flash | Auditing actual frontend/backend source folders to generate accurate Mermaid C4 Container and Component diagrams. |
| OpenCode | DeepSeek V4.1 Flash | Implementing VNPay configuration, `PaymentTransactionRepository`, `PaymentService`, payment endpoints (`payments.py`, `GET /stores/me`), security fixes and unit/integration tests. |

**AI-assisted work mapped to each Jira issue:**

| Jira issue | AI-assisted work content | Verification performed by the member |
| :--- | :--- | :--- |
| SCRUM-45 & SCRUM-46 — `[PA4-C]` C4 Level 2 Container & Level 3 Component Diagrams | Scanned `docker-compose.yml`, `frontend/src/` and `backend/app/` to generate C4 Level 2 Container and Level 3 Frontend/Backend Component Mermaid diagrams and descriptions. | Audited every node, folder path and protocol arrow against the actual codebase and rendered all three Mermaid diagrams to verify clean syntax and 100% code alignment. |
| SCRUM-49 — `[PA4-F]` AI Usage Report, Jira Screenshots and Git Log | Compiled per-member Sprint 4 AI usage declarations, mapped Jira issues (`SCRUM-41` … `SCRUM-71`) and consolidated Git commit history evidence into Section F. | Cross-checked all Jira ticket IDs, assignees and commit counts directly against the exported Jira Sprint 4 boards and `Git_log_commit.txt`. |
| SCRUM-50, SCRUM-51 & SCRUM-52 — `[BE][F6]` VNPay Config, `PaymentTransactionRepository`, `PaymentService` & Endpoints | Generated VNPay sandbox settings, `PaymentTransactionRepository`, HMAC-SHA512 URL signing and idempotent IPN/Return verification in `PaymentService`, plus `payments.py` and `GET /stores/me`. | Verified HMAC-SHA512 signature generation/verification by hand, tested duplicate IPN replay protection and validated HTTP status codes across all endpoints. |
| SCRUM-53, SCRUM-64, SCRUM-65 & SCRUM-66 — `[BE][F6/QA]` VNPay Security Fixes & Unit/Integration Tests | Assisted in patching 6 VNPay logic/security edge cases, fixing 9 failing unit tests in `test_payment_service.py` and adding integration tests for `GET /api/v1/stores/me`. | Executed `pytest tests/unit/test_payment_service.py` and `pytest tests/integration/test_api_stores.py` locally to confirm 100% pass rate and proper role/ownership enforcement. |

**Verification and member accountability.** Every AI-generated endpoint, repository method, security patch and Mermaid diagram produced via OpenCode was manually inspected, tested locally and verified against the automated quality gates (`ruff check app/`, `ruff format --check app/`, `mypy app/`, `pytest tests/ -v`). All pull requests were peer-reviewed prior to merging. The member remains responsible for the accuracy and quality of all assigned deliverables.

#### F.1.4 AI Usage Report — Võ Ngọc Thịnh (24127246)

- **Full name:** Võ Ngọc Thịnh
- **Student ID:** 24127246
- **Role:** Frontend & UI/UX Lead — Scrum Coordinator
- **Reporting period:** 15/11/2026 – 28/11/2026
- **Assigned Sprint 4 Jira issues:** SCRUM-42, SCRUM-44, SCRUM-61, SCRUM-62, SCRUM-63, SCRUM-69, SCRUM-70

**AI tools and models used:**

| AI tool | Model | Purpose |
| :--- | :--- | :--- |
| Antigravity | Gemini Argon | Revising Use-Case specifications (`Changes.md`), structuring Spec Kit artifacts for VNPay Checkout/Order Lifecycle and scripting the demo video. |
| Antigravity | Claude Code | Building the Admin KYC & Store Partner Portals, VNPay Checkout redirect/return pages and Orders page QR lock states. |
| Antigravity | Codex | Configuring Vitest (`vitest.config.ts`), standardizing TypeScript DTOs/API services and resolving `frontend/package.json` key conflicts. |

**AI-assisted work mapped to each Jira issue:**

| Jira issue | AI-assisted work content | Verification performed by the member |
| :--- | :--- | :--- |
| SCRUM-42 — `[PA4-E]` Spec Kit, Full-Stack VNPay Checkout, Order Lifecycle and Demo Video | Assisted with Spec Kit workflow execution (`spec.md`, `plan.md`, `tasks.md`) for VNPay Checkout/Order Lifecycle (`002`/`004`) as well as Store KYC, Base Menu, Surplus Dishes & Live Radar (`003`/`001`, documented as Functional Group 2 in Section E2), and structured the demo narration. | Verified both the VNPay/QR order lifecycle and the full-stack Admin KYC → Store Menu → Surplus Dishes → Live Radar flow end-to-end, and recorded the narrated Group 2 demo video (`https://youtu.be/NILywFWzqB0`). |
| SCRUM-44 — `[PA4-A]` Revise Use-Case Model, Spec and `Changes.md` | Updated the Use-Case model and detailed Use-Case specifications based on PA3 TA feedback and generated the itemised `Changes.md` comparison log. | Cross-checked every revised use case against the implemented Sprint 4 features and ensured complete alignment with the Vision Document. |
| SCRUM-61 & SCRUM-69 — `[FE][Setup]` Configure Vitest, Standardize Types/API Services & Fix `package.json` | Configured `vitest.config.ts`, synchronized `src/types/api.ts` and `src/services/*` with backend schemas and resolved duplicate `"test"` key in `frontend/package.json`. | Ran `npm run type-check`, `npm run lint` and `npm test` locally to confirm clean TypeScript compilation and working Vitest runner configuration. |
| SCRUM-62, SCRUM-63 & SCRUM-70 — `[FE]` Admin KYC & Store Portals, VNPay Checkout & Orders QR Lock | Implemented Admin KYC review and Store Partner management views, VNPay checkout redirect/return flows and QR visibility locking on unpaid orders. | Tested all user journeys across desktop and mobile viewports, verifying that unpaid VNPay orders lock QR display until payment confirmation. |

**Verification and member accountability.** All generated TypeScript components, pages and specifications were reviewed against `tsconfig.json` (`strict: true`) and Constitution Principle VII. The member executed `npm run lint`, `npm run type-check` and `npm test` locally before submitting pull requests. The member remains responsible for the quality and accuracy of all assigned deliverables.

#### F.1.5 AI Usage Report — Đàng Thế Tony (24127561)

- **Full name:** Đàng Thế Tony
- **Student ID:** 24127561
- **Role:** QA / Testing Lead — Backend Engineer
- **Reporting period:** 15/11/2026 – 28/11/2026
- **Assigned Sprint 4 Jira issues:** SCRUM-47, SCRUM-48, SCRUM-54, SCRUM-55, SCRUM-56, SCRUM-57, SCRUM-67, SCRUM-68

**AI tools and models used:**

| AI tool | Model | Purpose |
| :--- | :--- | :--- |
| Antigravity | Gemini Argon | Drafting C4 Level 1 System Context documentation (Tech Stack PA1–PA4) and consolidating Sprint 4 Weekly Ceremonies reports. |
| Antigravity | Claude Code | Completing `OrderService` payment-to-QR locking and COD green-point logic, implementing the Verified Reviews module (`F8A`) and refactoring order DB queries into repositories. |
| Antigravity | Codex | Synchronizing backend environment baselines, writing unit tests for `OrderService`/`ReviewService` and fixing 21 failing tests to restore 100% Backend Quality Gate. |

**AI-assisted work mapped to each Jira issue:**

| Jira issue | AI-assisted work content | Verification performed by the member |
| :--- | :--- | :--- |
| SCRUM-47 — `[PA4-F]` Weekly Ceremonies Report and Export PDFs | Compiled Sprint Planning, Scrum meeting logs and Sprint Review notes into Section F.2 and formatted the Markdown report for PDF export. | Verified all meeting dates, action items and attendee attributions against team meeting records and audited the exported PDF layout. |
| SCRUM-48 — `[PA4-B]` Tech Stack (PA1 to PA4) and C4 Level 1 System Context | Documented the full-stack technologies across PA1–PA4 and generated the Mermaid C4 Level 1 System Context diagram with actor/external system descriptions. | Verified consistency between the Level 1 System Context actors/external systems (VNPay, Google Gemini 2.5 Flash) and Section C's Level 2 Container diagram. |
| SCRUM-54, SCRUM-57 & SCRUM-67 — `[BE][QA]` Sync Backend Baseline, Order/Review Tests & Restore 100% Quality Gate | Synchronized backend dependencies, generated unit tests for `OrderService` and `ReviewService` and resolved 21 failing regression tests across the backend suite. | Executed the full `pytest tests/ -v`, `ruff check app/` and `mypy app/` suite locally to confirm 100% passing tests and zero lint/type errors. |
| SCRUM-55, SCRUM-56 & SCRUM-68 — `[BE][F7/F8A]` Complete `OrderService`, Verified Reviews Module & Repository Refactor | Implemented payment-state QR locking and COD green-point awarding in `OrderService`, built the Verified Reviews module (`F8A`) and extracted raw DB queries into `OrderRepository`. | Tested order-to-review eligibility guards (only completed orders can be reviewed) and verified clean separation between Service and Repository layers. |

**Verification and member accountability.** Every AI-generated service method, repository refactor, test suite and architectural diagram was executed and verified locally prior to commit. The member ran the full backend verification suite (`ruff check app/`, `ruff format --check app/`, `mypy app/`, `pytest tests/ -v`) and confirmed all quality gates passed. The member remains responsible for the quality of the backend modules and QA deliverables in Sprint 4.

---

### F.2 Weekly Ceremonies Report (Sprint Planning, Scrum Meetings, Sprint Review)

**Process Methodology:** Scrum  
**Sprint:** PA4 (tracked across 3 Jira boards: `PA4`, `Sprint 4 (16/11 – 22/11/2026)`, `Sprint 4 (23/11 – 28/11/2026)`)  
**Sprint Period:** 15/11/2026 – 28/11/2026

This section documents the Scrum ceremonies conducted during Sprint PA4, including one Sprint Planning meeting, two Weekly Scrum Meetings, and one Sprint Review. These meetings were organized to establish the sprint objectives, assign responsibilities, monitor individual progress, identify obstacles, evaluate completed deliverables, and discuss improvements for future development.

All four team members participated in the four ceremonies through Google Meet. Jira was used to assign tasks, monitor progress, and track the completion of all **31 PA4/Sprint 4 work items** (`SCRUM-41` through `SCRUM-71`).

#### F.2.1 Sprint Planning — 15/11/2026

**Meeting Information**

| Item | Detail |
|---|---|
| Date | 15/11/2026 |
| Platform | Google Meet |
| Facilitator | Phùng Quốc Huy (Scrum Master) |
| Attendees | Phùng Quốc Huy, Đặng Trọng Phúc, Võ Ngọc Thịnh, Đàng Thế Tony — 4 of 4 (full attendance) |
| Sprint | PA4 |
| Sprint period | 15/11/2026 – 28/11/2026 |

**Sprint Goal**

Complete all deliverables required by PA4-2026, including revising the Use-Case Model and Specifications based on TA feedback, formally documenting the software architecture covering all features from PA1 through PA4, implementing two additional full-stack functional groups using Spec Kit, and completing the AI Usage Report and Weekly Ceremonies Report.

The team aimed to ensure that all implementation artifacts, architecture diagrams, and documentation were consistent with the actual project implementation and the PA4 assignment requirements.

**Capacity**

Four part-time student engineers working during the PA4 sprint period. The team distributed responsibilities according to each member's assigned tasks and availability.

**Committed Scope**

31 Jira work items (`SCRUM-41` … `SCRUM-71`) organized across three active Jira Sprint boards:
1. **PA4 Deliverables Board (`SCRUM-41` … `SCRUM-49`, 9 work items):** Covering all six sections of the PA4 report (Sections A–F).
2. **Sprint 4 Engineering Week 5 Board (`SCRUM-50` … `SCRUM-63`, 14 work items):** Backend VNPay integration (`F6`), Order lifecycle & QR guards (`F7`), Verified Reviews (`F8A`), Seed data enrichment, Frontend portals, and Vitest setup.
3. **Sprint 4 Engineering Week 6 Board (`SCRUM-64` … `SCRUM-71`, 8 work items):** VNPay security hardening, unit/integration test suites, `OrderRepository` refactoring, frontend VNPay checkout/return & QR locks, and `dev` branch PR verification.

**PA4 Deliverable Task Assignment (`SCRUM-41` – `SCRUM-49`)**

| Jira Issue | Task Description | Assignee |
|---|---|---|
| SCRUM-41 | [PA4-E] Spec Kit, Full-Stack Store KYC, Menu, Surplus Dishes and Demo Video — implement the Store-related functional group, covering frontend UI, backend API/business logic, database persistence, and generated Spec Kit artifacts and tests. | Phùng Quốc Huy |
| SCRUM-42 | [PA4-E] Spec Kit, Full-Stack VNPay Checkout, Order Lifecycle and Demo Video — implement the VNPay-related functional group, covering frontend payment flow, backend payment integration, database persistence, and generated Spec Kit artifacts and tests. | Võ Ngọc Thịnh |
| SCRUM-43 | [PA4-D] Deployment Diagram in Mermaid — document deployment nodes, deployed containers, infrastructure, and communication protocols. | Phùng Quốc Huy |
| SCRUM-44 | [PA4-A] Revise Use-Case Model, Spec and Changes.md — address TA feedback, maintain consistency with the Vision Document and implemented features, and prepare `Changes.md` listing changes from PA3. | Võ Ngọc Thịnh |
| SCRUM-45 | [PA4-C] C4 Level 2 Container Diagram and Descriptions — identify containers, technologies, responsibilities, and communication relationships. | Đặng Trọng Phúc |
| SCRUM-46 | [PA4-C] C4 Level 3 Component Diagrams (Backend and Frontend) — document the major frontend and backend components, their responsibilities, and interactions. | Đặng Trọng Phúc |
| SCRUM-47 | [PA4-F] Weekly Ceremonies Report and Export PDFs — document Sprint Planning, Scrum Meetings, Sprint Review, and collect Jira progress evidence. | Đàng Thế Tony |
| SCRUM-48 | [PA4-B] Tech Stack (PA1 to PA4) and C4 Level 1 System Context — document the project-wide technology stack and create the C4 Level 1 System Context Diagram in Mermaid. | Đàng Thế Tony |
| SCRUM-49 | [PA4-F] AI Usage Report, Jira Screenshots and Git Log — prepare the AI Usage Report and collect supporting Jira and Git evidence for the submission. | Đặng Trọng Phúc |

**Key Planning Decisions**

1. Revise the Use-Case Model and Specifications based on TA feedback from PA3 and maintain consistency with the project's Vision Document and implemented features.
2. Document the complete software architecture covering all project features from PA1 through PA4.
3. Use Mermaid syntax for all required architecture diagrams.
4. Ensure that the Container and Component Diagrams accurately represent the actual frontend and backend architecture.
5. Implement both additional functional groups end to end, including frontend, backend, and database persistence.
6. Include the generated Spec Kit specifications, plans, tasks, and tests in the submission.
7. Prepare a narrated video demonstration, upload it to YouTube as Unlisted or Public, and include the video link in the submission.
8. Package the complete source code while excluding `node_modules`, virtual environments, build artifacts, and other generated directories.
9. Maintain Jira task assignments and progress evidence throughout the sprint.
10. Complete the AI Usage Report and Weekly Ceremonies Report according to the course guidelines.

**Definition of Done for Sprint PA4**

A deliverable is considered complete when it satisfies the following criteria:
1. The revised Use-Case Model and Specifications address the TA feedback and include a `Changes.md` file with separate sections for the revised documents.
2. The Tech Stack document describes the technologies actually used across PA1–PA4, and the C4 Level 1 diagram correctly represents the system, actors, and external systems.
3. The C4 Level 2 diagram documents the major containers, technologies, responsibilities, and communication protocols.
4. The C4 Level 3 diagrams describe the important frontend and backend components and their interactions.
5. The Deployment Diagram maps the containers to the corresponding physical or logical infrastructure nodes.
6. Both additional functional groups are implemented end to end, including frontend, backend, database persistence, and corresponding Spec Kit artifacts.
7. Generated Spec Kit test cases and all required specification, plan, and task files are included.
8. The narrated video demonstration and YouTube link are included in the submission.
9. The complete source code is packaged according to the assignment requirements.
10. The AI Usage Report, Weekly Ceremonies Report, and Jira screenshots are included.
11. All deliverables are reviewed for consistency with the actual implementation and PA4 requirements.

#### F.2.2 Weekly Scrum Meetings

The team conducted two Weekly Scrum Meetings during Sprint PA4. All four members attended both meetings through Google Meet. Each member reported completed tasks, planned tasks, and any issues or obstacles, following the three questions required by the WeeklyReports guidelines.

##### Weekly Scrum Meeting 1 — 23/11/2026

**Meeting Information**

| Item | Detail |
|---|---|
| Date and time | 23/11/2026, 20:00 |
| Platform | Google Meet |
| Facilitator | Phùng Quốc Huy (Scrum Master) |
| Team members present | Phùng Quốc Huy, Đặng Trọng Phúc, Võ Ngọc Thịnh, Đàng Thế Tony — 4 of 4 (full attendance) |
| Sprint | PA4 |

**Status Reports**

**1. Phùng Quốc Huy**
- **Completed tasks:**
  - Completed seed data updates for Vouchers, Store KYC & Ledger (`SCRUM-58`, `SCRUM-60`) and Spec Kit 002/003 PR reviews (`SCRUM-59`).
  - Started the Store-related full-stack functional group (`SCRUM-41`) and the Deployment Diagram (`SCRUM-43`).
- **To-do tasks:**
  - Complete the Store-related frontend, backend, and database implementation and demo video (`SCRUM-41`).
  - Finalize the Deployment Diagram (`SCRUM-43`) and synchronize `dev` branch PRs (`SCRUM-71`).
- **Issues/Obstacles:**
  - Ensure that the deployment architecture accurately reflects the actual project environment and container configuration.

**2. Đặng Trọng Phúc**
- **Completed tasks:**
  - Completed VNPay configuration, `PaymentTransactionRepository`, `PaymentService`, payment endpoints, and initial unit tests (`SCRUM-50`, `SCRUM-51`, `SCRUM-52`, `SCRUM-53`).
  - Started the C4 Level 2 Container Diagram (`SCRUM-45`), C4 Level 3 Component Diagrams (`SCRUM-46`), and AI Usage Report (`SCRUM-49`).
- **To-do tasks:**
  - Harden VNPay security/idempotency fixes and expand unit/integration tests (`SCRUM-64`, `SCRUM-65`, `SCRUM-66`).
  - Complete the C4 Level 2 & Level 3 diagrams (`SCRUM-45`, `SCRUM-46`) and finalize the AI Usage Report & Git log (`SCRUM-49`).
- **Issues/Obstacles:**
  - Maintain consistency between the architecture diagrams, project source code, and other PA4 documents.

**3. Võ Ngọc Thịnh**
- **Completed tasks:**
  - Configured Vitest, standardized TypeScript types/services (`SCRUM-61`), built Admin KYC & Store Partner portals (`SCRUM-62`), and integrated initial VNPay checkout (`SCRUM-63`).
  - Started the VNPay full-stack functional group (`SCRUM-42`) and Use-Case revisions (`SCRUM-44`).
- **To-do tasks:**
  - Fix duplicate `"test"` key in `frontend/package.json` (`SCRUM-69`) and finalize VNPay checkout redirect, `/orders/vnpay-return`, and QR locks (`SCRUM-70`).
  - Finalize Spec Kit artifacts for VNPay Checkout & Order Lifecycle (`SCRUM-42`) and `Changes.md` (`SCRUM-44`).
- **Issues/Obstacles:**
  - Ensure that the revised specifications accurately represent the implemented features and address the TA feedback.

**4. Đàng Thế Tony**
- **Completed tasks:**
  - Synchronized backend baseline (`SCRUM-54`), completed `OrderService` payment-to-QR locking (`SCRUM-55`), built Verified Reviews module (`SCRUM-56`), and wrote unit tests (`SCRUM-57`).
  - Started the Tech Stack & C4 Level 1 System Context (`SCRUM-48`) and Weekly Ceremonies Report (`SCRUM-47`).
- **To-do tasks:**
  - Refactor direct DB queries in `order_service.py` into `OrderRepository` and restore 100% Backend Quality Gate (`SCRUM-67`, `SCRUM-68`).
  - Complete the Tech Stack & System Context Diagram (`SCRUM-48`) and Weekly Ceremonies Report (`SCRUM-47`).
- **Issues/Obstacles:**
  - Verify that the technology stack, system actors, and external-system relationships accurately represent the EcoBite architecture.

**Actions**

1. Each member continues working on the assigned Jira issues across Week 6 (`SCRUM-64` – `SCRUM-71`) and PA4 deliverables (`SCRUM-41` – `SCRUM-49`).
2. Members cross-check architecture and specification documents against the actual implementation.
3. The team coordinates the integration of the two full-stack functional groups.
4. The team prepares the required Spec Kit artifacts, tests, and implementation evidence.
5. Remaining documentation and reporting tasks are prioritized for completion before the final review.

**Meeting Summary**

The first Weekly Scrum Meeting reviewed the completion of the Week 5 engineering backlog (`SCRUM-50` – `SCRUM-63`) and tracked initial progress on the nine PA4 report deliverables (`SCRUM-41` – `SCRUM-49`). All four members attended and aligned on the remaining Week 6 hardening tasks (`SCRUM-64` – `SCRUM-71`).

##### Weekly Scrum Meeting 2 — 27/11/2026

**Meeting Information**

| Item | Detail |
|---|---|
| Date and time | 27/11/2026, 20:00 |
| Platform | Google Meet |
| Facilitator | Phùng Quốc Huy (Scrum Master) |
| Team members present | Phùng Quốc Huy, Đặng Trọng Phúc, Võ Ngọc Thịnh, Đàng Thế Tony — 4 of 4 (full attendance) |
| Sprint | PA4 |

**Status Reports**

**1. Phùng Quốc Huy**
- **Completed tasks:**
  - Completed the Store-related full-stack functional group (`SCRUM-41`), Deployment Diagram (`SCRUM-43`), and `dev` branch synchronization/PR reviews (`SCRUM-71`).
- **To-do tasks:**
  - Perform final verification of the Store-related functional group, Deployment Diagram, and narrated demo video.
- **Issues/Obstacles:**
  - No outstanding task was reported.

**2. Đặng Trọng Phúc**
- **Completed tasks:**
  - Completed VNPay security hardening and unit/integration tests (`SCRUM-64`, `SCRUM-65`, `SCRUM-66`).
  - Completed the C4 Level 2 Container Diagram (`SCRUM-45`), C4 Level 3 Component Diagrams (`SCRUM-46`), and AI Usage Report (`SCRUM-49`).
- **To-do tasks:**
  - Perform final consistency checks on the architecture diagrams and export the latest `Git_log_commit.txt`.
- **Issues/Obstacles:**
  - No outstanding task was reported.

**3. Võ Ngọc Thịnh**
- **Completed tasks:**
  - Completed `package.json` cleanup (`SCRUM-69`), VNPay checkout/return & QR locks (`SCRUM-70`), VNPay full-stack functional group (`SCRUM-42`), and revised Use-Case specifications (`Changes.md`, `SCRUM-44`).
- **To-do tasks:**
  - Perform final verification of the Spec Kit metrics and `Changes.md` before packaging.
- **Issues/Obstacles:**
  - No outstanding task was reported.

**4. Đàng Thế Tony**
- **Completed tasks:**
  - Completed backend test suite restoration (`SCRUM-67`), `OrderRepository` refactoring (`SCRUM-68`), Tech Stack & C4 Level 1 System Context (`SCRUM-48`), and Weekly Ceremonies Report (`SCRUM-47`).
- **To-do tasks:**
  - Perform final frontend component tests (`ReviewModal`, `GreenPointsPage`) and consolidate the PA4 PDF report.
- **Issues/Obstacles:**
  - No outstanding task was reported.

**Actions**

1. All members perform a final review of their assigned deliverables.
2. Verify the completeness of the source code and Spec Kit artifacts.
3. Check the narrated video demonstration and YouTube link.
4. Ensure that all 31 Jira issues (`SCRUM-41` – `SCRUM-71`) are transitioned to `Done`.
5. Consolidate the final PA4 submission package and verify it against the assignment checklist.

**Meeting Summary**

The second Weekly Scrum Meeting focused on final verification and completion of the PA4 deliverables. All four members reported that their assigned tasks had been completed. The team reviewed the remaining submission requirements, confirmed the completion of the assigned work, and prepared the final deliverables for the Sprint Review.

#### F.2.3 Sprint Review — 28/11/2026

**Meeting Information**

| Item | Detail |
|---|---|
| Date | 28/11/2026 |
| Platform | Google Meet |
| Facilitator | Phùng Quốc Huy (Scrum Master) |
| Attendees | Phùng Quốc Huy, Đặng Trọng Phúc, Võ Ngọc Thịnh, Đàng Thế Tony — 4 of 4 (full attendance) |
| Sprint | PA4 |
| Presenters | All four members presented and reviewed their assigned deliverables. |
| Verified against | PA4-2026 assignment requirements, Sprint PA4 Jira backlogs (`SCRUM-41` … `SCRUM-71`), and the completed project deliverables. |
| Outcome | All 31 Sprint 4 / PA4 Jira work items (including all 9 core PA4 deliverables) were completed and accepted. All four team members completed 100% of their assigned responsibilities. |

**Review of PA4 Deliverables (`SCRUM-41` – `SCRUM-49`)**

| # | PA4 Deliverable | Jira Evidence | Responsible Member | Review Status |
|---|---|---|---|---|
| 1 | Revised Use-Case Model and Specifications, including `Changes.md` | SCRUM-44 | Võ Ngọc Thịnh | Accepted |
| 2 | Tech Stack and C4 Level 1 System Context Diagram | SCRUM-48 | Đàng Thế Tony | Accepted |
| 3 | C4 Level 2 Container Diagram | SCRUM-45 | Đặng Trọng Phúc | Accepted |
| 4 | C4 Level 3 Frontend and Backend Component Diagrams | SCRUM-46 | Đặng Trọng Phúc | Accepted |
| 5 | Deployment Diagram in Mermaid | SCRUM-43 | Phùng Quốc Huy | Accepted |
| 6 | First additional full-stack functional group implemented using Spec Kit | SCRUM-41 | Phùng Quốc Huy | Accepted |
| 7 | Second additional full-stack functional group implemented using Spec Kit | SCRUM-42 | Võ Ngọc Thịnh | Accepted |
| 8 | Weekly Ceremonies Report and Export PDFs | SCRUM-47 | Đàng Thế Tony | Accepted |
| 9 | AI Usage Report, Jira Screenshots and Git Log | SCRUM-49 | Đặng Trọng Phúc | Accepted |

**Overall Sprint PA4 Completion Summary**

| Item | Final Result |
|---|---:|
| Total tracked Sprint 4 / PA4 Jira work items (`SCRUM-41` – `SCRUM-71`) | 31 |
| Core PA4 report deliverables (`SCRUM-41` – `SCRUM-49`) | 9 |
| Sprint 4 engineering & QA work items (`SCRUM-50` – `SCRUM-71`) | 22 |
| Completed & Accepted work items | 31 |
| Unfinished work items | 0 |
| Overall task completion | 100% |
| Team members completing assigned tasks | 4/4 (100%) |

**Team Contribution Summary (All 31 Sprint 4 Jira Issues)**

| Team Member | Assigned Jira Issues | Count | Completion |
|---|---|---:|---:|
| Phùng Quốc Huy | SCRUM-41, SCRUM-43, SCRUM-58, SCRUM-59, SCRUM-60, SCRUM-71 | 6 | 100% |
| Đặng Trọng Phúc | SCRUM-45, SCRUM-46, SCRUM-49, SCRUM-50, SCRUM-51, SCRUM-52, SCRUM-53, SCRUM-64, SCRUM-65, SCRUM-66 | 10 | 100% |
| Võ Ngọc Thịnh | SCRUM-42, SCRUM-44, SCRUM-61, SCRUM-62, SCRUM-63, SCRUM-69, SCRUM-70 | 7 | 100% |
| Đàng Thế Tony | SCRUM-47, SCRUM-48, SCRUM-54, SCRUM-55, SCRUM-56, SCRUM-57, SCRUM-67, SCRUM-68 | 8 | 100% |

**1. What Went Well**

- All 31 Jira work items across the PA4 deliverables board and Sprint 4 engineering boards were completed and accepted.
- All four team members fulfilled 100% of their assigned responsibilities.
- The team successfully covered all six PA4 sections, from revised Use-Case Specifications and software architecture to full-stack implementation and reporting.
- The architecture documentation was organized into separate System Context, Container, Component, and Deployment Diagrams.
- Both additional functional groups were completed using the Spec Kit workflow, covering frontend, backend, and database persistence.
- The team maintained clear task ownership and progress tracking through Jira.
- The final reporting and evidence collection were included in the PA4 submission package.

**2. What Went Wrong**

- Architecture and implementation tasks required coordination across multiple project documents and source-code modules.
- The two full-stack functional groups required integration across frontend, backend, and database layers.
- The final submission required careful consolidation of documentation, Spec Kit artifacts, source code, video demonstration, and Jira evidence.

Despite these challenges, the team completed all assigned work and finalized the PA4 deliverables.

**3. Problems and Causes**

| Problem | Cause | Resolution |
|---|---|---|
| Maintaining consistency between architecture diagrams and implementation | Architecture tasks depend on the actual source code and project configuration | Cross-checked the architecture documentation against the implementation |
| Coordinating full-stack implementation | Frontend, backend, and database work must be integrated | Coordinated the assigned functional groups and completed their end-to-end deliverables |
| Managing multiple submission artifacts | PA4 requires documentation, Spec Kit files, tests, source code, video, and reports | Organized the deliverables according to the PA4 submission requirements |
| Maintaining complete project traceability | Multiple PA4 sections and Jira tasks must correspond to each other | Used Jira issue assignments and the final report to track deliverables |

**4. What Could Be Done Differently in the Next Sprint**

1. Start cross-checking architecture documentation against source code earlier in the sprint.
2. Define integration checkpoints for frontend, backend, and database tasks.
3. Reserve more time for peer reviews and final acceptance checks.
4. Prepare the submission package incrementally instead of collecting all artifacts at the end.
5. Keep Jira issue descriptions, statuses, and evidence updated throughout the sprint.

**5. Lessons Learned**

- Clear task assignment and ownership improve accountability and team coordination.
- Architecture documentation must evolve alongside implementation to remain accurate.
- Spec Kit helps organize the full-stack development workflow and maintain traceability between specifications, plans, tasks, and implementation.
- Regular Scrum Meetings help identify unfinished work and coordinate dependencies before the final review.
- A structured submission checklist reduces the risk of missing required artifacts.

**Acceptance Checklist**

| # | PA4 Deliverable | Evidence | Status |
|---|---|---|---|
| 1 | Revised Use-Case Model and Specifications | SCRUM-44 deliverable and `Changes.md` | Accepted |
| 2 | Tech Stack and C4 Level 1 System Context Diagram | SCRUM-48 deliverable | Accepted |
| 3 | C4 Level 2 Container Diagram | SCRUM-45 deliverable | Accepted |
| 4 | C4 Level 3 Component Diagrams | SCRUM-46 deliverable | Accepted |
| 5 | Deployment Diagram | SCRUM-43 deliverable | Accepted |
| 6 | First Spec Kit-driven full-stack functional group | SCRUM-41 implementation and Spec Kit artifacts | Accepted |
| 7 | Second Spec Kit-driven full-stack functional group | SCRUM-42 implementation and Spec Kit artifacts | Accepted |
| 8 | AI Usage Report | SCRUM-49 report | Accepted |
| 9 | Weekly Ceremonies Report | SCRUM-47 report | Accepted |
| 10 | Jira task assignment and progress screenshots | PA4 Jira screenshots (`images_jira_1.png`, `images_jira_2.png`, `images_jira_3.png`) | Accepted |
| 11 | Narrated video demonstration and YouTube link | PA4 video submission | Accepted |
| 12 | Complete source code and Spec Kit artifacts | PA4 source-code package | Accepted |

**Sprint Review Conclusion**

Sprint PA4 was successfully completed, with all 31 assigned Jira work items (including all 9 core deliverables across Sections A–F) finalized and accepted. All four team members completed 100% of their assigned responsibilities.

The team delivered the revised Use-Case Model and Specifications, complete software architecture documentation, Mermaid architecture diagrams, Deployment Diagram, two Spec Kit-driven full-stack functional groups, and the required AI Usage and Weekly Ceremonies Reports.

The final review confirmed that all planned deliverables were completed, reviewed, and prepared for submission. No outstanding assigned work items remained. Sprint PA4 was therefore considered successfully completed, achieving **100% task completion and 100% completion of assigned team responsibilities**.

---

### F.3 Jira Task Assignment & Progress Screenshots

The Jira Scrum boards for **Sprint 4 / PA4** (`15 Nov – 28 Nov`, showing all 31 completed work items `SCRUM-41` – `SCRUM-71` across the four team members) are presented below:

![Jira Scrum Board - PA4 Deliverables (SCRUM-41 to SCRUM-49)](./images_jira_1.png)
![Jira Scrum Board - Sprint 4 Week 5 (SCRUM-50 to SCRUM-63)](./images_jira_2.png)
![Jira Scrum Board - Sprint 4 Week 6 (SCRUM-64 to SCRUM-71)](./images_jira_3.png)
---

### F.4 Git Commit History Log

The PA4-2026 brief requires a Git log (screenshot or exported log) showing the commit history of the repository. As recorded in `Git_log_commit.txt`, the repository contains **146 commits in total** (from 14/10/2026 to 28/11/2026), of which **71 were produced during the Sprint 4 window** (15/11/2026 – 28/11/2026) and **133 since 25/10/2026**. All Sprint-4 engineering commits follow the Conventional Commits convention mandated by the EcoBite Constitution (excluding standard Git merge commits and log snapshots).

| Contributor | Git Username(s) | Sprint 4 Commits (15/11 – 28/11/2026) | Total Repository Commits |
| :--- | :--- | :---: | :---: |
| Đặng Trọng Phúc | `TrongPhuc61206` | 27 | 69 |
| Đàng Thế Tony | `DangTheTony` | 20 | 36 |
| Phùng Quốc Huy | `pqhuy1807`, `huylasiunhan` | 10 | 20 |
| Võ Ngọc Thịnh | `Thinh-Manu`, `VNThinh` | 14 | 21 |
| **Total** | — | **71** | **146** |

The complete machine-readable Git commit history (`git log --graph --stat`) is committed at the repository root and included in the submission archive as `Git_log_commit.txt`.