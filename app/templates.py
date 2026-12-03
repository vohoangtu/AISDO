from typing import Dict, Any, List

LIFECYCLE_STAGES = [
    {"id": 1, "code": "INTAKE", "name": "01 Intake", "desc": "Phân tích Khả thi, Phạm vi & Rủi ro", "agent": "Alice (Lead BA/PM)"},
    {"id": 2, "code": "DISCOVERY_PRD", "name": "02 Discovery & PRD", "desc": "Đặc tả Nghiệp vụ 6 phần & Gate 1", "agent": "Alice (PM) & Gate 1"},
    {"id": 3, "code": "ARCHITECTURE", "name": "03 Architecture", "desc": "Giải pháp ADR, Schemas, API & Gate 2", "agent": "Bob (Architect) & Gate 2"},
    {"id": 4, "code": "PLANNING", "name": "04 Planning", "desc": "Ma trận Truy vết RTM & WBS Sprint", "agent": "Mike (Scrum Master)"},
    {"id": 5, "code": "DEVELOPMENT", "name": "05 Development", "desc": "Sinh mã nguồn & Unit Test", "agent": "Alex (Senior Dev)"},
    {"id": 6, "code": "QA_SECURITY", "name": "06 QA & Security", "desc": "Kiểm thử, SAST & Circuit Breaker", "agent": "Charlie (QA Lead)"},
    {"id": 7, "code": "RELEASE_APPROVAL", "name": "07 Release Approval", "desc": "Thẩm định phát hành & Gate 3", "agent": "Workflow Engine & Gate 3"},
    {"id": 8, "code": "DEPLOY_OPERATE", "name": "08 Deploy & Operate", "desc": "Runbook Vận hành, SLA & Smoke Test", "agent": "DevOps Runner"},
    {"id": 9, "code": "CLOSE_LEARN", "name": "09 Close & Learn", "desc": "Nghiệm thu, Codemap & Tri thức", "agent": "Alice & Charlie"}
]

STAGE_DOC_REGISTRY: Dict[int, Dict[str, str]] = {
    1: {"doc_id": "DOC-01", "filename": "01_INTAKE_FEASIBILITY.md", "title": "Hồ Sơ Tiếp Nhận, Phạm Vi & Ma Trận Rủi Ro"},
    2: {"doc_id": "DOC-02", "filename": "02_PRD_SPECIFICATION.md", "title": "Đặc Tả Yêu Cầu Sản Phẩm (PRD), UI Flow & Invariants"},
    3: {"doc_id": "DOC-03", "filename": "03_SOLUTION_ARCHITECTURE.md", "title": "Kiến Trúc Giải Pháp, Code Blueprint, SQL & Migration"},
    4: {"doc_id": "DOC-04", "filename": "04_RTM_WBS_AND_UAT_PLAN.md", "title": "Ma Trận Truy Vết RTM, WBS Đa Sprint & Kịch Bản UAT"},
    5: {"doc_id": "DOC-05", "filename": "05_DEVELOPMENT_HANDOVER.md", "title": "Hồ Sơ Bàn Giao Mã Nguồn & Bằng Chứng TDD"},
    6: {"doc_id": "DOC-06", "filename": "06_QA_SAST_AUDIT_REPORT.md", "title": "Báo Cáo Kiểm Thử Tự Động & Quét Bảo Mật SAST"},
    7: {"doc_id": "DOC-07", "filename": "07_RELEASE_DOSSIER.md", "title": "Hồ Sơ Phát Hành (Release Dossier & SHA-256)"},
    8: {"doc_id": "DOC-08", "filename": "08_OPERATIONS_RUNBOOK.md", "title": "Sổ Tay Vận Hành, Giám Sát SLA & Incident Playbook"},
    9: {"doc_id": "DOC-09", "filename": "09_CLOSE_AND_POSTMORTEM.md", "title": "Hồ Sơ Nghiệm Thu, Postmortem & AST Codemap"},
}

