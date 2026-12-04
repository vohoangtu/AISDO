# AISDO Enterprise Platform — Company Production Edition

**AISDO (AI-Driven Software Development Orchestrator)** là nền tảng quản trị vòng đời phát triển phần mềm (SDLC) đầu cuối gồm 9 giai đoạn chuẩn mực doanh nghiệp. Hệ thống tích hợp các AI Agents chuyên trách (PM, Architect, Senior Dev, QA Lead, DevOps Runner) làm việc cộng tác dưới sự kiểm soát và phê duyệt bắt buộc của con người thông qua các Cổng Kiểm Soát Mật Mã (Human-in-the-loop Gates).

---

## 🌟 Tính Năng Nổi Bật

- **Quy trình 9 Giai đoạn SDLC Chuẩn hóa:**
  1. `01 Concept` — Đề xuất ý tưởng & Định hướng giải pháp (PM Alice)
  2. `02 PRD` — Đặc tả yêu cầu kỹ thuật & BDD User Stories (PM Alice)
  3. `03 Architecture` — Thiết kế kiến trúc, CSDL & API Contracts (Architect Bob)
  4. `04 WBS Plan` — Phân rã công việc WBS & Lập kế hoạch Sprint (PM/Tech Lead)
  5. `05 Dev` — Lập trình mã nguồn thật vào Workspace cô lập (Senior Dev Alex)
  6. `06 QA & Security` — Kiểm thử tự động & Quét tĩnh SAST/Secret (QA Lead Charlie)
  7. `07 Release` — Đóng gói Artifacts đã xác thực SHA-256 (Release Manager)
  8. `08 Ops & Monitor` — Vận hành, Giám sát SLA & Kịch bản ứng phó sự cố (DevOps David)
  9. `09 Close & Learn` — Nghiệm thu, AST Codemap & Tổng kết tri thức (PM & Team)

- **Ba kịch bản bàn giao** (độc lập với loại SDLC Enterprise / Agile / Hotfix / Maintenance):
  1. **Xây mới dài hạn (`greenfield`)** — sản phẩm lớn làm từ workspace trống, giữ ADR và cột mốc MS-01 → MS-04 trong nhiều tháng.
  2. **Phát triển tiếp mã có sẵn (`brownfield`)** — vào Git repository đang chạy, chụp baseline, onboard, rồi thêm tính năng sau test bảo vệ.
  3. **Tiếp quản dự án dở dang (`migration`)** — đánh giá hiện trạng, khoảng trống, nợ kỹ thuật và cắt chuyển theo WAVE-0 → WAVE-3.

  Hồ sơ sống nằm ở `docs/ENGAGEMENT/CONTEXT.md`. Xây mới và tiếp quản dùng bản đồ Wayfinder, mẫu mục riêng, và cắt chuyển nhiều repo theo wave. Trước khi tách repo, dashboard cho chọn phân hệ, gán wave, xem trước file sẽ tạo và xác nhận. Báo cáo tiến độ cho quản lý nằm ở `GET /api/projects/{id}/status-report`, kể cả rủi ro quá hạn rà và lịch quý kế tiếp. Team gắn vai trò theo dự án hoặc phân hệ; khi đã có thành viên, cổng duyệt và các thao tác vận hành đối chiếu đúng người. `GET /api/portfolio` gom vá nóng, rủi ro quá hạn, lịch quý và việc chặn trước code của mọi dự án. `GET /api/projects/{id}/analysis-board` là bảng phân tích trước khi vào giai đoạn code. Khung CMS nhiều ngôn ngữ, hợp đồng hook/REST và cổng chất lượng theo PHP, TypeScript, Python nằm ở [docs/du-an-cms.md](docs/du-an-cms.md). Engine AI và mã cổng duyệt: [docs/cau-hinh-engine.md](docs/cau-hinh-engine.md). Lịch quý gắn cột mốc `MS-xx` trước ngày đóng băng. Vá nóng mở trên dòng phát hành hiện tại và đóng bằng cách tăng số vá. Tiếp quản chỉ đóng wave khi kiểm tra tương đương hành vi đã khớp, và `close_takeover` xuất `docs/ENGAGEMENT/HANDOVER.md`. Xây mới xếp lịch phát hành theo quý, khóa phạm vi ở ngày đóng băng, rồi gắn với phiên bản và vá nóng. Gist chỉ khuếch tán trong công ty khi dự án bật chia sẻ và không ở chế độ riêng tư. Graphify cục bộ vẽ cộng đồng Leiden theo lô khi đồ thị lớn; không có thì wiki theo file. Comment GitHub kéo về tracker, không có token thì giữ markdown. Hướng dẫn: [docs/kich-ban-ban-giao.md](docs/kich-ban-ban-giao.md).

