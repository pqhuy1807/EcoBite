# EcoBite Constitution

**Project:** EcoBite – Food Rescue & Zero-Waste Platform

**Organization:** Group 05 – HCMUS
**Purpose:** Establish mandatory engineering principles, architectural constraints, quality standards, and governance rules for all contributors and AI Coding Agents.

## Core Principles

### I. Test-First Development (NON-NEGOTIABLE)

All new business logic, bug fixes, and significant refactoring MUST follow a test-first development approach.

- Analyze requirements, existing architecture, user roles, and edge cases before implementation.
- Write or update relevant tests before or alongside implementation.
- Backend business logic in `backend/app/services/`, data access in `backend/app/repositories/`, and API endpoints in `backend/app/api/` MUST have corresponding tests in `backend/tests/`.
- Frontend components containing important business logic and custom hooks MUST have corresponding tests in `frontend/__tests__/` executed via Vitest.
- Follow the Red-Green-Refactor cycle: establish a failing test, implement the solution, and refactor while keeping tests passing.
- Tests MUST cover relevant normal cases, boundary conditions, invalid inputs, and failure scenarios.

No feature is considered complete merely because its code has been written.

### II. Security, Privacy & Access Control

Security MUST be enforced at the application, API, database, and integration boundaries.

- Never commit `.env` files, API keys, passwords, tokens, private certificates, or other secrets.
- Load configuration and sensitive values through environment variables and `pydantic-settings` (`backend/app/core/config.py`).
- Public self-registration (`POST /api/v1/auth/register`) MUST be restricted to `CONSUMER` accounts (`UserCreate` with `extra="forbid"`, rejecting client-supplied `role` or privileged fields).
- Protect sensitive APIs with role-based authorization using `require_roles(...)`, `require_store_owner`, `CurrentUser`, or fail-closed `OptionalUser` (missing `Authorization` header allows guest access; invalid or expired Bearer tokens MUST return `401`).
- Support the defined application roles: `CONSUMER`, `STORE_PARTNER`, and `ADMIN`.
- Inactive accounts (`is_active=False`) MUST be blocked with `403 Forbidden` (`"Inactive user"`) on login and all JWT-protected endpoints (`401` on `/api/v1/auth/refresh`).
- Authentication MUST use JWT dual tokens signed with `python-jose` using the algorithm configured in Settings (`HS256`, default access TTL `60` minutes, refresh TTL `7` days). The signing secret MUST come exclusively from `SECRET_KEY` via `pydantic-settings`; tokens MUST embed `exp` and `type` claims and MUST be verified on every protected request with `401` + `WWW-Authenticate: Bearer` on failure.
- Passwords MUST be persisted only as bcrypt hashes (`users.hashed_password`) through passlib (`bcrypt` pinned at `4.0.1` for passlib 1.7.4 compatibility). Plaintext passwords MUST NOT be stored, logged, compared in plaintext, or returned by any API response schema.
- Validate and authorize user input on the server side (including `http://`/`https://` URL validation on store onboarding); frontend restrictions alone are insufficient.
- Apply appropriate input validation, error handling, and secure logging. Sensitive credentials and payment data MUST NOT appear in logs.
- AI-generated code MUST NOT bypass existing authentication, authorization, or data-protection requirements.

### III. Data Integrity & Transactional Consistency

Database correctness and consistency are mandatory, especially for inventory, orders, and payments.

- Use PostgreSQL 16 with PostGIS (`Geometry(POINT, srid=4326)`, cast to `Geography(srid=4326)` for metric spatial queries) for persistent and geospatial data, keeping SQLite portable fallbacks for unit/integration test suites.
- Use database transactions for operations that modify related business records.
- Prevent overselling through an atomic inventory update with a sufficient-quantity condition, such as:

  `UPDATE dishes SET remaining_quantity = remaining_quantity - :qty WHERE id = :dish_id AND remaining_quantity >= :qty`

  The operation MUST verify the affected row count and handle insufficient inventory correctly.
- Redis distributed locks (`backend/app/core/redis.py`) MAY be used as an additional concurrency-control mechanism for orders, VNPay IPN, and voucher redemptions; they MUST degrade safely and MUST NOT replace database-level integrity guarantees.
- Payment callbacks and other retryable operations MUST be idempotent to prevent duplicate business effects.
- Handle concurrent requests, duplicate submissions, expired orders, and network failures explicitly.

