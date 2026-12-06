# ✅ Biên bản Nghiệm thu Người dùng Thực tế (UAT) & Kịch bản Demo Release `1.0` (PA5)

> **Dự án**: EcoBite Platform — Release `v1.0.0` (Group 05 — HCMUS)
> **Spec-Kit**: [`specs/009-week8-golive-uat-coverage-release/`](../../../specs/009-week8-golive-uat-coverage-release/spec.md)
> **Môi trường kiểm thử**: Live 4-Service Docker Compose (`postgres` PostGIS 16 + `redis` 7 + `backend` FastAPI + `frontend` Next.js 14) + Live Gemini API + VNPay Sandbox *(**KHÔNG dùng mock**)*
> **Ngày thực hiện dự kiến**: Thứ Tư `09/12/2026` · **Chủ trì QA**: Đàng Thế Tony

---

## 1. Chuẩn bị Môi trường & Tài khoản Demo Thật (`backend/app/db/seed.py`)

```bash
# Khởi động sạch 4 service từ gốc dự án
docker compose up -d --build
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.db.seed
```

| Vai trò | Email | Mật khẩu | Trạng thái / Mục đích |
| :--- | :--- | :---: | :--- |
| **`ADMIN`** | `admin@ecobite.vn` | `Password123!` | Duyệt hồ sơ KYC quán ăn tại `/admin` |
| **`STORE_PARTNER` (Approved)** | `merchant.bui@ecobite.vn` | `Password123!` | Quản lý Base Menu, AI-1 Voice Quick-Post, quét QR |
| **`STORE_PARTNER` (Pending)** | `merchant.boke@ecobite.vn` | `Password123!` | Quán chờ Admin duyệt KYC |
| **`CONSUMER`** | `consumer.an@ecobite.vn` | `Password123!` | Dị ứng 14 EU FIC, AI-2, Radar, Đặt đơn, QR, Review, Điểm Xanh |

*Khuyến nghị*: Mở song song **1 cửa sổ Chrome thường** (`CONSUMER`) và **1 cửa sổ Incognito** (`ADMIN` / `STORE_PARTNER`), mở sẵn **DevTools (`F12`) → Console & Network** để bắt mọi lỗi JS hoặc HTTP `500`.

---

## 2. Checklist Kiểm thử Như Người Dùng Thật (Real-User UAT)

### 2.1 Hành trình 1 — Admin & Chủ quán (`F1`, `F2`, `F3`, **`AI-1`**)

| Mã UAT | Kịch bản thao tác trên trình duyệt thật | Kết quả kỳ vọng (Pass Criteria) | Người test | Kết quả | Ghi chú |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **`UAT-A01`** | Đăng nhập `admin@ecobite.vn` → mở `/admin` → xem giấy phép ATVSTP và bấm **Duyệt (`APPROVED`)** cho quán `merchant.boke@ecobite.vn` | Trạng thái quán đổi sang `APPROVED`, không lỗi console/network | Huy / Tony | `[ ] PASS` | |
| **`UAT-S01`** | Đăng nhập `merchant.bui@ecobite.vn` → mở `/store/menu` → tạo 1 món gốc mới có giá gốc & `base_allergens` | Món mới lưu thành công, hiển thị ngay trong bảng thực đơn gốc | Thịnh | `[ ] PASS` | |
| **`UAT-S02`** | Mở `/store/dishes` → bấm **Ghi âm (Micro)** nói câu tiếng Việt: *"Còn 4 cơm sườn bì chả, 2 bún thịt nướng có đậu phộng rang, bún bán 20 cành tới 10 giờ tối"* | Draft Cards hiện ra `< 5s` (mục tiêu `< 3s`), quy đổi `20 cành` → `20,000đ`, giờ khớp server time `Asia/Ho_Chi_Minh`, badge đỏ **`EXPLICIT`** (*đậu phộng*) & badge vàng **`INFERRED`** (*nước mắm/trứng*) | Huy | `[ ] PASS` | |
| **`UAT-S03`** | Chỉnh sửa nhanh số lượng trên 1 Draft Card → bấm **Đăng hàng loạt (Batch Publish)** | Cả 2 món lập tức xuất hiện trong danh sách đang mở bán kèm giá giảm theo khung giờ (`-50%`/`-70%`) | Huy / Thịnh | `[ ] PASS` | |

