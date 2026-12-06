# Implementation Plan: Week 8 Go-Live, Coverage Closure, Real-User UAT & Release `v1.0.0`

> **Spec**: [`spec.md`](./spec.md) · **Action Plan**: [`docs/project_management/pa5_sprint5/06_Week8_Detailed_Action_Plan.md`](../../docs/project_management/pa5_sprint5/06_Week8_Detailed_Action_Plan.md)
> **UAT Script**: [`docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md`](../../docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md)

---

## 1. Execution Architecture (4 Disjoint Lanes — Zero Git Conflicts)

```text
Baseline: origin/main == origin/dev == 9111df0 (07/12/2026)
   │
   ├── Lane A (Phúc: chore/pa5-docker-e2e-and-be-cov)
   │     • Verify 4-service Docker Compose + Alembic + Seed + CORS
   │     • Add unit tests: payment_repo (37%->85%+), dish_repo (69%->85%+), order_service (62%->80%+)
   │     • Fix any backend bug discovered during UAT
   │
   ├── Lane B (Thịnh: test/pa5-fe-coverage-and-uat-polish)
   │     • Restore @vitest/coverage-v8 via `npm ci --legacy-peer-deps`
   │     • Measure FE coverage + add Vitest for api-client, allergens, AI services/components
   │     • Polish UI edge cases during UAT + record 1080p demo clips
   │
   ├── Lane C (Tony: qa/pa5-uat-signoff-and-final-gate)
   │     • Deduplicate test_allergen_invariant.py (keep tests/integration/)
   │     • Add tests: auth.py (73%/79%), ml.py (72%), session.py (60%) -> >=80%
   │     • Update 03_PA5_AI_Test_Plan.md (BE + FE coverage) & lead UAT Sign-off (04_PA5_UAT...)
   │     • Execute Final Gate + `pre-commit run --all-files`
   │
   └── Lane D (Huy: docs/pa5-report-and-release-v1)
         • Coordinate Docker UAT & review PRs (Phúc, Tony)
         • Compile reportPA5.md/.pdf, Changes.md, Git_log_commit.txt, Jira Sprint 5 proofs
         • Assemble Video Demo Release 1.0, close Sprint 5 trackers & push tag `v1.0.0`
```

---

## 2. Exact File Ownership Matrix

| Owner | Branch | Owned Files |
| :--- | :--- | :--- |
| **Đặng Trọng Phúc** | `chore/pa5-docker-e2e-and-be-cov` | `docker-compose.yml`, `backend/Dockerfile`, `backend/tests/unit/test_payment_repo.py`, `backend/tests/unit/test_dish_repo.py`, `backend/tests/unit/test_order_service.py` |
| **Võ Ngọc Thịnh** | `test/pa5-fe-coverage-and-uat-polish` | `frontend/package.json` / `package-lock.json`, `frontend/__tests__/**`, `frontend/src/**` (UI polish only) |
| **Đàng Thế Tony** | `qa/pa5-uat-signoff-and-final-gate` | `backend/tests/test_allergen_invariant.py` *(cleanup)*, `backend/tests/unit/test_auth_service.py`, `backend/tests/integration/test_api_ml.py`, `docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md`, `04_PA5_UAT_Signoff_and_Demo_Script.md` |
| **Phùng Quốc Huy** | `docs/pa5-report-and-release-v1` | `report/PA5-Group05/**`, `Changes.md`, `Git_log_commit.txt`, `docs/project_management/00_Overall_Roadmap_and_PA_Tracker.md`, `docs/project_management/pa5_sprint5/02_Sprint5_Progress_Tracker.md`, `specs/README.md` |

---

## 3. Daily Integration Checkpoints
- **Mon `07/12` EOD**: Docker 4-service verified `healthy`; `@vitest/coverage-v8` unblocked; `test_allergen_invariant.py` deduplicated.
- **Tue `08/12` EOD**: All BE & FE coverage PRs merged to `dev`; `03_PA5_AI_Test_Plan.md` updated with real BE (`>= 92%`) and FE coverage tables.
- **Wed `09/12` EOD**: Real-User UAT executed on live Docker stack across all 3 roles + chaos scenarios; `04_PA5_UAT_Signoff_and_Demo_Script.md` signed off.
- **Thu `10/12` `21:00`**: **Code Freeze** — 1080p Demo Video assembled, `reportPA5.md` finalized, Final Quality Gate + `pre-commit run --all-files` exit `0`.
- **Fri `11/12` `23:59`**: **Internal Deadline** — 4/4 cross-review complete, `reportPA5.pdf` exported, `main` == `dev`, annotated tag **`v1.0.0`** pushed to `origin`.
