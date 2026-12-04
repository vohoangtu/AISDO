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

## Bộ nhớ có phân rã

Ký ức không bị ghim mãi. Episode (kinh nghiệm, fact mã, ghi chú ticket đang mở) có cường độ. Mỗi lần đóng giai đoạn hoặc `sync_from_workspace`, cường độ nhân với hệ số phân rã. Dưới sàn thì tắt. Khi sổ episode đạt ngưỡng, mục mạnh nhất thành gist (`MENTAL_MODEL`) và các mục còn lại bị hấp thụ (nhân hệ số nhỏ hơn), không giữ nguyên lực. Gist cũng phai nếu không có episode mới cùng thẻ hoặc cùng nguyên nhân.

Quyết định `ACCEPTED` và bài học Stage 09 đi theo cường độ này. Stage 09 chỉ ghi kiến trúc khi có bằng chứng `commit` / `test` / `trace`. Cùng một nội dung không ghi thêm dòng. Cảnh báo lặp chỉ hạ cường độ. Từ chối HITL (`reject_ticket`) hạ cường độ, không xóa ticket. Đo đạc bác một quyết định hoặc fact thì ghi `EXPERIENCE` với `caused_by` và `supersedes_ref` trỏ `DEC-xx` hoặc `FACT-xx`, rồi tắt mục cũ.

Brief mỗi giai đoạn có một khối quy tắc công ty (tiếng Việt, không hosted, không file `AGENTS.md` / `CLAUDE.md` / `.cursorrules` trong repo khách, cổng ký bởi người). Nếu dự án chép lệch, brief báo lệch. Fact xếp theo số bước trên đồ thị mã từ file đang làm. Fact không được `refresh_code_graph` xác nhận sẽ phân rã; mất điểm neo thì stale ngay. `built_from_commit` khác HEAD thì brief báo đồ thị cũ hơn code. Khi quá dài, brief bỏ cột mốc `DONE` và câu đã trả lời trước, không cắt cụt đuôi.

Snapshot chỉ giữ `memory_index` (id, gist, cường độ). Gộp sổ hai phía là union theo id, lấy cường độ cao hơn, rồi cắt theo trần. Không bỏ im một phía.

Hằng số mặc định, đổi bằng biến môi trường:

| Biến | Mặc định | Ý nghĩa |
| :--- | :--- | :--- |
| `AISDO_MEMORY_DECAY` | 0.85 | Phân rã episode mỗi nhịp |
| `AISDO_MEMORY_GIST_DECAY` | 0.92 | Phân rã gist |
| `AISDO_MEMORY_FLOOR` | 0.02 | Sàn, dưới mức này thì tắt |
| `AISDO_MEMORY_PROMOTE_AT` | 64 | Đủ episode thì thăng gist |
| `AISDO_MEMORY_ABSORPTION` | 0.4 | Hệ số hấp thụ phần còn lại |
| `AISDO_MEMORY_CAP` | 256 | Trần sổ |
| `AISDO_MEMORY_FACT_TICKS` | 4 | Số nhịp không xác nhận thì fact phân rã thêm |
| `AISDO_MEMORY_BRIEF_CHARS` | 6000 | Trần brief |

## Khuếch tán gist trong công ty

Mặc định tắt. Dự án `privacy_mode` không gửi và không nhận. Bật trên cả hai phía, cùng `company_id`:

```json
{
  "action": "set_sharing",
  "payload": {
    "company_id": "acme",
    "allow_gist_diffusion": "true",
    "accept_company_gists": "true",
    "share_tags": "billing",
    "link_project_ids": "du_an_lien_quan"
  }
}
```

Rồi `diffuse_gists`. Hai dự án liên quan khi trùng thẻ, trùng tech stack, trùng tên repo, hoặc khai báo link. Mỗi bước nhảy nhân cường độ 0.5. Chỉ dòng gist được chép, không chép thân episode.

## Mẫu mục theo kịch bản

`get_sections_for_stage(stage, scenario)` thêm mục riêng: lộ trình nhiều tháng (xây mới), hành vi đang chạy và test bảo vệ (mã có sẵn), hiện trạng và strangler theo wave (tiếp quản). Các mục 9 giai đoạn gốc vẫn giữ.

## Cắt chuyển nhiều repo

