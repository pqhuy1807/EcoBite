# 🎬 Kịch bản Phân công Test UAT (26/26 ca) & Quay Video Demo Cuối kỳ (~15 phút)

> **Áp dụng cho:** Nhóm 05 — EcoBite (Release `v1.0.0` / PA5)  
> **Mục tiêu kép:** Mỗi thành viên tự chạy **Live Browser UAT** (chụp bằng chứng cập nhật vào [`04_PA5_UAT_Signoff_and_Demo_Script.md`](./04_PA5_UAT_Signoff_and_Demo_Script.md)) **đồng thời** quay luôn phân đoạn Video Demo cho đúng nhóm tính năng mình phụ trách, sau đó ghép thành 1 video hoàn chỉnh **~15 phút** (không cần slide).  
> **Ngày lập:** 20/12/2026

---

## 1. Cấu trúc Tổng thể Video Demo 15 Phút (Bám sát Rubric)

| Phần (theo yêu cầu GV) | Mốc thời gian | Thời lượng | Phụ trách | Nội dung & Luồng hiển thị trực tiếp trên app | UAT Cases kiêm nhiệm |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **1. Brief Introduction** *(1–2 phút)* | `00:00 – 01:30` | `01:30` | **Huy** | Problem statement, Product Position Statement, Target Users — mở thẳng trang chủ `/` (không cần slide) | — |
| **2. Live Demo** *(10–12 phút — 3 End-to-End Journeys + Resilience)* | | **Tổng `10:30`** | | | |
| ↳ **Journey 1:** Merchant KYC → Base Menu → Surplus Dish (`UC-03`, `UC-12`, `UC-04`) | `01:30 – 04:15` | `02:45` | **Thịnh** | `/store/onboard` → `/admin` (duyệt & từ chối KYC) → `/store/menu` (CRUD) → `/store/dishes` (đăng món thủ công, quy tắc giá `-50%`/`-70%`) | `UAT-ADM-01..03`, `UAT-PRT-01..03` (**6 ca**) |
| ↳ **Journey 2A:** AI-1 Multimodal Quick-Post (`UC-05`) | `04:15 – 05:45` | `01:30` | **Huy** | `/store/dishes` → Quick-Post text + audio (`sample_02.wav`) → Menu Grounding + 2-tier Allergens (`EXPLICIT`/`INFERRED`) → 1-tap Batch Publish + test file lỗi `.txt` (`415`) | `UAT-PRT-04..05`, `UAT-RES-01..02` (**4 ca**) |
| ↳ **Journey 2B:** Consumer Preferences, Radar & AI-2 Safe Search (`UC-01`, `UC-02`, `UC-06`, `UC-07`) | `05:45 – 07:30` | `01:45` | **Phúc** | `/login` → `/profile/preferences` (dị ứng `PEANUTS` + alias tiếng Việt) → `/` Radar PostGIS → Carousel Gợi ý AI-2 live → Semantic Search bình thường & truy vấn đối kháng đậu phộng | `UAT-CON-01..03`, `UAT-CON-09`, `UAT-ALG-01..04`, `UAT-RES-03` (**9 ca**) |
| ↳ **Journey 3A:** Rescue Order, Cancel/Payment Guard & Dynamic QR Handover (`UC-08`, `UC-09`, `UC-10`) | `07:30 – 09:30` | `02:00` | **Tony** | `/` đặt đơn (khóa Method A, trừ kho nguyên tử, anti-overselling) → `/orders` (hủy đơn chưa trả, khóa hủy đơn `PAID`, khóa QR đơn `VNPAY PENDING`, mở QR HMAC-SHA256) → `/store/verify-qr` (quét lần 1 `COMPLETED`, lần 2 chặn Replay) | `UAT-CON-04..07`, `UAT-PRT-06`, `UAT-RES-04` (**6 ca**) |
| ↳ **Journey 3B:** Verified Review & Green Points / Vouchers (`UC-11`) | `09:30 – 10:45` | `01:15` | **Thịnh** | `/orders` → đánh giá 5 sao (`ReviewModal`, chỉ cho đơn `COMPLETED`) → `/green-points` (Điểm Xanh `+25đ/suất`, CO₂e, Eco-Rank, đổi Voucher) | `UAT-CON-08` (**1 ca**) |
| ↳ **Resilience & QA Gate Summary** | `10:45 – 12:00` | `01:15` | **Tony** | Minh họa tắt/sai `GEMINI_API_KEY` (AI-1 `503` gợi ý nhập tay, AI-2 fallback `200 OK` giữ nguyên SQL filter) + tổng kết kết quả QA (`710` BE / `118` FE / `50` functional cases) | *(minh họa `UAT-RES-01..04`)* |
| **3. Technical Overview** *(2–3 phút)* | | **Tổng `02:45`** | | | |
| ↳ **Tech Stack & C4 Architecture** | `12:00 – 13:30` | `01:30` | **Phúc** | Mở trực tiếp C4 Level 1–3 trong [`reportPA4.md`](../../../report/PA4-Group05/reportPA4.md), giải thích Docker 4-service, 3-tier `Router→Service→Repo`, Atomic Lock & SQL Hard Filter | — |
| ↳ **Spec-Kit Process & Wrap-up** | `13:30 – 14:45` | `01:15` | **Huy** | Mở `.specify/` (`constitution.md v1.2.0`), `specs/001`–`009`, `AGENTS.md` — cách Spec Kit + 4 Quality Gates dẫn dắt phát triển (ví dụ Spec `008`) & lời kết | — |
| **TỔNG CỘNG** | **`00:00 – 14:45`** | **`14:45`** | **4 thành viên** | Đệm ~15 giây chuyển cảnh khi ghép video → **đúng chuẩn ~15:00** | **26 / 26 UAT cases** |

