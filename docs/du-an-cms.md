# Làm một CMS nhiều ngôn ngữ

AISDO chưa thay một bản WordPress chạy được. Khung này cho một sản phẩm sống lâu, cỡ CMS, đi hết vòng: phân hệ, hợp đồng, catalog ngôn ngữ, và cổng chất lượng trước khi phát hành. PHP, TypeScript và Python dùng chung hợp đồng. Lệnh `phpunit`, `phpstan` và `eslint` được khóa trong profile. Chạy các lệnh đó trong sandbox vẫn là việc tồn đọng, ghi trên bảng phân tích.

## Tạo dự án

1. Tạo dự án **xây mới**, để trống repository. Stack lúc tạo chỉ là gợi ý. Ba stack thật nằm trong khung CMS.
2. Mở **Dự Án CMS** trên sidebar.
3. Giữ `php,typescript,python` và bấm **Áp dụng khung CMS**.
4. AISDO thêm mười một phân hệ: lõi, nội dung, phương tiện, người dùng, plugin, giao diện, quản trị, REST, đa ngôn ngữ, nâng cấp, an ninh.
5. Hai hợp đồng được ghi: hook `cms_content_save` (nội dung cung cấp, plugin tiêu thụ) và `GET /cms/v1/posts?locale=`.
6. Catalog có `vi` và `en` cho `cms.save`, `cms.publish`, `cms.media.upload`.
7. Hồ sơ yêu cầu và kế hoạch được nối thêm chín `REQ-CMS` có câu nghiệm thu. `docs/CMS.md` nằm trong workspace.
8. Bảng phân tích nhận các việc để sau, không chặn bước code: trình soạn khối, kho plugin có chữ ký, nhiều site, chạy toolchain thật, biến đổi ảnh, nhập site WordPress có sẵn.

Cùng việc qua API:

```json
{
  "action": "apply_cms_blueprint",
  "payload": {"stacks": "php,typescript,python"},
  "actor": "Fox (CTO)"
}
```

Đổi stack đang nhắm: `set_product_stacks` với `stacks` là danh sách `php`, `typescript`, `python`. Sửa một câu: `set_locale_string` với `locale`, `key`, `value`.

## Chạy cổng và phát hành

Bấm **Chạy cổng chất lượng** hoặc gửi `run_product_gates`. Mỗi stack phải xanh bảy kiểm tra: test, lint, typecheck, an ninh, tài liệu, i18n, hợp đồng.

- i18n đỏ khi thiếu `vi` hoặc `en`, thiếu khóa, hoặc bản dịch rỗng. Chuỗi `t("khoa")` trong nguồn cũng phải có bản.
- Hợp đồng đỏ khi fixture thiếu trường bắt buộc, locale không được bật, hook không có tên, hoặc REST mất đường dẫn.
- Bốn kiểm tra lệnh xanh khi profile đúng lệnh đã khóa, chưa phải khi phpunit chạy thật.

`ship_release_train` từ chối nếu còn kiểm tra chưa xanh. Sửa bản dịch xong phải chạy lại cổng. Việc này cũng hiện trong báo cáo tiến độ.

Khi dự án đã có thành viên: áp dụng khung thuộc `CTO` hoặc `ARCHITECT`, đổi stack thuộc `CTO` hoặc `PM`, sửa câu dịch thuộc `CTO`, `PM` hoặc `ARCHITECT`, chạy cổng thuộc `CTO` hoặc `QA`.

## Còn thiếu để thành sản phẩm hoàn hảo

- Chưa có mã CMS chạy được ở ba ngôn ngữ lập trình.
- Chưa chạy phpunit, phpstan, eslint trong sandbox.
- Chưa có trình soạn khối, kho plugin, nhiều site, biến đổi ảnh, hay nhập WordPress.
- Chưa có wave thực thi cắt mã theo `CMS-W0` đến `CMS-W3`. Các wave mới là thứ tự làm, chưa phải cổng cắt chuyển.