`plan_cutover` gắn mỗi phân hệ với một wave và các ticket có `wave_id` trùng. Trước khi tách repo, mở **Chọn Phân Hệ Cắt Chuyển** trên dashboard: chọn phân hệ, gán wave, bấm xem trước danh sách file sẽ được tạo, rồi bấm xác nhận. API `POST /api/projects/{id}/cutover` nhận `subsystem_ids` và `wave_assignments`. `materialize=true` chỉ chạy khi `confirm=true` và danh sách phân hệ không rỗng. `GET /api/projects/{id}/cutover/preview` chỉ xem kế hoạch, không tạo repo.

## Team, rủi ro, bàn giao và lịch quý

Khi dự án chưa có thành viên, cổng duyệt vẫn nhận ba vai trò cũ `CTO`, `PM`, `ARCHITECT`. Sau khi có team, người ký phải đúng tên trong team, vai trò gửi lên phải trùng ghế, và ghế gắn phân hệ không được ký cổng toàn dự án. Thêm team bằng `add_team`, thêm người bằng `add_team_member` (`role`, `subsystem_id`). Chỉ CTO cấp dự án sửa team sau khi đã có thành viên.

Sổ rủi ro tách khỏi sổ nợ. `add_risk` nhận tiêu đề, xác suất, tác động (`LOW|MEDIUM|HIGH`), chủ, ngày rà `YYYY-MM-DD` và phương án giảm nhẹ. `update_risk` đổi trạng thái `OPEN|MITIGATING|ACCEPTED|CLOSED`. Rủi ro chưa đóng và quá ngày rà xuất hiện trong báo cáo tiến độ.

Đóng tiếp quản bằng `close_takeover`. AISDO ghi `docs/ENGAGEMENT/HANDOVER.md`: kiến trúc, quyết định, nợ, rủi ro, runbook giai đoạn 08, liên hệ team và câu hỏi mở.

Dự án xây mới có lịch quý. `add_release_train` nhận `quarter` dạng `2026-Q1`, phạm vi, `freeze_date` và phiên bản. `freeze_release_train` khóa phạm vi. `ship_release_train` ghi phiên bản của lịch lên dòng phát hành, và bị chặn khi còn vá nóng. Vá nóng mở trong lúc có lịch thì được gắn vào lịch đang đóng băng hoặc lịch kế tiếp.

Khi dự án đã có thành viên, thao tác toàn dự án cũng đối chiếu ghế. Chưa có thành viên thì các thao tác này vẫn mở, giống cổng duyệt cũ. Quyết định, khoảng trống, nợ và phiếu hiện trạng thuộc `CTO` hoặc `ARCHITECT`. Cột mốc, wave và lịch quý thuộc `CTO` hoặc `PM`. Vá nóng thuộc `CTO` hoặc `OPS`. Ghi kiểm tra tương đương thuộc `CTO` hoặc `QA`. Đóng tiếp quản thuộc `CTO`. Ghế gắn phân hệ không làm các thao tác này.

Lịch quý gắn cột mốc bằng `bind_release_train` với `milestone_ids` dạng `MS-01,MS-02`. Chỉ gắn khi lịch còn `PLANNED`. Mã phải là cột mốc đang có trong hồ sơ. Sau ngày đóng băng, danh sách cột mốc đứng yên cùng phạm vi.

`GET /api/portfolio` gom mọi dự án: vá nóng đang mở, rủi ro quá hạn rà, cột mốc quá hạn và lịch quý quá ngày đóng băng. Màn **Toàn Công Ty** trên sidebar mở trang này, không cần chọn một dự án trước.

Màn **Vận Hành Dự Án** trên sidebar gọi các thao tác của một dự án. Ô người thao tác gửi đúng tên và vai trò trong ngoặc, ví dụ `Lan (PM)`.

## Bảng phân tích trước code

`GET /api/projects/{id}/analysis-board` là ma trận giai đoạn × loại việc cho phần trước khi lập trình: tiếp nhận, yêu cầu, kiến trúc, kế hoạch, và khám phá (mã có sẵn hoặc tiếp quản). Loại việc gồm câu hỏi, quyết định, nợ, rủi ro, yêu cầu, phụ thuộc và phát hiện. Mỗi ô đếm việc còn mở và số việc đang chặn. Mỗi việc có trạng thái, vai trò chủ, mức và cờ chặn.