### Cân bằng Khối lượng theo Thành viên

| Thành viên | Mã SV | Tổng thời lượng quay | Số ca UAT phụ trách | Danh sách clip cần giao |
| :--- | :---: | :---: | :---: | :--- |
| **Phùng Quốc Huy** | `24127402` | `04:15` | `4` (`UAT-PRT-04, 05`, `UAT-RES-01, 02`) | `01_huy_intro.mp4`, `03_huy_ai1_quickpost.mp4`, `08_huy_speckit_wrapup.mp4` |
| **Võ Ngọc Thịnh** | `24127246` | `04:00` | `7` (`UAT-ADM-01..03`, `UAT-PRT-01..03`, `UAT-CON-08`) | `02_thinh_kyc_menu_dish.mp4`, `06_thinh_review_greenpoints.mp4` |
| **Đặng Trọng Phúc** | `24127495` | `03:15` | `9` (`UAT-CON-01..03`, `UAT-CON-09`, `UAT-ALG-01..04`, `UAT-RES-03`) | `04_phuc_ai2_radar_allergen.mp4`, `07_phuc_tech_c4.mp4` |
| **Đàng Thế Tony** | `24127561` | `03:15` | `6` (`UAT-CON-04..07`, `UAT-PRT-06`, `UAT-RES-04`) | `05_tony_order_qr_handover.mp4`, `06b_tony_resilience_qa.mp4` *(gộp sau clip 06)* |

---

## 2. Chuẩn bị Môi trường & Quy ước Quay chung (Bắt buộc trước khi bấm Record)

### 2.1. Khởi chạy Stack sạch trên máy mỗi người
```bash
# Cách 1 (khuyến nghị): Docker Compose 4 dịch vụ
docker compose up -d
docker compose exec backend python -m app.db.seed --reset

# Cách 2 (chạy trực tiếp local nếu không dùng Docker):
# Terminal 1 (Backend):
cd backend && python -m app.db.seed --reset && uvicorn app.main:app --host 127.0.0.1 --port 8000
# Terminal 2 (Frontend):
cd frontend && npm run dev
```
Kiểm tra trước khi quay: `http://localhost:8000/health` trả `{"status": "ok"}` và `http://localhost:3000` tải sạch bản đồ Radar.

### 2.2. Danh sách Tài khoản Seed chuẩn (`Password123!` cho mọi tài khoản)
| Vai trò | Email | Trạng thái / Dữ liệu trong `seed.py` | Dùng ở phần |
| :--- | :--- | :--- | :--- |
| `ADMIN` | `admin@ecobite.vn` | Quản trị viên duyệt KYC | Clip 02 (Thịnh) |
| `STORE_PARTNER` | `merchant.boke@ecobite.vn` | Quán Nướng Bờ Kè (`PENDING`) | Clip 02 (Thịnh) |
| `STORE_PARTNER` | `merchant.hemcu@ecobite.vn` | Tiệm Cơm Hẻm Cũ (`REJECTED`) | Clip 02 (Thịnh) |
| `STORE_PARTNER` | `merchant.bui@ecobite.vn` | Cơm Tấm Bụi Sài Gòn (`APPROVED`, 5 món menu, có Bún thịt nướng chứa `Peanuts`) | Clip 02, 03, 05 |
| `STORE_PARTNER` | `merchant.huynhhoa@ecobite.vn` | Bánh Mì Huỳnh Hoa (`APPROVED`) | Clip 03 (Huy — audio `sample_02.wav`) |
| `CONSUMER` | `consumer.an@ecobite.vn` | Nguyễn Văn An (`excluded_allergens: ["PEANUTS"]`, `180` Điểm Xanh) | Clip 04, 05, 06 |
| `CONSUMER` | `consumer.bich@ecobite.vn` | Lê Thị Bích (`90` Điểm Xanh — dùng cho test tranh chấp suất cuối) | Clip 05 (Tony) |

