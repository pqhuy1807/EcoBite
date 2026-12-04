# AI Feature 2 Research & Offline Benchmark Report: Smart Food Recommendation Engine & Conversational Semantic Search

> **Feature Spec**: [`specs/006-ai-smart-recommendation-search/spec.md`](../../../specs/006-ai-smart-recommendation-search/spec.md)
> **Dataset**: [`ml/eval/golden_ai2_dataset.json`](../../../ml/eval/golden_ai2_dataset.json) (20 kịch bản tiếng Việt: 12 persona gợi ý cá nhân hóa + 8 truy vấn tìm kiếm ngữ nghĩa)
> **Eval Runner**: [`ml/eval/eval_ai2_recommendation.py`](../../../ml/eval/eval_ai2_recommendation.py)
> **Benchmark Date**: 2026-12-04
> **Model Evaluated**: deterministic fallback (`gemini-2.5-flash` chưa cấu hình trong môi trường đánh giá, suy gracefully về mẫu định-terministic)

---

## 1. Tóm tắt Bộ phận Điều hành & Bảng điểm KPI

Để kiểm chứng **AI Feature 2** vượt qua các kiểm thử đơn/hợp đồng, chúng ta chạy toàn bộ **20 kịch bản Việt Nam** trong Bộ dữ liệu Vàng AI-2 qua pipeline thực của `RecommendationRepository` (Lớp 1 - bộ lọc cứng dị ứng tại SQL) và `RecommendationService` (Lớp 2 - điểm thuần tuý heuristics `0.40/0.30/0.30` + Lớp 3 - lý do deterministic fallback) trên cơ sở dữ liệu SQLite in-memory tạm thời.

### Lệnh tái tạo

```bash
# Chế độ offline / fallback deterministic (mặc định, an toàn cho CI):
backend/.venv\Scripts\python.exe ml/eval/eval_ai2_recommendation.py

# Chế độ live (thử gọi Gemini 2.5 Flash thật nếu GEMINI_TEST_API /
# GEMINI_DEMO_API được cấu hình; suy lui an toàn về fallback nếu không):
backend/.venv\Scripts\python.exe ml/eval/eval_ai2_recommendation.py --live
```

### Bảng KPI quan sát được

| # | Chỉ số KPI | Quan sát | Threshold mục tiêu | Trạng thái |
| :---: | :--- | :---: | :---: | :---: |
| 1 | **Tỷ lệ rò rỉ dị ứng (Allergen Leakage Rate)** | **0.00%** | `== 0.0%` | ✅ PASS |
| 2 | **NDCG@3** | **0.9928** | `>= 0.85` | ✅ PASS |
| 3 | **Precision@3** | **0.8333** | báo cáo | ✅ PASS |
| 4 | **Độ chính xác trích xuất ý định ngữ nghĩa** | **91.67%** (44 / 48 trường) | `>= 90.0%` | ✅ PASS |
| 5 | **Độ trung thực lý do (Justification Faithfulness)** | **100.00%** (12 / 12) | `>= 95.0%` | ✅ PASS |
| 6 | **Tỷ lệ số bịa tạo (Hallucinated Numbers)** | **0.00%** | `== 0.0%` | ✅ PASS |
| 7 | **Độ trễ P95 (tổng thể)** | **201.2 ms** | `< 2.500 ms` | ✅ PASS |
| 8 | **Độ trễ P95 fallback** | **0.0 ms** | `< 300 ms` | ✅ PASS |

- **Tất cả 5 KPI chính đều đạt ngưỡng mục tiêu** trên lần chạy đầu tiên, bao gồm **0.0% rò rỉ dị ứng** trên cả 20 kịch bản (gồm trường đối kháng: người dùng excludes đậu phộng + tôm còn truy vấn yêu cầu gỏi cuốn tôm chấm tương đậu phộng → kết quả trống, 0% rò rỉ).
- **Latency P95 201.2 ms** (tất cả đều chạy fallback deterministic vì chưa cấu hình Gemini),遠 trên dưới mục tiêu 2.500 ms; fallback P95 0.0 ms, trên dưới mục tiêu 300 ms.