### IV. Food Safety & Allergen Protection

Food information and allergen handling MUST prioritize consumer safety and transparency.

- EcoBite MUST display identifiable surplus dishes rather than using undisclosed mystery-bag descriptions.
- Food listings SHOULD provide accurate names, images, original prices, discounted prices, ingredients, and structured 2-tier allergen information.
- Allergen information MUST distinguish between:
  - `EXPLICIT`: information explicitly provided by the store partner.
  - `INFERRED`: information inferred by AI from food knowledge and ingredients.
- Allergen handling MUST standardize against the 14 EU FIC allergen categories defined centrally in `backend/app/core/allergens.py` (`EUAllergen`, canonical codes such as `PEANUTS`).
- The recommendation engine MUST enforce `excluded_allergens` as a 100% SQL `WHERE NOT EXISTS` hard filter in `backend/app/repositories/recommendation_repo.py` over BOTH `dishes.allergens` and `menu_items.base_allergens` before ranking or generating AI explanations.
- Gemini MUST NOT be treated as the authority for deciding whether a dish is safe for a user with an allergy.
- Inferred allergen information MUST be identifiable as AI-inferred information (accompanied by Spec 008 deterministic `evidence_span` and `verification_status` metadata during Quick-Post) and MUST NOT be presented as a medically guaranteed assessment.
- When information is incomplete or uncertain, the system MUST communicate that limitation rather than silently assuming a dish is safe.

### V. Deterministic Business Rules & Payment Integrity

Critical business and financial operations MUST use deterministic, verifiable rules.

- Discount calculation MUST follow the defined time-based business rules evaluated against authoritative Vietnam time (`Asia/Ho_Chi_Minh` via `backend/app/core/time.py`), not AI-generated price predictions.
- Standard rescue periods apply the configured 50% rescue discount; the final rush clearance window (default **45 minutes** before `pickup_end_time`, overridable via `rule_discount_start_time`) applies the 70% deep clearance discount, with optional merchant `override_discounted_price`.
- The backend MUST be the authoritative source for discount, order totals, Green Points (`+25 pts/dish` = `10 pts/kg CO₂`), and payment calculations.
- Order cancellation (`PATCH /api/v1/orders/{order_id}/cancel`) MUST block already-paid orders (`payment_status == PAID`) with `409 Conflict`.
- Order QR tokens (`POST /api/v1/orders/{order_id}/qr`) MUST use HMAC-SHA256 signatures with persisted `token_hash = SHA-256(HMAC-SHA256(...))`, TTL capped at `min(pickup_deadline, now + QR_TOKEN_VALIDITY_MINUTES)` (60 min) with in-place rotation upon expiry, and atomic single-use `is_used` enforcement to prevent replay. QR payloads MUST remain hidden from `STORE_PARTNER`, `ADMIN`, and unpaid `VNPAY` orders.
- VNPay IPN callbacks (`GET /api/v1/payments/vnpay/ipn`) MUST verify HMAC-SHA512 signatures, `vnp_TmnCode`, `vnp_Amount`, and `vnp_TransactionStatus` before accepting payment results, with idempotent handling (`"01"` unknown order, `"02"` already paid, `"99"` lock contention) and atomic DB state transitions.
- Order completion and review eligibility MUST be based on verified order status (`COMPLETED`), including successful QR pickup confirmation.

### VI. AI Reliability, Structured Output & Model Isolation

AI features MUST support business workflows without replacing deterministic safety and integrity controls.

