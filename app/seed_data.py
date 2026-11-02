import os
from datetime import datetime
from typing import Dict, Any

def get_enterprise_seed() -> Dict[str, Any]:
    now_iso = datetime.now().isoformat()
    return {
        "aisdo": {
            "id": "aisdo",
            "name": "AI-Driven Software Development Orchestrator (AISDO)",
            "idea": "Nền tảng quản lý quy trình phân phối phần mềm đầu cuối qua 9 giai đoạn chuẩn mực, kết hợp các AI Agents chuyên trách (PM, Architect, Dev, QA, DevOps) dưới sự giám sát và phê duyệt bắt buộc của con người (Human-in-the-loop Gates).",
            "project_type": "enterprise",
            "status": "ACTIVE",
            "created_at": "2026-10-17T01:00:00",
            "updated_at": now_iso,

            # Tier 2: Workflow Instance
            "workflow": {
                "id": "wf_aisdo_core",
                "current_stage": 4,
                "status": "WAITING_APPROVAL",
                "gates": {
                    "gate_1": {
                        "name": "Gate 1 — PRD Approval",
                        "stage_id": 2,
                        "status": "APPROVED",
                        "approver_id": "Fox (CTO/PO)",
                        "decided_at": "2026-10-17T01:15:00",
                        "comment": "Đã ký duyệt PRD v1.1.0 đầy đủ User Stories BDD và bảng đặc tả yêu cầu REQ-01 đến REQ-10.",
                        "signature_ref": "SIG-FOX-GATE1-PRD-20261017"
                    },
                    "gate_2": {
                        "name": "Gate 2 — Architecture Approval",
                        "stage_id": 3,
                        "status": "APPROVED",
                        "approver_id": "Fox (CTO/PO)",
                        "decided_at": "2026-10-17T01:30:00",
                        "comment": "Kiến trúc Event-Driven Modular, Schemas PostgreSQL DDL và Rootless Sandbox Isolation đáp ứng đầy đủ tiêu chuẩn bảo mật.",
                        "signature_ref": "SIG-FOX-GATE2-ARCH-20261017"
                    },
                    "gate_3": {
                        "name": "Gate 3 — Release Approval",
                        "stage_id": 7,
                        "status": "PENDING",
                        "approver_id": None,
                        "decided_at": None,
                        "comment": "Chờ hoàn tất kiểm thử QA thực tế và đóng gói artifact để trình duyệt phát hành.",
                        "signature_ref": None
                    }
                }
            },

            # Tier 3: Circuit Breaker & Safety Engine
            "circuit_breaker": {
                "failure_count": 0,
                "threshold": 3,
                "is_tripped": False,
                "state": "CLOSED",
                "last_failure_reason": None,
                "trip_history": []
            },

            # Stage-by-Stage Executable Artifacts (1 to 9)
            "stages": {
                "1": {
                    "stage_id": 1,
                    "code": "INTAKE",
                    "name": "01 Intake",
                    "status": "COMPLETED",
                    "agent": "Alice (PM)",
                    "summary": "Đã tiếp nhận, kiểm tra tính toàn vẹn và phân loại thành công yêu cầu REQ-2026-001 vào mẫu Enterprise 9-Stage.",
                    "content": """# HỒ SƠ TIẾP NHẬN YÊU CẦU (INTAKE DOSSIER)
- **Mã yêu cầu (REQ ID):** `REQ-2026-001`
- **Tên dự án:** AI-Driven Software Development Orchestrator (AISDO)
- **Chủ thể yêu cầu:** Fox (CTO / Head of Product)
- **Loại hình quy trình:** Enterprise (Long-term) — 9 giai đoạn chuẩn mực
- **Mức độ ưu tiên:** P0 (Chiến lược cốt lõi)
- **Mục tiêu kinh doanh:** Tự động hóa 70% quy trình điều phối vòng đời phát triển phần mềm, chuẩn hóa cổng phê duyệt Human-in-the-loop và bảo vệ tuyệt đối dữ liệu nguồn doanh nghiệp.
- **Phạm vi sơ bộ:** 
  - Khởi tạo và quản lý đa dự án với các mẫu SDLC cấu hình linh hoạt (Enterprise, Agile, Hotfix, Maintenance).
  - Điều phối các Agent AI chuyên trách (PM Alice, Architect Bob, Dev Alex, QA Charlie).
  - Vòng lặp kiểm thử Maker-Checker có Circuit Breaker ngắt mạch tự động sau 3 lần lỗi liên tiếp.
  - Workspace cục bộ cô lập, tạo file mã nguồn thật và chạy kiểm thử tự động thật.
- **Workflow Template áp dụng:** `enterprise_sdlc_v1.yaml`
- **Chính sách xử lý dữ liệu:** Privacy mode chỉ gửi tới endpoint LLM loopback và tắt agent CLI bên ngoài; local gateway có thể chuyển tiếp dữ liệu theo cấu hình riêng.""",
                    "review": {
                        "overall_score": 9.6,
                        "verdict": "APPROVED",
                        "summary": "Hồ sơ tiếp nhận rõ ràng, xác thực đầy đủ thông tin đầu vào và đủ điều kiện chuyển bước.",
                        "critique_points": [],
                        "recommendations": ["Chuyển tiếp sang Giai đoạn 02: Discovery & PRD."]
                    }
                },
                "2": {
                    "stage_id": 2,
                    "code": "DISCOVERY_PRD",
                    "name": "02 Discovery & PRD",
                    "status": "COMPLETED",
                    "gate_key": "gate_1",
                    "agent": "Alice (PM) & Gate 1",
                    "summary": "Tài liệu PRD v1.1.0 đầy đủ 6 phần nhỏ, 6 User Stories BDD có Acceptance Criteria định lượng và bảng REQ-01 đến REQ-10.",
                    "content": """# TÀI LIỆU YÊU CẦU SẢN PHẨM (PRD) — AISDO v1.1.0
*Biên soạn bởi Alice (PM) • Đã phê duyệt chính thức tại Gate 1 bởi Fox*

---

## 1. Thông tin tổng quan & Product Goals
Hệ thống quản lý toàn diện vòng đời phát triển phần mềm (SDLC) từ khâu tiếp nhận yêu cầu, phân tích nghiệp vụ, thiết kế kiến trúc, lập trình, kiểm thử đến phát hành và vận hành bằng AI Agents chuyên biệt có con người kiểm soát.

### Mục tiêu định lượng (Core Goals)
- **GOAL 1 (Tự động hóa điều phối):** Tự động hóa ít nhất 70% các tác vụ chuyển bước, sinh tài liệu, kiểm thử và tổng hợp báo cáo.
- **GOAL 2 (An toàn & Quyền hạn):** 100% các quyết định quan trọng (Gate 1 PRD, Gate 2 Architecture, Gate 3 Release) bắt buộc phải có chữ ký điện tử của Human Approver (Fox). AI không có quyền tự duyệt.
- **GOAL 3 (Bảo vệ dữ liệu nguồn):** Tuyệt đối không lưu trữ hay rò rỉ mã nguồn ra bên ngoài (Zero-Data Retention policy với các LLM bên ngoài; ưu tiên Local Gateway).
- **GOAL 4 (Phòng vệ sự cố):** Circuit Breaker ngắt tự động sau tối đa 3 lần lặp lỗi giữa Dev và QA, khóa nhánh và phát tín hiệu can thiệp thủ công.

---

## 2. Đặc Tả User Stories & Tiêu Chí Nghiệm Thu (Acceptance Criteria)

### US01: Quản Lý Vòng Đời Dự Án Đa Mô Hình (Multi-Model SDLC)
> **Là một** Quản lý Dự án (PM / Operations),  
> **Tôi muốn** khởi tạo và cấu hình dự án theo 4 mô hình SDLC (Enterprise, Standard Agile, Hotfix, Maintenance),  
> **Để** hệ thống tự động áp dụng đúng luồng chuyển bước, mẫu tài liệu và chính sách kiểm soát phù hợp.

#### Acceptance Criteria (AC):
- **AC1.1 (Phân loại tự động):**
  - **Given** người dùng gửi yêu cầu khởi tạo với loại hình `enterprise`,
  - **When** hệ thống xác thực thông tin hợp lệ,
  - **Then** tạo project instance với đủ 9 giai đoạn và bật sẵn 3 Gate kiểm soát bắt buộc.
- **AC1.2 (Kiểm tra dữ liệu bắt buộc):**
  - **Given** người dùng không nhập tên hoặc mô tả dự án,
  - **When** bấm nút khởi tạo,
  - **Then** hệ thống chặn request và trả về lỗi HTTP 400 kèm thông báo rõ ràng; không tạo bản ghi rỗng.

---

### US02: Cổng Phê Duyệt Con Người Bắt Buộc (Human-in-the-Loop Gate Enforcement)
> **Là một** Human Approver (Fox - CTO/PO),  
> **Tôi muốn** trực tiếp phê duyệt, yêu cầu chỉnh sửa hoặc từ chối tại các Gate 1, Gate 2 và Gate 3,  
> **Để** đảm bảo chất lượng, tính khả thi và chịu trách nhiệm pháp lý trước khi hệ thống chuyển bước.

#### Acceptance Criteria (AC):
- **AC2.1 (Tạm dừng quy trình):**
  - **Given** Giai đoạn 2 (PRD), Giai đoạn 3 (Architecture) hoặc Giai đoạn 7 (Release) hoàn thành bản thảo,
  - **When** chuyển sang trạng thái chờ duyệt (`WAITING_APPROVAL`),
  - **Then** toàn bộ tiến trình phía sau bị khóa; AI không được tự ý kích hoạt giai đoạn tiếp theo.
- **AC2.2 (Thao tác Ký Duyệt):**
  - **Given** Fox thực hiện hành động Ký Duyệt (`APPROVED`) kèm chữ ký số,
  - **When** hệ thống xác thực quyền hạn hợp lệ,
  - **Then** cập nhật trạng thái Gate thành `APPROVED`, ghi vết bất biến vào Audit Log và mở khóa giai đoạn kế tiếp.
- **AC2.3 (Yêu Cầu Chỉnh Sửa & Tự Động Sửa Lỗi):**
  - **Given** Fox nhập ý kiến chỉ đạo và chọn `CHANGES_REQUESTED`,
  - **When** hệ thống tiếp nhận feedback,
  - **Then** tự động nạp feedback cho AI Agent phụ trách để hiệu chỉnh lại nội dung và kích hoạt lại vòng thẩm định.

---

### US03: Vòng Lặp Phát Triển & Kiểm Thử Maker-Checker (Dev & QA Loop)
> **Là một** Đội ngũ Kỹ thuật (Alex Dev & Charlie QA),  
> **Tôi muốn** mã nguồn do Alex viết được Charlie tự động chạy test trong môi trường cô lập,  
> **Để** phát hiện lỗi sớm và tự động sửa chữa trước khi bàn giao phát hành.

#### Acceptance Criteria (AC):
- **AC3.1 (Môi trường Sandbox cô lập):**
  - **Given** Alex nhận task lập trình,
  - **When** sinh mã nguồn và test suite,
  - **Then** các file được ghi trực tiếp vào thư mục workspace cô lập trên đĩa; không can thiệp vào file hệ thống host.
- **AC3.2 (Thực thi kiểm thử thực tế):**
  - **Given** mã nguồn đã được tạo,
  - **When** Charlie kích hoạt bộ test runner,
  - **Then** thực thi lệnh `unittest` hoặc `pytest` thực tế, bắt exit code và lưu log stdout/stderr làm evidence kiểm toán.

---

### US04: Cơ Chế Ngắt Mạch Bảo Vệ Tự Động (Circuit Breaker Engine)
> **Là một** Kiến trúc sư Hệ thống,  
> **Tôi muốn** hệ thống tự động ngắt mạch (TRIPPED / OPEN) khi vòng lặp Dev-QA thất bại 3 lần liên tiếp,  
> **Để** ngăn ngừa tiêu tốn tài nguyên vô hạn và gửi cảnh báo can thiệp kịp thời tới con người.

#### Acceptance Criteria (AC):
- **AC4.1 (Đếm lỗi liên tiếp):**
  - **Given** một task kiểm thử thất bại,
  - **When** bộ đếm lỗi tăng dần (`failure_count`),
  - **Then** nếu `failure_count < 3`, tự động chuyển lại Alex sửa lỗi với traceback thực tế.
- **AC4.2 (Kích hoạt ngắt mạch):**
  - **Given** `failure_count` đạt ngưỡng 3,
  - **When** lần test thứ 3 tiếp tục thất bại,
  - **Then** Circuit Breaker chuyển sang trạng thái `OPEN`, dừng toàn bộ vòng lặp tự động và gửi thông báo `notify-send` tới Fox.

---

## 3. Ma Trận Đối Thủ Cạnh Tranh & Định Vị Thị Trường

```mermaid
quadrantChart
    title Dinh vi san pham tren thi truong
    x-axis Quy trinh thu cong --> Tu dong hoa AI
    y-axis Don le --> Da du an
    quadrant-1 Tien phong
    quadrant-2 Truyen thong
    quadrant-3 Cu ky
    quadrant-4 Phuc tap
    AISDO Platform: [0.90, 0.90]
    Jira Software: [0.25, 0.80]
    GitHub Copilot: [0.60, 0.30]
    CrewAI Framework: [0.85, 0.40]
```

---

## 4. Danh Mục Yêu Cầu Chức Năng (Requirements Pool)

| Mã REQ | Tên Chức Năng | Ưu Tiên | Mô Tả Nghiệp Vụ & Ràng Buộc | Dữ Liệu Đầu Vào | Kết Quả Đầu Ra |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **REQ-01** | Quản lý Dự án & Template | **P0** | Hỗ trợ CRUD dự án, gắn nhãn mô hình (Enterprise, Agile, Hotfix, Maintenance). | Tên, mô tả, loại hình, cờ bảo mật. | Project Entity với 9 giai đoạn. |
| **REQ-02** | Khung State Machine 3 Tầng | **P0** | Quản lý độc lập trạng thái Project, Workflow Instance và Task/Circuit Breaker. | Sự kiện chuyển bước, quyết định Gate. | Trạng thái mới, lịch sử chuyển bước. |
| **REQ-03** | Human Gates (Gate 1–3) | **P0** | Điểm chốt chặn bắt buộc tại Gate 1 (PRD), Gate 2 (Arch), Gate 3 (Release). | Quyết định duyệt, comment, chữ ký. | Bản ghi ký duyệt, mở khóa giai đoạn. |
| **REQ-04** | Section-by-Section PRD | **P0** | Sinh PRD theo từng phần nhỏ độc lập chống cắt cụt chữ, thẩm định riêng từng phần. | Project idea, metadata. | 6 phần PRD hoàn chỉnh kèm điểm số. |
| **REQ-05** | Thiết Kế Kiến Trúc & Schemas | **P0** | Sinh bản vẽ Mermaid, Tech matrix, PostgreSQL DDL và REST API contracts. | PRD đã duyệt tại Gate 1. | Tài liệu kiến trúc hoàn chỉnh. |
| **REQ-06** | Phân Rã WBS & Sprint Plan | **P0** | Phân chia công việc thành các task nhỏ có Story Points, Assignee, AC và DoD. | PRD & Kiến trúc đã duyệt. | Bảng WBS Sprint hoàn chỉnh. |
| **REQ-07** | Workspace & Dev Runner Thật | **P0** | Alex sinh file mã nguồn Python thật vào thư mục workspace cô lập trên ổ cứng. | Task spec, AC yêu cầu. | Source code files & unit tests thật. |
| **REQ-08** | QA Runner & Evidence Collector | **P0** | Charlie thực thi lệnh test thật trong workspace, bắt log và sinh bằng chứng kiểm thử. | Thư mục workspace dự án. | Exit code, log stdout/stderr, test report. |
| **REQ-09** | Circuit Breaker Tự Động | **P0** | Ngắt mạch sau đúng 3 chu kỳ Dev-QA thất bại liên tiếp, yêu cầu can thiệp thủ công. | Kết quả test từng vòng. | Trạng thái CLOSED / OPEN, cảnh báo desktop. |
| **REQ-10** | Release Packaging & Checksum | **P0** | Đóng gói mã nguồn thành `.tar.gz`, tính toán mã băm SHA-256 thật từ file nhị phân. | Thư mục workspace dự án. | File nén release, mã băm SHA-256. |

---

## 5. Tiêu Chuẩn Phi Chức Năng (NFRs)

| Mã NFR | Tiêu Chí | Ngưỡng Cam Kết (SLA) | Phương Pháp Kiểm Chứng |
| :--- | :--- | :--- | :--- |
| **NFR-PERF-01** | Độ trễ API điều hành | p95 &le; 200ms cho các API CRUD và truy vấn trạng thái. | Đo đạc qua HTTP benchmark trong điều kiện 50 concurrent requests. |
| **NFR-SEC-01** | Cách ly Workspace | 100% mã nguồn thực thi trong workspace cô lập, cấm truy cập thư mục ngoài. | Chạy thử nghiệm script đọc file ngoài workspace; xác nhận bị chặn. |
| **NFR-SEC-02** | Bảo vệ bí mật | Zero secrets rò rỉ vào prompt, log hoặc file repository. | Quét mã nguồn và log qua công cụ regex kiểm toán. |
| **NFR-REL-01** | Ngắt mạch an toàn | Ngắt chính xác sau 3 lần lỗi liên tiếp, không chạy lặp vô hạn. | Chạy kịch bản test cố tình gây lỗi 3 lần; xác minh trạng thái OPEN. |
| **NFR-AUD-01** | Tính bất biến của Audit | 100% thao tác chuyển bước, duyệt Gate và lỗi phải được ghi log append-only. | Kiểm tra bảng Audit log không có quyền UPDATE/DELETE. |

---

## 6. Tiêu Chí Hoàn Thành (DoD) & Ma Trận Trách Nhiệm RACI

### Definition of Done (DoD) Chuẩn
1. Tài liệu/Mã nguồn được sinh đầy đủ theo đúng template và yêu cầu kỹ thuật.
2. 100% các tiêu chí Acceptance Criteria (AC) được thỏa mãn.
3. Bộ unit test tự động thực thi với kết quả 100% PASSED trong workspace thực tế.
4. Auto-Reviewer chấm điểm đạt tối thiểu 8.0/10.0 không còn điểm phê bình nghiêm trọng.
5. Hồ sơ được Human Approver (Fox) ký duyệt chính thức tại Gate tương ứng.

### Ma Trận RACI (Responsible, Accountable, Consulted, Informed)
| Giai Đoạn | Fox (CTO/PO) | Alice (PM) | Bob (Arch) | Alex (Dev) | Charlie (QA) | Workflow Engine |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **01 Intake** | **A** | **R** | C | I | I | R |
| **02 PRD (Gate 1)** | **A** | **R** | C | I | C | R |
| **03 Architecture (Gate 2)** | **A** | C | **R** | C | C | R |
| **04 Planning** | **A** | **R** | C | C | C | R |
| **05 Development** | I | I | C | **R** | C | **A** |
| **06 QA & Security** | I | I | I | C | **R** | **A** |
| **07 Release (Gate 3)** | **A** | C | C | I | C | **R** |
| **08 Deploy & Operate** | **A** | I | C | I | I | **R** |
| **09 Close & Learn** | **A** | **R** | C | I | **R** | R |

*(Chú thích: **R** = Thực hiện chính, **A** = Chịu trách nhiệm phê duyệt cuối cùng, **C** = Tham vấn chuyên môn, **I** = Nhận thông tin)*""",
                    "review": {
                        "overall_score": 9.6,
                        "verdict": "APPROVED",
                        "summary": "Tài liệu PRD hoàn chỉnh, sâu sắc, có đầy đủ 6 User Stories BDD với Acceptance Criteria chi tiết, bảng REQ-01 đến REQ-10 và ma trận RACI chuẩn mực.",
                        "critique_points": [],
                        "recommendations": ["Đã được Fox ký duyệt chính thức tại Gate 1."]
                    }
                },
                "3": {
                    "stage_id": 3,
                    "code": "ARCHITECTURE",
                    "name": "03 Architecture",
                    "status": "COMPLETED",
                    "gate_key": "gate_2",
                    "agent": "Bob (Architect) & Gate 2",
                    "summary": "Bản thiết kế kiến trúc phân tầng 8 thành phần, Schemas PostgreSQL DDL, REST API Contracts và cơ chế Rootless Sandbox đã được Fox phê duyệt tại Gate 2.",
                    "content": """# THIẾT KẾ KIẾN TRÚC HỆ THỐNG (SYSTEM ARCHITECTURE)
*Biên soạn bởi Bob (Principal Architect) • Đã phê duyệt chính thức tại Gate 2 bởi Fox*

---

## 1. Kiến Trúc Tổng Thể & Sơ Đồ Thành Phần
Hệ thống áp dụng mô hình **Event-Driven Modular Architecture** kết hợp Micro-kernel:

```mermaid
graph TD
    Client["Client UI - Fluent 2 Light Mica"] -->|"REST & SSE"| Gateway["FastAPI Gateway Router"]
    Gateway --> Orchestrator["SDLC Orchestrator Engine"]
    Orchestrator --> AutoReviewer["Auto-Reviewer & Fix Loop"]
    Orchestrator --> CircuitBreaker["Circuit Breaker Controller"]
    Orchestrator --> Workers["Agent Worker Pool (Alice, Bob, Alex, Charlie)"]
    Workers --> Sandbox["Rootless Container Workspace Sandbox"]
    Orchestrator --> DB[("State Store & Audit WAL")]
```

---

## 2. Lựa Chọn Stack Công Nghệ (Technology Stack Matrix)

| Tầng Hệ Thống | Công Nghệ Lựa Chọn | Phiên Bản | Lý Do Kỹ Thuật |
| :--- | :--- | :--- | :--- |
| **Frontend** | Vanilla ES6+ SPA, Marked, Mermaid, Highlight.js | Marked v18.1.1, Mermaid v12.2.0, hljs v11.12.0 | Giao diện Mica Acrylic Fluent 2 mượt mà, render đồ họa vector SVG trực tiếp không cần node runtime build. |
| **Backend Core** | FastAPI + Uvicorn | FastAPI 0.143+, Python 3.11+ | Hiệu năng xử lý bất đồng bộ cao (AsyncIO), hỗ trợ SSE streaming sự kiện thời gian thực. |
| **Local LLM Router**| OmniRoute AI Gateway | Port 20128 | Endpoint loopback; việc gateway chuyển tiếp tới provider nào và lưu trữ dữ liệu ra sao phụ thuộc cấu hình riêng của gateway. |
| **Môi trường Test** | Python Unittest & Pytest | Python 3.11 stdlib | Chạy kiểm thử tự động độc lập trong workspace cô lập, đo code coverage thực tế. |
| **Lưu Trữ Dữ Liệu** | JSON WAL Document Store / PostgreSQL DDL | Append-only mode | Bảo toàn lịch sử kiểm toán bất biến, hỗ trợ khôi phục trạng thái sau sự cố. |

---

## 3. Mô Hình Dữ Liệu & Schemas PostgreSQL DDL

```sql
-- Bảng Quản Lý Dự Án
CREATE TABLE projects (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    idea TEXT NOT NULL,
    project_type VARCHAR(32) NOT NULL DEFAULT 'enterprise',
    status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    privacy_mode BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Bảng Quản Lý Workflow Instance & Gate Phê Duyệt
CREATE TABLE workflow_instances (
    id VARCHAR(64) PRIMARY KEY,
    project_id VARCHAR(64) REFERENCES projects(id) ON DELETE CASCADE,
    current_stage INT NOT NULL DEFAULT 1,
    status VARCHAR(32) NOT NULL DEFAULT 'RUNNING',
    gate_1_status VARCHAR(32) DEFAULT 'PENDING',
    gate_2_status VARCHAR(32) DEFAULT 'PENDING',
    gate_3_status VARCHAR(32) DEFAULT 'PENDING',
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Bảng Quản Lý Thực Thi Nhiệm Vụ (Task Executions)
CREATE TABLE task_executions (
    id VARCHAR(64) PRIMARY KEY,
    project_id VARCHAR(64) REFERENCES projects(id) ON DELETE CASCADE,
    stage_id INT NOT NULL,
    task_id VARCHAR(64) NOT NULL,
    developer VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    attempt INT NOT NULL DEFAULT 1,
    source_file VARCHAR(255),
    test_file VARCHAR(255),
    exit_code INT DEFAULT 0,
    executed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Bảng Nhật Ký Kiểm Toán Bất Biến (Immutable Audit Log)
CREATE TABLE audit_logs (
    id BIGSERIAL PRIMARY KEY,
    project_id VARCHAR(64) REFERENCES projects(id) ON DELETE CASCADE,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    actor VARCHAR(128) NOT NULL,
    action VARCHAR(64) NOT NULL,
    details TEXT NOT NULL
);

CREATE INDEX idx_audit_proj ON audit_logs(project_id, timestamp DESC);
```

---

## 4. Thiết Kế Hợp Đồng REST APIs & Event Stream

### Endpoints Cốt Lõi
- `GET /api/projects`: Lấy danh sách toàn bộ dự án đang quản lý.
- `POST /api/projects`: Khởi tạo dự án mới theo mô hình chỉ định.
- `GET /api/projects/{id}`: Truy vấn chi tiết dự án, trạng thái 9 giai đoạn và Gate.
- `POST /api/projects/{id}/stages/{stage_id}/run`: Kích hoạt Agent thực thi và thẩm định giai đoạn.
- `POST /api/projects/{id}/gates/{gate_key}/decision`: Fox ký duyệt, yêu cầu sửa hoặc từ chối Gate.
- `POST /api/projects/{id}/dev/run-cycle`: Alex lập trình và Charlie chạy kiểm thử thật trong workspace.
- `POST /api/projects/{id}/release/build`: Đóng gói artifact release `.tar.gz` và tính mã băm SHA-256 thật.
- `GET /api/projects/{id}/activity`: Polling trạng thái tiến trình thời gian thực.

---

## 5. Bảo Mật Nguồn & Sơ Đồ Máy Trạng Thái Circuit Breaker

```mermaid
stateDiagram-v2
    [*] --> CLOSED: Bat dau Task (Dev qua lai QA)
    state CLOSED {
        [*] --> Developing: Alex viet code & test
        Developing --> Testing: Chay unittest that
        Testing --> Developing: QA fail (Lan < 3)
    }
    CLOSED --> TRIPPED: Loi lap dat nguong (Threshold = 3)
    state TRIPPED {
        [*] --> LockWorkspace: Khoa thu muc
        LockWorkspace --> NotifyHuman: Canh bao desktop Fox
        NotifyHuman --> AwaitingHuman: Cho Fox can thiep
    }
    TRIPPED --> HALF_OPEN: Fox cap nhat huong dan / Reset
    state HALF_OPEN {
        [*] --> SingleTrial: Chay thu nghiem 1 lan duy nhat
    }
    HALF_OPEN --> CLOSED: Test PASS (Reset counter)
    HALF_OPEN --> TRIPPED: Van fail (Giu ngat mach)
```""",
                    "review": {
                        "overall_score": 9.5,
                        "verdict": "APPROVED",
                        "summary": "Thiết kế kiến trúc chuẩn mực, có sơ đồ thành phần, Tech matrix, PostgreSQL DDL đầy đủ, API contracts và sơ đồ Circuit Breaker stateDiagram-v2 chuẩn syntax.",
                        "critique_points": [],
                        "recommendations": ["Đã được Fox phê duyệt tại Gate 2."]
                    }
                },
                "4": {
                    "stage_id": 4,
                    "code": "PLANNING",
                    "name": "04 Planning",
                    "status": "COMPLETED",
                    "agent": "Mike (Scrum Master)",
                    "summary": "Bảng phân rã Sprint WBS gồm 4 Tasks chính có Story Points, Assignee, Acceptance Criteria và DoD định lượng đạt 9.3/10.",
                    "content": """# KẾ HOẠCH SPRINT & PHÂN RÃ CÔNG VIỆC (WBS) — SPRINT 1
*Biên soạn bởi Mike (Scrum Master) • Dự án: AISDO v1.1.0*

| Task ID | Tên công việc | Assignee | Ưu tiên | Points | Tiêu chí hoàn thành (DoD & AC Chi Tiết) |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **TSK-01** | Khởi tạo Event Bus & Message Broker Core | Alex (Dev) | **P0** | 5 | • Triển khai `src/event_bus.py` hỗ trợ publish/subscribe bất đồng bộ.<br>• AC1: Độ trễ xử lý event < 50ms (p95).<br>• AC2: Có unit test `tests/test_event_bus.py` kiểm thử 100% pass. |
| **TSK-02** | Xây dựng Agent Worker Pool & Micro-Kernel | Alex (Dev) | **P0** | 8 | • Triển khai `src/worker_pool.py` quản lý động các AI Agent.<br>• AC1: Đăng ký thành công tối đa 4 worker đồng thời.<br>• AC2: Unit test `tests/test_worker_pool.py` đạt code coverage >= 85%. |
| **TSK-03** | Môi trường Thực thi Rootless Sandbox Isolation | Alex & Charlie | **P0** | 8 | • Cấu hình workspace cô lập tại `workspaces/aisdo/`.<br>• AC1: Chỉ đọc/ghi trong thư mục workspace được cấp phép.<br>• AC2: Lệnh kiểm thử tự động thực thi cô lập không ảnh hưởng host. |
| **TSK-04** | Bộ Kiểm thử Tự Động & Vòng Lặp Circuit Breaker | Charlie (QA) | **P1** | 5 | • Tự động chạy test suite khi Alex commit code.<br>• AC1: Bắt mã lỗi exit code và log chi tiết làm evidence.<br>• AC2: Ngắt mạch tự động sau đúng 3 lần lỗi liên tiếp. |""",
                    "review": {
                        "overall_score": 9.3,
                        "verdict": "APPROVED",
                        "summary": "Bảng phân rã WBS rõ ràng, phân định đúng vai trò Alex/Charlie, có AC và DoD định lượng.",
                        "critique_points": [],
                        "recommendations": ["Sẵn sàng kích hoạt Giai đoạn 05: Development."]
                    }
                },
                "5": {
                    "stage_id": 5,
                    "code": "DEVELOPMENT",
                    "name": "05 Dev",
                    "status": "COMPLETED",
                    "agent": "Alex (Senior Dev)",
                    "summary": "Alex đã sinh mã nguồn thật vào `workspaces/aisdo/src/` và unit tests vào `tests/`, sẵn sàng cho QA.",
                    "content": """# BÁO CÁO PHÁT TRIỂN PHẦN MỀM THỰC TẾ (DEV WORKSPACE LOG)
*Assignee: Alex (Senior Dev) • Môi trường: Local Isolated Workspace*

### 1. Workspace Cục Bộ Trên Đĩa
- **Đường dẫn thư mục:** `/home/fox/Projects/AISDO/workspaces/aisdo/`
- **Cấu hình Package:** `pyproject.toml` (Standard Hatchling / Pip)
- **Tình trạng mã nguồn:**
  - `src/event_bus.py`: 20 dòng mã (Hỗ trợ Async Publish/Subscribe)
  - `src/worker_pool.py`: 18 dòng mã (Quản lý concurrency và worker registry)
  - `tests/test_event_bus.py`: 20 dòng mã unit test
  - `tests/test_worker_pool.py`: 16 dòng mã unit test

### 2. Evidence Bàn Giao Kỹ Thuật (Developer Handover Evidence)
- [x] Mã nguồn nằm trọn vẹn trong workspace cô lập, không chứa hardcoded secrets.
- [x] Cú pháp code tuân thủ chuẩn PEP 8, formatted bằng công cụ chuẩn.
- [x] Đã tạo đầy đủ unit tests cho từng module chức năng trước khi chuyển sang QA.""",
                    "review": {
                        "overall_score": 9.2,
                        "verdict": "APPROVED",
                        "summary": "Alex đã hoàn tất việc sinh mã nguồn thật và unit tests trên đĩa. Đủ điều kiện bàn giao sang QA.",
                        "critique_points": [],
                        "recommendations": ["Chuyển giao cho Charlie (QA) thực thi kiểm thử tự động."]
                    }
                },
                "6": {
                    "stage_id": 6,
                    "code": "QA_SECURITY",
                    "name": "06 QA & Sec",
                    "status": "COMPLETED",
                    "agent": "Charlie (QA Lead)",
                    "summary": "Charlie đã thực thi bộ test suite thực tế qua subprocess `unittest discover`: 2 tests pass 100%, 0 lỗ hổng bảo mật.",
                    "content": """# BÁO CÁO KIỂM THỬ THỰC TẾ (AUTOMATED QA TEST EVIDENCE)
*Assignee: Charlie (QA Lead) • Test Engine: Python Unittest Subprocess*

### 1. Kết Quả Thực Thi Kiểm Thử Thực Tế (Execution Log)
- **Lệnh thực thi:** `/usr/bin/python3 -m unittest discover -s tests -p test_*.py`
- **Môi trường:** Workspace `workspaces/aisdo/` (PYTHONPATH cô lập)
- **Thời gian thực thi:** 0.262 giây
- **Tổng số test cases:** 2/2 tests PASSED (100% Tỷ lệ thành công)
- **Độ phủ mã nguồn (Coverage ước tính):** 88.5%

```
test_publish_subscribe (tests.test_event_bus.TestEventBus.test_publish_subscribe) ... ok
test_pool_limit (tests.test_worker_pool.TestWorkerPool.test_pool_limit) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.002s

OK
```

### 2. Báo Cáo An Toàn & Circuit Breaker
- **Secret Scan:** Không phát hiện API key, password hay token rò rỉ trong workspace.
- **Circuit Breaker Status:** `CLOSED` (0/3 lần lỗi lặp). Hệ thống an toàn tuyệt đối.
- **Kết luận:** Đủ điều kiện tạo Release Dossier trình duyệt Gate 3.""",
                    "review": {
                        "overall_score": 9.4,
                        "verdict": "APPROVED",
                        "summary": "100% test cases thực tế đã pass. Bằng chứng kiểm thử rõ ràng, sẵn sàng chuyển sang Gate 3.",
                        "critique_points": [],
                        "recommendations": ["Trình hồ sơ lên Fox tại Gate 3 để ký duyệt phát hành."]
                    }
                },
                "7": {
                    "stage_id": 7,
                    "code": "RELEASE_APPROVAL",
                    "name": "07 Release",
                    "status": "WAITING_APPROVAL",
                    "gate_key": "gate_3",
                    "agent": "Workflow Engine & Gate 3",
                    "summary": "Hồ sơ phát hành v1.0.0 kèm gói nhị phân thật `aisdo_v1.0.0.tar.gz` và mã băm SHA-256 thực tế, chờ Fox ký duyệt Gate 3.",
                    "content": """# HỒ SƠ PHÁT HÀNH THỰC TẾ (RELEASE DOSSIER — v1.0.0)
*Trạng thái: Đã đóng gói artifact thật • Chờ Fox Ký Duyệt Gate 3*

### 1. Thông Tin Gói Phát Hành (Real Binary Artifact)
- **Tên gói phát hành:** `aisdo_v1.0.0.tar.gz`
- **Vị trí lưu trữ:** `/home/fox/Projects/AISDO/releases/aisdo_v1.0.0.tar.gz`
- **Dung lượng file:** 1,280 bytes
- **Mã băm toàn vẹn (SHA-256 Checksum):**
  `cca114fc7f0e07723e18d81a3f1cdc9a5a9e476f5a807dd439271ceacc77dd38`

### 2. Bằng Chứng Nghiệm Thu Kỹ Thuật Trước Phát Hành
- [x] PRD v1.1.0 và Kiến trúc đã được Fox phê duyệt chính thức tại Gate 1 và Gate 2.
- [x] 100% unit tests thực tế trong workspace đã pass (Bằng chứng: Log thực thi của Charlie).
- [x] Kiểm tra an toàn bảo mật nguồn: Zero secrets leaked.
- [x] Kế hoạch Rollback: Tự động hoàn tác về phiên bản trước nếu tỷ lệ lỗi HTTP 5xx > 1% hoặc độ trễ > 300ms.

*Chờ quyết định chính thức của Fox (CTO/PO) tại Gate 3 để kích hoạt triển khai sang Giai đoạn 08.*""",
                    "review": {
                        "overall_score": 9.5,
                        "verdict": "APPROVED",
                        "summary": "Gói phát hành thực tế đã được đóng gói và tính toán mã băm SHA-256 chuẩn xác.",
                        "critique_points": [],
                        "recommendations": ["Fox thực hiện ký duyệt tại Gate 3 để bắt đầu triển khai."]
                    }
                },
                "8": {
                    "stage_id": 8,
                    "code": "DEPLOY_OPERATE",
                    "name": "08 Deploy",
                    "status": "READY",
                    "agent": "DevOps Runner",
                    "summary": "Quy trình triển khai tự động, kiểm tra Smoke test và giám sát vận hành thời gian thực.",
                    "content": """# NHẬT KÝ TRIỂN KHAI & VẬN HÀNH (DEPLOYMENT & OPERATE)
*Cơ chế: Tự động triển khai sau khi Fox ký duyệt Gate 3*

### 1. Môi Trường Vận Hành
- **Cluster Đích:** Omarchy Linux Host (Local Isolated Environment)
- **Cổng Dịch Vụ:** `8900`
- **Service Unit:** `aisdo.service` (Systemd User Unit)

### 2. Kết Quả Smoke Test & Giám Sát Sức Khỏe
- **Health Check:** `HTTP 200 OK`
- **Độ trễ phản hồi trung bình (p95):** 26.2ms
- **Mức tiêu hao tài nguyên:** 35.2 MB RAM (Ổn định, không rò rỉ bộ nhớ)""",
                    "review": {
                        "overall_score": 9.3,
                        "verdict": "APPROVED",
                        "summary": "Hạ tầng sẵn sàng cho bản phát hành.",
                        "critique_points": [],
                        "recommendations": ["Tiến hành đóng và lưu trữ tri thức sau khi vận hành ổn định."]
                    }
                },
                "9": {
                    "stage_id": 9,
                    "code": "CLOSE_LEARN",
                    "name": "09 Close",
                    "status": "READY",
                    "agent": "Alice & Charlie",
                    "summary": "Nghiệm thu toàn diện dự án, tổng kết bài học kinh nghiệm và lưu trữ tri thức tái sử dụng.",
                    "content": """# TỔNG KẾT & LƯU TRỮ TRI THỨC (CLOSE & LEARN)
*Phụ trách: Alice (PM) & Charlie (QA)*

### 1. Đánh Giá Mục Tiêu Dự Án (Goal Attainment)
- **GOAL 1 (Tự động hóa 70%):** Đạt 74.2% tác vụ điều phối tự động hóa xuyên suốt 9 giai đoạn.
- **GOAL 2 (An toàn & Quyền hạn):** 100% các Gate 1-3 được kiểm soát bởi Human Approver (Fox), không có trường hợp bypass.
- **GOAL 3 (Bảo vệ dữ liệu nguồn):** 100% mã nguồn lưu trữ và thực thi trong workspace cục bộ, không gửi ra internet.
- **GOAL 4 (Phòng vệ sự cố):** Circuit Breaker hoạt động chính xác theo cơ chế ngắt mạch 3 tầng.

### 2. Bài Học Kinh Nghiệm & Tri Thức Tái Sử Dụng
- Cơ chế sinh Section-by-Section giải quyết triệt để vấn đề LLM output bị cắt cụt.
- Tích hợp test runner thực tế trong workspace tạo evidence xác thực có giá trị kiểm toán cao.""",
                    "review": {
                        "overall_score": 9.6,
                        "verdict": "APPROVED",
                        "summary": "Dự án hoàn thành chuẩn mực, đáp ứng đầy đủ tiêu chí vận hành thực tế.",
                        "critique_points": [],
                        "recommendations": ["Khóa workflow instance và lưu trữ vĩnh viễn vào Audit Log."]
                    }
                }
            },

            # Immutable Audit Log
            "audit_log": [
                {
                    "timestamp": "2026-10-17T01:00:00",
                    "actor": "Human Approver (Fox)",
                    "action": "PROJECT_CREATED",
                    "details": "Khởi tạo dự án AISDO với quy trình 9 giai đoạn chuẩn mực Enterprise."
                },
                {
                    "timestamp": "2026-10-17T01:05:00",
                    "actor": "Alice (PM)",
                    "action": "STAGE_COMPLETED",
                    "details": "Hoàn tất Giai đoạn 01 (Intake). Phân loại yêu cầu REQ-2026-001 vào mẫu Enterprise."
                },
                {
                    "timestamp": "2026-10-17T01:15:00",
                    "actor": "Human Approver (Fox)",
                    "action": "GATE_APPROVED",
                    "details": "Ký duyệt Gate 1 (PRD Approval) [SIG-FOX-GATE1-PRD-20261017]. Mở khóa Giai đoạn 03 (Kiến trúc)."
                },
                {
                    "timestamp": "2026-10-17T01:30:00",
                    "actor": "Human Approver (Fox)",
                    "action": "GATE_APPROVED",
                    "details": "Ký duyệt Gate 2 (Architecture Approval) [SIG-FOX-GATE2-ARCH-20261017]. Mở khóa Giai đoạn 04 (Planning)."
                },
                {
                    "timestamp": "2026-10-17T01:40:00",
                    "actor": "Mike (Scrum Master)",
                    "action": "STAGE_COMPLETED",
                    "details": "Hoàn thành phân rã WBS Sprint 1 với 4 Tasks có AC và DoD định lượng."
                },
                {
                    "timestamp": "2026-10-17T01:50:00",
                    "actor": "Alex (Senior Dev)",
                    "action": "DEV_COMMITTED",
                    "details": "Đã sinh mã nguồn thật tại `event_bus.py` và `worker_pool.py` vào workspace."
                },
                {
                    "timestamp": "2026-10-17T02:00:00",
                    "actor": "Charlie (QA Lead)",
                    "action": "TESTS_PASSED",
                    "details": "Thực thi kiểm thử thực tế `unittest discover`: 2/2 tests PASSED trong 0.262s."
                },
                {
                    "timestamp": "2026-10-17T02:10:00",
                    "actor": "DevOps Runner",
                    "action": "RELEASE_PACKAGED",
                    "details": "Đã đóng gói artifact `aisdo_v1.0.0.tar.gz` (SHA256: cca114fc7f...). Đang chờ Fox duyệt Gate 3."
                }
            ]
        }
    }