Bảng đọc hồ sơ sống, không chép một sổ thứ hai. Câu hỏi chưa trả lời, quyết định chưa `ACCEPTED`, nợ `P0`, rủi ro quá hạn hoặc chưa có chủ, yêu cầu chưa có nghiệm thu trong kế hoạch, task thiếu tiêu chí hoặc phụ thuộc mã không tồn tại, checklist onboard chưa xong, phiếu hiện trạng chưa chấp nhận, và fact mã chưa có chủ đều hiện lên. Ma trận rủi ro chỉ nằm trong hồ sơ tiếp nhận mà chưa vào sổ rủi ro thì thành một việc chặn `LEDGER-RISK`.

`readiness.ready_for_code` là có khi không còn việc chặn. Danh sách `blockers` nêu đúng mã và tiêu đề. Việc này cũng vào báo cáo tiến độ và trang toàn công ty.

Thêm việc bằng `add_analysis_item` (`stage`, `kind`, `title`, `severity`, `blocking`). Giao bằng `assign_analysis_item` (`id`, `owner_role`). Giải quyết bằng `resolve_analysis_item` (`id`, `resolution`): câu hỏi được trả lời, quyết định chuyển `ACCEPTED`, nợ và rủi ro đóng, onboard xong, phiếu hiện trạng được chấp nhận, tiêu chí nghiệm thu ghi vào task, phụ thuộc hỏng bị gỡ. Khi đã có thành viên, thêm và giải quyết thuộc `CTO`, `PM` hoặc `ARCHITECT`; giao việc thuộc `CTO` hoặc `PM`. Ghế gắn phân hệ không làm các thao tác này. Chưa có thành viên thì vẫn mở.

Màn **Bảng Phân Tích Trước Code** trên sidebar mở ma trận này.

## CMS nhiều ngôn ngữ

`apply_cms_blueprint` gắn mười một phân hệ, hợp đồng hook và REST, catalog `vi`/`en`, và profile lệnh cho `php`, `typescript`, `python`. `run_product_gates` chấm i18n, hợp đồng và profile. `ship_release_train` dừng khi còn kiểm tra chưa xanh. Cách tạo một dự án CMS: [du-an-cms.md](du-an-cms.md). Cấu hình engine và `AISDO_GATE_PIN`: [cau-hinh-engine.md](cau-hinh-engine.md). Màn **Dự Án CMS** trên sidebar gọi các thao tác này. Việc chưa làm (chạy toolchain thật, trình soạn khối, kho plugin) nằm trên bảng phân tích.

## Báo cáo tiến độ, vá nóng và kiểm tra tương đương

`GET /api/projects/{id}/status-report` là một trang cho quản lý: giai đoạn, cổng, phiên bản, cột mốc quá hạn, câu hỏi, nợ, khoảng trống, frontier và wave đang mở. Cùng nội dung được ghi vào hồ sơ sống mỗi lần lưu bối cảnh.

Vá nóng nằm trên dòng phát hành của chính dự án, không nhảy thẳng tới Gate 3. `open_hotfix` mở một vá (`HF-01`) và chặn vá thứ hai khi vá trước còn mở. `close_hotfix` bắt buộc ghi cách đóng, đưa kênh về `main` và tăng số vá: `v1.0.0` thành `v1.0.1`.

Với mã có sẵn và tiếp quản, `add_parity_check` ghi một hành vi cần giữ, kèm bằng chứng và wave. `record_parity` so sánh kết quả trước và sau: giống nhau là `MATCH`, khác là `DIFF`. Wave tiếp quản chỉ đóng `DONE` khi mọi kiểm tra bắt buộc của wave đó đã `MATCH`.

## Leiden và comment GitHub

Khi máy đã cài `graphifyy`, wiki trong `graphify-out/wiki` là cộng đồng Leiden. Đồ thị lớn hơn ngưỡng `AISDO_LEIDEN_BATCH_NODES` (mặc định 48 nút) được chia theo gói cấp một, rồi thành phần liên thông, rồi từng khúc cố định. Mỗi lô chạy Leiden riêng và kết quả được khâu lại theo thứ tự ổn định. Một lô lỗi thì cả wiki quay về từng file. Chưa cài Graphify thì wiki theo file. `sync_tracker_comments` kéo comment issue về: dòng bắt đầu `RESOLUTION:` đóng ticket, comment khác vào ghi chú. Id đã thấy thì bỏ qua. HTTP 429 thì dừng. Không có token thì ở tracker cục bộ.