STAGE_SECTIONS: Dict[int, List[Dict[str, str]]] = {
    1: [  # Stage 1: Executive Discovery & Feasibility Intake
        {
            "key": "problem_scope",
            "title": "1. Phân Tích Bài Toán & Giới Hạn Phạm Vi (In-Scope / Out-of-Scope)",
            "prompt": (
                "Phân tích sâu yêu cầu đầu vào thành: (1) Bối cảnh & Nỗi đau nghiệp vụ cốt lõi (Problem Statement), "
                "(2) Giá trị mang lại cho doanh nghiệp (Business Value), (3) Bảng phân định rõ Phạm vi Trong dự án (In-Scope) "
                "và Ngoài dự án (Out-of-Scope) để chống trượt phạm vi (Scope Creep)."
            )
        },
        {
            "key": "stakeholders_assumptions",
            "title": "2. Các Bên Liên Quan, Giả Định & Ràng Buộc Kỹ Thuật",
            "prompt": (
                "Lập danh mục Stakeholders, các Giả định nghiệp vụ (Key Assumptions), Ràng buộc hạ tầng/tuân thủ (Constraints) "
                "và các Câu hỏi làm rõ nghiệp vụ (Clarification Questions & Recommended Defaults) mà BA khuyến nghị."
            )
        },
        {
            "key": "risk_feasibility",
            "title": "3. Ma Trận Rủi Ro Sớm & Đánh Giá Khả Thi (Risk Register)",
            "prompt": (
                "Lập bảng Ma trận Rủi ro (Mã RISK-01..RISK-05, Mô tả rủi ro Nghiệp vụ/Kỹ thuật/Bảo mật, Xác suất, Mức độ tác động, "
                "Giải pháp giảm thiểu cụ thể) và Kết luận đánh giá tính khả thi ban đầu."
            )
        }
    ],
    2: [  # Stage 2: Discovery & PRD (6 Modular Sections)
        {
            "key": "overview",
            "title": "1. Tổng Quan, Tầm Nhìn & Mục Tiêu Định Lượng (OKRs/KPIs)",
            "prompt": (
                "Trình bày 1.1 Bối cảnh chiến lược, 1.2 Tầm nhìn sản phẩm (Product Vision), "
                "1.3 Bảng mục tiêu theo input, chỉ tiêu chưa có nguồn ghi Đề xuất — cần xác nhận; không ép số lượng. Các cột (Goal ID, Chỉ số đo lường KPI, Mức cơ sở hiện tại, Mục tiêu cam kết)."
            )
        },
        {
            "key": "user_stories",
            "title": "2. Đặc Tả Persona, User Stories BDD & Luồng Trạng Thái Màn Hình (UI/UX Flow)",
            "prompt": (
                "Đặc tả chân dung người dùng (Personas), các User Stories bao phủ đầy đủ yêu cầu gốc, đánh số theo số lượng thực tế chuẩn BDD (Given - When - Then + AC định lượng), "
                "kèm Bảng Đặc tả Luồng Màn hình / Giao diện (Screen/View ID, Mục đích, Các trạng thái bắt buộc: Loading / Empty / Error / Success) để liên kết chặt từ UX xuống API."
            )
        },
        {
            "key": "competitors",
            "title": "3. Phân Tích Giải Pháp Thay Thế & Ma Trận Định Vị",
            "prompt": (
                "So sánh giải pháp xây dựng dự án này với các công cụ/giải pháp hiện có trên thị trường (Bảng so sánh ưu/nhược điểm) "
                "và vẽ sơ đồ Mermaid `quadrantChart` chuẩn syntax (lưu ý không dùng dấu ngoặc đơn hoặc ngoặc kép trong tên điểm)."
            )
        },
        {
            "key": "requirements",
            "title": "4. Danh Mục Yêu Cầu (WHEN-THEN REQs) & Luật Bất Biến (Domain Invariants)",
            "prompt": (
                "Theo chuẩn ECC Spec-Miner, lập 2 bảng Markdown: "
                "(1) Bảng Functional Requirements (đánh số REQ theo yêu cầu thực tế) với các cột: `Mã REQ`, `Ưu Tiên (P0/P1)`, `Thực Thể (Entities)`, "
                "`Hành Vi Kích Hoạt (WHEN -> THEN)`, `Cơ Chế Cưỡng Chế (Enforced By: DB/Service/API)`, `Triggers / Depends On`; "
                "(2) Bảng Luật Bất Biến Nghiệp Vụ (đánh số INV theo luật nghiệp vụ thực tế, không tự thêm để đủ số lượng) với các cột: "
                "`Mã INV`, `Quy Tắc Bất Biến`, `Tầng Cưỡng Chế`, `Hành Động Khi Vi Phạm`."
            )
        },
        {
            "key": "nfr_security",
            "title": "5. Yêu Cầu Phi Chức Năng (NFR), SLA & An Toàn Dữ Liệu",
            "prompt": (
                "Lập bảng NFR định lượng (`NFR-PERF`, `NFR-SEC`, `NFR-REL`, `NFR-AUD`, `NFR-MAINT`) kèm ngưỡng SLA có nguồn từ input hoặc ghi rõ Đề xuất — cần xác nhận "
                "(chỉ áp dụng các tiêu chí phù hợp sản phẩm) và phương pháp kiểm thử nghiệm thu."
            )
        },
        {
            "key": "raci_dod",
            "title": "6. Tiêu Chí Hoàn Thành (DoD) & Ma Trận Trách Nhiệm RACI",
            "prompt": (
                "Xây dựng danh sách kiểm tra Definition of Done (DoD) bắt buộc trước khi nghiệm thu và "
                "Bảng Ma trận RACI (Responsible, Accountable, Consulted, Informed) xuyên suốt 9 giai đoạn SDLC."
            )
        }
    ],
    3: [  # Stage 3: Solution Architecture (6 Modular Sections)
        {
            "key": "adr_decisions",
            "title": "1. Hồ Sơ Quyết Định Kiến Trúc & Đánh Đổi (ADR Trade-offs)",
            "prompt": (
                "Lập ít nhất 3 Hồ sơ Quyết định Kiến trúc (`ADR-01`: Mô hình kiến trúc, `ADR-02`: Cơ sở dữ liệu & Lưu trữ, "
                "`ADR-03`: Cơ chế giao tiếp & Bảo mật). Mỗi ADR trình bày rõ: Bối cảnh, Các phương án cân nhắc (Option A vs Option B), "
                "Quyết định lựa chọn và Đánh đổi kỹ thuật (Trade-offs)."
            )
        },
        {
            "key": "pattern_diagram",
            "title": "2. Kiến Trúc Tổng Thể & Sơ Đồ Luồng (Component & Sequence)",
            "prompt": (
                "Mô tả chi tiết các tầng kiến trúc và vẽ 2 sơ đồ Mermaid chuẩn syntax: "
                "(1) Sơ đồ thành phần `flowchart TD` (bọc nhãn có ký tự đặc biệt trong dấu ngoặc kép `id[\"Nhãn\"]`) và "
                "(2) Sơ đồ tuần tự `sequenceDiagram` mô tả luồng xử lý một giao dịch cốt lõi từ Client qua các tầng đến Database."
            )
        },
        {
            "key": "tech_stack",
            "title": "3. Bản Vẽ Triển Khai Cấp Độ File (Code Blueprint) & Ước Lượng Tài Nguyên",
            "prompt": (
                "Theo chuẩn ECC Code-Architect, trình bày: "
                "(1) Bảng `Files to Create / Modify` (`Đường Dẫn File`, `Trách Nhiệm Chính`, `Public Interfaces / Classes`, `Dependencies`), "
                "(2) Trình tự xây dựng 6 bước chuẩn ECC (`1. Types/Schemas -> 2. Core Domain -> 3. Persistence/Locks -> 4. Service/API -> 5. 8-Edge-Case Tests -> 6. Codemap`), "
                "(3) Bảng Technology Stack Matrix & Capacity Sizing (CPU, RAM, IOPS, Băng thông, Dung lượng lưu trữ tăng trưởng 1 năm)."
            )
        },
        {
            "key": "data_models",
            "title": "4. Thiết Kế Cơ Sở Dữ Liệu, Chống Race Condition & Kịch Bản Migration (UP/DOWN)",
            "prompt": (
                "Theo chuẩn ECC Database-Reviewer, thiết kế mô hình dữ liệu 3NF với khối mã `sql` chứa đầy đủ `CREATE TABLE`, "
                "chỉ mục tối ưu (`CREATE INDEX`), Chiến lược Khóa Giao dịch & Chống Race Condition (`Optimistic Locking version_id`, `Lock Ordering`), "
                "và Kịch bản Chuyển đổi / Nâng cấp CSDL (`UP Migration`, `DOWN Rollback Migration` & `Seed Data`) đảm bảo tính liên tục khi nâng cấp phiên bản."
            )
        },
        {
            "key": "apis_events",
            "title": "5. Đặc Tả Hợp Đồng API (REST Contracts) & Xử Lý Lỗi",
            "prompt": (
                "Lập bảng danh mục REST API Endpoints (`Method`, `Path`, `Mục đích`, `Auth`, `Rate Limit`), mẫu JSON Request/Response "
                "cho các API quan trọng nhất và Chuẩn mã lỗi doanh nghiệp (Error Code Taxonomy & Retry/Idempotency Strategy)."
            )
        },
        {
            "key": "security_circuit",
            "title": "6. Mô Hình Đe Dọa (STRIDE Threat Model) & Circuit Breaker",
            "prompt": (
                "Phân tích bảo mật theo khung STRIDE (Spoofing, Tampering, Repudiation, Information Disclosure, DoS, Elevation of Privilege), "
                "cơ chế cô lập Sandbox và vẽ sơ đồ trạng thái `stateDiagram-v2` cho Circuit Breaker (dùng `HALF_OPEN` có gạch dưới)."
            )
        }
    ],
    4: [  # Stage 4: Planning, RTM & WBS
        {
            "key": "rtm_matrix",
            "title": "1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)",
            "prompt": (
                "Lập bảng **Requirements Traceability Matrix (RTM)** đối chiếu 1-1 từ `Mã REQ (Stage 2)` và `Mã INV` -> `User Story & AC` "
                "-> `Thành phần Kiến trúc / Bảng DB / API (Stage 3)` -> `Mã Task WBS (TSK-01..TSK-07)` -> `Kịch bản Kiểm thử QA (Stage 6: UAT-01..UAT-07)`, "
                "đảm bảo độ bao phủ 100% yêu cầu không bỏ sót."
            )
        },
        {
            "key": "wbs_sprint",
            "title": "2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử 8 Biên (ECC TDD)",
            "prompt": (
                "Theo chuẩn ECC Planner & TDD-Guide, phân rã thành bảng WBS gồm 6–8 Task kỹ thuật cấp Enterprise (`TSK-01`..`TSK-07`) "
                "bao phủ toàn diện các tầng kiến trúc (Persistence Repository, Core Domain Service, Cryptographic Security & Audit, Business Invariants Validator, REST API Controller, Analytics Telemetry, Resilience Circuit Breaker). "
                "Mỗi task có `Module Kỹ Thuật` (snake_case, theo cấu trúc source code của Tech Stack), `Dependencies`, `Risk Level (Low/Med/High)`, `Priority`, `Story Points`, `Tiêu chí hoàn thành & Ca kiểm thử biên trọng tâm (súc tích, tập trung vào ca biên rủi ro cao nhất)` "
                "và đính kèm khối ```json ... ``` danh sách các task ở cuối."
            )
        },
        {
            "key": "uat_test_plan",
            "title": "3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Master Test Plan & UAT)",
            "prompt": (
                "Xây dựng Kế hoạch Kiểm thử 3 tầng (Unit, Integration, E2E/UAT) và lập Bảng Kịch Bản Kiểm Thử Nghiệm Thu Người Dùng (`UAT-01`..`UAT-07`) "
                "bao phủ đầy đủ 100% các yêu cầu nghiệp vụ và luật bất biến, với các cột: `Mã UAT`, `Mã REQ/INV Liên Kết`, `Tiền Điều Kiện`, `Các Bước Thao Tác`, `Dữ Liệu Kiểm Thử`, `Kết Quả Nghiệm Thu Kỳ Vọng`."
            )
        }
    ],
    5: [
        {
            "key": "code_implementation",
            "title": "Mã Nguồn Phát Triển & Unit Test",
            "prompt": "Alex (Senior Dev) triển khai code implementation hoàn chỉnh, kèm unit tests trong môi trường Git workspace cô lập."
        }
    ],
    6: [
        {
            "key": "qa_security_audit",
            "title": "Báo Cáo Kiểm Thử & Quét Bảo Mật SAST",
            "prompt": "Charlie (QA) thực thi bộ test suite, kiểm tra độ phủ, quét AST SAST/Secret và xác nhận trạng thái Circuit Breaker."
        }
    ],
    7: [
        {
            "key": "release_dossier",
            "title": "Hồ Sơ Phát Hành (Release Dossier & Gate 3)",
            "prompt": "Tổng hợp Release Candidate gồm Checksum SHA-256, Báo cáo test QA đạt chuẩn, 0 lỗ hổng bảo mật và Kế hoạch Rollback."
        }
    ],
    8: [
        {
            "key": "deployment_record",
            "title": "Nhật Ký Triển Khai & Giám Sát Vận Hành",
            "prompt": "Ghi nhận kết quả Smoke Test các module thực tế, Health Check và độ trễ vận hành."
        }
    ],
    9: [
        {
            "key": "postmortem_knowledge",
            "title": "Hồ Sơ Nghiệm Thu & Đóng Dự Án",
            "prompt": "Tổng hợp nghiệm thu sản phẩm, bài học kinh nghiệm (Postmortem/Lessons Learned) và đóng workflow."
        }
    ]
}


