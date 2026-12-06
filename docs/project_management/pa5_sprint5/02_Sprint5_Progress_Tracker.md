# 📊 Theo dõi Tiến độ & Scrum Log — Sprint 5 (PA5)

> **Trạng thái hiện tại (`06/12/2026` — ĐÓNG TUẦN 7 / AI FEATURE FREEZE)**: `AI FEATURE FREEZE REACHED` *(100% BE + FE của AI-1 & AI-2, Eval/Research AI-1 & AI-2, Docker 4-service, và Backend Coverage Baseline `90%` đã đồng bộ trên `main` & `dev`; chuyển sang Tuần 8: FE Coverage, UAT 3 vai trò, Báo cáo `PA5` & Release `v1.0.0`)*.

---

## 1. Bảng Trạng thái Công việc PA5

| Hạng mục | Mô tả | Người phụ trách | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| **AI-1 Backend, Eval & Spec 008** | `quick_post_service.py` + `POST /ml/parse-dish-nlp` + Deterministic Evidence Verifier + Safety Backstop + 60-case Ablation (`A0`–`A4`) | Phùng Quốc Huy | `DONE` | Merged `bdf068e` & `4e0fd42` (`100%` schema, `99.32%` recall, `95.89%` 2-tier) |
| **AI-2 SQL Filter, Preferences & Eval** | `core/allergens.py` + `/users/me/preferences` + SQL `WHERE NOT EXISTS` Hard Filter + `eval_ai2_recommendation.py` + `research_ai2_recommendation_eval.md` | Đặng Trọng Phúc | `DONE` | Đã merge (`70eaaf5`..`3aa143b`, `0.0%` allergen leakage) |
| **AI-2 Scoring & Search (Gemini Live)** | Heuristic Scoring + Gemini Async Justification + Redis Cache + Semantic Search & Fallback | Đặng Trọng Phúc | `DONE` | Đã merge (`5df09c7`, `5581fe3`, `ca793be`, `ae55980` pricing fix) |
| **AI Frontend Suite** | Voice Recorder Draft Cards + Smart Recs + Semantic Search + `/profile/preferences` + Vitest (`13` files / `49` tests) | Võ Ngọc Thịnh | `DONE` | Đã merge (`b24d924`, `npm run lint`/`type-check`/`test`/`build` PASS) |
| **Docker 4-service Packaging** | `frontend/Dockerfile` (`legacy-peer-deps`), `frontend/.dockerignore`, `docker-compose.yml` 4 services & `.env.example` | Phùng Quốc Huy | `DONE` | Đã merge (`914a2bf`, `307082f`, `75790e2`, `2cb24bf`) |
| **AI Safety & Coverage QA** | `03_PA5_AI_Test_Plan.md` + `test_allergen_invariant.py` + Resilience/Fault-Injection + Coverage Baseline | Đàng Thế Tony | `DONE (W7)` | Đã merge (`529ee22`, `f44a2ec`): **BE Coverage `90%`** (`524` tests PASS); Tuần 8 đo tiếp FE coverage (`@vitest/coverage-v8`) |
| **Go-Live & PA5 Report** | FE Coverage, UAT 3 roles trên Docker Compose, `docs/PA5.md`/`.pdf`, Video Demo & tag `v1.0.0` | Cả nhóm (Huy PM) | `IN PROGRESS (W8)` | Internal Deadline `11/12/2026` · Nộp Moodle `12/12/2026` |

---

## 2. Nhật ký Họp & Blocker Sprint 5

- **Sprint 5 Planning**: Đã chốt kế hoạch Tuần 7 tại `05_Week7_Detailed_Action_Plan.md` (`02/12/2026`).
- **Đóng sổ PA4 & Đồng bộ `main` (`04/12/2026`)**: Đã gắn tag `v0.3.0-pa4` tại commit PA4 cuối (`4203774`) và merge `dev` (`75790e2`) vào `main`.
- **Đóng Tuần 7 — AI Feature Freeze (`06/12/2026`)**: `origin/main` và `origin/dev` đồng bộ `100%` (`48/48` deliverables của 4 thành viên đã merge); BE Coverage đạt `90%` (`524` tests PASS), `ruff check app/ tests/` & `mypy app/` xanh `0` lỗi; chuyển sang Tuần 8 hoàn thiện FE coverage (`@vitest/coverage-v8`), UAT 4-service Docker Compose, `docs/PA5.md`/`.pdf` và Video Demo `v1.0.0`.
- **Mốc Internal Deadline**: `23:59 Thứ Sáu, 11/12/2026`.
- **Mốc Nộp PA5 Chính thức**: `12/12/2026`.