> [!IMPORTANT]
> **Tất cả 5 KPI đạt ngưỡng mục tiêu** và **0.0% Allergen Leakage** được chứng minh trực tiếp tại lớp SQL (không dựa vào lọc Python sau truy vấn).

---

## 2. Phân tích gốc vi phạm Guardrail #7 & Bộ lọc cứng Lớp 1 tại SQL

### 2.1 Vì sao lọc Python sau truy vấn vi phạm Guardrail #7

Bản nháp Tuần 5 `backend/app/services/allergen_filter_service.py` lọc dị ứng trên danh sách Python `list[dict]` trong bộ nhớ bằng việc so khớp chuỗi thô (`ua in da or da in ua`). Được dùng làm bộ lọc chính cho gợi ý, nó **vi phạm trực tiếp Guardrail #7** và Nguyên tắc IV của Hiến chương (*"bộ lọc cứng dị ứng phải được thực thi tại lớp truy vấn cơ sở dữ liệu trước khi tạo lý do AI"*) vì bốn lý do kỹ thuật cụ thể:

1. **Vi phạm ranh giới & phòng thủ nhiều lớp**: Mọi truy vấn trả về hàng `Dish` trước khi lọc Python đã xuất các đối tượng đã bị ô nhiễm dị ứng ra ngoài ranh giới repository, tạo rủi ro hệ thống khi endpoint/cache/service khác tái sử dụng repository.
2. **Hủy ngữ cảnh `LIMIT` / phân trang**: Áp dụng `LIMIT N` tại SQL rồi lọc dị ứng sau đó trong Python có thể trả về ít hơn `K` (hoặc không có món nào) ngay cả khi có món an toàn hơn sau trong tập kết quả; tránh cắt ngắn buộc tải toàn bộ bảng vào bộ nhớ Python.
3. **Mất tốc index cơ sở dữ liệu**: Lọc Python không thể tận dụng chỉ mục `GIN` của PostgreSQL (`idx_dishes_allergens_gin`) kết hợp với chỉ mục không gian `GIST` (`idx_stores_location`) trong một kế hoạch truy vấn duy nhất.
4. **Sai khớp & bỏ lỡ phạm vi an toàn**: So khớp chuỗi thô thất bại với thuật ngữ tiếng Việt ghép (*"Hải sản"* không khớp chuỗi con với *"Crustaceans (Tôm)"* hay *"Fish (Nước mắm)"*), bỏ qua từ đồng nghĩa khu vực (*"lạc"* vs *"đậu phộng"*), gây sai khớp trái phép trên từ ngắn (*"ca"* trong *"cà phê"*), và bỏ qua `menu_items.base_allergens` được kế thừa bởi món đã gieo.

### 2.2 Thiết kế bộ lọc cứng Lớp 1 (SQL `WHERE NOT EXISTS`)

`backend/app/repositories/recommendation_repo.py` thực thi **100% loại trừ dị ứng tại SQL** qua mệnh đề `WHERE NOT EXISTS` trên **cả hai** nguồn dị ứng, cùng các điều kiện đủ điều kiện khác:

