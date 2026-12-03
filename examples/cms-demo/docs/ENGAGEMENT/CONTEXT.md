# BỐI CẢNH KỊCH BẢN BÀN GIAO — CMS Song Ngu

- **Kịch bản:** Xây mới dài hạn (`greenfield`)
- **Loại SDLC:** `enterprise`
- **Tech stack đã chọn:** `python-fastapi`
- **Cập nhật:** `2026-12-03T17:01:36.927402`

Dùng khi công ty bắt đầu một sản phẩm chưa có mã nguồn. AISDO mở workspace trống, đi đủ 9 giai đoạn và lưu ADR cùng cột mốc để đội còn đọc lại sau nhiều tháng.

## Cách đi 9 giai đoạn trong kịch bản này

1. Phân tích bài toán mới, phạm vi nhiều tháng, giả định và rủi ro. Chưa có mã nguồn để bám.
2. PRD theo từng cột mốc có thể phát hành. Sprint đầu chỉ nhận lát cắt dọc nhỏ nhất của tầm nhìn.
3. Mỗi ADR ghi bối cảnh, phương án đã xét, quyết định và hệ quả trong nhiều tháng. Giữ tech stack đã chốt.
4. WBS gắn với MS-01 đến MS-04. Việc của sprint hiện tại tách khỏi lộ trình các tháng sau.
5. Lập trình đúng lát cắt của cột mốc đang mở, kèm unit test.
6. Kiểm thử theo cột mốc đang mở và các invariant đã chốt.
7. Hồ sơ phát hành ghi phiên bản, checksum và cách rollback của lát cắt này.
8. Runbook vận hành cho lát cắt vừa phát hành, để chu kỳ sau còn đọc lại.
9. Tổng kết quyết định còn hiệu lực, cột mốc đã xong và bài học đưa vào hồ sơ sống.

## Quyết định còn lưu

| Mã | Trạng thái | Tiêu đề | Quyết định |
| --- | --- | --- | --- |
| DEC-001 | ACCEPTED | Chọn kịch bản xây mới dài hạn | Đi đủ 9 giai đoạn trên workspace trống. Giữ ADR và cột mốc MS-01 đến MS-04 suốt vòng đời. |
| DEC-02 | ACCEPTED | Lát cắt nào đi trước? | Lát đầu là CMS-W0: lõi, người dùng và kiểm năng lực, rồi mới nội dung song ngữ. |
| DEC-03 | ACCEPTED | Mở rộng bằng hook, không sửa lõi | Plugin chỉ nhận cms_content_save. Đổi lõi là việc của CMS-W0. |
| DEC-04 | ACCEPTED | Nội dung mang locale | Mỗi bản bài thuộc một locale. REST bắt buộc tham số locale. |
| DEC-05 | ACCEPTED | Ba stack dùng chung hợp đồng | PHP, TypeScript và Python cùng fixture hook và REST. |

## Lộ trình và cột mốc

| Mã | Trạng thái | Cột mốc | Neo giai đoạn | Kết quả cần có |
| --- | --- | --- | --- | --- |
| MS-01 | PLANNED | Chốt Intake và PRD | 2 | Gate 1 đã ký, phạm vi lát cắt đầu đã khóa. |
| MS-02 | PLANNED | Chốt kiến trúc và ADR | 3 | Gate 2 đã ký, các quyết định kiến trúc còn hiệu lực. |
| MS-03 | PLANNED | Lát cắt dọc đầu tiên | 5 | Một luồng nghiệp vụ chạy được trong workspace, có unit test. |
| MS-04 | PLANNED | Phát hành vận hành | 7 | Gate 3 đã ký và runbook của lát cắt này đã lưu. |

## Câu hỏi mở

_Chưa có bản ghi._

## Ghi chú đội dự án

<!-- aisdo:notes -->
Ghi quyết định kiến trúc vào DEC và cập nhật trạng thái cột mốc khi Gate tương ứng được ký.
<!-- /aisdo:notes -->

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


## Báo cáo tiến độ

- **Tóm tắt:** Đang ở 02 Discovery & PRD, phát hành v1.0.0.
- **Kịch bản:** `greenfield`
- **Giai đoạn:** 02 Discovery & PRD
- **Phát hành:** `v1.0.0` kênh `main`
- **Vá nóng đang mở:** `—`
- **Cổng:** gate_1 PENDING, gate_2 PENDING, gate_3 PENDING
- **Cột mốc quá hạn:** không
- **Câu hỏi mở:** 0
- **Nợ đang mở:** 0
- **Khoảng trống đang mở:** 0
- **Kiểm tra tương đương chưa khớp:** 0
- **Frontier:** 0
- **Wave đang mở:** `—`
- **Rủi ro quá hạn rà:** không
- **Release train kế:** `—`
- **Cột mốc của lịch kế:** —
- **Sẵn sàng vào code:** có
- **Việc chặn trước code:** không
- **Cổng sản phẩm:** xanh

---

AISDO sinh lại file này từ `project_context` mỗi lần lưu bối cảnh. Sửa trên dashboard để còn giữ trong cơ sở dữ liệu.
