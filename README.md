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
- **Công cụ bổ trợ:** `git` và `tar` (mặc định đã có sẵn trên Windows 10/11 và Linux).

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
uvicorn app.main:app --host 0.0.0.0 --port 8900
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
│   └── seed_data.py            # Dữ liệu dự án mẫu khởi tạo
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
3. **🤖 Claude Code CLI Engine:**
   - Tự động gọi binary `claude -p` nếu đã cài đặt trên máy.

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