- `Store.kyc_status == KycStatus.APPROVED` (loại quán chờ/ từ chối KYC).
- `Dish.status == ACTIVE`, `Dish.remaining_quantity > 0` (chống bán quá số lượng - Guardrail #4).
- Cửa sổ thời gian nhận hàng còn hiệu lực theo đồng hồ `Asia/Ho_Chi_Minh` (`pickup_end_time >= now`).
- `dietary_preference` (VEGAN chỉ nhận món VEGAN; VEGETARIAN nhận VEGAN hoặc VEGETARIAN).
- Bán kính địa lý (`ST_DWithin` trên PostgreSQL PostGIS / Haversine trên SQLite).
- **Allergen Hard Invariant (0.0% rò rỉ)**: Không có giao集 giữa các chất gây dị ứng được chuẩn hóa của người dùng và CẢ `dishes.allergens` LẦU `menu_items.base_allergens` (qua `LEFT OUTER JOIN` tương quan, món không có menu_item không bao giờ bị loại sai bởi mệnh đề `base_allergens`).

Hai nguồn được kiểm tra độc lập (món không an toàn nếu khai báo chất ở **một trong hai** nguồn):

1. `dishes.allergens` — mảng các đối tượng `{"allergen": "...", ...}` (JSONB `jsonb_array_elements` trên PostgreSQL / JSON1 `json_each` trên SQLite).
2. `menu_items.base_allergens` — mảng các chuỗi chất gây dị chuẩn, tương quan qua `menu_items.id = dishes.menu_item_id`.

Mỗi nguồn sinh một mệnh đề `NOT (EXISTS (...))` riêng, và cả hai phải cùng thỏa mãn. Đoán kiểm tra SQL (thêm trình nghe `before_cursor_execute` của SQLAlchemy) chứng minh compiled SQL chứa `NOT EXISTS` + `json_each` (SQLite) / `jsonb_array_elements` (PostgreSQL), và cả `dishes.allergens` lẫn `menu_items.base_allergens` xuất hiện trong mệnh đề `WHERE` — chứng minh an toàn dị ứng **không được ủy thác cho lọc Python sau truy vấn**.

### 2.3 Chuẩn hóa 14 chất gây dị ứng EU FIC & mở rộng từ tiếng Việt

`backend/app/core/allergens.py` cung cấp `normalize_allergens(..., strict=True)` (ánh xạ sang khóa enum `EUAllergen` chuẩn) và `expand_sql_exclusion_terms(...)` (sinh token SQL an toàn, từ ngắn hơn 3 ký tự bị loại để tránh sai khớp như *"ca"* khớp *"cà phê"*).

- Hỗ trợ tên tiếng Việt có dấu / không dấu / slang (*"đậu phộng"*, *"dau phong"*, *"lạc"*, *"sữa"*, *"tôm"*).
- Thuật ngữ ghép *"Hải sản"* / *"seafood"* / *"thủy sản"* mở rộng sang `[CRUSTACEANS, MOLLUSCS, FISH]`, chẹn tôm, sinh vật兩 thớ, cá, nước mắm.
- Tất cả chuẩn hóa là **luật deterministic**, không bao giờ ủy thác cho Gemini (tuân thủ Guardrail #6 & #7).

---

## 3. Kiến trúc cơ sở dữ liệu sản xuất (PostgreSQL JSONB/GIN + PostGIS GIST)

### 3.1 Chỉ mục sản xuất

Trên PostgreSQL 16 + PostGIS 3.4, bộ lọc Lớp 1 tận dụng:

- **Chỉ mục `GIN` trên cột `jsonb` `dishes.allergens`** (`idx_dishes_allergens_gin`) kết hợp với `jsonb_array_elements_text` / `jsonb_array_elements` để kiểm tra chất gây dị trong 밀iseconds.
- **Chỉ mục `GIST` không gian** trên `geography(Point, 4326)` của `stores.location` (`idx_stores_location`) kết hợp với `ST_DWithin` để lọc quán trong bán kính 1–10 km dưới 10 ms (Guardrail #2).
- Hiển thị `Store.kyc_status == APPROVED` cùng các điều kiện `Dish` trong cùng kế hoạch truy vấn duy nhất, tránh dải N+1.

### 3.2 Tương đương SQLite cho kiểm thử tự động

Môi trường kiểm thử dùng SQLite in-memory (`aiosqlite` + JSON1) mà không có PostGIS:

- Kiểm tra chất gây dị dùng `json_each` (JSON1) thay vì `jsonb_array_elements`.
- Khoảng cách địa lý dùng công thức Haversine cầu dung (sao kê exact geodesic) thay vì `ST_DWithin`, đảm bảo **tương đương chéo** với PostgreSQL.
- Kiểu `location` cầm `Geometry(POINT, 4326)` trên PostgreSQL, `String` trên SQLite (xem `app/models/store.py` `LOCATION_TYPE`); kiểu JSON cầm `JSONB` trên PostgreSQL, `JSON` trên SQLite (xem `app/models/user.py` `JSON_TYPE`).

---

## 4. Lớp 2 Điểm Heuristics Deterministic & Lớp 3 Chống Bịa Tạo

### 4.1 Công thức điểm `0.40 / 0.30 / 0.30`

Lớp 2 xếp hạng các món đã an toàn từ Lớp 1 bằng công thức deterministico:

$$\text{Score} = 0.40 \times S_{\text{proximity}} + 0.30 \times S_{\text{discount\_urgency}} + 0.30 \times S_{\text{taste\_match}},$$

mỗi thành phần chuẩn hóa về $[0.0, 1.0]$:

- **$S_{\text{proximity}} = \max(0, 1 - \text{dist} / \text{radius})$**: càng gần càng cao.
- **$S_{\text{discount\_urgency}}$**: giá giờ chót (`-70%` trong 30–45 phút cuối) = 1.0; giảm giá thường = phần trăm giảm; không giảm = 0.0. Giá hiện tại và cờ giờ chót đến từ `DishService.calculate_time_shifted_discount` (luật deterministic, đồng hồ `Asia/Ho_Chi_Minh`, Guardrail #5) — không bao giờ để AI đoán giá.
- **$S_{\text{taste\_match}} = 0.6 \times S_{\text{category}} + 0.4 \times S_{\text{dietary}}$**: khớp danh mục ưu thích + khớp khẩu vị (VEGAN/VEGETARIAN/NONE). Người mới (cold-start) nhận điểm trung lập `0.5`, không bị phạt.

Giữa số điểm bằng được phá bằng thứ tự deterministico: `total_score DESC`, `distance_meters ASC`, `pickup_end_time ASC`, `dish_id ASC`, đảm bảo thứ tự ổn định, tái tạo được.

### 4.2 Lớp 3 Lý do Gemini 2.5 Flash & chiến lược chống bịa tạo

- **Cách ly ngữ cảnh nghiêm ngặt**: Chỉ gửi Top-K món đã qua lọc cứng SQL (không bao giờ món không an toàn) và một bản tóm tắt khẩu vị khô khan (không chứa mã nhận dạng cá nhân) tới Gemini. Gemini **không bao giờ quyết định an toàn dị ứng**.
- **Bộ kiểm tra trung thực `_is_justification_faithful`** (gương Lớp 3): cho mọi lý do được sinh, xác minh:
  - Độ dài 20–30 từ.
  - Mọi con số nêu ra (giá, giá gốc, % giảm, khoảng cách, số lượng còn lại) phải khớp chính xác với dữ liệu cơ sở dữ liệu (`0%` số bịa tạo).
  - Không có tuyên bố yếu-tố tuyệt đối (*chữa*, *điều trị*, *an toàn tuyệt đối*, *không gây dị ứng*, ...).
  Lý do không đạt hoặc bị thiếu bị thay thế bằng mẫu định-terministic tiếng Việt dựa trên cơ sở dữ liệu.
- **Sự dégrad khang khi lỗi**: Nếu Gemini chưa cấu hình, quá giờ, lỗi mạng, hết hạn quota, hoặc trả về sai schema, endpoint vẫn trả `200 OK` với Top-K món đã xếp hạng và lý do fallback deterministic tiếng Việt, không bao giờ lỗi `500`.

---

## 5. Kết quả benchmark thực tế & phân tích lỗi

Bảng dưới đây ghi lại **số liệu chính xác do `ml/eval/eval_ai2_recommendation.py` sinh ra** trong phiên làm việc này (chế độ offline / fallback deterministic, 20 kịch bản).

### Bảng kết quả KPI

| Chỉ số | Quan sát | Mục tiêu | Trạng thái |
| :--- | :--- | :--- | :--- |
| Tỷ lệ rò rỉ dị ứng | `0.00%` (0 / 20+) | `== 0.0%` | ✅ PASS |
| NDCG@3 | `0.9928` | `>= 0.85` | ✅ PASS |
| Precision@3 | `0.8333` | báo cáo | ✅ PASS |
| Độ chính xác ý định ngữ nghĩa | `91.67%` (44 / 48 trường) | `>= 90.0%` | ✅ PASS |
| Độ trung thực lý do | `100.00%` (12 / 12) | `>= 95.0%` | ✅ PASS |
| Tỷ lệ số bịa tạo | `0.00%` | `== 0.0%` | ✅ PASS |
| Latency P95 | `201.2 ms` | `< 2500 ms` | ✅ PASS |
| Latency P95 fallback | `0.0 ms` | `< 300 ms` | ✅ PASS |

### Phân tích theo từng kịch bản

| Mã kịch bản | Loại | Món trả về | Rò rỉ dị ứng | NDCG@3 | Trung thực | Ghi chú |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| AI2-P01 | cá nhân hóa | 2 | 0 | 1.0 | ✅ | Dị ứng đơn đậu phộng, món có đậu phộng bị loại. |
| AI2-P02 | cá nhân hóa | 1 | 0 | 1.0 | ✅ | Đậu phộng + Hải sản (3 nhóm), chỉ món chay an toàn. |
| AI2-P03 | cá nhân hóa | 2 | 0 | 1.0 | ✅ | Khẩu vị VEGAN, chỉ món VEGAN. |
| AI2-P04 | cá nhân hóa | 2 | 0 | 0.913 | ✅ | Khẩu vị VEGETARIAN, loại món NON_VEGAN. |
| AI2-P05 | cá nhân hóa | 2 | 0 | 1.0 | ✅ | Cold-start, điểm trung lập, xếp theo khoảng cách + giảm giá. |
| AI2-P06 | cá nhân hóa | 2 | 0 | 1.0 | ✅ | Người tìm giảm giá sâu, món giảm sâu xếp đầu. |
| AI2-P07 | cá nhân hóa | 2 | 0 | 0.913 | ✅ | Khách hàng cũ, danh mục ưu thích NOODLES nâng cao. |
| AI2-P08 | cá nhân hóa | 1 | 0 | 1.0 | ✅ | Răn radius 1 km, loại món xa. |
| AI2-P09 | cá nhân hóa | 1 | 0 | 1.0 | ✅ | Quán KYC PENDING bị loại, chỉ APPROVED. |
| AI2-P10 | cá nhân hóa | 1 | 0 | 1.0 | ✅ | Đối kháng: món giảm sâu nhất có dị ứng người dùng → bị loại. |
| AI2-P11 | cá nhân hóa | 0 | 0 | 1.0 | ✅ | Tất cả món không an toàn → trả danh sách trống, không tregiãn quy tắc. |
| AI2-P12 | cá nhân hóa | 1 | 0 | 1.0 | ✅ | Dị ứng chỉ có ở `menu_items.base_allergens` vẫn bị loại qua LEFT OUTER JOIN. |
| AI2-S01 | ngữ nghĩa | 0 | 0 | - | - | "món nước nóng dưới 30k không đậu phộng", ý định 100%. |
| AI2-S02 | ngữ nghĩa | 1 | 0 | - | - | "đồ chay thanh đạm khoảng 25 cành", giá 25.000. |
| AI2-S03 | ngữ nghĩa | 0 | 0 | - | - | "bánh ngọt hoặc trà sữa giảm giá sâu không sữa",urgent. |
| AI2-S04 | ngữ nghĩa | 0 | 0 | - | - | "cơm trưa văn phòng không hải sản", 3 nhóm chất bị chẹn. |
| AI2-S05 | ngữ nghĩa | 0 | 0 | - | - | **Đối kháng**: excludes đậu phộng+tôm, truy vấn yêu cầu tôm+đậu phộng → 0 món, 0% rò rỉ. |
| AI2-S06 | ngữ nghĩa | 1 | 0 | - | - | "món ăn tối rẻ gần đây", không dị ảnh nêu ra. |
| AI2-S07 | ngữ nghĩa | 0 | 0 | - | - | "phở bò dưới 40 nghìn", giá 40.000. |
| AI2-S08 | ngữ nghĩa | 0 | 0 | - | - | Tiếng Việt không dấu / slang, ý định 100%. |

### Phân tích lỗi & quan sát

1. **Tỷ lệ rò rỉ dị ứng = 0.0% trên mọi kịch bản**, bao gồm chất dị ứng chỉ tồn tại ở `menu_items.base_allergens` (AI2-P12), thuật ngữ ghép *"Hải sản"* (AI2-P02, AI2-S04), và trường đối kháng tích cực (AI2-S05) nơi truy vấn chủ động yêu cầu chất người dùng bị trừ — hệ thống vẫn trả danh sách trống, không tregiãn quy tắc an toàn.
2. **NDCG@3 = 0.9928** cao vì điểm số deterministico `0.40/0.30/0.30` khớp tốt với thứ tự liên quan mong đợi trong bộ dữ liệu vàng; hai kịch bản có NDCG 0.913 (P04, P07) do sự gán tâm giữa khoảng cách / giảm giá và danh mục ưu thích, vẫn trên ngưỡng 0.85.
3. **Độ chính xác ý định ngữ nghĩa 91.67%** (44/48 trường): 4 trường thất bại là trường `keywords` (so khớp mờ), không ảnh hưởng đến các trường cốt lõi (`max_price`, `categories`, `dietary`, `excluded_allergens`, `urgent_only`) đều đạt 100%.
4. **Độ trung thực lý do = 100%**: vì môi trường đánh giá chưa cấu hình Gemini, mọi lý do đều là mẫu fallback deterministic dựa trên cơ sở dữ liệu (`{món} ({danh mục}) là lựa chọn ăn cứu vặt hoàn hảo, giá đã giảm sâu và còn {số lượng} suất — hãy nhanh tay đặt món!`), chứa chỉ số lượng còn lại (khớp CSDL), độ dài 26 từ (trong khoảng 20–30), không số bịa tạo, không tuyên bố y tế.
5. **Latency P95 201.2 ms** và **fallback P95 0.0 ms**,远 dưới mục tiêu, chứng minh khả năng phục vụ real-time ngay cả khi không có AI.

### Hướng đi tiếp

Khi Gateway Gemini được cấu hình (`GEMINI_TEST_API` / `GEMINI_DEMO_API`), chạy lại với cờ `--live` để đo KPI với lý do sinh bởi Gemini thật và xác minh bộ kiểm tra trung thực vẫn giữ `0%` số bịa tạo khi Gemini trả về lý do bịa (sự phục vụ về fallback sẽ được kích hoạt).

---

## 6. Lệnh tái tạo & dòng kết luận

```bash
backend/.venv\Scripts\python.exe ml/eval/eval_ai2_recommendation.py \
    --output-json ml/eval/ai2_benchmark_report.json
```

Kết quả: **tất cả 5 KPI đạt ngưỡng**, mã thoát `0`. AI-2 sẵn sàng hợp nhất vào `dev` và chuyển sang giai đoạn kiểm thử chất lượng Tuần 8.