SCENARIO_SECTION_EXTRAS: Dict[str, Dict[int, List[Dict[str, str]]]] = {
    "greenfield": {
        1: [{
            "key": "roadmap_horizon",
            "title": "4. Lộ Trình Nhiều Tháng Và Lát Cắt Đầu",
            "prompt": "Chỉ dựng lát cắt đầu có thể phát hành. Các tháng sau ghi vào cột mốc, không đưa vào sprint 1.",
        }],
        3: [{
            "key": "adr_horizon",
            "title": "7. ADR Sống Nhiều Tháng",
            "prompt": "Mỗi ADR ghi phương án đã loại và hệ quả sau nhiều tháng. Giữ tech stack đã chốt.",
        }],
    },
    "brownfield": {
        1: [{
            "key": "baseline_behavior",
            "title": "4. Hành Vi Đang Chạy Và Vùng Không Được Đụng",
            "prompt": "Tách hành vi đã có khỏi việc sắp thêm. Ghi lệnh test hiện tại và module không được sửa trong lát này.",
        }],
        4: [{
            "key": "protect_then_change",
            "title": "4. Test Bảo Vệ Trước Khi Sửa",
            "prompt": "WBS xếp task đọc và test bảo vệ trước task tính năng. Module cũ dùng action MODIFY.",
        }],
    },
    "migration": {
        1: [{
            "key": "current_state",
            "title": "4. Hiện Trạng, Phần Dở Và Dữ Liệu Phải Giữ",
            "prompt": "Liệt kê phần đang chạy, phần dở, nợ và dữ liệu không được mất. Chưa lập kế hoạch viết lại toàn bộ.",
        }],
        3: [{
            "key": "strangler_wave",
            "title": "7. Kiến Trúc Strangler Theo Wave",
            "prompt": "Façade, đường lùi từng wave, và repo nào thuộc wave nào. Wave sau chờ tiêu chí thoát của wave trước.",
        }],
        4: [{
            "key": "wave_wbs",
            "title": "4. WBS Gắn Wave Cắt Chuyển",
            "prompt": "Mỗi task ghi cutover_wave. Không xếp việc WAVE sau vào sprint của wave đang mở.",
        }],
    },
}


