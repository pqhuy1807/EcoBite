# 🗺️ Tổng hợp Lộ trình & Tiến độ Toàn Dự án EcoBite (PA1 – PA5)

> **Cập nhật lần cuối**: `04/12/2026` (Đóng sổ PA4 tag `v0.3.0-pa4`, đồng bộ `dev` → `main` & triển khai Tuần 7 / Sprint 5)
> **Nhóm thực hiện**: Group 05 — Phùng Quốc Huy (`PM / AI & BE`), Đặng Trọng Phúc (`BE Lead`), Đàng Thế Tony (`QA Lead & BE`), Võ Ngọc Thịnh (`FE Lead`)

---

## 1. Bảng Tổng quan Tiến độ 5 Đợt Đánh giá (PA1 – PA5)

| Giai đoạn | Thời gian Sprint | Hạn nội bộ | Hạn nộp Moodle | Chủ trì chính | Sản phẩm & Release | Trạng thái (`04/12`) | Thư mục Chi tiết |
| :--- | :---: | :---: | :---: | :--- | :--- | :---: | :--- |
| **PA1 (Sprint 1)** | `04/10 – 17/10` | `16/10` | `17/10/2026` | Phùng Quốc Huy | Proposal, PRD, Kiến trúc, Docker PostGIS + Redis, Jira, Pre-commit (`v0.1`) | `DONE` | [`pa1_sprint1/`](./pa1_sprint1/README.md) |
| **PA2 (Sprint 2)** | `18/10 – 31/10` | `30/10` | `31/10/2026` | Đặng Trọng Phúc | JWT/RBAC, KYC, Menu Catalog, Dishes, Time-shift Discount, `PA2.md` | `DONE` | [`pa2_sprint2/`](./pa2_sprint2/README.md) |
| **PA3 (Sprint 3)** | `01/11 – 14/11` | `13/11` | `14/11/2026` | Võ Ngọc Thịnh & Đặng Trọng Phúc | PostGIS Radar, Leaflet UI, Atomic Order Lock, Dynamic QR Preview (`v0.2`) | `DONE` | [`pa3_sprint3/`](./pa3_sprint3/README.md) |
| **PA4 (Sprint 4)** | `15/11 – 28/11` | `27/11` | `28/11/2026` | Đàng Thế Tony & Cả nhóm | **Đóng 100% Core F1–F8**: VNPay HMAC-SHA512 + IPN, QR Payment Guard, Reviews/Green Points/Vouchers, Store/Admin Portals, Vitest (`v0.3.0-pa4`) | `DONE` | [`pa4_sprint4/`](./pa4_sprint4/README.md) |
| **PA5 (Sprint 5)** | `29/11 – 12/12` *(AI kickoff `23/11`)* | `11/12` | `12/12/2026` | Phùng Quốc Huy & Cả nhóm | **AI Suite (Gemini 2.5 Flash)**: Voice Quick-Post + 2-Tier Allergen Guard, 3-Layer Recommendation + Semantic Search, Docker 4-service, UAT & Go-Live (`v1.0`) | `IN PROGRESS` | [`pa5_sprint5/`](./pa5_sprint5/01_PA5_Plan_and_Backlog.md) |

---

## 2. Ma trận Hoàn thành Tính năng Toàn Hệ thống (8 Core + 2 AI)