- **Cổng Phê Duyệt An Toàn (Human-in-the-loop Gates):**
  - **Gate 1:** Phê duyệt PRD trước khi thiết kế kiến trúc.
  - **Gate 2:** Phê duyệt Kiến trúc trước khi phân rã task & viết mã.
  - **Gate 3:** Phê duyệt Phát hành sản phẩm với chữ ký số HMAC-SHA256 & mã PIN Gate.
- **Bảo Mật & Kiểm Toán Toàn Vẹn (Audit Trail):**
  - Chuỗi băm SHA-256 (Hash Chain) chống can thiệp dữ liệu lưu trong SQLite WAL.
  - Quét tĩnh mã nguồn AST SAST & phát hiện rò rỉ Secret (OWASP Top 10, Tokens, API Keys, Private Keys, SQL Injection, Command Injection).
- **Workspace Cô Lập & Tự Sửa Lỗi (Self-Healing):**
  - Sinh mã nguồn thật và unit test trong thư mục `workspaces/`.
  - Cơ chế tự vá lỗi mã nguồn khi test thất bại (Self-heal with traceback).
- **Giao Diện Trực Quan:**
  - Bảng điều khiển tích hợp Live Task IDE, sơ đồ quy trình Mermaid, Docs-as-Code register, so sánh thay đổi phiên bản (Version Diff), và theo dõi tiến trình Agent thời gian thực.

---

## 💻 Yêu Cầu Hệ Thống

- **Hệ điều hành:** Windows 10/11, Linux (Ubuntu, Debian, Fedora,...), hoặc macOS.
- **Python:** Phiên bản 3.10 trở lên (đã kiểm định và tương thích hoàn toàn trên Python 3.14).
- **Công cụ bổ trợ:** `git` và `tar`; trên Linux cần thêm `bubblewrap` và `prlimit` (`util-linux`) để chạy sandbox cho agent/test. Docker image cài sẵn các gói này.

---

## 🚀 Hướng Dẫn Khởi Chạy

### 1. Khởi chạy nhanh trên Windows

Dự án đã có sẵn các script tự động tạo môi trường ảo `.venv` và cài đặt thư viện cần thiết:

* **Cách 1: Sử dụng PowerShell (Khuyên dùng)**
  ```powershell
  .\start.ps1
  ```

* **Cách 2: Sử dụng Command Prompt (CMD)**
  ```cmd
  start.bat
  ```

### 2. Khởi chạy trên Linux / macOS

* Cấp quyền thực thi và chạy script:
  ```bash
  chmod +x start.sh
  ./start.sh
  ```

### 3. Khởi chạy thủ công (Mọi hệ điều hành)

Nếu muốn tự thiết lập từng bước:

```bash
# 1. Tạo môi trường ảo
python -m venv .venv

# 2. Kích hoạt môi trường ảo:
# Trên Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Trên Windows (CMD):
.\.venv\Scripts\activate.bat
# Trên Linux/macOS:
source .venv/bin/activate

# 3. Cài đặt các gói phụ thuộc
pip install -r requirements.txt

# 4. Chạy máy chủ Uvicorn
uvicorn app.main:app --host 127.0.0.1 --port 8900
```

---

## 🌐 Địa Chỉ Truy Cập

Khi máy chủ khởi động thành công:

