# 📊 Theo dõi Tiến độ & Scrum Log — Sprint 5 (PA5)

> **Trạng thái hiện tại (`04/12/2026`)**: `IN PROGRESS` *(Tuần 7 đang triển khai theo `05_Week7_Detailed_Action_Plan.md`; đã đóng sổ PA4 tag `v0.3.0-pa4` và đồng bộ `dev` → `main` tại `75790e2`)*.

---

## 1. Bảng Trạng thái Công việc PA5

| Hạng mục | Mô tả | Người phụ trách | Trạng thái | Ghi chú |
| :--- | :--- | :--- | :---: | :--- |
| **AI-1 Backend & Eval** | `quick_post_service.py` + `POST /ml/parse-dish-nlp` + `eval_ai1_quick_post.py` + `research_ai1_quick_post_eval.md` | Phùng Quốc Huy | `DONE` | Đã merge `bdf068e` (`5a993b0`) |
| **AI-2 SQL Filter, Preferences & Eval** | `core/allergens.py` + `/users/me/preferences` + SQL `WHERE NOT EXISTS` Hard Filter + `eval_ai2_recommendation.py` + `research_ai2_recommendation_eval.md` | Đặng Trọng Phúc | `DONE` | Đã merge (`70eaaf5`..`3aa143b`) |
| **AI-2 Scoring & Search (Gemini Live)** | Heuristic Scoring + Gemini 2.5 Flash Async Justification + Semantic Search Regex Fallback | Phùng Quốc Huy / Phúc | `IN PROGRESS` | Baseline đã có; còn hoàn thiện adapter Gemini live & faithfulness guard (`EC5-03`) |
| **AI Frontend Suite** | Voice Recorder Draft Cards + Smart Recs + Semantic Search + `/profile/preferences` + Vitest | Võ Ngọc Thịnh | `DONE` | Đã merge (`b24d924`) |
| **Docker 4-service Packaging** | `frontend/Dockerfile`, `frontend/.dockerignore`, `docker-compose.yml` 4 services & `.env.example` | Phùng Quốc Huy | `DONE` | Đã merge (`914a2bf`, `307082f`, `75790e2`) |
| **AI Safety & Coverage QA** | `03_PA5_AI_Test_Plan.md` + `test_allergen_invariant.py` + Coverage `>= 80%` + UAT | Đàng Thế Tony | `IN PROGRESS` | Guardrail #7 & DoD `05_Agile_Roadmap` |
| **Go-Live & PA5 Report** | `docs/PA5.md`, `PA5.pdf`, Release `1.0`, Video Demo | Cả nhóm (Huy PM) | `PLANNED` | Internal Deadline `11/12/2026` |

---

## 2. Nhật ký Họp & Blocker Sprint 5

- **Sprint 5 Planning**: Đã chốt kế hoạch Tuần 7 tại `05_Week7_Detailed_Action_Plan.md` (`02/12/2026`).
- **Đóng sổ PA4 & Đồng bộ `main` (`04/12/2026`)**: Đã gắn tag `v0.3.0-pa4` tại commit PA4 cuối (`4203774`) và merge `dev` (`75790e2`) vào `main`.
- **Họp Chốt Tuần 7 (AI Feature Freeze)**: Dự kiến **20:30 Chủ Nhật `06/12/2026`** (Google Meet).
- **Mốc Internal Deadline**: `23:59 Thứ Sáu, 11/12/2026`.
- **Mốc Nộp PA5 Chính thức**: `12/12/2026`.