| Mã Tính năng | Tên Tính năng | Backend | Frontend | Automated Tests | Mốc Đóng Tính năng |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **F1** | Auth JWT Dual-tokens, Store KYC & Admin Duyệt | `100%` | `100%` | Unit + Integration BE | **PA4 (Đã xong — `v0.3.0-pa4`)** |
| **F2** | Base Menu Catalog (`menu_items`) & Surplus Dishes | `100%` | `100%` | Integration BE + Vitest | **PA4 (Đã xong — `v0.3.0-pa4`)** |
| **F3** | Rule-Based Time-Shift Discounting (50% / 70%) | `100%` | `100%` | Unit BE + Vitest | **PA4 (Đã xong — `v0.3.0-pa4`)** |
| **F4** | Location-Based Search & PostGIS Radar Discovery | `100%` | `100%` (`RadarMap.tsx`) | Unit + Integration BE | **PA3 (Đã xong)** |
| **F5** | Anti-Overselling Inventory Lock & Order Cancel | `100%` | `100%` | Concurrency 50 reqs BE | **PA3 / Khóa ở PA4** |
| **F6** | VNPay Payment Gateway (HMAC-SHA512 & Idempotent IPN) | `100%` | `100%` | Unit + Integration BE + Vitest | **PA4 (Đã xong — `v0.3.0-pa4`)** |
| **F7** | Dynamic HMAC-SHA256 QR & Web Camera Scanner | `100%` | `100%` | Unit + Integration BE + Vitest | **PA4 (Đã xong — `v0.3.0-pa4`)** |
| **F8** | Verified Reviews, Green Points, CO₂ & Vouchers | `100%` | `100%` | Unit + Integration BE + Vitest | **PA4 (Đã xong — `v0.3.0-pa4`)** |
| **AI-1** | Gemini 2.5 Flash Voice Quick-Post & 2-Tier Allergen Guard | `100%` | `100%` | Unit + Integration + Eval | **PA5 (BE + FE + Eval xong)** |
| **AI-2** | 3-Layer Recommendation (SQL Hard Filter) & Semantic Search | `85%` *(SQL Filter + Eval xong; đang nối Gemini live)* | `100%` | Unit + Integration + Eval | **PA5 (Đang hoàn thiện Tuần 7)** |

---

## 3. Lịch Trình Gối đầu Tổng thể (PA1 – PA5)

```mermaid
gantt
    title EcoBite Platform - Lộ trình Thực thi Toàn Dự án (PA1 – PA5)
    dateFormat  YYYY-MM-DD
    axisFormat  %d/%m

    section PA1 - Foundation
    Proposal, PRD, Docker PostGIS/Redis & Toolchain :done, pa1, 2026-10-04, 2026-10-17
    section PA2 - Identity & Menu
    JWT/RBAC, KYC, Menu/Dishes, Pricing & PA2.md    :done, pa2, 2026-10-18, 2026-10-31
    section PA3 - Radar & Stock Safety
    PostGIS Radar, Leaflet, Atomic Lock, QR Preview :done, pa3, 2026-11-01, 2026-11-14
    section PA4 - Payment, QR & Full Core
    3 BE đóng F1-F8 Tuần 5 + FE Portals/VNPay/F8 + QA :done, pa4, 2026-11-15, 2026-11-28
    section PA5 - AI Intelligence & Go-Live
    Khởi động sớm AI Backend (nhánh feat/ai-*)       :done, ai_early, 2026-11-23, 2026-11-28
    AI Quick-Post + Smart Rec + UAT + Release 1.0   :active, pa5, 2026-11-29, 2026-12-12
```

---

## 4. Quy chế Phân vai Chung Qua Các Sprint

| Thành viên | Vai trò Chính | Trọng tâm từ PA4 đến PA5 |
| :--- | :--- | :--- |
| **Phùng Quốc Huy** (`24127402`) | PM / Scrum Master · AI & Data Lead · Backend Engineer | **PA4 Tuần 5**: Gamification/Vouchers BE + Seed + Spec/PRs.<br>**PA4 Tuần 6 → PA5**: Báo cáo PA4/PA5 + Chủ trì AI Feature 1 & 2. |
| **Đặng Trọng Phúc** (`24127495`) | Backend & Architecture Lead | **PA4 Tuần 5**: VNPay Gateway (HMAC-SHA512, IPN, Hoàn kho) + `/stores/me`.<br>**PA4 Tuần 6 → PA5**: Sandbox E2E + Layer 1 SQL PostGIS Hard Filter & Kiến trúc hệ thống. |
| **Đàng Thế Tony** (`24127561`) | QA / Testing Lead · Backend Engineer | **PA4 Tuần 5**: Env Sync + Payment↔QR Guard + Reviews BE.<br>**PA4 Tuần 6 → PA5**: Integration/Concurrency Tests, Quality Gates, Test AI Safety & UAT. |
| **Võ Ngọc Thịnh** (`24127246`) | Frontend & UI/UX Lead | **PA4 (2 tuần)**: Vitest + Admin KYC + Store Menu/Dishes + VNPay UI + Feature 8 UI (`/green-points`, Review).<br>**PA5**: UI Voice Quick-Post, Smart Recommendation Cards, Semantic Search & PWA Polish. |
