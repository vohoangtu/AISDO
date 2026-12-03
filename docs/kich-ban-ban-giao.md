# Ba kịch bản bàn giao

AISDO giữ nguyên quy trình 9 giai đoạn và ba cổng phê duyệt. `project_type` vẫn là độ chặt của SDLC (`enterprise`, `standard_agile`, `hotfix`, `maintenance`). `delivery_scenario` cho biết công ty đang bước vào việc theo cách nào.

Hồ sơ sống của mỗi dự án nằm ở `docs/ENGAGEMENT/CONTEXT.md` trong workspace và trong trường `project_context` của dự án. Mỗi lần lưu trên dashboard, AISDO ghi lại file này và một sự kiện `ENGAGEMENT_CONTEXT_UPDATED` trên chuỗi audit.

## 1. Xây mới dài hạn — `greenfield`

Dùng khi sản phẩm chưa có mã nguồn và sẽ chạy nhiều tháng.

- Để trống đường dẫn Git. AISDO tạo workspace trống.
- Bốn cột mốc sẵn: **MS-01** chốt PRD, **MS-02** chốt kiến trúc, **MS-03** lát cắt dọc đầu tiên, **MS-04** phát hành vận hành.
- Quyết định **DEC-001** ghi việc đi đủ 9 giai đoạn. Các ADR sau này thêm bằng nút **Ghi quyết định**.
- Stage 01–04 nhận khối bối cảnh này trong prompt, nên PRD và WBS bám cột mốc thay vì nhồi cả tầm nhìn vào sprint 1.

## 2. Phát triển tiếp mã có sẵn — `brownfield`

Dùng khi hệ thống đang chạy và công ty phải thêm tính năng trên đúng repository đó.

- Nhập đúng gốc Git repository. Có thể bật in-place nếu muốn làm trực tiếp trên thư mục gốc.
- AISDO nhập tối đa 20 module Python vào workspace cách ly (hành vi sẵn có) và kiểm kê tên file của cả cây, không đọc nội dung file, không đi theo symlink.
- Checklist **OB-01 → OB-04**: khóa baseline, đọc ranh giới module, ghi hành vi cũ, rồi mới thêm tính năng sau test bảo vệ.
- Câu hỏi mở **Q-01** và **Q-02** giữ những gì chưa được phép đổi và lệnh test đội đang dùng.
- Khi gọi API mà không gửi `delivery_scenario` nhưng có đường dẫn repo, AISDO chọn `brownfield` để giữ tương thích với luồng import cũ.

## 3. Tiếp quản dự án dở dang — `migration`

Dùng khi nhận việc giữa chừng từ đội khác hoặc phải đổi stack mà hệ thống cũ vẫn sống.

- Cần gốc Git của phần việc hiện tại. Stack đích là tech stack đã chọn lúc tạo dự án. Stack nguồn nhập riêng, để trống thì ghi `chưa xác định`.
- Phiếu hiện trạng bắt đầu ở `DRAFT`. Ghi chú bàn giao từ đội trước nằm trong phiếu.
- Bốn wave: **WAVE-0** kiểm kê, **WAVE-1** façade tương thích, **WAVE-2** cắt một lát dọc, **WAVE-3** rút stack cũ. Wave sau chờ tiêu chí thoát của wave trước.
- Sổ khoảng trống (`GAP`) và sổ nợ (`DEBT`) dùng cho kịch bản này và cho `brownfield`. Dự án xây mới ghi câu hỏi mở hoặc quyết định.

## Cách dùng trên dashboard

1. **Dự Án Mới** → chọn **Kịch Bản Bàn Giao**. Ô repository chỉ mở với mã có sẵn và tiếp quản.
2. Mở **Kịch Bản & Bối Cảnh** trên sidebar để xem cách đi 9 giai đoạn, đổi trạng thái cột mốc, ghi quyết định, gap, nợ và wave.
3. Chạy Stage 01 trở đi như mọi dự án khác. Prompt của Stage 01–04 và lần sửa theo góp ý mang theo hồ sơ sống.

## API

```http
GET  /api/delivery-scenarios
GET  /api/projects/{id}/engagement
POST /api/projects/{id}/engagement
```

Tạo dự án (`POST /api/projects`) nhận thêm `delivery_scenario`, `source_stack`, `takeover_notes`.

Cập nhật bối cảnh gửi JSON:

```json
{
  "action": "add_decision",
  "payload": {
    "title": "Giữ PostgreSQL",
    "decision": "Dữ liệu giao dịch ở PostgreSQL hiện tại đến hết WAVE-2.",
    "status": "ACCEPTED"
  },
  "actor": "Fox (CTO)"
}
```

Các `action` hợp lệ: `add_decision`, `update_decision`, `add_milestone`, `update_milestone`, `add_question`, `update_question`, `set_notes`, `update_onboarding`, `add_gap`, `update_gap`, `add_debt`, `update_debt`, `update_wave`, `set_assessment`.

Payload chỉ nhận chuỗi. Mã bản ghi do máy chủ cấp (`DEC-02`, `GAP-01`, `WAVE-0`, …).

## Việc để các vòng sau

- Đọc lại sửa tay trên `docs/ENGAGEMENT/CONTEXT.md` vào `project_context`.
- Phân tích cây mã đa ngôn ngữ, vượt mức nhập 20 file Python.
- Chặn Stage 05 khi task nằm ngoài wave đang mở.
- Mẫu mục tài liệu riêng cho từng kịch bản, thay vì chỉ phủ prompt lên 9 giai đoạn hiện có.
- Nhắc rà cột mốc khi một mốc quá hạn, và nối ADR Stage 03 với bản ghi `DEC`.
- Cắt chuyển nhiều repo bằng công cụ multi-repo sẵn có.
