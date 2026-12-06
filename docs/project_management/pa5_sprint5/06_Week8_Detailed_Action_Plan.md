# 📅 Kế hoạch Hành động & Giao việc Chi tiết Tuần 8 (`07/12/2026 – 11/12/2026`)

> **Bối cảnh & Mục tiêu Tuần 8 (Nửa cuối Sprint 5 / PA5 — Release `v1.0.0` Go-Live)**:
> - **Mốc PA5 (Release `1.0` — Final Acceptance)**: Internal Deadline **23:59 Thứ Sáu `11/12/2026`** · Nộp Moodle **Thứ Bảy `12/12/2026`** (annotated tag **`v1.0.0`**).
> - **Hiện trạng đầu Tuần 8 (`07/12`, mốc `origin/main` = `origin/dev` = `9111df0`)**:
>   - **AI Feature Freeze ĐẠT 100%**: Toàn bộ `48/48` deliverables Tuần 7 của 4 thành viên (AI-1 + Spec 008 60-case Ablation, AI-2 SQL Hard Filter + Gemini Async + Eval, AI Frontend Suite, Docker 4-service, QA Test Plan) đã đồng bộ trên cả `main` và `dev`.
>   - **Chất lượng hiện tại**:
>     - Backend: `ruff check app/ tests/` & `ruff format --check` (`128/128`), `mypy app/` (`76/76`) exit `0`; `pytest` đạt **`524+` tests PASS**, tổng **Backend Coverage = `90%`** (`69/76` file `>= 80%`, còn `7` module dưới `80%`).
>     - Frontend: `npm run lint`, `npm run type-check`, `npm run test` (`13` files / `49` tests), `npm run build` exit `0`; **riêng `npm run test:coverage` đang `BLOCKED`** do thiếu runtime `@vitest/coverage-v8` trong `node_modules`.
> - **Nguyên tắc Vàng Tuần 8 (STRICT FEATURE FREEZE)**:
>   - ❌ **KHÔNG thêm tính năng mới** (hạng mục *áp Voucher vào Checkout* chốt đưa vào mục **Future Work — Release 1.1** trong báo cáo PA5 để bảo vệ độ ổn định tuyệt đối cho Go-Live).
>   - ✅ Tập trung 100% vào 4 trụ cột: **(1) Khóa Coverage BE & FE**, **(2) Nghiệm thu Docker Compose 4-service & UAT 3 vai trò**, **(3) Hoàn thiện Báo cáo PA5 + Video Demo Release 1.0**, và **(4) Đóng gói & Tag `v1.0.0`**.

---

## 1. Quy tắc Git Hygiene & Phân nhánh 1-1 Tuần 8

1. **Đồng bộ trước khi bắt đầu**: Tất cả thành viên chạy `git pull origin dev` về đúng mốc **`9111df0`** (trùng `origin/main`).
2. **Phân nhánh 1-1 theo lane (tránh xung đột Git)**:
   - **Phùng Quốc Huy**: `docs/pa5-report-and-release-v1` *(sở hữu `report/PA5-Group05/`, `docs/PA5.md`/`.pdf`, `Changes.md`, `Git_log_commit.txt`, `00_Overall_Roadmap_and_PA_Tracker.md`, `02_Sprint5_Progress_Tracker.md`, `specs/README.md`)*
   - **Đặng Trọng Phúc**: `chore/pa5-docker-e2e-and-be-cov` *(sở hữu `docker-compose.yml`, `backend/Dockerfile`, `backend/tests/unit/test_payment_repo.py`, mở rộng test cho `order_service.py` & `dish_repo.py`, fix bug backend phát sinh khi UAT)*
   - **Võ Ngọc Thịnh**: `test/pa5-fe-coverage-and-uat-polish` *(sở hữu toàn bộ `frontend/`: mở khóa `npm run test:coverage`, bổ sung Vitest đẩy FE coverage, polish lỗi UI phát sinh khi UAT)*
   - **Đàng Thế Tony**: `qa/pa5-uat-signoff-and-final-gate` *(sở hữu `docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md`, `04_PA5_UAT_Signoff_and_Demo_Script.md`, dọn trùng `test_allergen_invariant.py`, bù test `auth.py`/`ml.py`, chạy `pre-commit` & Final QA Gate)*
