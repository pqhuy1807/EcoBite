# Feature Specification: Week 8 Go-Live, Coverage Closure, Real-User UAT & Release `v1.0.0` (PA5)

> **Feature Directory**: `specs/009-week8-golive-uat-coverage-release/`
> **Sprint / Milestone**: Sprint 5 — Tuần 8 (`07/12/2026 – 11/12/2026`, Internal Deadline `23:59 Thứ Sáu 11/12`, Moodle `12/12/2026`)
> **Release Target**: **EcoBite Release `v1.0.0`** (8 Core Features `F1`–`F8` + 2 AI Features `AI-1` & `AI-2` + 4-Service Docker Compose)
> **Strict Policy**: **FEATURE FREEZE** — không thêm tính năng nghiệp vụ mới; hạng mục *Voucher Checkout*, *Hybrid Menu Retrieval*, *UC-13/UC-14 Admin Consoles*, *DB-10 GIST/GIN/Compound Index Migration* và *ARCH-08/09 3-Tier Refactor* ghi vào *Future Work (Release 1.1)* tại `Changes.md`.
> **Baseline Commit**: `9111df0` (`origin/main` = `origin/dev`, AI Feature Freeze Tuần 7 đã đóng `06/12/2026`) · **Tiến độ 14/12/2026**: `US2` Backend (`>= 94%` coverage, `0` module `< 80%`, `test_allergen_invariant.py` đã gộp) & Frontend (`@vitest/coverage-v8` đã chạy + `19` files / `84` tests), 2-Phase Live PostgreSQL 18.3 / PostGIS 3.6 + Chrome UAT, và đồng bộ toàn bộ mã nguồn ↔ tài liệu đã hoàn tất.

---

## 1. Problem Statement & Objectives

Sau mốc **AI Feature Freeze Tuần 7 (`9111df0`)**, toàn bộ `48/48` deliverables của 4 thành viên (`F1`–`F8`, `AI-1` + Spec 008, `AI-2`, AI Frontend Suite, Docker 4-service, QA Test Plan) đã hợp nhất trên `main` và `dev`. Để chốt **Release `v1.0.0` (PA5)** đạt chuẩn nghiệm thu DoD (`docs/05_Agile_Roadmap_and_Kanban.md`), Tuần 8 cần giải quyết triệt để **4 mục tiêu đóng gói & kiểm chứng cuối cùng**:

1. **Khóa Coverage Gate `>= 80%` trên cả Backend & Frontend**:
   - Backend hiện đạt tổng **`90%`** (`524+` tests PASS), nhưng còn `7/76` module dưới `80%` (`payment_repo.py 37%`, `session.py 60%`, `order_service.py 62%`, `dish_repo.py 69%`, `ml.py 72%`, `auth.py service 73%`, `auth.py endpoint 79%`) và còn 2 file `test_allergen_invariant.py` trùng vị trí.
   - Frontend đang bị `BLOCKED` ở lệnh `npm run test:coverage` do thiếu runtime `@vitest/coverage-v8` trong `node_modules`.
2. **Kiểm chứng Triển khai Thực tế (4-Service Docker Compose E2E)**:
   - Xác minh hệ thống chạy sạch bằng 1 lệnh `docker compose up -d --build` + `alembic upgrade head` + `python -m app.db.seed` trên đủ 4 container (`postgres`, `redis`, `backend`, `frontend`).
3. **Kiểm thử Nghiệm thu Như Người Dùng Thật (Real-User UAT — 3 Vai Trò + Chaos/Edge Cases)**:
   - Thực thi kiểm thử đầu-cuối trên trình duyệt thật (`http://localhost:3000`, không mock) cho `ADMIN`, `STORE_PARTNER`, `CONSUMER` cùng các kịch bản lỗi thực tế (từ chối micro, đặt lố tồn kho `409`, quét QR lần 2 chống Replay, tắt key Gemini không crash `500`, lọc cứng dị ứng `0%` rò rỉ).
4. **Hoàn thiện Gói Bàn giao PA5 & Gắn Tag `v1.0.0`**:
   - Tổng hợp báo cáo cuối kỳ (`reportPA5.md` + `reportPA5.pdf`), `Changes.md`, `Git_log_commit.txt`, Video Demo Release `1.0`, chạy `pre-commit run --all-files`, cross-review 4/4 thành viên và gắn annotated tag **`v1.0.0`**.

---

## 2. User Stories & Acceptance Criteria

