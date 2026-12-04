# Cấu hình engine AI và cổng ký duyệt

Giai đoạn tài liệu và giai đoạn code gọi engine đang chọn. Nếu engine không sẵn sàng, `POST /api/projects/{id}/stages/1/run` trả 503 và giao diện ghi rõ đang thiếu gì.

## Chọn engine

Đặt một trong các giá trị sau cho `AISDO_AI_ENGINE`:

| Giá trị | Ý nghĩa |
| :--- | :--- |
| `antigravity` | CLI Antigravity đã cài. Có thể trỏ binary bằng `AISDO_ANTIGRAVITY_BIN`. |
| `openai_compat` | API tương thích OpenAI (`/chat/completions`). |
| `fake` | Engine giả, không gọi mạng. Dùng cho test và diễn tập trên CI. |

Không đặt biến thì AISDO giữ engine đã lưu trong cấu hình máy, mặc định là Antigravity.

## OpenAI-compatible

```bash
export AISDO_AI_ENGINE=openai_compat
export AISDO_OPENAI_BASE_URL=https://api.example.com/v1
export AISDO_OPENAI_MODEL=ten-model
export AISDO_OPENAI_API_KEY=dat-trong-moi-truong
```

Endpoint không phải máy cục bộ phải dùng HTTPS. Khóa không ghi vào git và không trả về trong `/api/settings/engine`. `OPENAI_BASE_URL`, `OPENAI_MODEL` và `OPENAI_API_KEY` cũng được đọc nếu biến `AISDO_` tương ứng chưa đặt.

Sau khi chạy máy chủ, dòng trạng thái trên sidebar và `GET /api/settings/engine` nói engine nào đang dùng và còn thiếu base URL, model, API key hay binary.

## Cổng ký duyệt

```bash
export AISDO_GATE_PIN=mot-ma-ban-tu-chon
```

Không có `AISDO_GATE_PIN` hoặc `AISDO_TOTP_SECRET` thì ký Gate 1 trả 401. Không có mã mặc định.

## Diễn tập CMS bằng engine giả

Trong CI và máy không có model, dùng engine giả rồi chạy cổng sản phẩm trên mã mẫu:

```bash
export AISDO_AI_ENGINE=fake
export AISDO_COOKIE_SECURE=0
uvicorn app.main:app --host 127.0.0.1 --port 8900
```

Tạo dự án xây mới với yêu cầu CMS, gọi `apply_cms_blueprint` với `stacks=python`, rồi `POST /api/projects/{id}/stages/1/run`. Engine giả trả hồ sơ cố định và điểm duyệt, không mở mạng.

Chép `examples/cms-demo/code/` vào workspace của dự án và gọi `run_product_gates`. Cổng test Python chạy `pytest` nếu máy có pytest, không thì `unittest`. Mẫu CMS có 6 test. Không có file test thì trạng thái là `SKIPPED` kèm lý do, không tính là thất bại. `phpunit` thiếu thì stack PHP là `SKIPPED`. `eslint` hoặc `tsc` thiếu thì stack TypeScript là `SKIPPED`. Lệnh thoát khác 0 là `FAIL` và chặn `ship_release_train`.