### 2.2 Hành trình 2 — Khách hàng (`F4`–`F8`, **`AI-2`**)

| Mã UAT | Kịch bản thao tác trên trình duyệt thật | Kết quả kỳ vọng (Pass Criteria) | Người test | Kết quả | Ghi chú |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **`UAT-C01`** | Đăng nhập `consumer.an@ecobite.vn` → mở `/profile/preferences` → tích chọn **`Peanuts (Đậu phộng)`** + ngân sách tối đa → bấm **Lưu** | Lưu thành công (`200 OK`), reload trang vẫn giữ nguyên lựa chọn | Thịnh | `[ ] PASS` | |
| **`UAT-C02`** | Quay về trang chủ `/` → kiểm tra **Top 3 Gợi ý AI** & nhập **Tìm kiếm ngữ nghĩa**: *"món gì nóng dưới 30k gần đây"* | **Guardrail #7**: Tuyệt đối **`0` món có đậu phộng** (kể cả *Bún thịt nướng* vừa đăng ở `UAT-S03`) xuất hiện; lời giải thích AI tiếng Việt khớp giá/khoảng cách thật | Phúc / Tony | `[ ] PASS` | |
| **`UAT-C03`** | Kéo bán kính Radar Leaflet (`1–10 km`) + chọn lọc danh mục → bấm 1 món → đặt đơn **COD** | Bản đồ & danh sách cập nhật mượt; tạo đơn thành công (`201`), tồn kho món trừ ngay lập tức | Thịnh | `[ ] PASS` | |
| **`UAT-C04`** | Vào `/orders` → bấm **Xem mã QR** trên đơn COD vừa đặt → chuyển sang tab chủ quán `/store/verify-qr` quét/dán mã QR → sau đó **thử quét lại mã QR đó lần 2** | Lần 1: `200 OK`, đơn chuyển `COMPLETED`. Lần 2: **bị từ chối (`400`)** chống Replay Attack | Tony | `[ ] PASS` | |
| **`UAT-C05`** | Đặt 1 đơn mới chọn **VNPAY** → kiểm tra redirect VNPay Sandbox; thử quay lại `/orders` lúc đơn `PENDING` và thử 1 đơn bấm Hủy/Fail | Nút **Xem mã QR bị khóa** khi `VNPAY` chưa `PAID` (`409` Guard); khi Hủy/Fail tồn kho món tự hoàn lại đúng số lượng | Phúc | `[ ] PASS` | |
| **`UAT-C06`** | Tại `/orders`, bấm **Đánh giá** (chọn 5 sao + nhận xét) trên đơn `COMPLETED` → thử gửi đánh giá lần 2 | Lần 1 thành công (`201`), cập nhật điểm quán; lần 2 bị chặn (`409`) | Tony | `[ ] PASS` | |
| **`UAT-C07`** | Mở `/green-points` → kiểm tra Điểm Xanh & kg `CO₂e` đã tăng → bấm **Đổi 1 Voucher** | Điểm Xanh trừ chính xác nguyên tử; Voucher mới xuất hiện ở tab *"Voucher của tôi"* | Huy / Thịnh | `[ ] PASS` | |

### 2.3 Hành trình 3 — Tình huống Biên, Sự cố & Mobile Responsive (Chaos / Edge Cases)