### US1 — One-Command 4-Service Docker Compose Deployment (Priority: P0, Phúc + Huy)
*As a Grading Instructor or DevOps Reviewer, I want to start the entire EcoBite platform locally with a single `docker compose up -d --build` workflow so that PostgreSQL/PostGIS, Redis, FastAPI, and Next.js run cleanly together.*

- **Given** a fresh clone with `.env` and `backend/.env` populated from `.env.example`, **When** running `docker compose config --quiet`, `docker compose up -d --build`, `alembic upgrade head`, and `python -m app.db.seed`, **Then** all 4 containers reach `healthy`/`running`, `GET http://localhost:8000/docs` returns `200`, and `http://localhost:3000` loads seeded TP.HCM stores without CORS errors.

### US2 — Full Backend & Frontend Coverage Closure `>= 80%` (Priority: P0, Phúc + Thịnh + Tony)
*As a QA Lead enforcing the Team Contract DoD, I want both Backend and Frontend automated test suites to produce verified coverage reports (`>= 80%`) with zero blocked dependencies and zero duplicate test files.*

- **Given** `backend/tests/` after deduplicating `test_allergen_invariant.py` and adding tests for the 7 sub-80% modules, **When** running `pytest tests/ --cov=app --cov-report=term-missing`, **Then** all tests pass (`0` failed), total backend coverage is `>= 92%`, and core modules (`payment_repo`, `dish_repo`, `order_service`, `auth`, `ml`, `session`) reach `>= 80%`.
- **Given** `frontend/` after `npm ci --legacy-peer-deps` restores `@vitest/coverage-v8`, **When** running `npm run test:coverage`, **Then** the command exits `0`, emits a real per-file coverage report (removing `BLOCKED` from `03_PA5_AI_Test_Plan.md`), and all 4 FE gates (`lint`, `type-check`, `test:coverage`, `build`) exit `0`.

### US3 — Real-User End-to-End UAT Across 3 Personas & Edge Cases (Priority: P0, Tony + Cả nhóm)
*As a Product Owner validating Release `1.0`, I want every core and AI journey tested like a real user on Chrome (desktop & mobile 390×844) against the live Docker stack, with zero console errors and zero HTTP `500`s.*

- **Given** the live 4-service Docker Compose stack seeded with `seed.py`, **When** all 4 members execute the checklist in `docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md` (`ADMIN` KYC → `STORE_PARTNER` Menu + AI-1 Voice/Text Quick-Post + QR Scan → `CONSUMER` 14 EU FIC Allergens + AI-2 Top-3 & Semantic Search + Radar + COD/VNPay + QR Replay Block + Reviews + Green Points/Vouchers + Chaos/Edge cases), **Then** 100% of P0/P1 UAT cases PASS and all 4 members sign off.

### US4 — Final PA5 Report, Release `1.0` Demo Video & `v1.0.0` Tag (Priority: P0, Huy + Cả nhóm)
*As Group 05 submitting PA5, I want a verified, cross-reviewed submission package (`reportPA5.md`/`.pdf`, `Changes.md`, `Git_log_commit.txt`, Jira Sprint 5 screenshots, 5–8 min 1080p Demo Video, and git tag `v1.0.0`) ready before `23:59` `11/12/2026`.*

- **Given** Code Freeze (`21:00` `10/12`), **When** running all Final Quality Gates (`ruff`, `mypy`, `pytest --cov`, FE 4-gate, `docker compose config`, `pre-commit run --all-files`) and cross-reviewing all artifacts, **Then** every metric cited in `PA5.pdf` matches real execution logs, zero secrets are tracked, and annotated tag `v1.0.0` is pushed to `origin/main`.

---

## 3. Non-Functional Requirements & Guardrails

| ID | Requirement | Verification |
| :--- | :--- | :--- |
| **NFR-01** | Zero secrets / `.env` / files `> 5 MB` committed (Guardrail #1 & #8) | `pre-commit run --all-files` exit `0` |
| **NFR-02** | Zero allergen leakage (`0.0%`) in live UAT & automated SQL tests (Guardrail #7) | `test_allergen_invariant.py` + UAT Case `UAT-C02` |
| **NFR-03** | Zero HTTP `500` or blank white screen when Gemini key is missing/invalid | Fault-injection tests + UAT Case `UAT-E03` |
| **NFR-04** | All 4 Quality Gates green before tagging `v1.0.0` | BE (`ruff`, `mypy`, `pytest --cov`), FE (`lint`, `type-check`, `test:coverage`, `build`), Docker, `pre-commit` |
