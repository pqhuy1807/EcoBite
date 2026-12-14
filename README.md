# 🌱 EcoBite Platform — Nền tảng Giải cứu Thực phẩm & Không Phế liệu (Food Rescue & Zero-Waste Platform)

[![Architecture: Decoupled Three-Tier](https://img.shields.io/badge/Architecture-Decoupled_Three--Tier-00C781.svg)]()
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI_0.111-009688.svg?logo=fastapi)]()
[![Frontend: Next.js 14.2.35](https://img.shields.io/badge/Frontend-Next.js_14.2.35-black.svg?logo=next.js)]()
[![Database: PostGIS 16](https://img.shields.io/badge/Database-PostgreSQL_16_+_PostGIS_3.4-336791.svg?logo=postgresql)]()
[![Cache: Redis 7](https://img.shields.io/badge/Cache-Redis_7-DC382D.svg?logo=redis)]()
[![Payments: VNPay](https://img.shields.io/badge/Payment-VNPay_HMAC--SHA512-005BAA.svg)]()
[![AI: Google Gemini 2.5 Flash](https://img.shields.io/badge/AI%2FNLP-Gemini_2.5_Flash-4285F4.svg?logo=google)]()

**EcoBite** là nền tảng giải cứu thực phẩm thông minh theo mô hình **Online-to-Offline (O2O)**, được thiết kế nhằm kết nối các cơ sở kinh doanh thực phẩm thương mại (nhà hàng, tiệm bánh, quán cà phê và siêu thị) với người tiêu dùng địa phương có nhu cầu mua **các món ăn dư thừa trong ngày (Surplus Food Dishes)** với mức giá ưu đãi sâu từ **40% đến 70%**. Dự án hướng tới sứ mệnh giảm lãng phí thực phẩm, cắt giảm phát thải khí nhà kính ($\text{CH}_4$ và $\text{CO}_2$) và lan toả phong cách sống xanh bền vững.

---

## Thành viên Thực hiện (Team Members)

📌 **Group 05 — FIT HCMUS** *(Trường Đại học Khoa học Tự nhiên, ĐHQG TP.HCM)*

| MSSV | Họ và tên | Vai trò chính trong dự án (Role) | Email FIT |
| :--- | :--- | :--- | :--- |
| **24127402** | **Phùng Quốc Huy** | **AI & Data Lead / Full-Stack Engineer** | `pqhuy2425@clc.fitus.edu.vn` |
| 24127495 | Đặng Trọng Phúc | Backend Lead & AI Engineer / Full-Stack Engineer | `dtphuc2418@clc.fitus.edu.vn` |
| 24127561 | Đàng Thế Tony | QA/Tester Lead & Backend Engineer / Full-Stack Engineer | `dttony2424@clc.fitus.edu.vn` |
| 24127246 | Võ Ngọc Thịnh | Frontend Lead / Full-Stack Engineer | `vnthinh2418@clc.fitus.edu.vn` |

---

## Mục lục (Table of Contents)

1. [Thành viên Thực hiện (Team Members)](#thành-viên-thực-hiện-team-members)
2. [Mục lục (Table of Contents)](#mục-lục-table-of-contents)
3. [Tổng quan Dự án & Điểm Khác biệt Cốt lõi (Project Overview & Core Differentiators)](#tổng-quan-dự-án--điểm-khác-biệt-cốt-lõi-project-overview--core-differentiators)
4. [Đối tượng Sử dụng & Môi trường Vận hành (Target Users & Target Environments)](#đối-tượng-sử-dụng--môi-trường-vận-hành-target-users--target-environments)
5. [Tính năng Cốt lõi (Key Features)](#tính-năng-cốt-lõi-key-features)
6. [Phân hệ Trí tuệ Nhân tạo (AI Intelligence Suite)](#phân-hệ-trí-tuệ-nhân-tạo-ai-intelligence-suite---powered-by-google-gemini-25-flash)
7. [Kiến trúc Hệ thống & Sơ đồ (System Architecture & Diagrams)](#kiến-trúc-hệ-thống--sơ-đồ-system-architecture--diagrams)
8. [Cấu trúc Dự án (Project Directory Structure)](#cấu-trúc-dự-án-project-directory-structure)
9. [Hướng dẫn Khởi động Nhanh (Quick Start Guide)](#hướng-dẫn-khởi-động-nhanh-quick-start-guide)
10. [Biến Môi trường (Environment Variables)](#biến-môi-trường-environment-variables)
11. [Bộ Tài liệu Kỹ thuật (Documentation Index)](#bộ-tài-liệu-kỹ-thuật-documentation-index)
12. [Quy định Commit & Đóng góp (Commit & Contribution Conventions)](#quy-định-commit--đóng-góp-commit--contribution-conventions)
13. [Tuyên bố Miễn trừ Trách nhiệm & Giấy phép (Disclaimer & License)](#tuyên-bố-miễn-trừ-trách-nhiệm--giấy-phép-disclaimer--license)

---

## Tổng quan Dự án & Điểm Khác biệt Cốt lõi (Project Overview & Core Differentiators)

EcoBite vận hành trên nền tảng web **Progressive Web App (PWA)** với kiến trúc ba tầng tách rời (Decoupled Three-Tier): ứng dụng người dùng **Next.js 14.2.35**, máy chủ **FastAPI (Python 3.11)** và hạ tầng dữ liệu **PostgreSQL 16 + PostGIS 3.4** kết hợp **Redis 7**, tích hợp trực tiếp trí tuệ nhân tạo **Google Gemini 2.5 Flash** cho hai phân hệ AI thông minh.

Khác với các nền tảng phương Tây như *Too Good To Go* hay *Yindii* (sử dụng "Túi mù" / **Mystery Bags**), EcoBite định vị khác biệt qua **3 trụ cột (Three Core Differentiators)**:

1. **Minh bạch 100% từng món ăn (No Mystery Bags)**: Hiển thị rõ tên món, hình ảnh chân thực kế thừa từ thực đơn gốc, thành phần và cảnh báo dị ứng 2 tầng (`EXPLICIT` vs. `INFERRED`) theo chuẩn 14 nhóm dị ứng EU FIC.
2. **Giảm giá theo khung giờ tất định (Rule-Based Time-Shift Discounting)**: Tự động hạ giá minh bạch theo giờ Việt Nam (`Asia/Ho_Chi_Minh`): giảm 50% giờ giải cứu tiêu chuẩn, tự động giảm sâu **70% trong 45 phút cuối** mặc định trước giờ đóng cửa (có thể tùy chỉnh `rule_discount_start_time`), kèm khóa khung giờ nhận món trên UI (*"Mở đón từ HH:MM"*).
3. **Đăng món siêu tốc bằng AI giọng nói (AI Voice Quick-Post)**: Tận dụng Google Gemini 2.5 Flash nhận diện tiếng lóng ẩm thực Việt Nam (*"bốn lăm cành"*, *"bì chả"*), bóc tách danh mục món, rà soát dị ứng 2 tầng kèm kiểm chứng bằng chứng Spec 008 (`evidence_span`, `verification_status`) chỉ trong vài giây.

---

## Đối tượng Sử dụng & Môi trường Vận hành (Target Users & Target Environments)

### Đối tượng Người dùng (Target Users)

- **Consumers (Người giải cứu thực phẩm)**: Sinh viên, nhân viên văn phòng tìm kiếm các bữa ăn chất lượng hợp vệ sinh với giá ưu đãi (giảm 40% – 70%) và có ý thức giảm thiểu lãng phí thực phẩm đô thị.
- **Store Partners (Đối tác Cửa hàng)**: Tiệm bánh, nhà hàng, quán cà phê, siêu thị muốn tối ưu hoá chi phí nguyên liệu và thu hồi doanh thu từ món ăn dư thừa cuối ca.
- **System Administrators (Quản trị viên)**: Đội ngũ vận hành chịu trách nhiệm xác minh chứng nhận An toàn Vệ sinh Thực phẩm (ATVSTP), duyệt/từ chối hồ sơ cửa hàng và giám sát nền tảng.

### Môi trường Vận hành (Target Environments)

- **Client Application (Ứng dụng Khách)**: Progressive Web App (PWA) đa nền tảng xây dựng bằng Next.js `14.2.35` App Router, TypeScript (`strict: true`), Tailwind CSS, tương thích di động và máy tính.
- **Backend Infrastructure (Hạ tầng Hậu kỳ)**: FastAPI (Python 3.11), PostgreSQL 16 + PostGIS 3.4 (truy vấn không gian `Geography(srid=4326)`), Redis 7 (khóa phân tán chống bán vượt / IPN idempotent & cache 300s lời bình AI-2) và Google GenAI SDK (`gemini-2.5-flash`).

---

## Tính năng Cốt lõi (Key Features)

1. **Xác thực & Đăng ký cửa hàng — KYC & Kiểm tra ATVSTP (Authentication & Merchant Onboarding)**:
   - Đăng ký công khai dành riêng cho Người tiêu dùng (`POST /api/v1/auth/register`, `extra="forbid"`), đăng nhập Email/Password (hỗ trợ cả JSON và OAuth2 Form), phân quyền RBAC (`CONSUMER`, `STORE_PARTNER`, `ADMIN`) với JWT dual-tokens (`access_token` mặc định 60 phút, `refresh_token` 7 ngày, lưu phía SPA `localStorage`); tài khoản bị vô hiệu hóa (`is_active=False`) bị chặn `403 Forbidden` *(Google OAuth2 và HTTP-Only refresh cookies thuộc lộ trình hậu v1.0)*.
   - Đối tác nộp hồ sơ kèm tọa độ GPS bắt buộc và URL chứng nhận ATVSTP (`http://`/`https://`) để Admin duyệt (`APPROVED`/`REJECTED`); khi bị từ chối, Admin bắt buộc ghi `reject_reason`, các món đang mở bán bị chuyển sang `INACTIVE`, và chủ quán có thể nộp lại cập nhật trực tiếp bản ghi cửa hàng về `PENDING`.
2. **Danh mục Thực đơn Cơ bản & Quản lý Món Dư (Base Menu Catalog & Surplus Dish Management)**:
   - Quán duy trì danh mục cố định (`menu_items`) gồm 6 danh mục chuẩn (`RICE`, `NOODLES`, `BAKERY`, `BEVERAGE`, `VEGETARIAN`, `OTHER`) chứa ảnh chuẩn và giá gốc niêm yết.
   - Cuối ca, khởi tạo món dư (`POST /api/v1/dishes` hoặc `POST /api/v1/dishes/batch`, `DishStatus`: `ACTIVE`, `SOLD_OUT`, `EXPIRED`, `INACTIVE`) tự động kế thừa `name` chuẩn, ảnh, giá gốc và `base_allergens` từ `menu_item_id`.
3. **Công cụ Giảm giá theo Khung giờ Tất định (Rule-Based Time-Shift Discounting Engine)**:
   - Định giá giảm dần theo thời gian tất định theo giờ `Asia/Ho_Chi_Minh`, không dùng AI đoán giá: giảm 50% tiêu chuẩn, tự động chuyển sang giảm **70% trong 45 phút cuối** mặc định (tùy chỉnh qua `rule_discount_start_time`), hỗ trợ giá xả cố định `override_discounted_price` và đồng hồ đếm ngược trực tiếp.
   - Áp dụng **Method A pickup window lock** trên giao diện: trước `pickup_start_time`, nút đặt giải cứu tự động vô hiệu với nhãn `"Mở đón từ HH:MM"`.
4. **Tìm kiếm Dựa trên Vị trí & Khám phá Radar PostGIS (Location-Based Search & PostGIS Radar Discovery)**:
   - Truy vấn không gian PostgreSQL PostGIS (`Geography(srid=4326)`, `ST_DWithin`, `ST_Distance`) trong bán kính `1–10 km` (mặc định `3 km`), chỉ hiển thị quán đã duyệt `APPROVED`, tự động lọc bỏ món cũ qua ngày/đã quá giờ nhận, trả về cấu trúc dị ứng 2 tầng đầy đủ trên bản đồ radar Leaflet tương tác.
5. **Khóa Chống Bán Quá Tồn Kho & Quản lý Đơn Hàng (Inventory Anti-Overselling Lock & Order Management)**:
   - Kiểm soát đồng thời cấp CSDL bằng câu lệnh SQL nguyên tử (`UPDATE dishes SET remaining_quantity = remaining_quantity - :qty WHERE id = :dish_id AND remaining_quantity >= :qty`) kết hợp Redis distributed lock đảm bảo zero over-selling. Hủy đơn (`PATCH /api/v1/orders/{order_id}/cancel`) hoàn kho nguyên tử và chặn hủy đối với đơn đã thanh toán (`payment_status == PAID` trả về `409 Conflict`).
6. **Thanh toán Không Tiền Mặt Liền Mạch — Cổng VNPay (Seamless Cashless Checkout)**:
   - Khởi tạo URL thanh toán (`POST /api/v1/payments/vnpay/create-url` nhận query params `order_id`, `bank_code`; `410` nếu đơn hết hạn, `503` nếu thiếu cấu hình), xử lý IPN Webhook (`GET /api/v1/payments/vnpay/ipn`) xác thực HMAC-SHA512 + `vnp_TmnCode` + `vnp_TransactionStatus` idempotent qua Redis lock và chuyển trạng thái DB nguyên tử (`"01"` không tìm thấy đơn, `"02"` đã thanh toán, `"99"` tranh chấp lock), xác thực trang trả về (`GET /api/v1/payments/vnpay/return`, trang FE chuẩn `/orders/vnpay-return` + alias `/payment/vnpay-return`).
7. **Mã QR Một Lần Động HMAC-SHA256 & Trình Quét Web tại Cửa Hàng (Dynamic Single-Use QR Token & In-Store Scanner)**:
   - Khách lấy mã QR qua `POST /api/v1/orders/{order_id}/qr`; máy chủ ký HMAC-SHA256 và lưu `token_hash = SHA-256(HMAC-SHA256(...))`, giới hạn hiệu lực `min(pickup_deadline, now + 60m)` (tự xoay vòng tại chỗ khi hết hạn mà chưa dùng), ẩn `qr_token` khỏi `STORE_PARTNER`, `ADMIN` và đơn `VNPAY` chưa thanh toán.
   - Chủ quán dùng camera web (`html5-qrcode`) gọi `POST /api/v1/orders/verify-qr` để xác thực chữ ký, đánh dấu nguyên tử `is_used = true` chống Replay Attack và hoàn tất đơn.
8. **Đánh Giá Xác Thực, Điểm Xanh & Tác Động Môi Trường (Verified Reviews, Green Points & Voucher Redemption)**:
   - Chỉ đơn hàng đã quét QR thành công (`COMPLETED`) mới được đánh giá 1–5 sao (mỗi đơn tối đa 1 đánh giá, có cờ `has_reviewed` trên `OrderResponse`).
   - Tự động quy đổi mỗi suất ăn thành `2.5 kg` $\text{CO}_2\text{e}$ tiết kiệm và cộng **`+25 Điểm Xanh / suất`** (`10 điểm / kg CO₂`; hạng Eco-Rank tính theo hệ số `CO2_KG_TO_SCORE_FACTOR = 20`) vào sổ cái `green_points_ledger` để đổi voucher (`/green-points`).

---

## Phân hệ Trí tuệ Nhân tạo (AI Intelligence Suite - Powered by Google Gemini 2.5 Flash)

1. **AI-1: Trợ lý Đa Phương Thức Đăng Nhanh Hàng Loạt & Bộ Bảo Vệ Dị Ứng 2 Tầng (`POST /api/v1/ml/parse-dish-nlp`)**:
   - *Native Multimodal Audio & Text Ingestion*: Nhận `multipart/form-data` gồm `audio_file` (`.m4a`, `.mp3`, `.wav`, `.webm` ≤ 10 MB) và/hoặc `raw_text`, yêu cầu `STORE_PARTNER` có KYC `APPROVED`, gửi thẳng tới Gemini 2.5 Flash (`GEMINI_QUICK_POST_THINKING_BUDGET=0`) không qua STT trung gian.
   - *Menu-Catalog Grounding & Server-Time Resolution*: Tự động khớp tên món với Thực đơn gốc (`menu_items`) và quy đổi thời gian tương đối bằng đồng hồ máy chủ Việt Nam (`Asia/Ho_Chi_Minh`).
   - *Two-Tier Allergen Guard & Spec 008 Verification*: Chuẩn hóa 14 nhóm dị ứng EU FIC (`app/core/allergens.py`), phân tách `EXPLICIT` vs. `INFERRED`, bổ sung kiểm chứng tất định phía backend (`evidence_span`, `verification_status`). Khi Gemini gián đoạn, API trả `503 Service Unavailable` để giao diện chuyển mượt sang tab đăng thủ công.
2. **AI-2: Gợi ý Món Ăn Thông Minh & Tìm Kiếm Ngữ Nghĩa Hội Thoại (`GET /api/v1/recommendations/personalized` & `POST /api/v1/dishes/search-semantic`)**:
   - *Layer 1 — 100% SQL Hard Safety Invariant (`recommendation_repo.py`)*: Truy vấn PostGIS (`1–10 km`, mặc định `3 km`) kết hợp `WHERE NOT EXISTS` trực tiếp trên **cả `dishes.allergens` và `menu_items.base_allergens`** (mở rộng từ khóa chuẩn hóa qua `app/core/allergens.py`), đảm bảo loại trừ 100% dị ứng ở tầng CSDL.
   - *Layer 2 — Multi-Factor Heuristic Scoring*:
     $$\text{Score} = (0.40 \times \text{Proximity}) + (0.30 \times \text{Discount Depth \& Time Urgency}) + (0.30 \times \text{Taste Profile Match})$$
   - *Layer 3 — Generative AI Personalization & Cache*: Gemini 2.5 Flash sinh `ai_justification` ngắn gọn tiếng Việt (cache 300s trong Redis; fallback mẫu tất định kèm cờ `is_fallback` khi Gemini lỗi/timeout).
   - *Conversational Semantic Search*: Hỗ trợ cả khách đã đăng nhập (áp dụng hồ sơ dị ứng) lẫn khách vãng lai qua **fail-closed `OptionalUser`** (không gửi header `Authorization` → `200` chế độ khách; gửi token sai/hết hạn → `401 Unauthorized`).

---

## Kiến trúc Hệ thống & Sơ đồ (System Architecture & Diagrams)

Hệ thống EcoBite được tổ chức theo mô hình **Ba Tầng Tách rời (Decoupled Three-Tier)**: tầng ứng dụng Client (Next.js `14.2.35` PWA) giao tiếp HTTP/HTTPS với máy chủ FastAPI cốt lõi, kết nối hạ tầng dữ liệu PostgreSQL/PostGIS & Redis, và tích hợp ba dịch vụ bên ngoài (Gemini 2.5 Flash, VNPay Sandbox, OpenStreetMap/Leaflet).

### 1. Sơ đồ Kiến trúc Ba Tầng (Three-Tier Architecture Diagram)

```mermaid
graph TD
    %% Tầng Client
    subgraph Tang_Client ["Tầng Ứng Dụng Client (Next.js 14.2.35 PWA)"]
        ConsumerUI["Ứng Dụng Người Tiêu Dùng<br/>(Radar PostGIS, Gợi ý AI-2, VNPay, QR, Điểm Xanh)"]
        MerchantUI["Cổng Đối Tác Cửa Hàng<br/>(Menu, AI-1 Quick-Post Giọng nói, Quét QR)"]
        AdminUI["Bảng Quản Trị Hệ Thống<br/>(Duyệt Hồ Sơ KYC ATVSTP)"]
    end

    %% Tầng Core Backend
    subgraph Core_Backend ["Hệ Thống Cốt Lõi EcoBite (Docker Compose 4 Dịch Vụ)"]
        API["Máy Chủ FastAPI Backend<br/>(Python 3.11 — 11 v1 Routers + /health)"]
        Postgres["PostgreSQL 16 + PostGIS 3.4<br/>(13 Bảng, Geography 4326, SQL Allergen Hard Filter)"]
        Redis["Redis 7<br/>(Khóa Phân Tán Atomic & Cache AI-2 300s)"]
    end

    %% Tầng Dịch Vụ Bên Ngoài
    subgraph DichVu_BenNgoai ["Dịch Vụ Bên Ngoài"]
        Gemini["Google Gemini 2.5 Flash API<br/>(AI-1 Quick-Post & AI-2 Recommendations)"]
        VNPay["Cổng Thanh Toán VNPay<br/>(VNPAY-QR & HMAC-SHA512 IPN)"]
        MapService["Dịch Vụ Bản Đồ Tile<br/>(OpenStreetMap / Leaflet)"]
    end

    ConsumerUI -->|REST API JSON| API
    MerchantUI -->|REST API / Multipart Audio / Verify QR| API
    AdminUI -->|REST API JSON| API

    API -->|SQLAlchemy 2.0 Async + PostGIS| Postgres
    API -->|Distributed Locks & 300s Cache| Redis

    API -->|Google GenAI Async SDK| Gemini
    API <-->|Payment URL / IPN / Return| VNPay
    ConsumerUI -->|Bản Đồ Radar| MapService
```

### 2. Sơ đồ Hành trình Người dùng (User Journey Diagram)

Sơ đồ diễn tả hành trình người tiêu dùng qua **5 giai đoạn**: *Khám phá* (Radar PostGIS, Gợi ý AI-2 & Tìm kiếm ngữ nghĩa) → *Chọn món & Đặt hàng* (Cảnh báo dị ứng 2 tầng, đếm ngược giờ chót 45 phút, khóa khung giờ đón) → *Thanh toán* (COD hoặc VNPAY-QR) → *Nhận món tại quán* (Sinh mã QR động `POST /orders/{id}/qr` & Quét camera xác nhận) → *Đánh giá xác thực & Điểm Xanh* (Đánh giá 1–5 sao, cộng `+25` Điểm Xanh/suất, đổi Voucher).

```mermaid
graph TD
    %% Giai đoạn 1: Khám phá
    A["Truy cập Web PWA EcoBite<br/>(Cấp quyền GPS & Thiết lập Hồ sơ Dị ứng)"] --> B["Trang Chủ: Bản đồ Radar PostGIS (1–10 km)<br/>& Mục AI-2 Gợi ý Cá nhân hóa"]

    B --> C{"Hình thức tìm kiếm?"}
    C -- "Tìm ngữ nghĩa (AI-2)" --> D["Gõ câu tự nhiên: 'Món nóng dưới 30k gần đây'<br/>(POST /dishes/search-semantic — SQL lọc sạch dị ứng)"]
    C -- "Khám phá Radar / Gợi ý" --> E["Xem Thẻ Món Ăn Giảm Giá<br/>(Ảnh thực đơn gốc + Cảnh báo dị ứng 2 tầng + Lý do AI)"]
    D --> E

    %% Giai đoạn 2: Chọn món & Đặt hàng
    E --> F["Kiểm tra Khung giờ Nhận & Đếm ngược Giờ chót (-70%)<br/>(Trước pickup_start_time: nút khóa 'Mở đón từ HH:MM')"]
    F --> G["Bấm 'Đặt Hàng' (POST /orders)<br/>(Khóa tồn kho nguyên tử DB + Redis Distributed Lock)"]

    %% Giai đoạn 3: Thanh toán
    G --> H{"Phương thức thanh toán?"}
    H -- "VNPay" --> I["Thanh toán qua Cổng VNPAY-QR<br/>(IPN HMAC-SHA512 Idempotent → /orders/vnpay-return)"]
    H -- "COD" --> J["Đơn CONFIRMED — Sẵn sàng nhận món"]
    I -- "Thất bại / Hết hạn" --> E
    I -- "Thành công (PAID)" --> J

    %% Giai đoạn 4: Nhận món bằng QR
    J --> K["Lấy Mã QR Động HMAC-SHA256 (POST /orders/{id}/qr)<br/>Đưa cho Cửa hàng quét bằng Camera Web (POST /orders/verify-qr)"]
    K --> L["Hoàn Tất Đơn Hàng (COMPLETED)<br/>(+25 Điểm Xanh/suất · 2.5 kg CO2e/suất)"]

    %% Giai đoạn 5: Đánh giá xác thực & Đổi Voucher
    L --> M["Đánh giá Xác thực 1–5 sao (POST /orders/{id}/review)<br/>& Đổi Điểm Xanh lấy Voucher (/green-points)"]
```

---

## Cấu trúc Dự án (Project Directory Structure)

```text
EcoBite/
├── .agents/                      # ⚙️ Skills tự động cho AI Coding Agents
│   └── skills/                   #    └─ speckit-*, goal, teamwork
├── .env.example                  # 🔐 Biến môi trường mẫu (đã đồng bộ config.py, an toàn để commit)
├── .gitignore                    # 🙈 Loại trừ tệp nhạy cảm (.env, weights .pt, .venv...)
├── .pre-commit-config.yaml       # 🪝 Git Pre-commit Hooks (Ruff, detect-private-key, chặn commit .env)
├── AGENTS.md                     # 🤖 Bộ quy tắc Pair-Coding: quy trình 5 bước & 8 Guardrails
├── docker-compose.yml            # 🐳 4 dịch vụ: postgres (PostGIS 16), redis (7), backend, frontend
├── README.md                     # 📘 Tài liệu giới thiệu dự án (bạn đang đọc)
│
├── backend/                      # 🔧 Backend FastAPI (Python 3.11) — Router -> Service -> Repository
│   ├── .dockerignore             #    └─ Loại trừ .venv, .env, cache khi build Docker image
│   ├── .env.example              #    └─ Biến môi trường chuẩn riêng cho FastAPI
│   ├── alembic/                  #    └─ Database Migrations (13 bảng CSDL)
│   ├── app/
│   │   ├── api/v1/endpoints/     #    └─ 11 routers: auth, users, gamification, recommendations, stores, menu, dishes, orders, payments, reviews, ml
│   │   ├── core/                 #    └─ config, security, logging, redis, time (VN UTC+7), allergens (14 EU FIC)
│   │   ├── db/                   #    └─ AsyncSession SQLAlchemy 2.0 + seed dữ liệu demo
│   │   ├── models/               #    └─ 7 file ORM Models định nghĩa 13 bảng (Mapped[T], lazy="raise")
│   │   ├── repositories/         #    └─ 11 repositories (Atomic Update, PostGIS Geography, Layer 1 SQL Allergen Hard Filter)
│   │   ├── schemas/              #    └─ 12 file DTOs Pydantic v2 (kèm nlp, recommendation, gamification...)
│   │   ├── services/             #    └─ Domain Services (quick_post, recommendation, dish, order, payment, qr, review, gamification, store, menu, auth, user, discovery)
│   │   └── main.py               #    └─ App factory, CORS, exception handlers, Lifespan & GET /health
│   ├── tests/                    #    └─ Unit, Integration (kèm concurrency) & Property tests (pytest)
│   ├── Dockerfile                #    └─ Container image FastAPI (uvicorn)
│   ├── pyproject.toml            #    └─ Cấu hình Ruff / Mypy / Pytest
│   ├── requirements.txt
│   └── SETUP.md                  #    └─ Cẩm nang khắc phục môi trường Python/PowerShell
│
├── frontend/                     # 🖥️ Frontend Next.js 14.2.35 App Router (PWA)
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── src/app/                  #    └─ 13 routes: /, /login, /register, /orders, /orders/vnpay-return, /payment/vnpay-return, /profile/preferences, /green-points, /store/{onboard,menu,dishes,verify-qr}, /admin
│   ├── src/components/           #    └─ ui/, radar/, auth/, quick-post/, recommendations/, search/, preferences/, DishCard, OrderModal, ReviewModal, CountdownTimer
│   ├── src/services/             #    └─ 12 API services: auth, discovery, dish, gamification, menu, ml, order, payment, preference, recommendation, review, store
│   ├── src/hooks/                #    └─ useGeolocation.ts, useVoiceRecorder.ts
│   ├── src/lib/                  #    └─ api-client.ts (Axios + Bearer/refresh) & utils.ts
│   ├── src/providers/            #    └─ TanStack React Query provider
│   ├── src/types/                #    └─ DTO TypeScript dùng chung (api.ts)
│   ├── __tests__/                #    └─ Vitest + Testing Library + jsdom unit tests (components & hooks)
│   ├── package.json
│   ├── tailwind.config.js
│   └── tsconfig.json
│
├── ml/                           # 🧠 Module AI/ML độc lập — Huấn luyện & Đánh giá Benchmark
│   ├── eval/                     #    └─ Script đánh giá AI-1 (Quick-Post, Cascaded ASR) & AI-2 + golden datasets
│   ├── datasets/                 #    └─ Dữ liệu huấn luyện/đánh giá
│   ├── notebooks/                #    └─ Jupyter Notebooks thí nghiệm
│   ├── weights/                  #    └─ Model weights (.pt, gitignored)
│   ├── requirements.txt          #    └─ Thư viện ML/Eval tách khỏi backend runtime
│   └── README.md                 #    └─ Quy chuẩn ML/NLP
│
├── docs/                         # 📚 Bộ tài liệu kỹ thuật (Proposal, PRD, Architecture, ERD, API Spec, Roadmap, Setup, Quality Gates)
│
├── specs/                        # 📐 Đặc tả SDD theo feature (001 đến 009)
│   ├── 001-rescue-discovery-order-qr/
│   ├── 002-ai-quick-post-nlp/
│   ├── 002-vnpay-checkout-order-lifecycle/
│   ├── 003-auth-kyc-menu-pricing/
│   ├── 004-vnpay-payment-qr-guard/
│   ├── 005-reviews-gamification-vouchers/
│   ├── 006-ai-smart-recommendation-search/
│   ├── 007-ai-frontend-suite-and-golive/
│   ├── 008-ai1-evidence-verification-ablation/
│   └── 009-week8-golive-uat-coverage-release/
│
└── .specify/                     # 🧰 Khung Spec-Kit (Spec-Driven Development)
    ├── feature.json              #    └─ Con trỏ feature đang hoạt động cho Spec-Kit CLI
    ├── memory/constitution.md    #    └─ Hiến chương kỹ thuật (Constitution v1.3.0)
    ├── scripts/powershell/
    ├── templates/
    ├── workflows/
    └── integrations/
```

---

## Hướng dẫn Khởi động Nhanh (Quick Start Guide)

Chọn **một trong hai phương án** dưới đây (tránh chạy đồng thời container `backend`/`frontend` cùng lúc với `uvicorn`/`next dev` cục bộ để không bị xung đột cổng `8000` và `3000`).

### Phương án A: Chạy trọn bộ 4 dịch vụ bằng Docker Compose (Khuyên dùng cho Demo / QA)

1. **Tạo file `.env` tại thư mục gốc**:
   ```bash
   cp .env.example .env
   ```
   > ⚠️ `docker-compose.yml` khởi chạy container `backend` với `APP_ENV=production`. Bắt buộc đặt `SECRET_KEY` (và `QR_SIGNATURE_SECRET` nếu dùng riêng) tối thiểu **32 ký tự** không chứa `"CHANGE_ME"` (tạo nhanh bằng `openssl rand -hex 32`), đồng thời điền `GEMINI_API_KEY`, `VNP_TMN_CODE`, `VNP_HASH_SECRET` nếu cần chạy Gemini / VNPay thật.

2. **Build & khởi động cả 4 container (`postgres`, `redis`, `backend`, `frontend`)**:
   ```bash
   docker compose up -d --build
   docker compose ps
   ```

3. **Chạy Alembic migration khởi tạo 13 bảng CSDL**:
   ```bash
   docker compose exec backend alembic upgrade head
   ```

4. **Truy cập ứng dụng**:
   - **Frontend PWA**: `http://localhost:3000`
   - **Backend Healthcheck**: `http://localhost:8000/health`
   - **Swagger UI / ReDoc**: `http://localhost:8000/docs` · `http://localhost:8000/redoc`

---

### Phương án B: Phát triển Cục bộ (PostgreSQL + Redis qua Docker, Backend & Frontend chạy trên máy)

1. **Chỉ khởi động hạ tầng `postgres` và `redis`** (tránh xung đột cổng `8000`/`3000`):
   ```bash
   docker compose up -d postgres redis
   docker compose ps
   ```

2. **Cấu hình biến môi trường Backend**:
   ```bash
   cp backend/.env.example backend/.env
   # Cập nhật GEMINI_API_KEY, VNP_TMN_CODE, VNP_HASH_SECRET trong backend/.env
   ```
   > ⚠️ Tuyệt đối không commit tệp `.env` — Pre-commit hook (`forbid-env-files`) sẽ chặn mọi commit chứa `.env`.

3. **Khởi chạy Backend (FastAPI — Python 3.11)**:
   ```bash
   cd backend
   python3.11 -m venv .venv
   # Linux / macOS / Git Bash: source .venv/bin/activate
   # Windows PowerShell:       .\.venv\Scripts\Activate.ps1
   # Windows CMD:              .venv\Scripts\activate
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

4. **Khởi chạy Frontend (Next.js 14.2.35)** ở một cửa sổ terminal khác:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   > Ứng dụng PWA sẵn sàng tại `http://localhost:3000`, gọi API tại `http://localhost:8000/api/v1`.

---

### Chạy Bộ Kiểm thử Tự động & Quality Gates

#### Backend (trong `backend/` với `.venv` đã kích hoạt):
```bash
ruff check app/
ruff format --check app/
mypy app/
pytest tests/ -v
```

#### Frontend (trong `frontend/`):
```bash
npm run lint
npm run type-check
npm run test
npm run test:coverage
```

---

## Biến Môi trường (Environment Variables)

Tất cả các biến Backend dưới đây khớp chính xác tên field trong [`backend/app/core/config.py`](backend/app/core/config.py) (`case_sensitive=True`, `extra="ignore"`). Cả `.env.example` (root) và `backend/.env.example` đều đã đồng bộ tên biến.

### Ứng dụng, CSDL & Redis

| Biến (Variable) | Mặc định / Ví dụ | Mô tả (Description) |
| :--- | :--- | :--- |
| `APP_ENV` / `DEBUG` | `development` / `False` | Chế độ vận hành (`development`, `staging`, `production`). `production` bắt buộc `SECRET_KEY` ≥ 32 ký tự. |
| `PROJECT_NAME` / `API_V1_STR` | `EcoBite - Smart Meal Management` / `/api/v1` | Tên ứng dụng OpenAPI và tiền tố định tuyến REST API. |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Danh sách origin frontend được phép CORS (hỗ trợ JSON array hoặc chuỗi phân tách dấu phẩy). |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Chuỗi kết nối SQLAlchemy 2.0 async. Alembic tự suy chuỗi đồng bộ `psycopg2` qua `settings.sync_database_url`. |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` / `POSTGRES_PORT` | `postgres` / `...` / `ecobite_db` / `5432` | Biến khởi tạo container PostgreSQL 16 + PostGIS trong `docker-compose.yml`. |
| `REDIS_URL` | `redis://localhost:6379/0` | Kết nối Redis 7 — khóa phân tán (đơn hàng, VNPay IPN, đổi voucher) & cache lời bình AI-2 (TTL 300s). |
| `REDIS_SOCKET_TIMEOUT_SECONDS` / `REDIS_LOCK_TIMEOUT_SECONDS` | `2.0` / `10` | Timeout kết nối Redis và TTL mặc định cho distributed lock. |

### Bảo mật & Xác thực

| Biến (Variable) | Mặc định / Ví dụ | Mô tả (Description) |
| :--- | :--- | :--- |
| `SECRET_KEY` / `ALGORITHM` | `...` / `HS256` | Khoá ký JWT HS256 (tối thiểu 32 ký tự trong production). |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Thời hạn Access Token (60 phút = 3600 giây; Refresh Token cố định 7 ngày trong `security.py`). |
| `QR_SIGNATURE_SECRET` | *(fallback về `SECRET_KEY`)* | Khoá bí mật ký HMAC-SHA256 cho mã QR nhận món một lần. |
| `QR_TOKEN_VALIDITY_MINUTES` | `60` | Trần thời gian hiệu lực mã QR (`min(pickup_deadline, now + TTL)`). |

### AI Gemini 2.5 Flash & Thanh toán VNPay

| Biến (Variable) | Mặc định / Ví dụ | Mô tả (Description) |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` / `GEMINI_DEMO_API` / `GEMINI_TEST_API` | `""` | Khoá Google AI Studio (thứ tự ưu tiên: `GEMINI_API_KEY` → `GEMINI_DEMO_API` khi `GEMINI_USE_DEMO_KEY=True` → `GEMINI_TEST_API`). |
| `GEMINI_USE_DEMO_KEY` | `False` | Bật để ưu tiên sử dụng `GEMINI_DEMO_API` khi `GEMINI_API_KEY` để trống. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Tên model Gemini cho AI-1 Quick-Post và AI-2 Recommendation / Semantic Search. |
| `GEMINI_TIMEOUT_SECONDS` / `GEMINI_RECOMMENDATION_TIMEOUT_SECONDS` | `15` / `2.0` | Timeout riêng cho AI-1 (15s) và AI-2 (2.0s trước khi fallback tất định). |
| `GEMINI_QUICK_POST_THINKING_BUDGET` | `0` | Spec 008: đặt `0` để tắt thinking mode giúp Quick-Post đạt P95 < 3s (để trống = mặc định model). |
| `VNP_TMN_CODE` / `VNP_HASH_SECRET` | `""` | Mã đối tác & khoá ký HMAC-SHA512 của Cổng thanh toán VNPay Sandbox. |
| `VNP_URL` / `VNP_RETURN_URL` | `https://sandbox.vnpayment.vn/...` / `http://localhost:3000/orders/vnpay-return` | URL cổng thanh toán và trang nhận kết quả phía Frontend. |

### Frontend & Biến Lộ trình Hậu v1.0

| Biến (Variable) | Mặc định / Ví dụ | Mô tả (Description) |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000/api/v1` | Endpoint REST API công khai cho Next.js (`frontend/src/lib/api-client.ts`). |
| `GOOGLE_CLIENT_*`, `ML_*`, `REFRESH_TOKEN_EXPIRE_DAYS` | *(xem `.env.example`)* | Biến giữ chỗ cho lộ trình hậu v1.0 (Google OAuth2, local CV model, tùy biến refresh TTL) — không sử dụng ở v1.0. |

---

## Bộ Tài liệu Kỹ thuật (Documentation Index)

| Tài liệu | Mô tả nội dung chính |
| :--- | :--- |
| 🎓 [`docs/00_Project_Proposal_Section_B.md`](docs/00_Project_Proposal_Section_B.md) | Đề xuất dự án (Project Proposal): bối cảnh, vấn đề thực tiễn, 8 tính năng cốt lõi & 2 phân hệ AI. |
| 📄 [`docs/01_PRD_and_User_Stories.md`](docs/01_PRD_and_User_Stories.md) | Mục tiêu sản phẩm, Persona, khảo sát ứng dụng (Yindii, Too Good To Go), đặc tả chi tiết & User Stories. |
| 🏗️ [`docs/02_System_Architecture.md`](docs/02_System_Architecture.md) | Kiến trúc Three-Tier, Sequence Diagrams (AI-1 Quick-Post, AI-2 Recommendation, VNPay IPN, QR Scanner). |
| 🗄️ [`docs/03_Database_Schema_ERD.md`](docs/03_Database_Schema_ERD.md) | Thiết kế CSDL PostgreSQL/PostGIS, ERD Mermaid đầy đủ 13 bảng & chiến lược chỉ mục. |
| 🔌 [`docs/04_API_Specification.md`](docs/04_API_Specification.md) | Đặc tả chi tiết RESTful API v1 (11 routers + `/health`) đầy đủ Request/Response schemas Pydantic v2. |
| 📋 [`docs/05_Agile_Roadmap_and_Kanban.md`](docs/05_Agile_Roadmap_and_Kanban.md) | Thỏa ước hoạt động nhóm (Team Contract), phân chia Sprint PA1 – PA5, DoR & DoD. |
| 🛠️ [`docs/06_Environment_and_ML_Setup_Guide.md`](docs/06_Environment_and_ML_Setup_Guide.md) | Cẩm nang cài đặt Docker 4 dịch vụ, Python 3.11 (`.venv`), Gemini 2.5 Flash, VNPay Sandbox & Frontend. |
| 🛡️ [`docs/07_AI_Development_Workflow_and_Quality_Gates.md`](docs/07_AI_Development_Workflow_and_Quality_Gates.md) | Hướng dẫn chu trình TDD, 4 Quality Gates và cài đặt Git Pre-commit Hooks. |
| ⚙️ [`backend/SETUP.md`](backend/SETUP.md) | Cẩm nang khắc phục lỗi môi trường Python/PowerShell/Pylance cho lập trình viên Backend. |
| 🤖 [`ml/README.md`](ml/README.md) | Quy chuẩn ML/NLP, cấu trúc bộ đánh giá `ml/eval/` & hướng dẫn gọi model. |
| 📜 [`AGENTS.md`](AGENTS.md) | Bộ quy tắc & 8 ranh giới bất khả xâm phạm dành cho AI Coding Assistant. |
| 🏛️ [`.specify/memory/constitution.md`](.specify/memory/constitution.md) | Hiến chương kỹ thuật (Constitution v1.3.0) — nguyên tắc bắt buộc cho mọi contributor & AI agent. |
| 🧠 [`.agents/skills/`](.agents/skills/) | Bộ skill tự động cho AI agent: `speckit-*`, `goal`, `teamwork`. |
| 📐 [`specs/`](specs/) | Đặc tả SDD đầy đủ cho các tính năng `001` đến `009`. |

---

## Quy định Commit & Đóng góp (Commit & Contribution Conventions)

### Định dạng Commit chuẩn (Conventional Commits)

Mọi commit bám khung `type(scope): description`:

| Loại (Type) | Ý nghĩa (Meaning) | Ví dụ (Example) |
| :--- | :--- | :--- |
| `feat(...)` | Tính năng mới (New Feature) | `feat(order): add dynamic hmac qr signature verification and unit tests` |
| `fix(...)` | Sửa lỗi (Bug Fix) | `fix(dish): prevent race condition on remaining_quantity update` |
| `test(...)` | Bổ sung/cập nhật kiểm thử (Tests) | `test(payment): cover vnpay ipn idempotent flow` |
| `refactor(...)` | Tái cấu trúc không đổi hành vi (Refactoring) | `refactor(discovery): extract postgis radar query into repository` |
| `docs(...)` | Cập nhật tài liệu (Documentation) | `docs(readme): sync quick start and environment variables` |
| `chore(...)` | Công việc phụ trợ (CI, cấu hình, dependency) | `chore(docker): add backend dockerignore` |

### Chu trình Phát triển Bắt buộc (Mandatory Development Loop)

Tuân thủ quy trình 5 bước nêu trong [`AGENTS.md`](AGENTS.md): **Phân tích & Lập kế hoạch** → **Viết kiểm thử trước (Test-First)** → **Cài đặt** → **Chạy vòng kiểm chứng (`ruff` → `mypy` → `pytest` → `npm run lint` → `npm run type-check` → `npm run test`)** → **Đề xuất Commit**. Toàn bộ kiểm tra phải XANH 100% trước khi commit.

### Pre-commit Hooks

```bash
pip install pre-commit
pre-commit install
```

Cấu hình trong `.pre-commit-config.yaml` thực thi: **Ruff Linter/Formatter** (backend), `detect-private-key`, `check-merge-conflict`, chặn tệp lớn (> 5MB — tránh commit model `.pt`), sửa khoảng trắng cuối dòng và **tuyệt đối chặn commit tệp `.env`**.

---

## Tuyên bố Miễn trừ Trách nhiệm & Giấy phép (Disclaimer & License)

- **An toàn Vệ sinh Thực phẩm (Food Safety)**: Nền tảng EcoBite đóng vai trò cầu nối công nghệ. Cửa hàng đối tác chịu trách nhiệm pháp lý trực tiếp về chất lượng thực phẩm và thông tin ATVSTP công bố trên hệ thống.
- **Cảnh báo Dị ứng bằng AI (AI Allergen Advisory)**: Các thông tin suy luận dị ứng (`INFERRED`) do Gemini AI đưa ra chỉ mang tính chất hỗ trợ tham khảo. Người dùng có tiền sử dị ứng nghiêm trọng được khuyến cáo luôn kiểm tra lại với chủ cửa hàng trước khi tiêu dùng.
- **License (Giấy phép)**: Dự án thuộc quyền sở hữu học thuật của Group 05 - FIT HCMUS (2024–2026).