| Mã UAT | Kịch bản kiểm thử phá hoại / biên | Kết quả kỳ vọng (Pass Criteria) | Người test | Kết quả | Ghi chú |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **`UAT-E01`** | Đặt số lượng `> remaining_quantity` trong `OrderModal` | Hiện toast báo hết/không đủ suất (`409 Conflict`), tồn kho không âm, không crash UI | Tony | `[ ] PASS` | |
| **`UAT-E02`** | Chặn quyền Microphone trên Chrome ở `/store/dishes` và bấm nút Ghi âm | Hiển thị thông báo thân thiện và cho phép chuyển mượt sang nhập văn bản tay | Thịnh | `[ ] PASS` | |
| **`UAT-E03`** | Tạm bỏ trống `GEMINI_TEST_API` → restart `backend` → tải lại `/` và thử Quick-Post ở `/store/dishes` | **`0` lỗi `500` trắng trang**: AI-2 trả `200 OK` bằng lời giải thích fallback tiếng Việt; AI-1 báo tạm gián đoạn (`503`) và chuyển sang form nhập tay giữ nguyên text | Phúc / Huy | `[ ] PASS` | |
| **`UAT-E04`** | Mở Chrome DevTools chế độ Mobile (**390×844**) duyệt qua `/`, `/orders`, `/green-points`, `/profile/preferences`, `/store/dishes` | Không tràn ngang (horizontal overflow), BottomNavigation rõ ràng, **0 lỗi đỏ JS Console** và **0 HTTP 500** trong tab Network | Thịnh | `[ ] PASS` | |

---

## 3. Kịch bản Quay Video Demo Release `1.0` (5–8 phút, 1080p)

| Phân đoạn | Thời lượng | Nội dung trình diễn trên màn hình | Người phụ trách quay / thuyết minh |
| :--- | :---: | :--- | :--- |
| **1. Giới thiệu & Khởi chạy Docker** | `0:00 – 0:45` | Giới thiệu EcoBite & 1 lệnh `docker compose up -d` (4/4 container `healthy`) | Huy + Phúc |
| **2. Admin KYC & AI-1 Voice Quick-Post** | `0:45 – 2:30` | Duyệt quán `/admin` → chủ quán nói tiếng Việt trên `/store/dishes` → Draft Cards 2 tầng dị ứng (`EXPLICIT` đỏ / `INFERRED` vàng) → đăng hàng loạt 1 chạm | Huy + Thịnh |
| **3. AI-2 An toàn Dị ứng & Semantic Search** | `2:30 – 4:15` | Consumer chọn dị ứng Đậu phộng ở `/profile/preferences` → về `/` chứng minh `0%` món đậu phộng lọt vào Top 3 AI & Semantic Search + Radar Leaflet | Phúc + Thịnh |
| **4. Thanh toán, QR Anti-Replay & Điểm Xanh** | `4:15 – 6:15` | Đặt đơn VNPay Sandbox / COD → Mở QR động HMAC-SHA256 → Chủ quán quét hoàn tất & thử quét lần 2 bị chặn → Đánh giá 5 sao → Ví Điểm Xanh & Đổi Voucher | Thịnh + Tony |
| **5. QA Gates & Kết quả Nghiên cứu AI** | `6:15 – 7:15` | Show nhanh kết quả `pytest --cov` (`>= 90%`), `vitest`, bảng 60-case Ablation AI-1 (`100%` schema, `99.32%` recall, `95.89%` 2-tier) & AI-2 (`0.0%` leakage) → Kết | Tony + Huy |

---

## 4. Xác nhận Ký duyệt Nghiệm thu (UAT Sign-Off)

| Thành viên | Vai trò | Ngày xác nhận | Trạng thái | Ghi chú |
| :--- | :--- | :---: | :---: | :--- |
| **Phùng Quốc Huy** (`24127402`) | PM & AI Lead | `__/12/2026` | `[ ] APPROVED` | |
| **Đặng Trọng Phúc** (`24127495`) | Backend & Architecture Lead | `__/12/2026` | `[ ] APPROVED` | |
| **Võ Ngọc Thịnh** (`24127246`) | Frontend & UI/UX Lead | `__/12/2026` | `[ ] APPROVED` | |
| **Đàng Thế Tony** (`24127561`) | QA / Testing Lead | `__/12/2026` | `[ ] APPROVED` | |
