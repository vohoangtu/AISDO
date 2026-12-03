# CMS nhiều ngôn ngữ

Khung này tách một sản phẩm cỡ WordPress thành phân hệ, hợp đồng và catalog.
Lệnh PHP, TypeScript và Python được khóa theo profile. Chạy phpunit, phpstan và eslint trong sandbox vẫn là việc tồn đọng.

## Phân hệ

- `cms_core` Lõi CMS: Vòng đời cài đặt, cấu hình và phiên bản schema.
- `cms_content` Nội dung: Bài viết, trang, trạng thái và bản theo ngôn ngữ.
- `cms_media` Phương tiện: Tệp, ảnh và quyền truy cập thư viện.
- `cms_users` Người dùng và quyền: Tài khoản, vai trò và năng lực.
- `cms_plugins` Plugin và hook: Điểm nối do_action và apply_filters, không sửa lõi.
- `cms_themes` Giao diện: Template và vùng hiển thị, không chứa nghiệp vụ.
- `cms_admin` Trang quản trị: Màn hình soạn thảo và cài đặt.
- `cms_rest` REST API: API công khai cho nội dung và phương tiện.
- `cms_i18n` Đa ngôn ngữ: Catalog bản dịch và ngôn ngữ đang bật.
- `cms_upgrade` Nâng cấp: Migration schema giữa các phiên bản.
- `cms_security` An ninh: Kiểm năng lực, thoát đầu ra và phiên đăng nhập.

## Ngôn ngữ

- `vi`
- `en`

## Stack

- `python` test `python -m unittest discover -s tests -p test_*.py` lint `python -m compileall -q .` typecheck `python -m compileall -q .`

## Cổng chất lượng

- Sẵn sàng phát hành: có

## Việc để sau

- Trình soạn khối trực quan kiểu block editor.
- Kho plugin có chữ ký và cô lập tiến trình.
- Nhiều site trên một lần cài.
- Chạy phpunit, phpstan và eslint thật trong sandbox.
- Biến đổi ảnh và CDN cho thư viện phương tiện.
- Nhập dữ liệu từ một site WordPress có sẵn.