- Use Google Gemini 2.5 Flash through the official async Google GenAI SDK (`google-genai`) for the project's defined generative AI capabilities.
- AI responses used by business logic MUST follow validated Pydantic structured schemas (`QuickPostExtractionResponse` in `app/schemas/nlp.py`; `SemanticSearchFilter` and justification batch schemas in `app/services/recommendation_service.py`).
- Quick-post extraction (`QuickPostService`) MUST ground dish information against the store's active `menu_items` catalog when matching images and original prices, preserve `EXPLICIT` vs. `INFERRED` sources with Spec 008 deterministic `evidence_span`/`verification_status`, default `GEMINI_QUICK_POST_THINKING_BUDGET=0` for low latency, and return `503 Service Unavailable` when Gemini is unavailable so the UI cleanly falls back to manual posting.
- Natural-language time expressions MUST be resolved using authoritative Vietnam server time (`app/core/time.py`) rather than relying on an unverified client clock.
- Recommendation ranking (`RecommendationService`) uses deterministic Layer 2 heuristic scoring (`0.40 Proximity + 0.30 Discount/Urgency + 0.30 Taste`) and Layer 3 Gemini justifications (cached 300s in Redis with deterministic fallback), strictly AFTER Layer 1 SQL allergen hard filtering.
- Machine-learning models MUST NOT be loaded inside individual request bodies. Any local backend inference models MUST use the application lifespan and a shared singleton (`app.state.ml_model`), with inference executed under `torch.no_grad()`.
- Heavy model-training and evaluation dependencies, including `ultralytics`, `jupyterlab`, and `matplotlib`, MUST NOT be added to `backend/requirements.txt`. Training and benchmark evaluation belong exclusively in `ml/`.

### VII. Clean Architecture & Maintainable Code

All implementation MUST follow the established project architecture and technology conventions.

- Frontend: Next.js 14.2.35 App Router, TypeScript (`strict: true`), Tailwind CSS, TanStack React Query, Axios (`@/lib/api-client`), Leaflet, `html5-qrcode`, `qrcode.react`.
- Backend: FastAPI, Python 3.11, Pydantic v2, and SQLAlchemy 2.0 (`Router -> Service -> Repository`).
- Infrastructure: 4-service Docker Compose (`postgres`, `redis`, `backend`, `frontend`) with `backend/.dockerignore` and `frontend/.dockerignore`; PostgreSQL 16 + PostGIS 3.4 and Redis 7.
- Use asynchronous programming appropriately. FastAPI async routes MUST NOT execute blocking I/O directly.
- SQLAlchemy models MUST use typed mappings (`Mapped[T]`), explicit `lazy="raise"` relationships, and `passive_deletes=True` alongside DB-level foreign-key cascade rules.
- The backend MUST use the asynchronous database stack end-to-end: `create_async_engine` + `async_sessionmaker` with a per-request async session dependency (`get_db`). Synchronous database access inside request handlers is prohibited.
- PostgreSQL in production MUST connect through `asyncpg`; local development and test suites MAY connect through `aiosqlite`. Synchronous drivers such as `psycopg2` are permitted only inside Alembic migration tooling.
- Blocking operations (`time.sleep`, synchronous HTTP clients, synchronous file or database I/O) MUST NOT appear inside `async` request handlers or services.
- Prefer Next.js Server Components by default. Use `'use client'` only when browser APIs, state, hooks, or client-side interaction require it.
- Keep responsibilities separated between API routes, services, repositories, and presentation components.
- Avoid unnecessary abstractions, duplicated business logic, and unrelated changes.
- Follow existing naming conventions and repository structure.

### VIII. Verifiable Quality & Human Accountability

Code quality MUST be demonstrated through reproducible verification, not assumptions or AI claims.

- Every change MUST pass the applicable linting, formatting, static type-checking, and automated tests before it is proposed for commit.
- Backend verification MUST include `ruff check app/`, `ruff format --check app/`, `mypy app/`, and `pytest tests/ -v`.
- Frontend verification MUST include `npm run lint`, `npm run type-check`, and `npm run test` (Vitest).
- Pre-commit hooks MUST be used to enforce repository checks, prevent secrets and oversized model files from being committed, and apply configured formatting.
- CI MUST validate changes in a clean environment, including the required database and Redis services where integration tests depend on them.
- The project quality workflow targets at least 80% test coverage as specified in the team's Quality Gates documentation.
- Human review MUST remain part of the Pull Request process. AI-generated code is not exempt from review.
- Contributors and AI agents MUST report verification results honestly. A command that was not executed MUST NOT be reported as passed.

## Additional Constraints

### Technology and Infrastructure

