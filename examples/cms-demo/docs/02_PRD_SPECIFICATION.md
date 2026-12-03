<!-- AISDO_DOC_CONTROL_START -->
> **📋 HỒ SƠ KIỂM SOÁT TÀI LIỆU DOANH NGHIỆP (ENTERPRISE DOCUMENT CONTROL)**
> - **Mã Tài Liệu:** `DOC-02` • **Tệp Git:** `docs/02_PRD_SPECIFICATION.md`
> - **Dự Án:** CMS Song Ngu (`cms_song_ngu`) • **Chu Kỳ / Phiên Bản:** `v1.0.0 (Sprint 1)` • **Bản Lưu Tài Liệu:** `v1.2`
> - **Trạng Thái Giai Đoạn:** `COMPLETED` • **Điểm Thẩm Định ARB:** `0.0/10` • **Cổng Phê Duyệt:** `PENDING (Unsigned)`
> - **Mã Băm Toàn Vẹn (SHA-256):** `c17a5bf7c2f48264fa05cb7f3f3bdb7b969313a0e5cea6e05c93ae2c2a97c8b3`
<!-- AISDO_DOC_CONTROL_END -->

# TÀI LIỆU ĐẶC TẢ YÊU CẦU SẢN PHẨM
*Dự án: CMS Song Ngu (enterprise)*

## 1. Tổng Quan, Tầm Nhìn & Mục Tiêu Định Lượng (OKRs/KPIs)
- **Bối cảnh:** Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en
- **GOAL-01:** xử lý Bản ghi nghiệp vụ cốt lõi của CMS Song Ngu có kiểm tra toàn vẹn.

## 2. Đặc Tả Persona, User Stories BDD & Luồng Trạng Thái Màn Hình (UI/UX Flow)
- **US01:** Given yêu cầu `CmsSongNguRecord`, When `CmsSongNguService` nhận payload, Then hệ thống kiểm tra `record_id` và `name`.

## 3. Phân Tích Giải Pháp Thay Thế & Ma Trận Định Vị
Khung cục bộ này là điểm bắt đầu. Giai đoạn kiến trúc sẽ thay bằng quyết định đã duyệt.

## 4. Danh Mục Yêu Cầu (WHEN-THEN REQs) & Luật Bất Biến (Domain Invariants)
| Mã | Hành vi |
| :--- | :--- |
| **REQ-01** | WHEN đăng ký `CmsSongNguRecord` THEN kiểm tra `record_id` và `name` khác rỗng. |
| **REQ-02** | WHEN bản ghi đổi THEN tính SHA-256. |
| **REQ-03** | WHEN truy vấn `record_id` THEN đối chiếu mã băm. |
| **REQ-04** | WHEN gọi `/api/v1/cms/records` THEN trả tổng số bản ghi và trạng thái sẵn sàng. |
| **INV-01** | Không có `CmsSongNguRecord` với trường định danh rỗng. |
| **INV-02** | Mã băm hợp lệ dài 64 ký tự hex. |
| **INV-03** | Nhật ký kiểm toán chỉ ghi nối tiếp. |
| **INV-04** | Phép thống kê không chia cho 0. |


## CMS — yêu cầu có nghiệm thu
| Mã | Hành vi | Nghiệm thu |
| :--- | :--- | :--- |
| **REQ-CMS-01** | Mỗi bài và trang có bản vi và en, trạng thái draft hoặc publish. | Tạo bài ở vi, thêm bản en, xuất bản thì cả hai locale đọc được cùng post_id. |
| **REQ-CMS-02** | Thư viện tệp gắn được vào bài. | Tải một tệp, gắn vào bài, gỡ tệp thì bài không còn tham chiếu. |
| **REQ-CMS-03** | Vai trò editor được sửa bài, không được cài plugin. | Editor lưu bài thành công và bị từ chối khi gọi hook cài plugin. |
| **REQ-CMS-04** | Plugin chỉ mở rộng qua hook cms_content_save. | Một plugin ghi nhận payload đủ post_id, locale, status; thiếu trường thì bị từ chối. |
| **REQ-CMS-05** | Theme chỉ nhận dữ liệu đã dịch, không gọi cơ sở dữ liệu. | Template vi và en render cùng khóa cms.publish ra đúng câu của locale. |
| **REQ-CMS-06** | REST liệt kê bài theo locale. | GET /cms/v1/posts?locale=vi chỉ trả bản vi. |
| **REQ-CMS-07** | Catalog vi và en đủ khóa và không có chuỗi rỗng. | Cổng i18n đỏ khi thiếu khóa hoặc bản dịch rỗng. |
| **REQ-CMS-08** | Nâng cấp schema có bước lên và bước lùi. | Migration thêm cột locale chạy được hai chiều trên bản ghi cũ. |
| **REQ-CMS-09** | Mọi thao tác ghi kiểm tra năng lực trước khi vào lõi. | Người không có quyền nhận từ chối và không ghi dữ liệu. |