def get_sections_for_stage(stage_id: int, scenario: str = "") -> List[Dict[str, str]]:
    base = [dict(section) for section in STAGE_SECTIONS.get(stage_id, [])]
    extras = SCENARIO_SECTION_EXTRAS.get((scenario or "").strip().lower(), {}).get(stage_id, [])
    return base + [dict(section) for section in extras]


get_sections_for_phase = get_sections_for_stage


TECH_STACK_REGISTRY: Dict[str, Dict[str, Any]] = {
    "php-laravel13": {
        "name": "PHP 8.5 / Laravel 13 / DDD Clean Architecture",
        "language": "php",
        "version": "8.5",
        "framework": "laravel13",
        "paradigm": "framework",
        "extension": ".php",
        "src_dir": "app",
        "test_dir": "tests",
        "test_command": "php artisan test",
        "layers": {
            "domain": "app/Domain",
            "application": "app/Application",
            "infrastructure": "app/Infrastructure",
            "presentation": "app/Http"
        }
    },
    "php-vanilla": {
        "name": "PHP 8.5 Vanilla (Standard Library / PDO / PSR-4)",
        "language": "php",
        "version": "8.5",
        "framework": "vanilla",
        "paradigm": "vanilla",
        "extension": ".php",
        "src_dir": "src",
        "test_dir": "tests",
        "test_command": "php tests/runner.php",
        "layers": {
            "domain": "src/Domain",
            "application": "src/Application",
            "infrastructure": "src/Infrastructure",
            "presentation": "src/Presentation"
        }
    },
    "golang-gin": {
        "name": "Golang / Gin / GORM Microservice",
        "language": "go",
        "version": "1.22",
        "framework": "gin",
        "paradigm": "framework",
        "extension": ".go",
        "src_dir": "internal",
        "test_dir": "internal",
        "test_command": "go test -v ./...",
        "layers": {
            "domain": "internal/domain",
            "application": "internal/usecase",
            "infrastructure": "internal/repository",
            "presentation": "internal/handler"
        }
    },
    "golang-vanilla": {
        "name": "Golang Vanilla (net/http Standard Library)",
        "language": "go",
        "version": "1.22",
        "framework": "vanilla",
        "paradigm": "vanilla",
        "extension": ".go",
        "src_dir": "internal",
        "test_dir": "internal",
        "test_command": "go test -v ./...",
        "layers": {
            "domain": "internal/domain",
            "application": "internal/service",
            "infrastructure": "internal/store",
            "presentation": "internal/api"
        }
    },
    "node-typescript": {
        "name": "Node.js / TypeScript / NestJS / Clean Architecture",
        "language": "typescript",
        "version": "5.5",
        "framework": "nestjs",
        "paradigm": "framework",
        "extension": ".ts",
        "src_dir": "src",
        "test_dir": "tests",
        "test_command": "npx vitest run",
        "layers": {
            "domain": "src/domain",
            "application": "src/application",
            "infrastructure": "src/infrastructure",
            "presentation": "src/presentation"
        }
    },
    "node-vanilla": {
        "name": "Node.js Vanilla (Native HTTP / TypeScript)",
        "language": "typescript",
        "version": "5.5",
        "framework": "vanilla",
        "paradigm": "vanilla",
        "extension": ".ts",
        "src_dir": "src",
        "test_dir": "tests",
        "test_command": "npm test",
        "layers": {
            "domain": "src/domain",
            "application": "src/application",
            "infrastructure": "src/infrastructure",
            "presentation": "src/presentation"
        }
    },
    "python-fastapi": {
        "name": "Python 3.12 / FastAPI / Clean Architecture",
        "language": "python",
        "version": "3.12",
        "framework": "fastapi",
        "paradigm": "framework",
        "extension": ".py",
        "src_dir": "src",
        "test_dir": "tests",
        "test_command": "python -m unittest discover tests -v",
        "layers": {
            "domain": "src/domain",
            "application": "src/application",
            "infrastructure": "src/infrastructure",
            "presentation": "src/presentation"
        }
    },
    "python-vanilla": {
        "name": "Python 3.12 Vanilla (Standard Library Pure DDD)",
        "language": "python",
        "version": "3.12",
        "framework": "vanilla",
        "paradigm": "vanilla",
        "extension": ".py",
        "src_dir": "src",
        "test_dir": "tests",
        "test_command": "python -m unittest discover tests -v",
        "layers": {
            "domain": "src/domain",
            "application": "src/application",
            "infrastructure": "src/infrastructure",
            "presentation": "src/presentation"
        }
    },
    "rust-axum": {
        "name": "Rust / Axum / Tokio High-Perf",
        "language": "rust",
        "version": "2024",
        "framework": "axum",
        "paradigm": "framework",
        "extension": ".rs",
        "src_dir": "src",
        "test_dir": "tests",
        "test_command": "cargo test",
        "layers": {
            "domain": "src/domain",
            "application": "src/application",
            "infrastructure": "src/infrastructure",
            "presentation": "src/presentation"
        }
    }
}