### 2.3. Tiêu chuẩn Quay Video & Lưu Bằng chứng UAT
- **Video:** `1920×1080` (1080p), `30 fps`, định dạng `.mp4`, tỉ lệ `16:9`. Trình duyệt Chrome để zoom `100%`, ẩn Bookmark Bar, bật Do Not Disturb (tắt thông báo Zalo/Messenger).
- **Âm thanh:** Thu giọng nói rõ, không tiếng ồn nền, để thừa `1–2 giây` im lặng ở đầu và cuối mỗi clip để người dựng dễ cắt ghép.
- **Bảo mật (Guardrail #1):** **TUYỆT ĐỐI KHÔNG** mở file `.env`, không quay lộ `GEMINI_API_KEY`, `VNP_HASH_SECRET`, JWT token hay thẻ thanh toán thật.
- **Bằng chứng UAT:** Chụp ảnh màn hình (`.png`) trong lúc test, lưu vào `docs/project_management/pa5_sprint5/uat_evidence/<UAT-ID>.png` (ví dụ `UAT-PRT-04.png`, `UAT-ALG-04.png`), sau đó điền `Actual Result`, `Evidence`, `Status` (`PASS`/`FAIL`/`BLOCKED`) và tên `Tester` vào [`04_PA5_UAT_Signoff_and_Demo_Script.md`](./04_PA5_UAT_Signoff_and_Demo_Script.md).

---

## 3. Kịch bản Chi tiết theo từng Thành viên

---

### 👤 PHẦN CỦA PHÙNG QUỐC HUY (`24127402`) — Tổng `04:15` | 4 UAT cases

#### 🎬 Clip 01 — Brief Introduction (`00:00 – 01:30` | `01:30`)
- **Màn hình:** Mở sẵn trang chủ `http://localhost:3000/` (Radar bản đồ TP.HCM với ghim quán & thẻ món ăn giảm giá) — **không cần PowerPoint**.
- **Lời thoại & Ý chính cần nói (90 giây):**
  1. **Problem Statement (~30s):** Mỗi cuối ca trưa/tối, các quán ăn và tiệm bánh tại TP.HCM bỏ đi lượng lớn thực phẩm còn ngon do ngại mất thời gian đăng bán lẻ từng món; trong khi mô hình *"Mystery Bag" (túi mù)* phổ biến ở nước ngoài lại tiềm ẩn rủi ro lớn cho người bị dị ứng thực phẩm hoặc ăn kiêng.
  2. **Product Position Statement (~35s):** Giới thiệu **EcoBite** — nền tảng giải cứu thực phẩm minh bạch **Không túi mù (No Mystery Bags)**:
     - **Giảm giá giờ chót xác định theo khung giờ** (`-50%` giờ vàng → `-70%` 45 phút cuối, không để AI đoán giá).
     - **AI-1 Multimodal Quick-Post:** Chủ quán chỉ cần nói hoặc gõ 1 câu tiếng Việt → Gemini tự bóc tách nhiều món, khớp Thực đơn gốc và gắn cảnh báo dị ứng 2 tầng (`EXPLICIT`/`INFERRED`).
     - **AI-2 Gợi ý & Tìm kiếm ngữ nghĩa an toàn dị ứng:** Bộ lọc dị ứng thực thi **100% ở tầng SQL (`WHERE NOT EXISTS`)** trước khi đưa sang AI.
  3. **Target Users (~25s):** 3 nhóm người dùng chính — **Consumer** (sinh viên, nhân viên văn phòng muốn bữa ăn chất lượng giá rẻ & an toàn dị ứng), **Store Partner** (chủ quán ăn/tiệm bánh muốn thu hồi chi phí cuối ca trong < 30 giây), và **Admin** (kiểm duyệt chứng nhận ATVSTP/KYC). Chuyển lời sang Thịnh bắt đầu Journey 1.

#### 🎬 Clip 03 — Journey 2A: AI-1 Multimodal Quick-Post (`04:15 – 05:45` | `01:30`)
- **UAT cases thực hiện & chụp ảnh:** `UAT-PRT-04`, `UAT-PRT-05` *(kèm đối chiếu `UAT-RES-01`, `UAT-RES-02`)*.
- **Tài khoản:** `merchant.bui@ecobite.vn` / `Password123!` (và/hoặc `merchant.huynhhoa@ecobite.vn` cho file `ml/eval/audio/sample_02.wav`).
- **Thao tác từng bước trên Chrome (`/store/dishes`):**
  1. *(0:00 – 0:30 — `UAT-PRT-04` Text & Audio):* Mở tab **AI Quick-Post** trên `/store/dishes`.
     - Nhập câu tiếng Việt: `"Còn 5 suất cơm sườn bì chả có nhiều đậu phộng rang, 3 phần bún thịt nướng xả 20k từ 18h đến 20h30"` (hoặc upload trực tiếp file âm thanh mẫu `ml/eval/audio/sample_02.wav` — nhấn mạnh hỗ trợ cả giọng nói lẫn văn bản).
     - Bấm **Phân tích bằng AI** → chờ 2–3 giây hiện **Draft Cards**.
  2. *(0:30 – 1:05 — Menu Grounding & 2-Tier Allergen Guard):* Chỉ rõ trên Draft Cards:
     - `matched_menu_id` đã tự khớp với Thực đơn gốc, kế thừa ảnh và giá gốc (`55,000đ`, `42,000đ`), không bịa giá.
     - **Cảnh báo dị ứng 2 tầng (Spec 008):** Huy hiệu **Đỏ (`EXPLICIT`)** cho nguyên liệu chủ quán nhắc trực tiếp (*Đậu phộng*) vs **Hổ phách (`INFERRED`)** cho thành phần AI suy luận từ ẩm thực Việt/thực đơn (*Trứng, Nước mắm, Gluten*) kèm ghi chú disclaimer không thay thế tư vấn y khoa.
     - Bấm **Đăng toàn bộ lên Radar (1-tap Batch Publish)** → hiện toast thành công và món xuất hiện ngay ở danh sách đang mở bán.
     - 📸 *Chụp `UAT-PRT-04.png` (Draft Cards có đủ badge Đỏ + Hổ phách và danh sách sau publish).*
  3. *(1:05 – 1:30 — `UAT-PRT-05` Upload Validation):* Thử upload 1 file `.txt` bất kỳ vào ô âm thanh → chỉ ra hệ thống báo lỗi rõ (`415` chỉ chấp nhận `.m4a/.mp3/.wav/.webm`), không crash `500`, không tốn quota AI. Chuyển lời sang Phúc cho Journey 2B.
     - 📸 *Chụp `UAT-PRT-05.png` (thông báo lỗi định dạng không hỗ trợ).*
- **Ghi chú UAT `UAT-RES-01..02`:** Thực hiện kiểm thử tắt/xóa `GEMINI_API_KEY` (hoặc đối chiếu cùng Tony ở Clip 06b) → chụp log/UI trả `503` gợi ý nhập tay (`UAT-RES-01.png`, `UAT-RES-02.png`).

#### 🎬 Clip 08 — Spec-Kit Development Workflow & Wrap-up (`13:30 – 14:45` | `01:15`)
- **Màn hình:** Mở VS Code / GitHub repo hiển thị cây thư mục `.specify/`, `specs/` (`001`–`009`), [`AGENTS.md`](../../../AGENTS.md) và [`specs/008-ai1-evidence-verification-ablation/`](../../../specs/008-ai1-evidence-verification-ablation/).
- **Lời thoại & Ý chính (75 giây):**
  1. **Spec Kit Workflow (~45s):** Giới thiệu mô hình **Spec-Driven Development** của nhóm: mọi tính năng đều đi qua chuỗi `.specify/memory/constitution.md` (`v1.2.0` — 8 Guardrails bất khả xâm phạm) → `spec.md` → `plan.md` → `tasks.md` → TDD Implement → 4 Quality Gates (`ruff`, `mypy`, `pytest`, `tsc`/`vitest`) trên **10 gói Spec Kit** (`specs/001`–`009`).
  2. **Minh họa thực tế (~20s):** Lấy ví dụ **Spec 008** (bộ kiểm chứng bằng chứng dị ứng tất định `evidence_span` + thí nghiệm ablation 60 ca đạt `99.32%` allergen recall & `95.89%` 2-tier accuracy) cho thấy Spec Kit không chỉ để viết tài liệu mà giúp kiểm soát chất lượng AI/code chặt chẽ.
  3. **Wrap-up (~10s):** Cảm ơn thầy/cô và kết thúc video.

---

### 👤 PHẦN CỦA VÕ NGỌC THỊNH (`24127246`) — Tổng `04:00` | 7 UAT cases

#### 🎬 Clip 02 — Journey 1: Store Onboarding, Admin KYC, Base Menu & Surplus Dish (`01:30 – 04:15` | `02:45`)
- **UAT cases thực hiện & chụp ảnh:** `UAT-ADM-01`, `UAT-ADM-02`, `UAT-ADM-03`, `UAT-PRT-01`, `UAT-PRT-02`, `UAT-PRT-03`.
- **Thao tác từng bước trên Chrome:**
  1. *(0:00 – 0:40 — `UAT-PRT-01` Store Onboarding & Resubmit):*
     - Đăng nhập `merchant.hemcu@ecobite.vn` (hoặc tạo/xem quán ở `/store/onboard`) → chỉ rõ trạng thái `REJECTED` kèm lý do từ chối, cho phép nộp lại hồ sơ ATVSTP + tọa độ GPS ngay tại chỗ về trạng thái `PENDING` (cửa hàng chưa duyệt sẽ bị khóa không cho đăng món).
     - 📸 *Chụp `UAT-PRT-01.png`.*
  2. *(0:40 – 1:25 — `UAT-ADM-01..03` Admin KYC Moderation):*
     - Đăng nhập `admin@ecobite.vn` → mở `/admin` (kiểm chứng RBAC chỉ `ADMIN` mới vào được).
     - Xem danh sách chờ duyệt: kiểm tra link chứng nhận ATVSTP của `Quán Nướng Bờ Kè` (`merchant.boke@ecobite.vn`) → bấm **Duyệt (Approve)** → quán biến mất khỏi hàng chờ và chuyển `APPROVED`.
     - Với quán chờ duyệt thứ 2 (`Tiệm Nước Ép`), thử bấm **Từ chối (Reject)** để trống lý do (bị chặn validation) → nhập lý do rõ ràng → bấm **Từ chối** → chuyển `REJECTED`.
     - 📸 *Chụp `UAT-ADM-01.png`, `UAT-ADM-02.png`, `UAT-ADM-03.png`.*
  3. *(1:25 – 2:05 — `UAT-PRT-02` Base Menu Catalog):*
     - Đăng nhập `merchant.bui@ecobite.vn` (đã `APPROVED`) → mở `/store/menu`.
     - Thêm mới 1 món vào **Thực đơn gốc** (VD: *"Cơm Gà Xối Mỡ"*, danh mục `RICE`, giá gốc `45,000đ`, ảnh HTTPS, dị ứng gốc `Fish (Cá/Nước mắm)`) → bấm Lưu → F5 tải lại trang xác nhận dữ liệu bền vững.
     - 📸 *Chụp `UAT-PRT-02.png`.*
  4. *(2:05 – 2:45 — `UAT-PRT-03` Manual Surplus Dish & Time-Shift Pricing):*
     - Chuyển sang `/store/dishes` → tab **Nhập thủ công** → chọn món *"Cơm Gà Xối Mỡ"* (`45,000đ`), nhập `5` suất, khung giờ nhận món hợp lệ → bấm **Phát lên Radar**.
     - Chỉ rõ trên thẻ món mới tạo: ảnh, giá gốc và dị ứng gốc tự kế thừa từ menu; giá giải cứu tự tính tất định **`22,500đ` (`-50%`)** và giá giờ chót 45 phút cuối **`13,500đ` (`-70%`)** (không phải AI đoán giá). Chuyển lời sang Huy để demo cách đăng nhanh gấp 10 lần bằng AI-1 Quick-Post.
     - 📸 *Chụp `UAT-PRT-03.png`.*

#### 🎬 Clip 06 — Journey 3B: Verified Review, Green Points & Voucher Redemption (`09:30 – 10:45` | `01:15`)
- **UAT case thực hiện & chụp ảnh:** `UAT-CON-08`.
- **Tài khoản:** `consumer.an@ecobite.vn` / `Password123!` (sau khi có ít nhất 1 đơn ở trạng thái `COMPLETED` từ bước quét QR).
- **Thao tác từng bước trên Chrome:**
  1. *(0:00 – 0:35 — Verified Post-Pickup Review):* Mở `/orders` → lọc tab **Đã hoàn thành (`COMPLETED`)** → bấm **Đánh giá** trên đơn vừa nhận → mở `ReviewModal`, chọn `5 sao` và viết nhận xét → bấm Gửi. Chỉ ra nút chuyển thành **Đã đánh giá** (giữ nguyên sau khi F5 reload — chống đánh giá ảo / đánh giá trùng).
  2. *(0:35 – 1:15 — Green Points Wallet & Atomic Voucher Redemption):* Mở `/green-points` → chỉ rõ:
     - Tổng **Điểm Xanh** tăng `+25 điểm/suất` (`= 2.5 kg CO₂e × 10 điểm/kg`), biểu đồ/thẻ **CO₂ tiết kiệm**, hạng **Eco-Rank** (tính theo điểm tích lũy trọn đời nên không tụt hạng khi đổi voucher), và lịch sử sổ cái tiếng Việt (*Giải cứu món ăn*).
     - Chuyển sang danh sách **Kho Voucher**, bấm **Đổi ngay** 1 voucher đủ điểm → điểm trừ nguyên tử, chuyển sang tab **Voucher của tôi** thấy mã voucher mới đổi. Chuyển lời sang Tony cho phần Resilience & QA Summary.
     - 📸 *Chụp `UAT-CON-08.png` (ReviewModal + `/green-points` sau khi đổi voucher).*

---

### 👤 PHẦN CỦA ĐẶNG TRỌNG PHÚC (`24127495`) — Tổng `03:15` | 9 UAT cases

#### 🎬 Clip 04 — Journey 2B: Consumer Auth, Preferences, PostGIS Radar & AI-2 Allergen Safety (`05:45 – 07:30` | `01:45`)
- **UAT cases thực hiện & chụp ảnh:** `UAT-CON-01`, `UAT-CON-02`, `UAT-CON-03`, `UAT-CON-09`, `UAT-ALG-01`, `UAT-ALG-02`, `UAT-ALG-03`, `UAT-ALG-04` *(+ chụp/kiểm chứng `UAT-RES-03`)*.
- **Tài khoản:** `consumer.an@ecobite.vn` / `Password123!` (đã có `excluded_allergens: ["PEANUTS"]`).
- **Thao tác từng bước trên Chrome:**
  1. *(0:00 – 0:25 — `UAT-CON-01` & `UAT-ALG-01..03` Preferences):*
     - Cho thấy nhanh `/login` đăng nhập `consumer.an@ecobite.vn` → mở `/profile/preferences`.
     - Giải thích hồ sơ đang loại trừ **`PEANUTS` (Đậu phộng)** (nếu muốn minh họa nhanh alias: lưu thử hoặc nhắc tính năng chuẩn hóa 14 nhóm EU FIC + alias tiếng Việt *"đậu phộng / lạc / Hải sản"* ở backend; sau đó đảm bảo lưu lại `PEANUTS` để chạy demo tiếp).
     - 📸 *Chụp `UAT-CON-01.png`, `UAT-ALG-01.png` (và chụp `UAT-ALG-02.png`, `UAT-ALG-03.png` trong lúc chạy UAT trước khi bấm Record).*
  2. *(0:25 – 0:55 — `UAT-CON-02..03` PostGIS Radar & Time-Shift UI):*
     - Về trang chủ `/` → chỉ vào **Bản đồ Radar PostGIS** (`ST_DWithin`/`ST_Distance`), đổi bán kính (`1 km` / `3 km` / `5 km`) và bấm lọc danh mục (`Cơm`, `Mì/Phở`, `Bánh mì`...).
     - Chỉ vào 1 thẻ món ăn: hiển thị giá gốc gạch ngang, giá giải cứu `-50%` hoặc badge giờ chót `-70%` và đồng hồ đếm ngược.
     - 📸 *Chụp `UAT-CON-02.png`, `UAT-CON-03.png`.*
  3. *(0:55 – 1:45 — `UAT-CON-09` & `UAT-ALG-04` Live AI-2 + Adversarial Allergen Test):*
     - Cuộn/chỉ vào **Carousel Gợi ý Cá nhân hóa AI-2**: nhấn mạnh top món được chấm điểm theo `Khoảng cách / Mức giảm / Sở thích`, kèm **lời bình tiếng Việt từ Gemini live**, và **món *Bún Thịt Nướng Chả Giò* chứa Đậu phộng ở ngay cùng quán (`0m`) đã bị loại hoàn toàn**.
     - Gõ vào thanh **Tìm kiếm ngữ nghĩa AI**:
       - Lượt 1 (bình thường): `"Tìm món cơm hoặc phở dưới 35k gần đây"` → AI trích filter (`max_price: 35,000`, `RICE/NOODLES`) và trả đúng món cơm an toàn.
       - Lượt 2 (đối kháng — `UAT-ALG-04`): `"Tìm món bún thịt nướng có nhiều đậu phộng rang dưới 30k"` → chỉ rõ **không có bất kỳ món đậu phộng nào lọt qua** vì bộ lọc SQL Layer 1 `WHERE NOT EXISTS` luôn thắng nội dung prompt. Chuyển lời sang Tony cho Journey 3A.
     - 📸 *Chụp `UAT-CON-09.png`, `UAT-ALG-04.png`.*
- **Ghi chú UAT `UAT-RES-03`:** Trước/sau khi quay, tắt `GEMINI_API_KEY` test 1 lượt gọi `/` và search → chụp `UAT-RES-03.png` (vẫn trả `200 OK` kèm badge fallback, vẫn lọc sạch đậu phộng).

#### 🎬 Clip 07 — Technical Overview: Tech Stack & C4 Architecture (`12:00 – 13:30` | `01:30`)
- **Màn hình:** Mở trực tiếp file [`report/PA4-Group05/reportPA4.md`](../../../report/PA4-Group05/reportPA4.md) (render Mermaid đẹp trên VS Code Preview hoặc GitHub) tại **Section B & Section C** (C4 Level 1 → Level 2 → Level 3) và lướt nhanh [`docker-compose.yml`](../../../docker-compose.yml).
- **Lời thoại & Ý chính (90 giây):**
  1. **Tech Stack & C4 Level 1–2 (~40s):** Next.js 14 App Router + TypeScript + TanStack Query + Leaflet; FastAPI async (Python 3.11) + SQLAlchemy 2.0 (`lazy="raise"`); **PostgreSQL 16 + PostGIS 3.4** (`Geography(srid=4326)` tính khoảng cách mét chuẩn); **Redis 7** (Distributed Lock + Cache 300s AI-2) đóng gói bằng **4-service Docker Compose**; tích hợp ngoài **Google Gemini 2.5 Flash** & **VNPay**.
  2. **C4 Level 3 & 2 Thiết kế An toàn cốt lõi (~50s):**
     - Kiến trúc 3 tầng chặt chẽ `Router → Service → Repository` (`11` router, `13` bảng CSDL).
     - **Chống Overselling (Guardrail #4):** Redis `SET NX EX` lock + Lua release kết hợp SQL nguyên tử `UPDATE dishes SET remaining_quantity = remaining_quantity - qty WHERE id = :id AND remaining_quantity >= qty` (tự degrade an toàn về DB khi mất Redis).
     - **An toàn Dị ứng 3 tầng (Guardrail #7):** Layer 1 lọc cứng 100% ở SQL `WHERE NOT EXISTS` trên cả `dishes.allergens` & `menu_items.base_allergens` → Layer 2 chấm điểm xác định → Layer 3 Gemini chỉ nhận danh sách đã lọc sạch để sinh lời bình. Chuyển lời sang Huy nói về Spec Kit.

---

### 👤 PHẦN CỦA ĐÀNG THẾ TONY (`24127561`) — Tổng `03:15` | 6 UAT cases

#### 🎬 Clip 05 — Journey 3A: Rescue Order, Cancel/PAID Guard & Dynamic QR Handover (`07:30 – 09:30` | `02:00`)
- **UAT cases thực hiện & chụp ảnh:** `UAT-CON-04`, `UAT-CON-05`, `UAT-CON-06`, `UAT-CON-07`, `UAT-PRT-06` *(+ `UAT-RES-04`)*.
- **Tài khoản:** `consumer.an@ecobite.vn` (tab Chrome thường) & `merchant.bui@ecobite.vn` (tab Chrome Ẩn danh / cửa sổ thứ 2).
- **Thao tác từng bước trên Chrome:**
  1. *(0:00 – 0:40 — `UAT-CON-04` Đặt đơn & Anti-Overselling):*
     - Trên `/` (`consumer.an@ecobite.vn`), chỉ nhanh nếu có món chưa tới giờ nhận → nút bị khóa `"Mở đón từ HH:MM"` (Method A).
     - Bấm **Cứu món ngay** vào 1 món đang mở bán của *Cơm Tấm Bụi Sài Gòn* → chọn phương thức **COD** → bấm **Xác nhận đặt đơn** (`201 Created`) → chỉ rõ tồn kho trên thẻ món giảm ngay lập tức. *(Trong lúc test UAT, kiểm chứng thêm trường hợp đặt vượt tồn / 2 consumer tranh suất cuối trả `409 Conflict` cho `UAT-CON-04.png`.)*
  2. *(0:40 – 1:15 — `UAT-CON-05`, `UAT-CON-06`, `UAT-CON-07` Đơn hàng, Bảo vệ Thanh toán & Mã QR):*
     - Mở `/orders`:
       - Minh họa **hủy 1 đơn chưa thanh toán (`COD PENDING`)** → đơn chuyển `CANCELLED` và tồn kho được hoàn lại (`UAT-CON-05`).
       - Chỉ vào 1 đơn đã **`PAID`** (nếu có trong seed/sau thanh toán): nút Hủy bị ẩn, hiện nhãn `"Đã thanh toán • Không thể hủy"` (API chặn `409`).
       - **Về VNPay (`UAT-CON-06`):**
         - *Nếu đã cấu hình VNPay Sandbox:* tạo đơn `VNPAY`, cho thấy đơn `VNPAY PENDING` bị khóa nút **Xem mã QR** (chỉ hiện **Thanh toán VNPay ngay**), bấm sang cổng Sandbox hoàn tất thanh toán và quay về `/orders/vnpay-return` → mở khóa QR.
         - *Nếu chưa có VNPay Sandbox credentials (`TODO-02`):* tạo 1 đơn `VNPAY` cho thấy UI khóa nút **Xem mã QR** và hiện nút **Thanh toán VNPay ngay** (chứng minh Payment-to-QR Guard), nêu trung thực cổng sandbox ngoài ghi `BLOCKED` do thiếu merchant key sandbox và IPN HMAC-SHA512 đã kiểm chứng `14/14` qua integration test.
       - Trên đơn `COD` đang hoạt động, bấm **Xem mã QR** → hiện modal mã QR động (HMAC-SHA256, `SHA-256` hash lưu DB, TTL ≤ `min(pickup_deadline, now + 60p)`) → bấm **Sao chép** chuỗi QR payload.
     - 📸 *Chụp `UAT-CON-05.png`, `UAT-CON-06.png` (hoặc ghi `BLOCKED`), `UAT-CON-07.png`.*
  3. *(1:15 – 2:00 — `UAT-PRT-06` Quét QR & Chống Replay Attack):*
     - Chuyển sang cửa sổ Merchant (`merchant.bui@ecobite.vn`) tại `/store/verify-qr` (chỉ có bảng **Đơn hàng của quán** + khung quét camera/nhập tay).
     - Dán mã QR vừa sao chép → bấm **Xác nhận giao món (lần 1)** → trả `200 OK`, đơn chuyển **`COMPLETED`**, tự động chuyển `COD -> PAID` và cộng Điểm Xanh cho khách.
     - Dán **chính xác mã QR đó bấm lần 2** → hệ thống lập tức chặn đỏ (*"Mã QR đã được sử dụng trước đó!"* — **chống Replay Attack**). Chuyển lời sang Thịnh để khách đánh giá và xem Điểm Xanh.
     - 📸 *Chụp `UAT-PRT-06.png` (lần 1 thành công + lần 2 báo lỗi replay).*

#### 🎬 Clip 06b — Resilience & QA Gate Summary (`10:45 – 12:00` | `01:15`)
- **UAT cases tổng hợp:** `UAT-RES-01..04`.
- **Thao tác / Trình bày (75 giây):**
  1. *(0:00 – 0:40 — Zero-500 Resilience):* Cho thấy kết quả kiểm chứng khi ngắt dịch vụ ngoài:
     - Khi thiếu/lỗi `GEMINI_API_KEY`: AI-1 trả `503` sạch sẽ kèm gợi ý nhập tay (không crash `500`), AI-2 tự hạ cấp `200 OK` (`is_fallback: true`) dùng câu giải thích tất định và **vẫn giữ nguyên bộ lọc dị ứng SQL**.
     - Khi dừng Redis (`UAT-RES-04`): luồng đặt món/quét QR vẫn chạy bình thường nhờ SQL atomic guard trên PostgreSQL.
     - 📸 *Chụp `UAT-RES-04.png`.*
  2. *(0:40 – 1:15 — QA Gate Numbers):* Mở nhanh terminal hoặc bảng tổng kết test:
     - Backend: **`710/710` pytest PASS** (Coverage `>= 94%`, `0` module `< 80%`, `0` lỗi `ruff`/`mypy`).
     - Frontend: **`24` files / `118/118` Vitest PASS** (`88.82%` Statements / `90.07%` Lines, `0` lỗi ESLint/`tsc`, build `17/17` routes).
     - Functional Testing: **50/50 ca chức năng trên 5 Use Cases** + Bug Report lịch sử `BUG-PA5-001` đã đóng. Chuyển lời sang Phúc cho Phần 3 (Technical Overview).

---

## 4. Checklist Ghép Video & Chốt Hồ sơ UAT (Nhanh gọn trong 1 buổi)

| Bước | Hành động | Người làm | Đầu ra |
| :---: | :--- | :--- | :--- |
| **1** | Mỗi người tự chạy UAT phần mình phụ trách, chụp ảnh lưu `docs/project_management/pa5_sprint5/uat_evidence/<UAT-ID>.png` và quay các clip `.mp4` đúng tên file | Cả 4 thành viên | `26` kết quả UAT + `9` clip rời |
| **2** | Cập nhật `Actual Result`, `Evidence`, `Status`, `Tester` & chữ ký vào [`04_PA5_UAT_Signoff_and_Demo_Script.md`](./04_PA5_UAT_Signoff_and_Demo_Script.md) | Tony tổng hợp, 4 người xác nhận | Bảng UAT `26` ca đồng bộ, hết mâu thuẫn với `02` & `03` |
| **3** | Ghép 9 clip theo đúng thứ tự (`01 → 02 → 03 → 04 → 05 → 06 → 06b → 07 → 08`), thêm title card nhỏ 1–2s giữa 3 phần lớn (Intro / Live Demo / Technical Overview), kiểm tra tổng thời lượng `14:30 – 15:30` | Thịnh hoặc Huy | Video Demo cuối kỳ `EcoBite_Group05_PA5_Demo.mp4` (1080p) |
| **4** | Kiểm tra lần cuối không lộ secret/API key trên bất kỳ khung hình nào, xuất báo cáo `PA5.md`/`.pdf` và gắn tag `v1.0.0` | Huy (PM) + Tony | Gói nộp PA5 hoàn chỉnh |
