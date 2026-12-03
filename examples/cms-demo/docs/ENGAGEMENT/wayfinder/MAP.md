# Bản đồ quyết định

## Destination

Một lát cắt vận hành được, với ADR và phạm vi đã khóa. Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en

## Notes

Kịch bản xây mới dài hạn. Quyết định nằm trong ticket. Cột mốc MS-01 đến MS-04 là mốc cổng, không thay bản đồ.

## Decisions so far

<!-- aisdo:decisions-so-far -->
- [Chọn kịch bản xây mới dài hạn](docs/ENGAGEMENT/wayfinder/tickets/DEC-001.md): Đi đủ 9 giai đoạn trên workspace trống. Giữ ADR và cột mốc MS-01 đến MS-04 suốt
- [Lát cắt nào đi trước?](docs/ENGAGEMENT/wayfinder/tickets/DEC-02.md): Lát đầu là CMS-W0: lõi, người dùng và kiểm năng lực, rồi mới nội dung song ngữ.
- [Mở rộng bằng hook, không sửa lõi](docs/ENGAGEMENT/wayfinder/tickets/DEC-03.md): Plugin chỉ nhận cms_content_save. Đổi lõi là việc của CMS-W0.
- [Nội dung mang locale](docs/ENGAGEMENT/wayfinder/tickets/DEC-04.md): Mỗi bản bài thuộc một locale. REST bắt buộc tham số locale.
- [Ba stack dùng chung hợp đồng](docs/ENGAGEMENT/wayfinder/tickets/DEC-05.md): PHP, TypeScript và Python cùng fixture hook và REST.
<!-- /aisdo:decisions-so-far -->

## Not yet specified

<!-- aisdo:fog -->
- FOG-01 | Những quyết định chỉ hiện ra sau khi lát cắt đầu được chốt.
<!-- /aisdo:fog -->

## Out of scope

<!-- aisdo:out-of-scope -->
- OOS-01 | Viết lại toàn bộ sản phẩm trong một lần cắt. | - | Đích của bản đồ là lát cắt và đường lùi, không phải một cuộc viết lại.
<!-- /aisdo:out-of-scope -->