3. **Mốc Code Freeze Tuyệt đối**: **21:00 Thứ Năm `10/12/2026`** — sau mốc này chỉ nhận chỉnh sửa tài liệu/báo cáo và fix lỗi nghiêm trọng (Blocker/P0) trước khi gắn tag **`v1.0.0`**.

---

## 2. Phân công Chi tiết & Kết quả Cần đạt Từng Thành viên

### 👤 1. Phùng Quốc Huy — PM & AI Lead (`EC5-07`: Điều phối Go-Live, Báo cáo PA5, Video Demo & Tag `v1.0.0`)
- **Reviewer**: Cả nhóm cross-review Báo cáo PA5 & Video Demo (`11/12`).
- **Huy Review cho**: PR Docker/BE của Phúc (`08/12`) & UAT Sign-off của Tony (`09/12`).

#### Công việc chi tiết
1. **Thứ Hai – Thứ Ba (`07–08/12`) — Khởi động Tuần 8 & Kiểm thử Docker Go-Live**:
   - Phối hợp **Phúc** chạy thử trọn hệ thống từ đầu bằng `docker compose up -d --build` + `alembic upgrade head` + `python -m app.db.seed`, xác minh AI-1 (`POST /api/v1/ml/parse-dish-nlp`) và AI-2 (`GET /recommendations/personalized`, `POST /dishes/search-semantic`) chạy thật trên container với Gemini API key.
   - Rà soát tiến độ mở khóa FE coverage (`Thịnh` + `Tony`) và chốt toàn bộ các checkbox còn lại trong `specs/001`–`008`.
   - Chuẩn bị bộ ảnh minh chứng Jira Sprint 5 (Sprint Board, Burndown Chart, Velocity / Completed Issues `EC5-01`..`EC5-07`) và cập nhật README hướng dẫn chạy 1 lệnh Docker.
2. **Thứ Tư (`09/12`) — Tham gia UAT 3 Vai Trò & Dựng Dàn ý Báo cáo PA5**:
   - Trực tiếp kiểm thử luồng **AI-1 Quick-Post** (cả voice + text + Draft Cards 2 tầng) và **AI-2 Smart Recommendations** trong phiên UAT cùng nhóm.
   - Tổng hợp dữ liệu vào báo cáo cuối kỳ (`report/PA5-Group05/reportPA5.md` hoặc `docs/PA5.md`):
     - Tổng quan Release `1.0` (8 Core Features `F1`–`F8` + 2 AI Features `AI-1`, `AI-2`).
     - Kết quả nghiên cứu & thực nghiệm AI-1 từ [`research_ai1_quick_post_eval.md`](./research_ai1_quick_post_eval.md) *(60-case Ablation `A0`–`A4`, Evidence Verifier bắt hallucination, `100%` schema / `99.32%` recall / `95.89%` 2-tier)*.
     - Kết quả nghiên cứu & thực nghiệm AI-2 từ [`research_ai2_recommendation_eval.md`](./research_ai2_recommendation_eval.md) *(`0.0%` allergen leakage ở tầng SQL)*.
     - Kết quả QA Coverage, UAT Sign-off, User/Deployment Guide, Scrum Retrospective và mục *Future Work (Release 1.1: Voucher Checkout, Hybrid Menu Retrieval)*.
3. **Thứ Năm – Thứ Sáu (`10–11/12`) — Quay Video Demo Release `1.0`, Cross-Review & Tag `v1.0.0`**:
   - Điều phối ghép và duyệt **Video Demo Release `1.0`** (5–8 phút, đủ 3 vai trò `ADMIN` → `STORE_PARTNER` → `CONSUMER`, nhấn mạnh AI-1 & AI-2).
   - Cập nhật `Changes.md`, xuất `Git_log_commit.txt`, xuất `PA5.pdf`, đóng sổ `00_Overall_Roadmap_and_PA_Tracker.md` & `02_Sprint5_Progress_Tracker.md`.
   - Merge sạch mọi PR lên `main` & `dev`, gắn annotated tag **`v1.0.0`** và push remote trước **23:59 Thứ Sáu `11/12/2026`**.

