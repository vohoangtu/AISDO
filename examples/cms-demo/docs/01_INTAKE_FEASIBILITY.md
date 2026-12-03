<!-- AISDO_DOC_CONTROL_START -->
> **📋 HỒ SƠ KIỂM SOÁT TÀI LIỆU DOANH NGHIỆP (ENTERPRISE DOCUMENT CONTROL)**
> - **Mã Tài Liệu:** `DOC-01` • **Tệp Git:** `docs/01_INTAKE_FEASIBILITY.md`
> - **Dự Án:** CMS Song Ngu (`cms_song_ngu`) • **Chu Kỳ / Phiên Bản:** `v1.0.0 (Sprint 1)` • **Bản Lưu Tài Liệu:** `v1.1`
> - **Trạng Thái Giai Đoạn:** `COMPLETED` • **Điểm Thẩm Định ARB:** `0.0/10` • **Cổng Phê Duyệt:** `Auto-Verified`
> - **Mã Băm Toàn Vẹn (SHA-256):** `859b3b41ba7dcf640e5d802b6454116c9dea01bd22bffdd6b71bf4fa6c89d48b`
<!-- AISDO_DOC_CONTROL_END -->

# HỒ SƠ TIẾP NHẬN & PHÂN TÍCH KHẢ THI
*Dự án: CMS Song Ngu (enterprise)*

## 1. Phân Tích Bài Toán & Giới Hạn Phạm Vi (In-Scope / Out-of-Scope)
- **Bài toán cốt lõi:** Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en
- **Workspace:** `/workspace/workspaces/cms_song_ngu`
- **IN-SCOPE:** module nghiệp vụ, kiểm thử và lưu trữ bền vững theo yêu cầu gốc.
- **OUT-OF-SCOPE:** tích hợp hệ thống chưa có trong yêu cầu gốc.

## 2. Các Bên Liên Quan, Giả Định & Ràng Buộc Kỹ Thuật
- **Phê duyệt:** Fox (CTO).
- **Chính sách dữ liệu:** Dùng engine đang được cấu hình khi một giai đoạn được thực thi.
- Giả định dữ liệu trao đổi là JSON/UTF-8 cho đến khi giai đoạn đặc tả xác nhận khác.

## 3. Ma Trận Rủi Ro Sớm & Đánh Giá Khả Thi (Risk Register)
| Mã | Mô tả | Giảm thiểu |
| :--- | :--- | :--- |
| **RISK-01** | Trượt phạm vi | Khóa REQ đã ghi ở Gate 1 |
| **RISK-02** | Sai lệch dữ liệu đồng thời | Giao dịch và mã băm |
| **RISK-03** | Sinh mã lỗi | Circuit breaker sau 3 lần |
