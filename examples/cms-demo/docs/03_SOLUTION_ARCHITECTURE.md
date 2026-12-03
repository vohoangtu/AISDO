<!-- AISDO_DOC_CONTROL_START -->
> **📋 HỒ SƠ KIỂM SOÁT TÀI LIỆU DOANH NGHIỆP (ENTERPRISE DOCUMENT CONTROL)**
> - **Mã Tài Liệu:** `DOC-03` • **Tệp Git:** `docs/03_SOLUTION_ARCHITECTURE.md`
> - **Dự Án:** CMS Song Ngu (`cms_song_ngu`) • **Chu Kỳ / Phiên Bản:** `v1.0.0 (Sprint 1)` • **Bản Lưu Tài Liệu:** `v1.2`
> - **Trạng Thái Giai Đoạn:** `COMPLETED` • **Điểm Thẩm Định ARB:** `0.0/10` • **Cổng Phê Duyệt:** `PENDING (Unsigned)`
> - **Mã Băm Toàn Vẹn (SHA-256):** `4dc3962c5b79cf43b6bcc8aa0b2846ea02a6249dce46809db8d97b9fd9ba8e8c`
<!-- AISDO_DOC_CONTROL_END -->

# THIẾT KẾ KIẾN TRÚC GIẢI PHÁP
*Dự án: CMS Song Ngu*

## 1. Hồ Sơ Quyết Định Kiến Trúc
- **ADR-01:** Modular monolith cho `CmsSongNguService` trước khi tách dịch vụ.
- **ADR-02:** SQLite WAL và chuỗi băm cho `cms_audit_events`.

## 2. Luồng Thành Phần
`CmsSongNguService` gọi `CmsSongNguSecurityGuard` rồi `cms_records`.

## 3. Hợp Đồng và Lưu Trữ
REST `/api/v1/cms/records` và sự kiện kiểm toán. REQ-01, REQ-02, REQ-03, REQ-04 được giữ nguyên mã từ PRD.