#### Kết quả cần đạt cuối Tuần 8 (`11/12`)
- [ ] Gói báo cáo PA5 hoàn chỉnh (`reportPA5.md` + `reportPA5.pdf` + `Changes.md` + `Git_log_commit.txt` + ảnh Jira Sprint 5).
- [ ] **Video Demo Release `1.0`** rõ nét, chạy thật trên Docker Compose 4-service (có phụ đề/thuyết minh đủ Core + AI-1 + AI-2).
- [ ] Nhánh `main` = `dev` sạch sẽ, đã gắn và push tag **`v1.0.0`**, toàn bộ tracker chuyển `DONE`.

---

### 👤 2. Đặng Trọng Phúc — Backend & Architecture Lead (Docker Compose E2E + Bù BE Coverage + UAT Backend)
- **Reviewer**: Phùng Quốc Huy (Docker/UAT) & Đàng Thế Tony (Tests).
- **Phúc Review cho**: PR Frontend Coverage/UAT của Thịnh (`08–09/12`).

#### Công việc chi tiết
1. **Thứ Hai (`07/12`) — Xác minh Docker Compose 4-Service & Seed End-to-End**:
   - Chạy kiểm chứng toàn bộ stack 4 service (`postgres` PostGIS 16, `redis` 7, `backend` FastAPI, `frontend` Next.js) qua `docker compose config --quiet` và `docker compose up -d --build`.
   - Kiểm tra healthcheck, kết nối PostGIS (`alembic upgrade head`), Redis distributed lock + cache AI-2, `python -m app.db.seed`, và luồng CORS giữa `frontend:3000` ↔ `backend:8000`.
   - Vá ngay nếu phát sinh lỗi môi trường container (ví dụ `DATABASE_URL`, `NEXT_PUBLIC_API_BASE_URL`, `GEMINI_API_KEY`/`GEMINI_TEST_API`, múi giờ `Asia/Ho_Chi_Minh`).
2. **Thứ Ba (`08/12`) — Đẩy 3 Module Backend Lõi Lên `>= 80%` Coverage**:
   - Hiện tổng Backend coverage đã đạt **`90%`**, nhưng còn 3 module lõi dưới `80%` trong [`03_PA5_AI_Test_Plan.md`](./03_PA5_AI_Test_Plan.md):
     - `app/repositories/payment_repo.py` (`37%` → mục tiêu `>= 85%`): tạo `backend/tests/unit/test_payment_repo.py` phủ lookup/create/update/commit/flush.
     - `app/repositories/dish_repo.py` (`69%` → mục tiêu `>= 85%`): bổ sung test create/list/update và các nhánh biên của `atomic_decrement_quantity`.
     - `app/services/order_service.py` (`62%` → mục tiêu `>= 80%`): bổ sung unit tests cho các nhánh hủy đơn, hoàn kho, lỗi retry/collision và trạng thái đơn không hợp lệ.
