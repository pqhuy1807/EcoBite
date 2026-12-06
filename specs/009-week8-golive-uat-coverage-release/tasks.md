# Tasks: Week 8 Go-Live, Coverage Closure, Real-User UAT & Release `v1.0.0` (PA5)

> **Input**: [`spec.md`](./spec.md), [`plan.md`](./plan.md), [`06_Week8_Detailed_Action_Plan.md`](../../docs/project_management/pa5_sprint5/06_Week8_Detailed_Action_Plan.md)
> **Timeline**: `07/12/2026 – 11/12/2026` (Code Freeze `21:00` `10/12`, Internal Deadline `23:59` `11/12`, Moodle `12/12`)
> **Format**: `[ID] [P?] [Story] [Owner] Description`

---

## Phase 1: Docker 4-Service Verification & Dependency Unblock (`Mon 07/12`)

- [ ] **W8-T001** [US1] [Phúc] Verify `docker compose config --quiet` and boot clean 4-service stack (`docker compose up -d --build` + `alembic upgrade head` + `python -m app.db.seed`), confirming all 4 containers (`postgres`, `redis`, `backend`, `frontend`) are `healthy` and CORS/API connectivity works end-to-end
- [ ] **W8-T002** [P] [US1] [Huy] Verify live AI-1 (`POST /api/v1/ml/parse-dish-nlp`) and AI-2 (`GET /recommendations/personalized`, `POST /dishes/search-semantic`) inside the running Docker backend container with real Gemini API key and seeded TP.HCM catalog
- [ ] **W8-T003** [P] [US2] [Thịnh] Restore `@vitest/coverage-v8@5.1.1` via `cd frontend && npm ci --legacy-peer-deps`, execute `npm run test:coverage` cleanly (exit `0`), and share per-file FE coverage baseline with Tony
- [ ] **W8-T004** [P] [US2] [Tony] Audit and deduplicate `backend/tests/test_allergen_invariant.py` vs `backend/tests/integration/test_allergen_invariant.py` (merge unique cases into `tests/integration/test_allergen_invariant.py` and remove duplicate file)

**Checkpoint 1**: Clean 4-service Docker stack running live; FE coverage runner unblocked; test tree clean.

---

## Phase 2: Backend & Frontend Coverage Closure `>= 80%` (`Mon 07/12 – Tue 08/12`)

- [ ] **W8-T005** [P] [US2] [Phúc] Create `backend/tests/unit/test_payment_repo.py` covering create/lookup/update/commit/flush paths to raise `app/repositories/payment_repo.py` from `37%` to `>= 85%`
- [ ] **W8-T006** [P] [US2] [Phúc] Expand unit tests for `app/repositories/dish_repo.py` (`69%` → `>= 85%`) and `app/services/order_service.py` (`62%` → `>= 80%`) covering atomic decrement edge cases, cancellation stock restore, and status guard branches
- [ ] **W8-T007** [P] [US2] [Tony] Add unit/integration tests raising the 4 remaining sub-80% backend modules (`app/api/v1/endpoints/auth.py` `79%`, `app/services/auth.py` `73%`, `app/api/v1/endpoints/ml.py` `72%`, `app/db/session.py` `60%`) to `>= 80%`
- [ ] **W8-T008** [P] [US2] [Thịnh] Add Vitest suites in `frontend/__tests__/` for high-priority FE modules (`src/lib/api-client.ts`, `src/lib/allergens.ts`, `ml/preference/recommendation` services, and AI components) and confirm all 4 FE gates (`lint`, `type-check`, `test:coverage`, `build`) exit `0`
- [ ] **W8-T009** [US2] [Tony] Re-run official BE (`pytest tests/ --cov=app --cov-report=term-missing`) and FE (`npm run test:coverage`) measurements and update Section 5 of `docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md` (removing all `BLOCKED` / `NOT MEASURED` entries)

**Checkpoint 2**: Verified Backend (`>= 92%`) and Frontend coverage reports recorded in `03_PA5_AI_Test_Plan.md`.

