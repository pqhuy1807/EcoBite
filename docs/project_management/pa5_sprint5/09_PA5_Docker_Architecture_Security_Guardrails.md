# PA5 — Docker 4-Service Architecture & Security Guardrails (#1–#8)

This section documents the Docker Compose 4-service architecture and the 8 inviolable security guardrails enforced across the EcoBite platform.

---

## 1. Docker 4-Service Architecture

The platform runs as 4 services orchestrated by `docker-compose.yml` at the repo root:

| Service | Image | Port | Role |
|---------|-------|------|------|
| `postgres` | `postgis/postgis:16-3.4-alpine` | 5432 | Primary database with PostGIS 3.4 for geo queries |
| `redis` | `redis:7-alpine` | 6379 | Distributed locks + AI-2 cache (300s TTL) |
| `backend` | `./backend/Dockerfile` | 8000 | FastAPI application (asyncpg + SQLAlchemy 2.0) |
| `frontend` | `./frontend/Dockerfile` | 3000 | Next.js 14 App Router (port 3000) |

All services communicate over `ecobite_network`. Health checks:
- `postgres`: `pg_isready`
- `redis`: `redis-cli ping`
- `backend`: `GET /health` (liveness probe)
- `frontend`: HTTP 200 on port 3000

Startup order: `postgres` → `redis` → `backend` (depends_on postgres & redis `service_healthy`) → `frontend` (depends_on backend `service_healthy`).

Environment variables (zero secrets — see `.env.example`):
- `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `VNP_*`, `GEMINI_*`, `CORS_ORIGINS`, `NEXT_PUBLIC_API_BASE_URL`

---

## 2. Security Guardrails (#1–#8)

### Guardrail #1 — No Committed Secrets
No `.env`, token, key, or credential is ever committed to git. All runtime configuration is loaded via `pydantic-settings` at `backend/app/core/config.py` (`case_sensitive=True`, `extra="ignore"`). Template values exist only in `.env.example` (root and `backend/`). A pre-commit hook (`forbid-env-files`) blocks any attempt to stage `.env` or secret-bearing files.

### Guardrail #2 — Role-Based Access Control (RBAC)
Every sensitive API endpoint is wrapped with FastAPI dependency injection from `backend/app/api/deps.py`:
- `require_roles(*roles)` — enforces `UserRole.CONSUMER` / `STORE_PARTNER` / `ADMIN`
- `require_store_owner` — verifies the authenticated user owns the addressed store/resource
- `CurrentUser` — resolves the JWT-bearing user, rejects inactive accounts (`403`)
- `OptionalUser` — fail-closed for public endpoints: no header → `None`; invalid/expired token → `401`

### Guardrail #3 — QR Code Security & VNPay HMAC
- Pickup QR tokens are signed with HMAC-SHA256 (`QR_SIGNATURE_SECRET`), stored as `SHA-256(HMAC-SHA256(...))` in `qr_tokens.token_hash`
- QR TTL is clamped by `min(pickup_deadline, now + QR_TOKEN_VALIDITY_MINUTES)` (60 minutes), auto-rotates on expiry if unused
- Atomic `is_used` flag check in DB prevents replay attacks
- `qr_token` is hidden from `STORE_PARTNER`, `ADMIN`, and unpaid `VNPAY` orders
- VNPay IPN webhooks verified with HMAC-SHA512 (`VNP_HASH_SECRET`), checking `vnp_TmnCode`, `vnp_Amount`, `vnp_TransactionStatus`; idempotent DB transitions under Redis distributed lock

### Guardrail #4 — Anti-Over-Selling (Atomic Inventory)
All `remaining_quantity` decrements use `dish_repo.atomic_decrement_quantity`:
```sql
UPDATE dishes
SET remaining_quantity = remaining_quantity - :qty
WHERE id = :dish_id AND remaining_quantity >= :qty
```
Executed inside a DB transaction, combined with a Redis distributed lock (`SET NX EX` + Lua compare-and-delete) for the order. Degrades safely to DB-only when Redis is unavailable.

### Guardrail #5 — Rule-Based Time-Shift Discounting
No AI-driven pricing. Discounts are computed deterministically by `Asia/Ho_Chi_Minh` server clock:
- Standard rescue window: 50% off (`rescue_price`)
- Final 45-minute rush window: 70% off (`rule_discount_price`)
- Optional `override_discounted_price` set by store owner
- `DishService.calculate_time_shifted_discount()` and `serialize_dish()` compute `current_price` dynamically; `rescue_price` is always persisted as canonical 50% (or override), independent of rush-window timing

### Guardrail #6 — AI GenAI Security & Structured Output (Menu Grounding + 2-Tier Allergens)
All Google Gemini 2.5 Flash calls use Pydantic Structured Output schemas (`QuickPostExtractionResponse` at `backend/app/schemas/nlp.py`). The 14 EU FIC allergens are canonicalized via `EUAllergen` enum at `backend/app/core/allergens.py`. Allergen detection is split into 2 tiers:
- `EXPLICIT`: declared directly by the store partner
- `INFERRED`: inferred by AI from Vietnamese culinary knowledge
Each warning carries `evidence_span` and `verification_status` (Spec 008). Menu grounding cross-references the store's active `MenuItem` catalog to inherit verified `original_price` and images. `GEMINI_QUICK_POST_THINKING_BUDGET=0` disables thinking for P95 < 3s.

### Guardrail #7 — Allergen Hard Invariant (SQL-Level Filter)
Recommendation allergen filtering is executed **100% in SQL** via `WHERE NOT EXISTS` over BOTH `dishes.allergens` and `menu_items.base_allergens` in `backend/app/repositories/recommendation_repo.py::fetch_safe_candidates()`. Dual-dialect support:
- PostgreSQL: `jsonb_array_elements` + PostGIS `ST_DWithin` (Geography SRID 4326)
- SQLite: `json_each` + Haversine formula (test parity)
No Python post-filtering is trusted for allergen safety. The deprecated `allergen_filter_service.py` is kept only for backward-compatible unit tests.

### Guardrail #8 — Decoupled ML Runtime
No heavy ML training libraries (`ultralytics`, `jupyterlab`, `matplotlib`) in `backend/requirements.txt`. All training lives in `ml/` workspace (`ml/requirements.txt`, `ml/eval/`). Backend serves inference only: `torch` runtime + `google-genai` SDK. Model weights (`.pt`) live outside git at `../ml/weights`; pre-commit blocks any file > 5 MB.

---

## 3. Network & Deployment

- `backend/.dockerignore` excludes `.venv`, `.env`, caches, and test data
- `frontend/.dockerignore` excludes `node_modules`, `.next`, `.env`
- Multi-stage `frontend/Dockerfile` (Node 20 Alpine): `npm ci` → `npm run build` → `npm run start` on port 3000, with healthcheck
- Root `docker-compose.yml` mounts `ecobite_network` for inter-service communication; zero secrets in image layers