3. **Thứ Tư – Thứ Năm (`09–10/12`) — UAT Backend/VNPay/AI-2 & Hỗ trợ Báo cáo Kiến trúc**:
   - Phối hợp UAT luồng VNPay Sandbox, PostGIS Radar, AI-2 Personalized Recommendations & Semantic Search; xử lý nóng mọi bug backend phát sinh (nếu có).
   - Cung cấp mục **Kiến trúc triển khai Docker 4-service & Bảo mật hệ thống (Guardrails #1–#8)** cho báo cáo PA5 và tham gia quay đoạn demo AI-2 / Swagger.

#### Kết quả cần đạt cuối Tuần 8 (`11/12`)
- [ ] `docker compose up -d --build` + `alembic upgrade head` + `seed` khởi chạy sạch 1 lệnh, 4/4 service `healthy`.
- [ ] `payment_repo.py`, `dish_repo.py`, `order_service.py` đều vượt mốc **`>= 80%`** (kéo tổng Backend Coverage lên **`>= 92%`**).
- [ ] `0` bug P0/P1 ở tầng Backend trong biên bản UAT; hoàn tất phần kiến trúc & bảo mật cho `PA5.md`.

---

### 👤 3. Võ Ngọc Thịnh — Frontend & UI/UX Lead (Mở khóa FE Coverage + Bù Vitest + Polish UAT UI + Quay Demo)
- **Reviewer**: Đặng Trọng Phúc (Code) & Đàng Thế Tony (Coverage/QA).
- **Thịnh Review cho**: Kịch bản Demo UI & Video Demo của nhóm (`10–11/12`).

#### Công việc chi tiết
1. **Thứ Hai (`07/12`) — Gỡ Block `npm run test:coverage` & Đo FE Baseline Thật**:
   - Khôi phục đầy đủ `node_modules` khớp lockfile (`cd frontend && npm ci --legacy-peer-deps`) để `@vitest/coverage-v8@5.1.1` chạy thật.
   - Chạy `npm run test:coverage`, xuất bảng coverage per-file cho `frontend/src/**/*.{ts,tsx}` và gửi **Tony** cập nhật mục `5.2 Frontend Coverage Baseline` trong [`03_PA5_AI_Test_Plan.md`](./03_PA5_AI_Test_Plan.md) (xóa trạng thái `BLOCKED`).
2. **Thứ Ba (`08/12`) — Bổ sung Vitest Cho Các Luồng Nhạy cảm (Đẩy FE Coverage)**:
   - Ưu tiên viết test cho các module cốt lõi/rủi ro cao dựa theo báo cáo coverage vừa đo:
     - `src/lib/api-client.ts` (Bearer token attachment, 401 refresh flow) & `src/lib/allergens.ts` (14 EU FIC helpers).
     - `src/services/ml.service.ts`, `preference.service.ts`, `recommendation.service.ts` (request/response & error handling).
     - `src/components/quick-post/VoiceQuickPostPanel.tsx`, `src/components/recommendations/SmartRecommendationsCarousel.tsx`, `src/components/search/SemanticSearchBar.tsx`.
   - Đảm bảo 4 lệnh FE Gate (`npm run lint`, `npm run type-check`, `npm run test:coverage`, `npm run build`) đều exit `0`.
3. **Thứ Tư – Thứ Năm (`09–10/12`) — Polish UI Theo UAT & Quay Màn hình Demo Release `1.0`**:
   - Tham gia UAT trực tiếp trên trình duyệt (`http://localhost:3000` kết nối Docker backend): kiểm tra responsive mobile/desktop, xử lý trạng thái loading/error thân thiện (đặc biệt khi `search-semantic` yêu cầu đăng nhập hoặc khi từ chối quyền mic trên `/store/dishes`).
   - Quay các cảnh màn hình UI sắc nét (1080p) cho **Video Demo Release `1.0`** (cả 3 vai trò `ADMIN`, `STORE_PARTNER`, `CONSUMER`) và chụp ảnh màn hình giao diện đưa vào báo cáo `PA5.md`.

#### Kết quả cần đạt cuối Tuần 8 (`11/12`)
- [ ] `npm run test:coverage` hết trạng thái `BLOCKED`, chạy exit `0` và có bảng báo cáo coverage đầy đủ trong `03_PA5_AI_Test_Plan.md`.
- [ ] Toàn bộ 4 lệnh FE Gate (`lint`, `type-check`, `test:coverage`, `build`) xanh `100%` trên `main` & `dev`.
- [ ] Không còn lỗi UI/UX P0/P1 sau UAT; bàn giao trọn bộ ảnh chụp UI + clip quay màn hình 1080p cho Video Demo Release `1.0`.

---

### 👤 4. Đàng Thế Tony — QA/Tester Lead (Chốt Coverage Gate `>= 80%` + Dọn Test + UAT Sign-off & `pre-commit`)
- **Reviewer**: Phùng Quốc Huy (UAT Sign-off & Final Gate).
- **Tony Review cho**: PR bù coverage của Phúc (`08/12`) và Thịnh (`08/12`).

#### Công việc chi tiết
1. **Thứ Hai (`07/12`) — Dọn Trùng Test & Bù 4 Module Backend Nhỏ Dưới `80%`**:
   - Rà soát 2 file trùng tên `backend/tests/test_allergen_invariant.py` vs `backend/tests/integration/test_allergen_invariant.py`: gộp các case duy nhất về `tests/integration/test_allergen_invariant.py` và xóa bản dư thừa để cây test gọn sạch.
   - Bổ sung test đẩy 4 module còn lại lên `>= 80%`:
     - `app/api/v1/endpoints/auth.py` (`79%`) & `app/services/auth.py` (`73%`): nhánh refresh token sai type/subject, UUID lỗi, user inactive.
     - `app/api/v1/endpoints/ml.py` (`72%`): đủ exception-to-HTTP mapping (`401/403/404/413/415/422/503`).
     - `app/db/session.py` (`60%`): kiểm tra rollback & đóng session khi dependency phát sinh exception.
2. **Thứ Ba (`08/12`) — Chốt Bảng Coverage Cuối Cùng (BE + FE) Trong `03_PA5_AI_Test_Plan.md`**:
   - Sau khi Phúc và Thịnh merge PR bù test, chạy lại đo chính thức:
     - Backend: `pytest tests/ --cov=app --cov-report=term-missing` (xác nhận `0` failure, tổng coverage `>= 92%`, không còn module cốt lõi nào dưới `80%`).
     - Frontend: `npm run test:coverage` (cập nhật đầy đủ bảng Mục `5.2` & `5.3` trong `03_PA5_AI_Test_Plan.md`, thay thế toàn bộ `NOT MEASURED` / `BLOCKED`).
3. **Thứ Tư (`09/12`) — Soạn & Điều phối Ký Nghiệm thu UAT (`04_PA5_UAT_Signoff_and_Demo_Script.md`)**:
   - Tạo **`docs/project_management/pa5_sprint5/04_PA5_UAT_Signoff_and_Demo_Script.md`** gồm:
     - Checklist E2E cho 3 vai trò (`ADMIN`, `STORE_PARTNER`, `CONSUMER`) bao phủ đủ `F1`–`F8` + `AI-1` + `AI-2` + Resilience (tắt Gemini key không crash 500) + Allergen Safety (`0%` rò rỉ dị ứng).
     - Kịch bản demo từng phút (timestamp, tài khoản demo, dữ liệu đầu vào mẫu) để Thịnh & Huy quay Video Demo.
     - Bảng ký xác nhận nghiệm thu (UAT Sign-off) của 4 thành viên.
4. **Thứ Năm – Thứ Sáu (`10–11/12`) — Chạy Final Quality Gate & `pre-commit` Toàn Repo**:
   - Chạy kiểm định cuối cùng trên bản freeze `main`: `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ --cov=app`, FE 4-gate, `docker compose config --quiet`, và **`pre-commit run --all-files`**.
   - Cross-review báo cáo `PA5.md`/`.pdf` (kiểm tra số liệu test/coverage khớp 100% với log thực tế, không số liệu ảo).

#### Kết quả cần đạt cuối Tuần 8 (`11/12`)
- [ ] [`03_PA5_AI_Test_Plan.md`](./03_PA5_AI_Test_Plan.md) cập nhật đầy đủ số liệu **BE Coverage (`>= 90%`)** và **FE Coverage** thực đo (không còn `BLOCKED`).
- [ ] Hoàn thiện **`04_PA5_UAT_Signoff_and_Demo_Script.md`** với 100% kịch bản P0/P1 PASS trên Docker Compose 4-service.
- [ ] Cây test sạch (không còn file trùng `test_allergen_invariant.py`), toàn bộ Final Gate + `pre-commit run --all-files` exit `0`.

---

## 3. Lịch Trình Thực thi Từng Ngày (`07/12 – 11/12/2026`)

| Ngày | Phùng Quốc Huy (`PM / AI`) | Đặng Trọng Phúc (`BE / Docker`) | Võ Ngọc Thịnh (`FE / UI`) | Đàng Thế Tony (`QA / UAT`) |
| :--- | :--- | :--- | :--- | :--- |
| **Thứ Hai (`07/12`)** | Phối hợp Phúc chạy thử Docker Compose 4-service + AI-1/AI-2 live; rà soát Jira Sprint 5. | Xác minh `docker compose up -d --build` + `alembic` + `seed` + CORS 4 service `healthy`. | Chạy `npm ci --legacy-peer-deps` gỡ block `@vitest/coverage-v8`, đo FE coverage baseline. | Dọn trùng `test_allergen_invariant.py`; bù test `auth.py`, `ml.py`, `session.py` (`>= 80%`). |
| **Thứ Ba (`08/12`)** | Review PR Docker/BE của Phúc; tổng hợp khung báo cáo `PA5.md` & số liệu AI-1/AI-2. | Viết `test_payment_repo.py` + bù test `dish_repo.py`, `order_service.py` → merge `dev`. | Viết Vitest bù các luồng lõi (`api-client`, AI services/components) → merge `dev`. | Review PR Phúc & Thịnh; chạy đo chốt Coverage BE + FE, cập nhật `03_PA5_AI_Test_Plan.md`. |
| **Thứ Tư (`09/12`)** | Tham gia UAT 3 vai trò (chủ trì AI-1/AI-2); hoàn thiện bản nháp `PA5.md` & User Guide. | Tham gia UAT Backend/VNPay/AI-2; fix nóng bug backend (nếu có); viết mục Kiến trúc/Docker cho `PA5.md`. | Tham gia UAT UI 3 vai trò trên trình duyệt; polish lỗi UI phát sinh; chụp ảnh màn hình cho `PA5.md`. | Soạn & dẫn phiên UAT, chốt biên bản + kịch bản demo tại `04_PA5_UAT_Signoff_and_Demo_Script.md`. |
| **Thứ Năm (`10/12`)** *(21:00 Code Freeze)* | Hoàn thiện `PA5.md`, ghép & duyệt **Video Demo Release `1.0`**; cập nhật `Changes.md`. | Hỗ trợ quay đoạn Demo AI-2 / Docker; hoàn tất review code trước **21:00 Code Freeze**. | Quay clip màn hình 1080p đủ 3 vai trò cho Video Demo Release `1.0`; chốt FE Gate xanh. | Chạy **Final Quality Gate** toàn bộ BE + FE + `pre-commit run --all-files` sau Code Freeze. |
| **Thứ Sáu (`11/12`)** *(23:59 Internal Deadline)* | Cross-review, xuất `PA5.pdf` & `Git_log_commit.txt`, đóng trackers, merge `main` & gắn tag **`v1.0.0`**. | Cross-review báo cáo `PA5.pdf` & Video Demo; xác nhận tag `v1.0.0` chạy sạch từ clone mới. | Cross-review báo cáo `PA5.pdf` & Video Demo; kiểm tra link/hình ảnh UI trong báo cáo. | Cross-review đối chiếu 100% số liệu test/coverage/UAT trong `PA5.pdf`; ký QA Release Sign-off. |

---

## 4. Tiêu chí Nghiệm thu Release `v1.0.0` (`23:59 Thứ Sáu 11/12` — Final Exit Criteria)

- [ ] **Code & Quality Gates Xanh 100% trên `main`**:
  - Backend: `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ --cov=app` (`0` failed, tổng coverage **`>= 90%`**, không còn lỗi thời gian/flake).
  - Frontend: `npm run lint`, `npm run type-check`, `npm run test:coverage` (có report thật, không `BLOCKED`), `npm run build` đều exit `0`.
  - Security & Hygiene: `pre-commit run --all-files` exit `0` (tuyệt đối không lộ `.env`, secrets, hay file `> 5 MB`).
- [ ] **Docker & UAT Nghiệm thu Thực tế**:
  - `docker compose up -d --build` + `alembic upgrade head` + `seed` khởi động đủ 4 service `healthy`.
  - Toàn bộ kịch bản UAT 3 vai trò (`F1`–`F8` + `AI-1` + `AI-2`) PASS và đã ký xác nhận tại `04_PA5_UAT_Signoff_and_Demo_Script.md`.
- [ ] **Gói Deliverables PA5 Sẵn sàng Nộp Moodle (`12/12/2026`)**:
  - Báo cáo cuối kỳ `PA5.md` + `PA5.pdf` (kèm ảnh Jira Sprint 5, Burndown, bảng Ablation AI-1 `A0`–`A4`, bảng Benchmark AI-2, bảng Coverage BE/FE, và mục *Future Work*).
  - `Changes.md` + `Git_log_commit.txt` cập nhật tới commit cuối.
  - **Video Demo Release `1.0`** (5–8 phút) đã kiểm tra âm thanh/hình ảnh.
  - Annotated git tag **`v1.0.0`** trên `origin/main` (đồng bộ `origin/dev`).
