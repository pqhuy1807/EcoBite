# 📅 Kế hoạch Hành động & Giao việc Chi tiết Tuần 7 (`01/12/2026 – 06/12/2026`)

> **Bối cảnh & Mục tiêu Tuần 7 (Nửa đầu Sprint 5 / PA5 — Release 1.0)**:
> - **Mốc PA5 (Release 1.0 — Go-Live)**: Internal Deadline **23:59 Thứ Sáu `11/12/2026`** · Nộp Moodle **Thứ Bảy `12/12/2026`** (tag `v1.0.0`).
> - **Hiện trạng đầu tuần (`01/12`, mốc `origin/dev` = `bdf068e`)**:
>   - **Core F1–F8 (PA4)**: Đã đóng 100% BE + FE + Vitest trên `origin/main` (`4203774`) và đồng bộ về `origin/dev` (chỉ còn gắn tag `v0.3.0-pa4` và cập nhật các file Progress Tracker).
>   - **AI Feature 1 (Huy)**: Đã hoàn tất 100% endpoint `POST /api/v1/ml/parse-dish-nlp`, unit/integration tests, Golden Dataset + `eval_ai1_quick_post.py` và báo cáo `research_ai1_quick_post_eval.md` (`5a993b0` → merged `bdf068e`).
>   - **AI Feature 2 (Phúc)**: Đã có baseline ban đầu (`54e7953`, `1b15f64`), Phúc chủ trì trọn gói AI-2 (`EC5-02` + `EC5-03`): vá 2 lỗ hổng kỹ thuật (Guardrail #7 SQL filter & nối Gemini 2.5 Flash thật) và hoàn tất bộ Eval + Research AI-2.
>   - **Frontend AI Suite (Thịnh)** & **QA AI Safety (Tony)**: Bắt đầu triển khai toàn tốc theo [`specs/006`](../../../specs/006-ai-smart-recommendation-search/tasks.md) và [`specs/007`](../../../specs/007-ai-frontend-suite-and-golive/tasks.md).
> - **Mục tiêu cốt lõi Tuần 7**: Gộp trả nợ Tuần 6 thẳng vào thực thi PA5 để đến **20:30 Chủ Nhật `06/12` đạt AI Feature Freeze (xong 100% BE + FE của AI-1 & AI-2, xong Eval AI-2 và bộ Test An toàn Dị ứng `0.0%` leakage)** — dành trọn Tuần 8 (`07–11/12`) cho bù Coverage `>= 80%`, Docker 4-service, UAT, báo cáo `PA5` và Video Go-Live.

---

## 1. Quy tắc Git Hygiene & Phân nhánh 1-1 Tuần 7

1. **Đồng bộ trước khi code**: Tất cả thành viên chạy `git pull origin dev` về cùng mốc **`bdf068e`**.
2. **Phân nhánh 1-1 theo lane (tránh xung đột Git)**:
   - **Đặng Trọng Phúc**: `feat/ai-2-sql-hard-filter-eval` *(chủ trì trọn gói AI-2 `EC5-02` + `EC5-03`: `core/allergens.py`, `core/config.py` timeout AI-2, `api/deps.py` optional auth, `schemas/recommendation.py`, `user_preference.py`, `recommendation_repo.py`, `recommendation_service.py`, `endpoints/recommendations.py`, `router.py`, `ml/eval/*ai2*`, `research_ai2_recommendation_eval.md`)*
   - **Phùng Quốc Huy**: `feat/ai_1_quick_post` & `chore/pa5-docker-and-pm` *(sở hữu AI-1, đóng sổ PA4, `frontend/Dockerfile`, `frontend/.dockerignore`, `docker-compose.yml`, `.env.example`, Review PR & điều phối PM)*
   - **Võ Ngọc Thịnh**: `feat/fe-pa5-ai-suite` *(sở hữu toàn bộ `frontend/` — tách 2 PR: PR 1 `EC5-04` Quick-Post UI, PR 2 `EC5-05` Recommendations/Search/Preferences UI)*
   - **Đàng Thế Tony**: `test/pa5-ai-safety-and-coverage` *(sở hữu `03_PA5_AI_Test_Plan.md`, `test_allergen_invariant.py`, mở rộng `test_api_ml.py` & `test_api_recommendations.py`, `backend/requirements.txt` cho `pytest-cov`)*
3. **Điều kiện merge vào `dev`**:
   - Backend: `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ -v` đều exit `0`.
   - Frontend: `npm run lint`, `npm run type-check`, `npm run test:coverage`, `npm run build` đều exit `0`.
   - Tối thiểu **1 review approval** từ Reviewer được chỉ định trước khi merge.

---

## 2. Hai Lỗi Kỹ thuật Cần Vá Gấp Trong 48 Giờ Đầu (`01/12 – 02/12`)

1. **Vi phạm Guardrail #7 tại `backend/app/repositories/recommendation_repo.py`**:
   - Hiện tại đang lọc dị ứng bằng Python (`AllergenHardFilterService`) sau khi SQL trả về, và chưa lọc `Store.kyc_status == APPROVED` cũng như `menu_items.base_allergens`.
   - **Cách xử lý (`Phúc`)**: Chuyển 100% sang **SQL `WHERE NOT EXISTS`** (`jsonb_array_elements` trên PostgreSQL / `json_each` trên SQLite) kiểm tra cả `dishes.allergens` lẫn `menu_items.base_allergens` + `Store.kyc_status == APPROVED`.
2. **AI-2 chưa nối Gemini 2.5 Flash thật tại `backend/app/api/v1/endpoints/recommendations.py`**:
   - `_build_recommendation_service(db)` hiện không truyền Gemini client (`gemini_client=None`), logic `search_semantic` đang nằm trực tiếp trong router, chưa có fallback regex tiếng Việt và chưa có fail-closed optional auth.
   - **Cách xử lý (`Phúc`)**: Nối adapter `google-genai` async thật (dual-key, timeout `2.0s`), thêm faithfulness validator (`0%` bịa số), đưa `search_semantic` xuống `RecommendationService` kèm fallback regex tiếng Việt.

---

## 3. Phân công Chi tiết & Kết quả Cần đạt Từng Thành viên

### 👤 1. Đặng Trọng Phúc — Backend Lead (`EC5-02` & `EC5-03`: Trọn gói AI-2 Layer 1–3 + Semantic Search + Eval AI-2)
- **Reviewer**: Đàng Thế Tony (`EC5-02`), Phùng Quốc Huy (`EC5-03`) · **Phúc Review cho**: Võ Ngọc Thịnh (`EC5-05`)

#### Công việc chi tiết
1. **01–02/12 — Chuẩn hóa Dị ứng, Cấu hình & Vá Layer 1 SQL Hard Filter (`specs/006` T002–T014)**:
   - Tạo `backend/app/core/allergens.py`: chuẩn hóa 14 chất gây dị ứng EU FIC (`normalize_allergens`), hỗ trợ tiếng Việt có dấu/không dấu (`đ`/`Đ` → `d`), từ đồng nghĩa (`"đậu phộng"`/`"lạc"`, `"sữa"`, `"tôm"`), nhóm gộp `"Hải sản"`/`"seafood"` → `[CRUSTACEANS, MOLLUSCS, FISH]`, và hàm `expand_sql_exclusion_terms` sinh token lọc SQL an toàn (tránh wildcard ngắn gây match nhầm).
   - Cập nhật `backend/app/schemas/user_preference.py`: validate & chuẩn hóa `excluded_allergens` (`strict=True`) và `preferred_categories` (`ItemCategory`), giữ tương thích `test_cluster1_models.py`.
   - Thêm `GEMINI_RECOMMENDATION_TIMEOUT_SECONDS: float = 2.0` vào `backend/app/core/config.py` (cập nhật `backend/.env.example`), thêm `get_optional_current_user` (fail-closed: không có header trả `None`; có Bearer token sai/hết hạn trả `401`) vào `backend/app/api/deps.py`, và chuẩn hóa DTOs trong `backend/app/schemas/recommendation.py` khớp contract BE/FE (`specs/006` + `specs/007`).
   - Refactor `backend/app/repositories/recommendation_repo.py`:
     - Thực thi lọc cứng ngay trong mệnh đề SQL `WHERE NOT EXISTS` trên **cả** `dishes.allergens` và `LEFT OUTER JOIN menu_items.base_allergens` (hỗ trợ đồng thời PostgreSQL `jsonb_array_elements` + PostGIS `ST_DWithin` và SQLite `json_each` + Haversine).
     - Lọc đủ điều kiện: `Store.kyc_status == APPROVED`, `DishStatus.ACTIVE`, `remaining_quantity > 0`, còn trong `pickup_end_time` (`Asia/Ho_Chi_Minh`), và `dietary_preference`.
   - Thêm docstring đánh dấu deprecated cho `backend/app/services/allergen_filter_service.py` (không làm gãy test cũ).
   - Viết đầy đủ unit/integration tests:
     - `backend/tests/unit/test_preference_repo.py`
     - `backend/tests/integration/test_api_preferences.py`
     - `backend/tests/unit/test_recommendation_repo.py` (bao gồm **SQL query inspection test** bắt câu SQL qua SQLAlchemy event listener để chứng minh có `NOT EXISTS` + `json_each`/`jsonb_array_elements`).
2. **02–03/12 — Hoàn thiện Layer 2/3 & Semantic Search (`EC5-03`, `specs/006` T015–T023)**:
   - Nâng cấp `backend/app/services/recommendation_service.py`:
     - Triển khai `GoogleGenAIRecommendationAdapter` dùng `google-genai` async (`client.aio.models.generate_content`) + dual-key `settings.gemini_key` + `asyncio.wait_for(..., timeout=2.0)`.
     - Tinh chỉnh Layer 2 deterministic scoring (`0.40 * proximity + 0.30 * discount_urgency + 0.30 * taste_match`), cold-start neutral baseline `0.5`, tie-breaking xác định.
     - Triển khai `_is_justification_faithful` (kiểm tra độ dài 20–30 từ, khớp giá/khoảng cách/% giảm thực tế từ DB, cấm hứa hẹn y tế tuyệt đối → không đạt thì rơi về `_build_fallback_justification` `< 300ms`).
     - Đưa toàn bộ logic `search_semantic` xuống `RecommendationService`: Gemini bóc tách `SemanticSearchIntent` + `_extract_intent_fallback` regex tiếng Việt (`"dưới 30k"`, `"25 cành"`, `"món nước nóng"`, `"đồ chay"`, `"không đậu phộng"`), hợp nhất `UserPreference.excluded_allergens` + dị ứng trong câu hỏi đẩy qua Layer 1 SQL.
   - Refactor `backend/app/api/v1/endpoints/recommendations.py`:
     - Dùng `Depends(require_roles(UserRole.CONSUMER))` cho `GET /recommendations/personalized` và `Depends(get_optional_current_user)` cho `POST /dishes/search-semantic`, giữ router sạch không chứa logic nghiệp vụ.
     - Đảm bảo `recommendations.router` đăng ký **trước** `stores.router` trong `backend/app/api/v1/router.py`.
   - Cập nhật `backend/tests/unit/test_recommendation_service.py` cover đầy đủ Layer 2, Layer 3 faithfulness guard, semantic search + fallback regex.
3. **03–04/12 — Hoàn thành Golden Dataset, Eval Harness & Báo cáo AI-2 (`specs/006` T027–T029 — trả nợ Tuần 6)**:
   - Tạo `ml/eval/golden_ai2_dataset.json`: 15–20 kịch bản tiếng Việt (10–12 persona gợi ý cá nhân hóa + 6–8 câu truy vấn tìm kiếm ngữ nghĩa).
   - Tạo `ml/eval/eval_ai2_recommendation.py`: chạy đánh giá trực tiếp qua `RecommendationRepository` + `RecommendationService` trên SQLite in-memory, đo đủ 5 KPI (Allergen Leakage, `NDCG@3`/`Precision@3`, Semantic Intent Accuracy, Justification Faithfulness, Latency P95 & Fallback Latency).
   - Viết báo cáo `docs/project_management/pa5_sprint5/research_ai2_recommendation_eval.md`: giải thích vì sao lọc Python vi phạm Guardrail #7, thiết kế PostgreSQL JSONB/GIN + PostGIS GIST, phân tích trọng số `(0.40/0.30/0.30)`, chiến lược chống hallucination và bảng kết quả benchmark thực tế.
4. **05–06/12 — Review & Hỗ trợ Docker**:
   - Review PR `EC5-05` của Thịnh; phối hợp Huy kiểm thử `docker-compose.yml` 4-service.

#### Kết quả cần đạt cuối tuần (`06/12`)
- [ ] `allergens.py`, `user_preference.py`, `recommendation_repo.py`, `recommendation_service.py`, `endpoints/recommendations.py` và toàn bộ unit/integration tests AI-2 đã merge vào `dev`, pass 100% Backend Gate (`ruff`, `mypy`, `pytest`).
- [ ] SQL inspection test chứng minh bộ lọc dị ứng thực thi hoàn toàn tại tầng SQL (`NOT EXISTS`), **Allergen Leakage = `0.0%`**.
- [ ] `GET /api/v1/recommendations/personalized` và `POST /api/v1/dishes/search-semantic` chạy thành công với **Gemini 2.5 Flash thật** (qua Swagger) và tự fallback an toàn `< 300ms` khi lỗi/timeout.
- [ ] Có đủ 3 file Eval/Research AI-2 trên `dev`: `ml/eval/golden_ai2_dataset.json`, `ml/eval/eval_ai2_recommendation.py`, `docs/project_management/pa5_sprint5/research_ai2_recommendation_eval.md`.
- [ ] Kết quả chạy `eval_ai2_recommendation.py` đạt ngưỡng: **Allergen Leakage `0.0%`**, **`NDCG@3 >= 0.85`**, Semantic Intent `>= 90%`, Faithfulness `>= 95%` (`0%` bịa số), Latency `< 2.5s` / Fallback `< 300ms`.

---

### 👤 2. Phùng Quốc Huy — PM & AI Lead (Chốt PA4 + Docker 4-Service + Smoke Test & Review PR)
- **Huy Review cho**: Đặng Trọng Phúc (`EC5-03`), Võ Ngọc Thịnh (`EC5-04`) & Đàng Thế Tony (`EC5-06`)

#### Công việc chi tiết
1. **01–04/12 — Đóng sổ PA4 & Đồng bộ Nhánh Phát hành**:
   - Gắn git tag `v0.3.0-pa4` tại commit PA4 cuối trên `origin/main` (`4203774`) và push tag lên remote.
   - Cập nhật trạng thái thực tế tại `00_Overall_Roadmap_and_PA_Tracker.md`, `pa4_sprint4/04_Sprint4_Progress_Tracker.md` và `pa5_sprint5/02_Sprint5_Progress_Tracker.md`.
   - Đồng bộ `dev` ↔ `main` sạch sẽ, kiểm soát chất lượng merge của các nhánh PA5.
2. **03–05/12 — Đóng gói Docker 4-service (`specs/007` T027–T028)**:
   - Tạo `frontend/Dockerfile` (multi-stage Node 20 Alpine) và `frontend/.dockerignore`.
   - Mở rộng `docker-compose.yml` chạy đủ 4 service (`postgres`, `redis`, `backend`, `frontend`), đồng bộ `.env.example` khớp `backend/app/core/config.py` và `NEXT_PUBLIC_API_BASE_URL`, xác nhận `docker compose config --quiet` exit `0`.
3. **04–06/12 — Review PR, Smoke Test AI-1/AI-2 & Điều phối AI Feature Freeze**:
   - Review & merge PR `EC5-03` (Phúc), `EC5-04` (Thịnh) và `EC5-06` (Tony).
   - Chạy Swagger E2E smoke test cho cả AI-1 (`POST /api/v1/ml/parse-dish-nlp`) và AI-2 với dữ liệu seed TP.HCM; hỗ trợ xử lý blocker tích hợp giữa FE & BE.
   - Chủ trì **Họp Chốt Tuần 7 (`20:30` Chủ Nhật `06/12`)**: nghiệm thu AI Feature Freeze trên `dev` và phân bổ danh sách bù coverage `>= 80%` + UAT cho Tuần 8.

#### Kết quả cần đạt cuối tuần (`06/12`)
- [ ] Có tag `v0.3.0-pa4` trên remote và các file tracker đã cập nhật đến Tuần 7.
- [ ] `frontend/Dockerfile`, `frontend/.dockerignore` và `docker-compose.yml` 4-service hoàn thiện, lệnh `docker compose config --quiet` exit `0`.
- [ ] Hoàn tất review & merge các PR `EC5-03`, `EC5-04`, `EC5-06`; Swagger E2E smoke test cả AI-1 và AI-2 thông suốt trước mốc AI Feature Freeze (`06/12`).

---

### 👤 3. Võ Ngọc Thịnh — Frontend Lead (`EC5-04` & `EC5-05`: Toàn bộ AI Frontend Suite)
- **Reviewer**: Phùng Quốc Huy (`EC5-04`), Đặng Trọng Phúc (`EC5-05`)

#### Công việc chi tiết
1. **01/12 — Nền tảng FE PA5 & Coverage (`specs/007` T001, T003–T007)**:
   - Cài `@vitest/coverage-v8`, thêm `"test:coverage": "vitest run --coverage"` vào `frontend/package.json` và cấu hình v8 coverage trong `frontend/vitest.config.ts`.
   - Thêm toàn bộ PA5 DTOs vào `frontend/src/types/api.ts`.
   - Tạo `frontend/src/lib/allergens.ts`: danh mục 14 chất dị ứng EU FIC song ngữ (khớp `backend/app/schemas/nlp.py::EUAllergen`) + helper màu badge (`EXPLICIT` đỏ `"Chủ quán báo"` vs `INFERRED` vàng `"AI suy luận"`) + dòng khuyến cáo an toàn.
   - Tạo 3 API service đi qua `@/lib/api-client`:
     - `frontend/src/services/ml.service.ts` (`parseDishNlp`, `FormData`, `timeout: 20000`)
     - `frontend/src/services/preference.service.ts` (`getMyPreferences`, `updateMyPreferences`)
     - `frontend/src/services/recommendation.service.ts` (`getPersonalized`, `searchSemantic`)
2. **02–03/12 — `EC5-04`: Voice Quick-Post & Draft Cards Editor cho Chủ quán (`specs/007` T008–T014)**:
   - Viết hook `frontend/src/hooks/useVoiceRecorder.ts`: `MediaRecorder` chọn codec tự động (`webm`/`mp4`/`wav`), tự dừng ở 60 giây, chặn file `> 10 MB`, xử lý lỗi từ chối mic (`NotAllowedError`), dọn track khi unmount.
   - Tạo bộ component trong `frontend/src/components/quick-post/`:
     - `AllergenBadge.tsx` (đỏ/vàng có icon + tooltip lý do phát hiện)
     - `VoiceQuickPostPanel.tsx` (ghi âm + upload audio `.webm/.m4a/.mp3/.wav` + ô nhập text fallback + xử lý `503` chuyển mượt sang form nhập tay giữ nguyên text)
     - `QuickPostDraftEditor.tsx` (chỉnh sửa khung giờ, số lượng, giá; dropdown bắt buộc chọn món từ `menu_items` khi `matched_menu_id === null`; nút **Đăng hàng loạt 1 chạm** gọi `POST /dishes/batch`)
   - Tích hợp vào `frontend/src/app/store/dishes/page.tsx` cho quán `APPROVED` (tự làm mới danh sách món đang bán sau khi đăng).
   - Viết Vitest: `frontend/__tests__/hooks/useVoiceRecorder.test.ts` và `frontend/__tests__/components/QuickPostDraftEditor.test.tsx`.
3. **04–06/12 — `EC5-05`: Smart Recommendations, Semantic Search & Hồ sơ Dị ứng (`specs/007` T015–T021)**:
   - Tạo `frontend/src/components/preferences/AllergenPreferencesForm.tsx` và route `frontend/src/app/profile/preferences/page.tsx` (bọc `AuthGuard` `CONSUMER`, 14 checkbox EU FIC, chọn chế độ ăn `NONE`/`VEGAN`/`VEGETARIAN`, danh mục yêu thích, `max_budget >= 0`, lưu xong tự `invalidateQueries` cache `['recommendations']` & `['semantic-search']`).
   - Thêm link **`/profile/preferences`** (*Khẩu vị & Dị ứng*) cho `CONSUMER` vào `Navbar.tsx` và `BottomNavigation.tsx`.
   - Tạo `frontend/src/components/recommendations/SmartRecommendationsCarousel.tsx` (Top 3 món gợi ý + badge `-70%` + khoảng cách + lời giải thích AI 20–30 từ + nút mở `OrderModal`; không gọi API gây `401` khi chưa đăng nhập).
   - Tạo `frontend/src/components/search/SemanticSearchBar.tsx` (ô tìm kiếm tự nhiên + prompt chips tiếng Việt + hiển thị bộ lọc AI tách được + nút xóa lọc).
   - Tích hợp Carousel + Semantic Search vào `frontend/src/app/page.tsx` đồng bộ với `DynamicRadarMap` và `OrderModal`; cập nhật `DishCard.tsx` hiển thị nhãn dị ứng rõ ràng.
   - Viết Vitest: `frontend/__tests__/components/AllergenPreferencesForm.test.tsx` và `frontend/__tests__/components/SmartDiscoveryAI.test.tsx`.

#### Kết quả cần đạt cuối tuần (`06/12`)
- [ ] Cả 2 PR (`EC5-04` và `EC5-05`) đã merge vào `dev`, demo chạy thật được toàn bộ luồng AI-1 (`/store/dishes`) và AI-2 (`/profile/preferences`, `/`) nối với Backend.
- [ ] Có đủ 4 file Vitest mới (`useVoiceRecorder`, `QuickPostDraftEditor`, `AllergenPreferencesForm`, `SmartDiscoveryAI`) chạy xanh.
- [ ] Tất cả 4 lệnh Frontend Quality Gate exit `0`:
  - `npm run lint`
  - `npm run type-check`
  - `npm run test:coverage`
  - `npm run build`

---

### 👤 4. Đàng Thế Tony — QA/Tester Lead (`EC5-06`: AI Test Plan, Allergen Invariant, Resilience & Coverage)
- **Reviewer**: Phùng Quốc Huy (`EC5-06`) · **Tony Review cho**: Đặng Trọng Phúc (`EC5-02`)

#### Công việc chi tiết
1. **01–02/12 — Setup Coverage BE & Hoàn thành PA5 AI Test Plan (`specs/007` T002, T022 — trả nợ Tuần 6)**:
   - Thêm `pytest-cov` vào `backend/requirements.txt` (không cài thêm thư viện ML nặng) và xác nhận `pytest --cov=app` chạy sạch.
   - Soạn hoàn chỉnh `docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md`:
     - Ma trận kiểm thử **Allergen Hard Invariant (`0.0%` leakage)**.
     - Ma trận **Resilience / Fault-Injection** (timeout, missing key, `429`, malformed JSON → 0 lỗi `500`).
     - Giao thức đo **SLA Benchmarks** (`Quick-Post < 3.0s`, `Recommendation < 2.5s`, fallback `< 300ms`).
     - Kế hoạch nâng test coverage toàn dự án đạt `>= 80%`.
2. **03–04/12 — Bộ Test An toàn Dị ứng, Chịu lỗi & SLA (`specs/006` T024–T025 & `specs/007` T023–T025)**:
   - Tạo `backend/tests/integration/test_allergen_invariant.py`:
     - Chứng minh **0.0% rò rỉ dị ứng** trên cả `GET /api/v1/recommendations/personalized` và `POST /api/v1/dishes/search-semantic`.
     - Cover đủ 14 nhóm EU FIC, tiếng Việt có dấu/không dấu/từ lóng (`"đậu phộng"`, `"dau phong"`, `"lạc"`, `"hải sản"`), đơn & đa dị ứng, dị ứng chỉ có trong `menu_items.base_allergens`, dữ liệu seed cũ, câu truy vấn đối kháng cố tình hỏi món gây dị ứng, và **Hypothesis property-based fuzzing** với tập con ngẫu nhiên của `EUAllergen`.
     - Spy xác nhận món không an toàn **không bao giờ được gửi sang Layer 3 Gemini**.
   - Mở rộng `backend/tests/integration/test_api_ml.py` và `backend/tests/integration/test_api_recommendations.py`:
     - Test fault-injection: missing API key, timeout, `429` rate limit, network error, JSON sai schema → **tuyệt đối 0 lỗi `500`** (`503` sạch ở AI-1; `200 OK` deterministic fallback ở AI-2).
     - Test đo thời gian SLA (`Quick-Post < 3.0s`, `Rec < 2.5s`, fallback `< 300ms`).
3. **05–06/12 — Đo Baseline Coverage BE + FE (`specs/007` T026 phần chuẩn bị)**:
   - Chạy `pytest tests/ --cov=app --cov-report=term-missing` (BE) và `npm run test:coverage` (FE).
   - Tổng hợp danh sách các module/nhánh đang dưới 80% và ghi nhận vào `03_PA5_AI_Test_Plan.md` để cả nhóm bù test gọn gàng ngay ngày `07–08/12`.

#### Kết quả cần đạt cuối tuần (`06/12`)
- [ ] Có file `docs/project_management/pa5_sprint5/03_PA5_AI_Test_Plan.md` hoàn chỉnh trên `dev`.
- [ ] `test_allergen_invariant.py`, `test_api_ml.py`, `test_api_recommendations.py` đã merge vào `dev` và pass 100% (chứng minh **0.0% Allergen Leakage**, **0 lỗi `500`** khi giả lập lỗi AI, đạt SLA).
- [ ] Có bảng số liệu **Coverage Baseline** thực tế của BE và FE + danh sách file cần bù test để vượt mốc `>= 80%` vào đầu Tuần 8.

---

## 4. Lịch trình Tác chiến Từng Ngày (`01/12 – 06/12/2026`)

| Ngày | Đặng Trọng Phúc (`EC5-02` + `EC5-03`) | Phùng Quốc Huy (PM + Docker + Review) | Võ Ngọc Thịnh (`EC5-04` + `EC5-05`) | Đàng Thế Tony (`EC5-06`) |
| :--- | :--- | :--- | :--- | :--- |
| **Thứ Ba (`01/12`)** | Pull `dev`; tạo `core/allergens.py`, cập nhật `user_preference.py`, thêm timeout config & `get_optional_current_user`, bắt đầu refactor SQL `recommendation_repo.py`. | Rà soát tiến độ AI-1, chốt contract BE/FE với Phúc & Thịnh; chuẩn bị đóng gói `frontend/Dockerfile` & `docker-compose.yml`. | Cài `@vitest/coverage-v8`; hoàn tất PA5 DTOs (`types/api.ts`), `lib/allergens.ts` và 3 API service (`ml`, `preference`, `recommendation`). | Thêm `pytest-cov`; soạn `03_PA5_AI_Test_Plan.md` (Allergen matrix, fault-injection, SLA, coverage plan). |
| **Thứ Tư (`02/12`)** | Hoàn tất SQL `WHERE NOT EXISTS` (`recommendation_repo.py`) + unit/integration tests (`EC5-02`); nâng cấp `recommendation_service.py` (Gemini async adapter + faithfulness guard). | Tạo `frontend/Dockerfile`, `frontend/.dockerignore` và mở rộng `docker-compose.yml` 4-service + đồng bộ `.env.example`. | Triển khai `useVoiceRecorder.ts`, `AllergenBadge.tsx`, `VoiceQuickPostPanel.tsx` và test hook `useVoiceRecorder.test.ts`. | Hoàn tất `03_PA5_AI_Test_Plan.md`; review PR `EC5-02` của Phúc; bắt đầu khung `test_allergen_invariant.py`. |
| **Thứ Năm (`03/12`)** | Hoàn tất `search_semantic` + regex fallback + refactor `endpoints/recommendations.py` (`EC5-03`); xây `ml/eval/golden_ai2_dataset.json` & `eval_ai2_recommendation.py`. | Kiểm thử `docker compose config`; hỗ trợ tích hợp AI-1 BE ↔ FE; review tiến độ `EC5-03` & `EC5-04`. | Hoàn tất `QuickPostDraftEditor.tsx`, tích hợp `/store/dishes` + `QuickPostDraftEditor.test.tsx` → mở PR `EC5-04`. | Viết xong `test_allergen_invariant.py` (14 EU FIC + tiếng Việt + Hypothesis fuzzing) chạy trên Layer 1 SQL mới. |
| **Thứ Sáu (`04/12`)** | Chạy `eval_ai2_recommendation.py` (live + fallback), viết xong `research_ai2_recommendation_eval.md` → merge `EC5-02`/`EC5-03`. | Đóng sổ PA4 (tag `v0.3.0-pa4`, cập nhật trackers, merge `dev` → `main`); review & merge `EC5-04` cho Thịnh; chạy Swagger smoke test AI-1 & AI-2. | Tạo `/profile/preferences` (`AllergenPreferencesForm` + link `Navbar`/`BottomNavigation`) + `AllergenPreferencesForm.test.tsx`. | Mở rộng fault-injection (zero-500) & SLA tests trong `test_api_ml.py` và `test_api_recommendations.py` → mở PR `EC5-06`. |
| **Thứ Bảy (`05/12`)** | Review PR `EC5-05` của Thịnh; phối hợp Huy kiểm thử `docker-compose.yml` 4-service. | Review & merge `EC5-03` (Phúc) & `EC5-06` (Tony); kiểm thử chạy thử Docker 4-service cùng Phúc. | Tạo `SmartRecommendationsCarousel` + `SemanticSearchBar`, tích hợp `/`, đồng bộ `DynamicRadarMap` & `OrderModal` + Vitest. | Sửa comment review `EC5-06`; chạy đo coverage baseline BE (`pytest --cov=app`) và FE (`npm run test:coverage`). |
| **Chủ Nhật (`06/12`) — *AI Freeze*** | Sửa nốt feedback (nếu có); chuẩn bị demo trọn gói AI-2 & báo cáo eval trong buổi họp tối. | **20:30 Họp Chốt Tuần 7**: Nghiệm thu AI Feature Freeze trên `dev`, chốt danh sách bù coverage & UAT cho Tuần 8. | Merge PR `EC5-05`; xác nhận toàn bộ 4 lệnh FE Gate xanh 100% trên `dev`; demo UI AI-1 & AI-2. | Trình bày báo cáo Coverage Baseline BE & FE + phân bổ danh sách file cần bù test đạt `>= 80%` cho đầu Tuần 8. |

---

## 5. Tiêu chí Nghiệm thu Cuối Tuần 7 (`20:30 Chủ Nhật 06/12` — Exit Criteria — **CLOSED**)

- [x] **Backend AI-1 & AI-2 hoàn thiện trên `dev` & `main`**:
  - AI-1 (`POST /api/v1/ml/parse-dish-nlp` + Spec 008 Evidence Verifier & Safety Backstop) và AI-2 (`GET/PUT /users/me/preferences`, `GET /recommendations/personalized`, `POST /dishes/search-semantic`) chạy end-to-end với Gemini thật và fallback an toàn khi lỗi.
  - Guardrail #7 được chứng minh tại tầng SQL (`NOT EXISTS`) với **Allergen Leakage = `0.0%`**.
  - Có đủ 2 bộ nghiên cứu & benchmark: `research_ai1_quick_post_eval.md` (60-case Ablation `A0`–`A4`) + `research_ai2_recommendation_eval.md` (cùng `eval_ai1_quick_post.py`, `eval_ai2_recommendation.py`).
- [x] **Frontend AI Suite hoàn thiện trên `dev` & `main`**:
  - Đủ giao diện: `/store/dishes` (Voice/Text Quick-Post + Draft Cards 2-tier + Batch Publish), `/profile/preferences` (14 EU FIC), `/` (Top 3 Smart Recommendations + Semantic Search đồng bộ Radar & `OrderModal`).
- [x] **QA & Quality Gates Xanh (Tuần 7 Sign-off)**:
  - Backend: `ruff check app/ tests/`, `ruff format --check app/ tests/`, `mypy app/`, `pytest tests/ -v` (`524` tests, **BE Coverage `90%`**) exit `0`.
  - Frontend: `npm run lint`, `npm run type-check`, `npm run test` (`13` files / `49` tests), `npm run build` exit `0` *(riêng `npm run test:coverage` chờ khôi phục `@vitest/coverage-v8` trong `node_modules` sáng đầu Tuần 8)*.
  - Docker: `frontend/Dockerfile` (`legacy-peer-deps`) & `docker-compose.yml` đủ 4 service (`postgres`, `redis`, `backend`, `frontend`).
  - Đã có báo cáo Coverage Baseline tại `03_PA5_AI_Test_Plan.md` để đầu Tuần 8 hoàn thiện FE coverage & UAT.

---

## 6. Định hướng Tuần 8 (`07/12 – 11/12/2026` — Tuần Cuối Trước Nộp PA5 `12/12`)

- **Bắt buộc (`07–11/12`)**:
  1. Bù test kéo coverage toàn dự án đạt `>= 80%` và chạy `pre-commit run --all-files` xanh 100%.
  2. Chạy thử toàn hệ thống bằng 1 lệnh `docker compose up -d --build` + `alembic upgrade head` + `seed`, thực hiện UAT E2E đầy đủ 3 vai trò (`ADMIN`, `STORE_PARTNER`, `CONSUMER`) và ghi nhận tại `04_PA5_UAT_Signoff_and_Demo_Script.md`.
  3. Hoàn thiện báo cáo `docs/PA5.md` + xuất `docs/PA5.pdf`, quay **Video Demo Release 1.0**, merge sạch lên `main`, cập nhật `Git_log_commit.txt` và gắn tag **`v1.0.0`** trước **23:59 Thứ Sáu `11/12/2026`**.
- **Tùy chọn nâng cao (chỉ làm vào `07–08/12` nếu đã hoàn thành đúng hạn Tuần 7 — KHÔNG làm trong Tuần 7)**:
  - Nối **áp Voucher giảm giá vào Checkout** (`Order.user_voucher_id` + `discount_amount` atomic update + hoàn voucher khi hủy đơn/VNPay fail + dropdown chọn voucher trong `OrderModal.tsx`). Nếu không kịp thời gian, ghi rõ vào mục *Future Work (Release 1.1)* trong báo cáo `PA5.md`.
- **Nhánh Nghiên cứu Nâng cao Cá nhân (Phùng Quốc Huy — Non-Blocking, tách nhánh riêng `feat/ai1-research-evidence-ablation`)**:
  - Mở rộng AI-1 theo đặc tả [`specs/008-ai1-evidence-verification-ablation/`](../../../specs/008-ai1-evidence-verification-ablation/spec.md): **Evidence-Grounded 2-Tier Allergen Verification** (`evidence_span` + Deterministic Evidence Verifier), tối ưu **Prompt v2 + `thinking_budget=0`** (kéo P95 `< 3.0s`), và **Controlled Ablation Study** (bao gồm so sánh *Native Audio* vs *Cascaded ASR+LLM* + Error Typology trên `60–80` mẫu).
  - Bắt buộc giữ **tương thích ngược 100%** với API/FE hiện tại và chỉ merge vào `dev` khi toàn bộ Quality Gates xanh.