- The system follows a decoupled three-tier architecture.
- The frontend is delivered as a responsive Progressive Web App (PWA) using Next.js 14.2.35.
- The backend exposes RESTful APIs through FastAPI (11 v1 routers + `/health`).
- PostgreSQL 16 + PostGIS 3.4 is the authoritative persistent and geospatial data store (13 tables).
- Redis 7 supports distributed locking (with graceful DB fallback) and 300s AI-2 justification caching.
- VNPay is the designated cashless payment gateway.
- Google Gemini 2.5 Flash supports AI-1 Quick-Post extraction and AI-2 recommendation justifications / semantic search parsing.

### Required Project Structure for Tests

Backend tests:

- `backend/tests/conftest.py`
- `backend/tests/unit/`
- `backend/tests/integration/`
- `backend/tests/property/` (property-based tests using Hypothesis)

Frontend tests (Vitest + Testing Library + jsdom):

- `frontend/__tests__/components/`
- `frontend/__tests__/hooks/`

Test files SHOULD follow the naming conventions defined in `AGENTS.md` and the team's quality workflow documentation.

### Git and Commit Standards

- Use Conventional Commits.
- Supported commit prefixes include `feat`, `fix`, `test`, `refactor`, `docs`, and `chore`.
- Commit messages MUST clearly describe the affected scope and purpose.
- Never commit secrets, local environment files, or prohibited large model artifacts.
- Changes MUST be reviewed and validated before merging into `main`.

## Development Workflow & Quality Gates

Every feature, bug fix, or significant refactoring MUST follow this five-step development loop:

1. **Analyze & Plan:** Read relevant documentation, identify affected components, roles, dependencies, and edge cases.
2. **Write Tests First:** Add or update tests for the expected behavior and failure scenarios.
3. **Implement Code:** Make the smallest maintainable change that satisfies the requirements.
4. **Execute Verification Loop:** Run applicable checks, inspect failures, fix the underlying problems, and rerun verification.
5. **Propose Commit:** Report the changes and verification results, then propose a Conventional Commit message.

Changes MUST also pass the team's four Quality Gates:

1. **Gate 1 – AI Self-Verification:** Local tests, linting, formatting, and type-checking (`ruff`, `mypy`, `pytest`, `npm run lint`, `npm run type-check`, `npm run test`).
2. **Gate 2 – Git Pre-commit:** Automated checks for staged changes, secrets, oversized files, and formatting.
3. **Gate 3 – Human Pull Request Review:** Peer or Tech Lead review and Definition of Done verification.
4. **Gate 4 – CI/CD:** Automated verification in a clean GitHub Actions environment, including required services and test coverage checks.

Passing local tests does not replace human review or CI validation.

## Governance

- This Constitution defines the mandatory engineering principles for EcoBite and applies to all four team members and all AI Coding Agents contributing to the repository.
- The Constitution MUST be read together with `AGENTS.md`, the system architecture, API specification, database schema, and quality workflow documentation.
- If implementation guidance conflicts with this Constitution, the Constitution takes precedence for engineering principles and mandatory constraints. More specific technical details remain governed by the relevant project specifications unless they violate these principles.
- Every Pull Request MUST be checked for compliance with the applicable principles, security requirements, tests, and Quality Gates.
- Exceptions MUST be explicitly documented with their rationale, impact, and approval from the responsible team members before implementation.
- Amendments require team discussion and approval. Changes MUST update the version and amendment date and MUST be communicated to all contributors.
- AI Coding Agents MUST explain significant trade-offs and MUST NOT silently weaken security, food-safety, data-integrity, or testing requirements.
- The Constitution SHOULD be reviewed whenever the architecture, technology stack, or core business rules change.

**Version**: 1.3.0 | **Ratified**: Pending team approval | **Last Amended**: 2026-12-13

## Amendment Log

