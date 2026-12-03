# Ba kịch bản bàn giao

AISDO giữ nguyên quy trình 9 giai đoạn và ba cổng phê duyệt. `project_type` vẫn là độ chặt của SDLC (`enterprise`, `standard_agile`, `hotfix`, `maintenance`). `delivery_scenario` cho biết công ty đang bước vào việc theo cách nào.

Hồ sơ sống của mỗi dự án nằm ở `docs/ENGAGEMENT/CONTEXT.md` trong workspace và trong trường `project_context` của dự án. Mỗi lần lưu trên dashboard, AISDO ghi lại file này và một sự kiện `ENGAGEMENT_CONTEXT_UPDATED` trên chuỗi audit.

## 1. Xây mới dài hạn — `greenfield`

Dùng khi sản phẩm chưa có mã nguồn và sẽ chạy nhiều tháng.

- Để trống đường dẫn Git. AISDO tạo workspace trống.
- Bốn cột mốc **MS-01 → MS-04** vẫn là mốc cổng. Bản đồ quyết định (Wayfinder) mới là nơi giữ câu hỏi: một map, các ticket con, frontier, mục **Not yet specified** và **Out of scope**.
- Mỗi quyết định nằm đúng một ticket. Map chỉ ghi một dòng tóm tắt và đường dẫn tới ticket.
- Ticket có loại `research` (AFK), `prototype` (HITL), `grilling` (HITL), `task` (HITL hoặc AFK). Ticket HITL chỉ đóng khi người xác nhận.
- Stage 03 nối ADR bằng `link_adr`: mã `ADR-01` gắn vào ticket, prompt kiến trúc nhắc đúng ticket đó.

## 2. Phát triển tiếp mã có sẵn — `brownfield`

Dùng khi hệ thống đang chạy và công ty phải thêm tính năng trên đúng repository đó.

- Nhập đúng gốc Git repository. Có thể bật in-place nếu muốn làm trực tiếp trên thư mục gốc.
- AISDO đọc codebase bằng Graphify cục bộ (`pip install graphifyy`, lệnh `graphify`), chỉ AST và call graph. Không gọi graphify.com. Trích xuất tài liệu hoặc ảnh bằng LLM phải bật `allow_llm` trên `refresh_code_graph`; AISDO không tự gọi mô hình hosted.
- Khi chưa cài graphifyy, hệ thống hạ xuống kiểm kê tên file và không đọc nội dung. Bản sao vào workspace cô lập vẫn giới hạn 20 file Python.
- `impact` trả về file và test mà một symbol chạm tới. Fact gắn vào file hoặc nút đồ thị được đánh dấu stale khi điểm neo biến mất.
- Checklist **OB-01 → OB-04**: khóa baseline, đọc ranh giới module, ghi hành vi cũ, rồi mới thêm tính năng sau test bảo vệ.
- Câu hỏi mở **Q-01** và **Q-02** giữ những gì chưa được phép đổi và lệnh test đội đang dùng.
- Khi gọi API mà không gửi `delivery_scenario` nhưng có đường dẫn repo, AISDO chọn `brownfield` để giữ tương thích với luồng import cũ.

## 3. Tiếp quản dự án dở dang — `migration`

Dùng khi nhận việc giữa chừng từ đội khác hoặc phải đổi stack mà hệ thống cũ vẫn sống.

- Cần gốc Git của phần việc hiện tại. Stack đích là tech stack đã chọn lúc tạo dự án. Stack nguồn nhập riêng, để trống thì ghi `chưa xác định`.
- Phiếu hiện trạng bắt đầu ở `DRAFT`. Ghi chú bàn giao từ đội trước nằm trong phiếu.
- Bốn wave **WAVE-0 → WAVE-3** vẫn là lát thực thi. Bản đồ quyết định giữ câu hỏi của cuộc tiếp quản. Stage 05 từ chối task gắn `cutover_wave` khác wave đang mở (task không gắn wave vẫn chạy, để tương thích backlog cũ).
- Sổ khoảng trống (`GAP`) và sổ nợ (`DEBT`) dùng cho kịch bản này và cho `brownfield`. Dự án xây mới ghi câu hỏi mở hoặc quyết định.

## Cách dùng trên dashboard

1. **Dự Án Mới** → chọn **Kịch Bản Bàn Giao**. Ô repository chỉ mở với mã có sẵn và tiếp quản.
2. Mở **Kịch Bản & Bối Cảnh** trên sidebar để xem cách đi 9 giai đoạn, đổi trạng thái cột mốc, ghi quyết định, gap, nợ và wave.
3. Chạy Stage 01 trở đi như mọi dự án khác. Prompt chỉ nhận lát cần cho giai đoạn đó: đích bản đồ, frontier, gist quyết định đã đóng, cột mốc quá hạn, wave đang mở, và vài fact mã còn hiệu lực.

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

Các `action` hợp lệ gồm các thao tác cũ (`add_decision`, `update_milestone`, `add_gap`, `update_wave`, …) và:

- `add_ticket`, `claim_ticket`, `resolve_ticket`, `link_adr`
- `add_fog`, `graduate_fog`, `add_out_of_scope`
- `set_issue_tracker` với `provider=local|github` và `github_repo=owner/name`
- `sync_from_workspace` đọc lại `docs/ENGAGEMENT/CONTEXT.md` và ticket markdown
- `refresh_code_graph` (`allow_llm`, `incremental`), `impact` (`focus`), `install_graph_hook`, `add_code_fact`

Payload chỉ nhận chuỗi. Token GitHub đọc từ `AISDO_GITHUB_TOKEN`, không lưu trong dự án. Không có token thì tracker GitHub được khai báo vẫn rơi về markdown cục bộ.

Sửa tay hồ sơ sống: đổi ghi chú trong `<!-- aisdo:notes -->`, sương mù trong `<!-- aisdo:fog -->`, việc ngoài phạm vi trong `<!-- aisdo:out-of-scope -->`, hoặc phần `## Resolution` của ticket đã đóng. Rồi gọi `sync_from_workspace`.

Bật Graphify:

```bash
pip install graphifyy
graphify hook install   # trong workspace, hoặc action install_graph_hook
```

Mặc định chỉ AST. `refresh_code_graph` với `allow_llm=true` giữ các cạnh `AMBIGUOUS` đã có trong `graphify-out/graph.json` do một lần chạy Graphify tại máy; AISDO không gửi mã nguồn đi.

## Việc để các vòng sau

- Mẫu mục tài liệu riêng cho từng kịch bản, thay vì phủ prompt lên 9 giai đoạn hiện có.
- Cắt chuyển nhiều repo bằng công cụ multi-repo sẵn có.
- Chạy cụm Leiden của Graphify khi gói đã cài, thay cho wiki theo file mà AISDO tự ghi.
- Đồng bộ hai chiều đầy đủ comment GitHub, không chỉ lúc đẩy bản đồ.