SCALE_TIERS: Dict[str, Dict[str, Any]] = {
    "1k": {
        "code": "1k",
        "title": "Tier 1: 1.000 CCU",
        "target_ccu": 1000,
        "throughput_rps": "200 - 1.000 RPS",
        "p95_slo_ms": 50,
        "topology": "In-Memory Worker Mode (Octane / FrankenPHP / Fastify) + Optimistic Concurrency Control",
        "database_strategy": "Optimized SQLite WAL / Single PostgreSQL with Connection Pool",
        "caching": "In-process Memory Cache / Redis Single-Node"
    },
    "10k": {
        "code": "10k",
        "title": "Tier 2: 10.000 CCU",
        "target_ccu": 10000,
        "throughput_rps": "2.000 - 10.000 RPS",
        "p95_slo_ms": 40,
        "topology": "Stateless Horizontal Clustered Monolith + Load Balancer + Redis Cluster",
        "database_strategy": "1 Primary Master (Writes) + 3 Read Replicas (Reads)",
        "caching": "Distributed Redis Cluster (Master-Replica with Sentinel)"
    },
    "100k": {
        "code": "100k",
        "title": "Tier 3: 100.000 CCU",
        "target_ccu": 100000,
        "throughput_rps": "20.000 - 100.000 RPS",
        "p95_slo_ms": 30,
        "topology": "Event-Driven Microservices + Apache Kafka Partitioned Streaming",
        "database_strategy": "Database Sharding (Vitess / Citus / Horizontal Shards)",
        "caching": "Multi-tier Edge CDN + Redis + Saga Orchestrator"
    },
    "1m": {
        "code": "1m",
        "title": "Tier 4: 1.000.000 CCU (Hyper-Scale)",
        "target_ccu": 1000000,
        "throughput_rps": "200.000 - 1.000.000+ RPS",
        "p95_slo_ms": 20,
        "topology": "Hot-path Go/Rust Gateway + CQRS & Event Sourcing + Multi-Region Active-Active",
        "database_strategy": "ScyllaDB / Cassandra + Sharded Distributed Write Engine",
        "caching": "Global Anycast Edge CDN + CQRS Read Optimized Views"
    }
}


def get_tech_stack_info(stack_key: str) -> Dict[str, Any]:
    norm = (stack_key or "").lower().strip()
    return TECH_STACK_REGISTRY.get(norm, TECH_STACK_REGISTRY.get("python-fastapi", {}))


def get_scale_tier_info(tier_key: str) -> Dict[str, Any]:
    norm = (tier_key or "").lower().strip()
    return SCALE_TIERS.get(norm, SCALE_TIERS.get("1k", {}))