- **1.3.0 (2026-12-13)** — Full v1.0 release synchronization: updated Principles II–VIII and Appendix to reflect all 11 backend v1 routers + `/health`, 13 database tables, implemented `QuickPostService` (Spec 008 `evidence_span`/`verification_status`, `GEMINI_QUICK_POST_THINKING_BUDGET=0`), implemented `RecommendationService` + Layer 1 SQL `WHERE NOT EXISTS` (`recommendation_repo.py` + `app/core/allergens.py`), `GamificationService`, Vietnam timezone module (`app/core/time.py`), fail-closed `OptionalUser`, 45-minute default rush window, `SHA-256(HMAC-SHA256)` QR hash with TTL cap & rotation, `409` paid-order cancel block, 4-service Docker Compose + `backend/.dockerignore`, Next.js `14.2.35` with 13 routes / 12 services, and Vitest frontend testing. No principle was weakened.
- **1.2.0 (2026-11-20)** — Alignment with the current codebase: the VNPay payment flow (`POST /payments/vnpay/create-url`, `GET /payments/vnpay/ipn`, `GET /payments/vnpay/return` — HMAC-SHA512 signature verification with idempotent processing) and verified reviews (`POST /orders/{order_id}/review`, `GET /stores/{store_id}/reviews`) are now implemented in `backend/app/`, operating under Principles III and V. Added `backend/tests/property/` to the required test structure. No principle was weakened.
- **1.1.0 (2026-10-31)** — Hardened authentication wording (JWT `SECRET_KEY` via pydantic-settings, bcrypt pin 4.0.1), added async-stack end-to-end requirements, explicit ML lifespan/isolation constraints, and Quality Gates detail.
- **1.0.0** — Initial ratification draft of the eight Core Principles.

## Implementation Status Appendix (informational, non-normative)

As of 2026-12-13 (v1.0 release baseline):

- **Implemented backend domains (11 v1 routers + `/health`, 13 DB tables)**:
  - `auth` (consumer-only register with `extra="forbid"`, JSON/Form login with `403` inactive block, refresh), `users` (`/me`, `CONSUMER`-only `GET/PUT /me/preferences`), `stores` (onboard with GPS & HTTP(S) URL checks + in-place rejected resubmit, `/stores/me`, PostGIS `Geography(srid=4326)` Radar `/stores/nearby`, store detail, admin KYC pending & review), `menu` (CRUD with 6 `ItemCategory` values including `BEVERAGE`), `dishes` (single & batch menu-grounded publish, 45-min default rush window, active list, atomic quantity update, `DishStatus.INACTIVE`), `ml` (`POST /ml/parse-dish-nlp` via `QuickPostService` with Spec 008 verification & `503` fallback), `recommendations` (`GET /recommendations/personalized`, `POST /dishes/search-semantic` with fail-closed `OptionalUser` & Layer 1 SQL `WHERE NOT EXISTS` in `recommendation_repo.py`), `orders` (placement, history, store orders, detail with `has_reviewed` & `qr_token` visibility guard, `POST /orders/{id}/qr`, `POST /orders/verify-qr`, cancel blocking `PAID` with `409`), `payments` (VNPay `create-url`, HMAC-SHA512 idempotent `ipn`, stateless `return`), `reviews` (verified reviews + store rating aggregation), `gamification` (`/green-points/me`, `/vouchers`, `/vouchers/me`, `POST /vouchers/{id}/redeem`).
  - Core modules: `app/core/{config,security,logging,redis,time,allergens}.py`.
- **Implemented frontend (Next.js `14.2.35`, 13 routes, 12 services, Vitest)**:
  - Routes: `/`, `/login`, `/register`, `/orders`, `/orders/vnpay-return`, `/payment/vnpay-return` (alias), `/profile/preferences`, `/green-points`, `/store/onboard`, `/store/menu`, `/store/dishes`, `/store/verify-qr`, `/admin`.
  - Services: `auth`, `discovery`, `dish`, `gamification`, `menu`, `ml`, `order`, `payment`, `preference`, `recommendation`, `review`, `store` (`radar.service.ts` removed).
  - Test runner: Vitest 5.1 + Testing Library + jsdom (`npm run test`, `npm run test:coverage`).
- **Post-v1.0 roadmap items (explicitly out of v1.0 scope)**: Google OAuth2 social login, HTTP-Only refresh cookies & DB token revocation list, Nginx reverse proxy / Redis rate limiting, real-time push notifications delivery (schema table `notifications` ready), follow-up Alembic migration for PostGIS `GIST` / JSONB `GIN` / compound indexes, public Green Leaderboard, and local PyTorch CV inference weights.