---

## Phase 3: Real-User UAT (3 Personas + Chaos/Edge Cases) & Polish (`Wed 09/12`)

- [ ] **W8-T010** [US3] [Tony + Cả nhóm] Execute full Real-User UAT checklist in `docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md` on live Chrome (`http://localhost:3000` + Docker 4-service, desktop & mobile `390×844`):
  - Journey 1: `ADMIN` KYC Approval (`/admin`) + `STORE_PARTNER` Menu (`/store/menu`) + **AI-1 Voice/Text Quick-Post** (`/store/dishes`) + QR Verification (`/store/verify-qr`)
  - Journey 2: `CONSUMER` 14 EU FIC Allergens (`/profile/preferences`) + **AI-2 Top-3 & Semantic Search (`0%` leakage)** + Radar + COD/VNPay Checkout + QR Anti-Replay + Verified Review + Green Points/Voucher Redeem (`/green-points`)
  - Journey 3: Chaos/Edge Cases (`409` oversell guard, mic permission denied fallback, missing Gemini key zero-`500` fallback, DevTools Console/Network zero errors)
- [ ] **W8-T011** [P] [US3] [Phúc + Thịnh] Fix any P0/P1 backend or frontend defects found during UAT and re-verify affected journeys
- [ ] **W8-T012** [US3] [Tony] Record final PASS/FAIL evidence, screenshots, and 4/4 member sign-off in `docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md`

**Checkpoint 3**: Real-User UAT 100% PASS and signed off by all 4 team members.

---

## Phase 4: PA5 Final Report, Demo Video `1.0`, Final Gate & Tag `v1.0.0` (`Thu 10/12 – Fri 11/12`)

- [ ] **W8-T013** [P] [US4] [Thịnh] Capture clean 1080p UI screenshots and screen recordings for all 3 personas (following the minute-by-minute Demo Script in `04_PA5_UAT_Signoff_and_Demo_Script.md`)
- [ ] **W8-T014** [P] [US4] [Phúc] Deliver the Docker 4-service Architecture & Security Guardrails (#1–#8) section for the PA5 report and record any Backend/Swagger demo clips needed
- [ ] **W8-T015** [US4] [Huy] Compile `report/PA5-Group05/reportPA5.md` integrating AI-1 (`research_ai1_quick_post_eval.md`), AI-2 (`research_ai2_recommendation_eval.md`), QA Coverage (`03_PA5_AI_Test_Plan.md`), UAT Sign-off (`04_PA5_UAT_Signoff_and_Demo_Script.md`), Jira Sprint 5 screenshots/Burndown, User/Docker Guide, and Future Work (*Release 1.1*)
- [ ] **W8-T016** [US4] [Huy] Assemble, narrate/subtitle, and review **Video Demo Release `1.0`** (5–8 min)
- [ ] **W8-T017** [US4] [Tony] After **21:00 Thu `10/12` Code Freeze**, run full Final Quality Gate across repo: `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ --cov=app`, FE 4-gate, `docker compose config --quiet`, and `pre-commit run --all-files` (all exit `0`)
- [ ] **W8-T018** [US4] [Cả nhóm] Cross-review `reportPA5.md`/`reportPA5.pdf`, `Changes.md`, `Git_log_commit.txt`, and Video Demo Release `1.0` (verifying 100% factual alignment with test logs)
- [ ] **W8-T019** [US4] [Huy] Export `report/PA5-Group05/reportPA5.pdf`, update `Changes.md`, `Git_log_commit.txt`, `00_Overall_Roadmap_and_PA_Tracker.md`, `02_Sprint5_Progress_Tracker.md`, and `specs/README.md`
- [ ] **W8-T020** [US4] [Huy] Sync `main` == `dev`, create annotated git tag **`v1.0.0`**, push `origin main dev v1.0.0` before **23:59 Fri `11/12/2026`**, and prepare final Moodle submission package for **Sat `12/12/2026`**
