# CMS nhiều ngôn ngữ

Bản này do AISDO ghi vào workspace qua API sửa file, vì máy không có engine sinh mã. Ngôn ngữ lập trình là Python, chỉ thư viện chuẩn.

## Chạy

```bash
PYTHONPATH=. python -m cms
```

Mở http://127.0.0.1:8765/?locale=vi hoặc `?locale=en`.

REST, gửi header `X-User: editor` hoặc `admin`:

```bash
curl -s -H 'X-User: editor' -H 'Content-Type: application/json' \
  -d '{"type":"post","locale":"vi","title":"Xin chào","body":"Nội dung"}' \
  http://127.0.0.1:8765/cms/v1/posts
```

## Kiểm thử

```bash
PYTHONPATH=. python -m unittest discover -s tests -t . -p 'test_*.py' -v
```

Catalog có `vi` và `en` cho `cms.save`, `cms.publish`, `cms.media.upload`. Editor được xuất bản nhưng không được cài plugin. Hook `cms_content_save` bắt buộc `post_id`, `locale`, `status`.
