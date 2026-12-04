# Mẫu: AISDO xử lý yêu cầu làm CMS

Yêu cầu đưa vào AISDO, nguyên văn:

> Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en

Dự án trên máy chạy thử: `cms_song_ngu`, kịch bản xây mới, stack đã chọn là **Python**. Máy không có engine sinh mã (Antigravity báo không khả dụng). Phần AISDO làm được thì làm qua API. Phần cần mô hình thì ghi rõ là làm tay.

## AISDO làm tự động

- Tạo dự án từ câu yêu cầu và dựng hồ sơ giai đoạn 01–04, phân hệ, hợp đồng gốc.
- `apply_cms_blueprint` với `stacks=python`: mười một phân hệ CMS, chín `REQ-CMS` có nghiệm thu, quyết định hook/locale/stack, catalog `vi`/`en`, `docs/CMS.md`.
- Bảng phân tích trước code. Ban đầu chặn bởi `DEC-02` và `LEDGER-RISK`.
- Ghi rủi ro vào sổ (`add_risk`) và chốt quyết định lát đầu (`resolve_analysis_item`). Sau đó bảng báo **sẵn sàng vào giai đoạn code**.
- `run_product_gates`: Python xanh cả bảy mục (profile lệnh, tài liệu, i18n, hợp đồng).
- Lịch quý `RT-01`, gắn `MS-01` và `MS-02`, đóng băng, rồi `ship_release_train` đặt phiên bản `v1.0.0`.
- Chạy `tests/test_cms.py` trong sandbox. Kết quả: **6 tests, OK**, exit 0. Log nằm ở `aisdo/test-run.json`.

## Chạy lại giai đoạn tài liệu bằng engine

Máy có model thì đặt `AISDO_AI_ENGINE=openai_compat`, `AISDO_OPENAI_BASE_URL`, `AISDO_OPENAI_MODEL`, `AISDO_OPENAI_API_KEY`, và `AISDO_GATE_PIN` trước khi ký cổng. Cách đặt biến: [docs/cau-hinh-engine.md](../../docs/cau-hinh-engine.md).

Không có model thì `AISDO_AI_ENGINE=fake`. Engine giả không gọi mạng. `POST /stages/1/run` hoàn thành hồ sơ cố định. Cổng sản phẩm, sau khi mã trong `code/` nằm trong workspace, chạy pytest nếu có, không thì unittest. Không có `phpunit`, `eslint` hoặc `tsc` thì cổng đó là `SKIPPED` kèm lý do.

## Phải làm tay

- `POST /stages/1/run` trả 503 `AI_ENGINE_UNAVAILABLE`. Giai đoạn 05 cũng không chạy vì intake vừa bị đánh dấu thất bại và vì không có engine để sinh mã.
- Mã CMS Python trong `code/` được viết tay, rồi ghi vào workspace bằng `PUT /api/projects/{id}/workspace/file`, đúng API người dùng sửa file khi agent không chạy.
- Hồ sơ giai đoạn 01–04 được giữ bằng sửa trực tiếp (`PUT /stages/{id}/content`) thay vì để mô hình viết lại.
- `POST /gates/gate_1/decision` trả 401: máy chủ không cấu hình `AISDO_GATE_PIN` hay TOTP. Không bịa mã cổng.

Việc còn để sau vẫn nằm trên bảng phân tích: trình soạn khối, kho plugin có chữ ký, nhiều site, chạy phpunit/eslint thật, biến đổi ảnh, nhập site WordPress.

## Chạy CMS

```bash
cd code
PYTHONPATH=. python -m cms
```

Mở http://127.0.0.1:8765/?locale=vi hoặc `?locale=en`.

Tạo bài, gửi header `X-User: editor`:

```bash
curl -s -H 'X-User: editor' -H 'Content-Type: application/json' \
  -d '{"type":"post","locale":"vi","title":"Xin chào","body":"Nội dung"}' \
  http://127.0.0.1:8765/cms/v1/posts
```

Kiểm thử lại trên máy:

```bash
cd code
PYTHONPATH=. python -m unittest discover -s tests -t . -p 'test_*.py' -v
```

## Trong thư mục này

- `code/` — mã và test đã ghi vào workspace.
- `docs/` — hồ sơ AISDO: intake, PRD, kiến trúc, kế hoạch, `CMS.md`, quyết định Wayfinder.
- `aisdo/` — nhật ký các lệnh API, bảng phân tích, báo cáo tiến độ, log test.