| Dịch Vụ | Đường Dẫn URL | Mô Tả |
| :--- | :--- | :--- |
| **Web Dashboard** | [http://localhost:8900](http://localhost:8900) | Giao diện điều khiển AISDO Enterprise |
| **Health Check API** | [http://localhost:8900/api/health](http://localhost:8900/api/health) | Kiểm tra trạng thái máy chủ & engine |
| **API Docs (Swagger)** | [http://localhost:8900/docs](http://localhost:8900/docs) | Tài liệu tra cứu và thử nghiệm REST API |
| **ReDoc API** | [http://localhost:8900/redoc](http://localhost:8900/redoc) | Bản xem tài liệu API dạng ReDoc |

## 🔐 Bảo Mật Khi Khởi Chạy

- Mọi API ngoài `/api/health` yêu cầu admin token (mặc định là `fox@123` nếu chưa cấu hình `AISDO_ADMIN_TOKEN`). Trên Linux/macOS, máy chủ lưu token trong `data/.aisdo_admin_token` với quyền chỉ chủ sở hữu đọc/ghi; lấy token từ file đó hoặc dùng `fox@123` khi dashboard yêu cầu đăng nhập. Token không được ghi vào log.
- Nên đặt `AISDO_ADMIN_TOKEN` cố định (ít nhất 32 bytes) trong môi trường chạy. Session cookie bật cờ `Secure` mặc định; chỉ đặt `AISDO_COOKIE_SECURE=0` khi cần phát triển bằng HTTP thuần trên mạng loopback.
- Phê duyệt Gate yêu cầu `AISDO_GATE_PIN` hoặc mã TOTP được cấu hình bằng `AISDO_TOTP_SECRET`; hệ thống không dùng PIN/secret mặc định. Endpoint setup chỉ báo trạng thái cấu hình, không tiết lộ secret hay mã hiện hành.
- Docker Compose chỉ publish cổng trên loopback (`127.0.0.1`). Nếu cần truy cập từ máy khác, hãy cấu hình reverse proxy HTTPS và firewall phù hợp; API vẫn yêu cầu đăng nhập.
- Host header chỉ chấp nhận `localhost`, `127.0.0.1` và `::1` theo mặc định. Khi dùng reverse proxy với tên miền riêng, đặt `AISDO_ALLOWED_HOSTS` thành danh sách hostname phân tách bằng dấu phẩy (không gồm scheme hoặc port); chỉ đưa vào các hostname proxy thực sự phục vụ AISDO.
- Container chạy bằng user không đặc quyền. Với bind mount trên Linux, đặt `AISDO_UID` và `AISDO_GID` bằng kết quả `id -u` và `id -g` của tài khoản sở hữu thư mục `data/`, `workspaces/` và `releases/` nếu chúng không thuộc UID/GID mặc định `1000:1000`.
- Docker Compose giới hạn tổng tài nguyên mặc định ở 512 PID, 6 GiB RAM và 4 CPU; có thể điều chỉnh bằng `AISDO_PIDS_LIMIT`, `AISDO_MEMORY_LIMIT` và `AISDO_CPU_LIMIT`. Container bỏ toàn bộ Linux capabilities và bật `no-new-privileges`.
- Khi không đặt `AISDO_SIGNING_SECRET`, khóa HMAC ngẫu nhiên được lưu trong `data/.aisdo_signing_secret` với quyền file hạn chế để dùng lại qua lần khởi động.

---

## 🧪 Kiểm Thử (Unit Tests & Security Scan)

Dự án đi kèm bộ kiểm thử hồi quy tự động toàn diện:

```bash
# Windows
.\.venv\Scripts\python -m unittest discover -s tests -p "test_*.py" -v

# Linux / macOS
python -m unittest discover -s tests -p "test_*.py" -v
```

Bộ kiểm thử bao gồm:
* `tests/test_aisdo_enterprise.py`: Kiểm tra toàn bộ chu trình 9 giai đoạn, RBAC, phân rã WBS, Git branching, chữ ký mật mã Gate và chuỗi Audit SHA-256.
* `tests/test_sast_security.py`: Kiểm tra bộ quét AST SAST phát hiện Command Injection, SQL Injection, mã hóa yếu, hardcoded Secrets/Tokens.
* `tests/test_delivery_scenarios.py`: Kiểm tra ba kịch bản bàn giao, baseline repository, wave cắt chuyển và hồ sơ sống.

---

## 📁 Cấu Trúc Thư Mục Dự Án

```text
AISDO/
├── app/                        # Mã nguồn ứng dụng trung tâm
│   ├── main.py                 # FastAPI Web Server, REST API routing & Static mounting
│   ├── orchestrator.py         # Quản lý 9 giai đoạn SDLC, Gates, CRs & Audit chain
│   ├── real_runner.py          # Thực thi workspace, Git, AST SAST scanner & đóng gói
│   ├── agents.py               # AI Agents chuyên trách (PM, Architect, Dev, QA, DevOps)
│   ├── storage.py              # SQLite WAL storage & SHA-256 tamper-evident log
│   ├── reviewer.py             # Bộ đánh giá tự động chất lượng và tiêu chuẩn code
│   ├── circuit_breaker.py      # Circuit Breaker chống cascade failure
│   ├── llm_client.py           # Định tuyến đa tầng OmniRoute / LLM Gateway
│   ├── templates.py            # Mẫu chuẩn cho 9 giai đoạn tài liệu kỹ thuật
│   ├── delivery_scenarios.py   # Ba kịch bản bàn giao, lộ trình, onboard và cắt chuyển
│   └── seed_data.py            # Dữ liệu dự án mẫu khởi tạo
├── docs/                       # Hướng dẫn vận hành
│   └── kich-ban-ban-giao.md    # Cách dùng greenfield, brownfield và migration
├── data/                       # Dữ liệu hoạt động
│   ├── aisdo_enterprise.db     # Cơ sở dữ liệu SQLite chế độ WAL
│   └── projects.json           # Bản sao lưu snapshot JSON định kỳ
├── releases/                   # Các gói phân phối phần mềm đã đóng gói (.tar.gz)
├── static/                     # Giao diện web Frontend SPA (HTML5, CSS, Vanilla JS)
│   ├── index.html              # Trang chủ Dashboard
│   ├── mermaid.min.js          # Thư viện hiển thị sơ đồ kiến trúc
│   ├── marked.min.js           # Bộ render Markdown tài liệu kỹ thuật
│   └── highlight.min.js        # Highlight cú pháp code
├── tests/                      # Bộ kiểm thử tự động
│   ├── test_aisdo_enterprise.py
│   └── test_sast_security.py
├── workspaces/                 # Thư mục chứa workspace mã nguồn thật của từng dự án
├── requirements.txt            # Danh sách thư viện Python phụ thuộc
├── start.bat                   # Script khởi chạy Windows CMD
├── start.ps1                   # Script khởi chạy Windows PowerShell
├── start.sh                    # Script khởi chạy Linux/macOS Bash
└── README.md                   # Tài liệu hướng dẫn sử dụng
```

---

## ⚙️ Cổng Kết Nối AI Compute Engine (Kiến Trúc AgentPersona)

AISDO đã tích hợp kiến trúc **Compute Engine Router** đa tầng lấy cảm hứng từ dự án `AgentPersona`, cho phép điều phối linh hoạt giữa các bộ vi xử lý AI:

1. **⚡ Antigravity Native Engine (`agy` CLI - Khuyên dùng):**
   - Tự động phát hiện và kết nối trực tiếp với CLI `agy` trên máy.
   - Chạy với các mô hình mạnh mẽ (Gemini 3.8 Flash, Pro...) có sẵn mà **không cần cài đặt API key** hay máy chủ trung gian.
   - Cơ chế đọc luồng NDJSON stream thời gian thực.
2. **🌐 OpenAI-Compatible Engine (REST API):**
   - Hỗ trợ kết nối bất kỳ endpoint nào theo chuẩn OpenAI:
     - **Ollama Cục Bộ (Offline):** `http://localhost:11434/v1` (Model: `qwen2.5-coder`, `llama3.1`...)
     - **DeepSeek API:** `https://api.deepseek.com/v1` (Model: `deepseek-chat`, `deepseek-coder`)
     - **OpenAI API:** `https://api.openai.com/v1` (Model: `gpt-4o`, `gpt-4o-mini`)
     - **vLLM / LM Studio / OpenRouter**
   - Endpoint HTTP chỉ được dùng cho loopback (`localhost`/`127.0.0.0/8`/`::1`); endpoint từ xa phải dùng HTTPS. AISDO không lấy proxy ngầm từ biến môi trường khi gửi request.
3. **🤖 Claude Code CLI Engine:**
   - Tự động gọi binary `claude -p` nếu đã cài đặt trên máy.

### Cô lập agent và lệnh kiểm thử

- Codex chạy trong `workspace-write` sandbox với automatic approval review; Claude Code dùng auto permission mode và strict Bash sandbox trên Linux/macOS; Antigravity yêu cầu CLI 1.4.4 trở lên và bật terminal sandbox. Trên Windows cần Windows 11 24H2 với bản cập nhật tháng 8/2026 trở lên; môi trường không đạt yêu cầu sẽ bị từ chối trước khi chạy agent. Linux dùng GEMINI_API_KEY chạy toàn bộ CLI trong bubblewrap của AISDO để tránh chờ duyệt headless; lệnh không thể vượt khỏi lớp cô lập này. Trên macOS/Windows, lệnh đòi quyền chạy ngoài sandbox bị từ chối.
- Antigravity Linux không có mạng trực tiếp. Proxy chỉ cho phép các hostname registry mặc định (`pypi.org`, `files.pythonhosted.org`, npm, GitHub, crates.io, Maven, NuGet và RubyGems); có thể đặt `AISDO_AGENT_EGRESS_ALLOWLIST` thành danh sách hostname chính xác, phân tách bằng dấu phẩy. Để trống danh sách sẽ tắt egress proxy. Egress HTTP thuần bị từ chối. HTTPS CONNECT tới hostname được phép được giải mã tại proxy để kiểm tra HTTP `Host`/authority, sau đó mã hóa lại tới máy chủ với xác thực chứng chỉ TLS. CA tạm thời chỉ được tin cậy bởi tiến trình agent trong lần chạy đó. Cài `openssl` CLI cùng `bubblewrap` và `util-linux` để bật HTTPS egress trong Docker.
- Git remote do API dùng cho thao tác đồng bộ mặc định chỉ được trỏ tới `github.com`, `gitlab.com`, `bitbucket.org` hoặc `dev.azure.com`; HTTPS chỉ dùng cổng 443 và SSH cổng 22. Với Git server nội bộ, đặt `AISDO_GIT_REMOTE_ALLOWLIST` thành danh sách hostname chính xác, phân tách bằng dấu phẩy. Không hỗ trợ IP literal hoặc wildcard.
- Lệnh test và smoke test do nội dung repo quyết định chỉ chạy qua bubblewrap trên Linux, không có network, ghi vào overlay tạm và bị giới hạn thời gian, tài nguyên, dung lượng output. Nếu namespace/sandbox không dùng được, kiểm thử bị đánh dấu thất bại với lý do cụ thể; ứng dụng không chạy mã test trực tiếp trên host.
- Đọc/ghi/xóa file workspace yêu cầu hệ điều hành hỗ trợ directory handle không theo symlink; trên nền tảng thiếu primitive này, thao tác bị từ chối an toàn.

> **Thao tác nhanh trên Web UI:** Bấm vào nút **"Cổng AI Engine"** trên thanh tiêu đề để chuyển đổi engine và nhấn **"Kiểm Tra Kết Nối (Ping Test)"** để xem phản hồi tức thì. Cấu hình được lưu tự động tại `data/engine_config.json`.

---

## 🏆 Báo Cáo Nghiệm Thu & Tổng Kết Dự Án (Deliverables & Close Summary)

- **Deliverables Summary:** 24 files, 10 commits, 18 audit chain hashes; toàn bộ quy trình SDLC được điều phối tự động bởi các AI agents kết hợp Human-in-the-loop gates; hoàn thành toàn diện kiểm thử SAST, đóng gói artifact và smoke tests.
- **Quality & Security SLA:** Độ phủ 100% qua 9 giai đoạn phát triển tiêu chuẩn; 0 lỗ hổng nghiêm trọng (SAST passed); chuỗi bằng chứng kiểm toán bất biến (18 mã băm SHA-256 liên kết).
- **Lessons Learned:** Phân tách vai trò chuyên biệt cho từng AI agent kết hợp các cổng kiểm soát con người đem lại hiệu quả cao cho SDLC doanh nghiệp; cơ chế băm chuỗi kiểm toán (audit chain hashing) là yêu cầu tối quan trọng để bảo đảm tính toàn vẹn và tuân thủ.
- **Reusable Assets:**
  - AISDO Architecture Blueprint
  - Human-in-the-loop Gate Patterns & HMAC-SHA256 Signatures
  - Audit Chain Hashing Implementation
  - AI Agent Task & Document Templates

### Kết nối Codex CLI và Omni Router

Trong **Cổng AI Engine**:

- **Codex CLI:** nhập đường dẫn binary hoặc để trống để tự tìm. Chạy `codex login` trên máy chạy AISDO trước. Model có thể để trống hoặc nhập tên model được tài khoản hỗ trợ. AISDO dùng `codex exec` với đăng nhập CLI đã lưu ([tài liệu OpenAI](https://learn.chatgpt.com/docs/non-interactive-mode)).
- **OpenAI-Compatible API / Omni Router:** nhập Base URL gồm `/v1`, API key và model/alias có trên router. Không thêm `/chat/completions` vào Base URL. API từ xa dùng HTTPS; API loopback có thể dùng HTTP. Để trống ô key khi chỉnh sửa để giữ key đã lưu.
- **Kiểm tra kết nối** dùng thông tin đang nhập và không lưu thay đổi. Nhấn **Lưu & Áp Dụng** để sử dụng cấu hình mới. Kết nối lỗi được báo thất bại, không tự chuyển provider.
- Dự án bật chế độ riêng tư chỉ gọi endpoint OpenAI-compatible trên loopback. Muốn dùng CLI hoặc API từ xa cần tắt chế độ này cho dự án.
