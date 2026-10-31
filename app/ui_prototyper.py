"""Universal Dynamic Spec-Driven UI Prototype Engine for AISDO Enterprise (Stage 02 Discovery & PRD).

Architecture Principles:
1. SPECIFICATION-DRIVEN (Zero Hardcoded Domain Lock-in):
   - Dynamically parses ANY PRD specification (FinTech, DevOps, E-Commerce, Healthcare, Logistics, SaaS/CRM, etc.).
   - Extracts exact Screens (SCR-01 to SCR-xx), Invariants (INV-01 to INV-xx), User Stories (US01 to USxx), Personas, and API mappings.
   - Compiles an interactive, standalone single-file Web Application (HTML5 + Tailwind CSS v3 CDN + Vanilla Reactive JS) strictly reflecting that specific PRD.

2. PRD SECTION 2.3 SCREEN STATE FLOW CONFORMANCE:
   - Every individual screen has dedicated, distinct views for:
     * Loading State (.state-loading): Shimmer/Skeleton matching screen purpose (datatable shimmer, chart sparkline shimmer, stepper shimmer, or grid shimmer).
     * Empty State (.state-empty): Screen-specific empty illustration, message, and call-to-action button.
     * Error State (.state-error): Screen-specific alert banner, error code, and retry button.
     * Success State (.state-success): Interactive domain workspace with CRUD actions, search, filters, and business invariant checks.

3. DOMAIN-CONTEXTUAL DISPATCHER:
   - High-fidelity interactive components customized for the detected domain:
     * banking_fintech: Real-time settlement stream, SHA-256 hash chain inspector, transfer modal, balance constraints, OCC simulation.
     * devops_tools: Git repo/branch browser, deploy pipeline console with live build terminal, cgroup CPU/RAM sparklines, crash dump inspector.
     * ecommerce: Product showcase, faceted search, PDP with variants & 8-module specs sheet, O2O lead reservation with VN phone regex, spec comparison matrix, back-office catalog with INV-01 price checks.
     * general_enterprise / healthcare / logistics / saas_crm: Universal dynamic records datatable, filter facets, record inspection form enforcing PRD invariants, and append-only audit trail.

4. TWO-WAY HOST BRIDGE (window.__AISDO_BRIDGE__):
   - Allows external AISDO Inspector to toggle screens (AISDO_SWITCH_SCREEN), switch simulation states (AISDO_SET_STATE), toggle click-to-inspect (AISDO_TOGGLE_INSPECT), and receive selected element metadata (AISDO_ELEMENT_SELECTED).

5. MODERN REACT SCAFFOLD GENERATOR:
   - Generates a full Vite + React 18 + Tailwind project in workspaces/{project_id}/frontend reflecting the exact same PRD screens and state machines.
"""

import os
import re
import json
import html
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("aisdo.prototyper")


class UIPrototyper:
    r"""Universal Domain-Agnostic UI Prototype Engine for AISDO Enterprise (Stage 02 Discovery & PRD)."""

    def __init__(self, workspaces_dir: str = "workspaces"):
        self.workspaces_dir = workspaces_dir

    def get_prototype_dir(self, project_id: str) -> str:
        proto_dir = os.path.join(self.workspaces_dir, project_id, "docs", "prototype")
        os.makedirs(proto_dir, exist_ok=True)
        return proto_dir

    def get_prototype_file_path(self, project_id: str) -> str:
        return os.path.join(self.get_prototype_dir(project_id), "index.html")

    def get_frontend_dir(self, project_id: str) -> str:
        fe_dir = os.path.join(self.workspaces_dir, project_id, "frontend")
        os.makedirs(fe_dir, exist_ok=True)
        return fe_dir

    # =========================================================================
    # 1. DESIGN SYSTEM SPECIFICATION (DESIGN.MD)
    # =========================================================================

    def get_or_create_design_system(
        self,
        project_id: str,
        project_name: str,
        project_idea: str,
        domain: str = "general_enterprise"
    ) -> Dict[str, Any]:
        """Generates or retrieves workspaces/{project_id}/docs/DESIGN.md design tokens."""
        docs_dir = os.path.join(self.workspaces_dir, project_id, "docs")
        os.makedirs(docs_dir, exist_ok=True)
        design_path = os.path.join(docs_dir, "DESIGN.md")

        color_palettes = {
            "ecommerce": {
                "primary": "#2563eb", "primary_light": "#3b82f6", "accent": "#f59e0b",
                "bg_dark": "#070b14", "bg_card": "#0f172a", "border": "#1e293b",
                "theme_name": "Modern Retail High-Density Dark"
            },
            "banking_fintech": {
                "primary": "#059669", "primary_light": "#10b981", "accent": "#0ea5e9",
                "bg_dark": "#060d17", "bg_card": "#0c192c", "border": "#162b4c",
                "theme_name": "Institutional Swiss FinTech Dark"
            },
            "devops_tools": {
                "primary": "#6366f1", "primary_light": "#818cf8", "accent": "#10b981",
                "bg_dark": "#05070f", "bg_card": "#0d111e", "border": "#1f293d",
                "theme_name": "Engine Room Terminal Dark"
            },
            "healthcare": {
                "primary": "#0284c7", "primary_light": "#38bdf8", "accent": "#14b8a6",
                "bg_dark": "#06131c", "bg_card": "#0b1f2e", "border": "#16344d",
                "theme_name": "Clinical Precision Dark"
            },
            "logistics": {
                "primary": "#d97706", "primary_light": "#f59e0b", "accent": "#2563eb",
                "bg_dark": "#0f0e0b", "bg_card": "#1c1913", "border": "#2e291f",
                "theme_name": "Fleet Dispatch High-Contrast"
            },
            "saas_crm": {
                "primary": "#4f46e5", "primary_light": "#6366f1", "accent": "#ec4899",
                "bg_dark": "#090914", "bg_card": "#131326", "border": "#222240",
                "theme_name": "Modern Enterprise SaaS"
            },
            "general_enterprise": {
                "primary": "#3b82f6", "primary_light": "#60a5fa", "accent": "#10b981",
                "bg_dark": "#0b0f17", "bg_card": "#111827", "border": "#1f2937",
                "theme_name": "Universal Enterprise Dark"
            }
        }

        pal = color_palettes.get(domain, color_palettes["general_enterprise"])

        tokens = {
            "primary": pal["primary"],
            "primary_light": pal["primary_light"],
            "accent": pal["accent"],
            "bg_dark": pal["bg_dark"],
            "bg_card": pal["bg_card"],
            "border": pal["border"],
            "font_family": "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
            "colors": {
                "primary": pal["primary"],
                "primary_light": pal["primary_light"],
                "accent": pal["accent"],
                "bg_dark": pal["bg_dark"],
                "bg_card": pal["bg_card"],
                "border": pal["border"],
                "text_primary": "#f8fafc",
                "text_secondary": "#94a3b8"
            },
            "spacing": {"container_max_w": "max-w-7xl", "card_padding": "p-5", "border_radius": "rounded-2xl"},
            "typography": {"heading_1": "text-2xl font-extrabold tracking-tight", "body": "text-xs font-normal leading-relaxed"}
        }

        if not os.path.exists(design_path):
            design_md_content = f"""# Design System Specification — {project_name}

> Auto-generated by AISDO UI Prototyper conforming to PRD specifications.
> Domain: **{domain.upper()}** | Theme: **{pal['theme_name']}**

## 1. Visual Foundation
- **Font Family**: Plus Jakarta Sans, system fallback
- **Primary Color**: `{pal['primary']}`
- **Primary Light**: `{pal['primary_light']}`
- **Accent Color**: `{pal['accent']}`
- **Background Root**: `{pal['bg_dark']}`
- **Card Background**: `{pal['bg_card']}`
- **Border Surface**: `{pal['border']}`

## 2. Layout & Spacing Rules
- Screen padding: `px-4 lg:px-8 py-6`
- Card border radius: `rounded-2xl`
- Interactive buttons: `rounded-xl font-semibold shadow-sm transition`

## 3. PRD 2.3 State Representation
- **Loading State**: Shimmer animated skeleton placeholders.
- **Empty State**: Clear contextual message, centered box icon, call-to-action button.
- **Error State**: Non-blocking alert banner with retry action and error details.
- **Success State**: High-fidelity interactive UI with real business invariant enforcement.
"""
            try:
                with open(design_path, "w", encoding="utf-8") as f:
                    f.write(design_md_content)
            except Exception as e:
                logger.warning(f"[UIPrototyper] Could not write DESIGN.md: {e}")

        return tokens

    # =========================================================================
    # 2. UNIVERSAL SPECIFICATION PARSER & DOMAIN CLASSIFIER
    # =========================================================================

    def detect_domain(self, project_name: str, project_idea: str, prd_content: str) -> str:
        """Classifies the project into an architectural domain category using weighted semantic scoring."""
        name_idea = f"{project_name} {project_idea}".lower()
        content = (prd_content or "").lower()

        scores = {
            "ecommerce": 0,
            "banking_fintech": 0,
            "healthcare": 0,
            "logistics": 0,
            "saas_crm": 0,
            "devops_tools": 0
        }

        keywords = {
            "ecommerce": ["cửa hàng", "bán lẻ", "shop", "điện thoại", "e-commerce", "thương mại", "giỏ hàng", "mua sắm", "đặt hàng", "store", "product", "sku", "biến thể"],
            "banking_fintech": ["ngân hàng", "banking", "bank", "tài chính", "fintech", "liên ngân hàng", "settlement", "gateway", "ví điện tử", "chuyển tiền", "tài khoản", "giao dịch", "transaction", "đối soát"],
            "healthcare": ["bệnh viện", "y tế", "khám bệnh", "bác sĩ", "bệnh nhân", "healthcare", "phòng khám", "toa thuốc", "clinic", "bệnh án", "viện phí"],
            "logistics": ["vận tải", "kho vận", "logistics", "vận chuyển", "kho bãi", "giao hàng", "chuyến xe", "fleet", "warehouse", "vận đơn"],
            "saas_crm": ["khách hàng", "crm", "lead", "cơ hội", "sales", "doanh số", "deal", "pipeline", "chăm sóc khách"],
            "devops_tools": ["git", "pipeline", "ci/cd", "devops", "mã nguồn", "docker", "orchestrator", "automation", "kubernetes", "ast", "compiler", "deploy", "instance", "cgroup"]
        }

        for domain, kw_list in keywords.items():
            for kw in kw_list:
                if kw in name_idea:
                    scores[domain] += 5
                if kw in content:
                    scores[domain] += 1

        top_domain = max(scores, key=scores.get)
        if scores[top_domain] >= 3:
            return top_domain
        return "general_enterprise"

    def extract_prd_structure(self, prd_content: str, project_name: str, project_idea: str) -> Dict[str, Any]:
        """Extracts User Stories, Domain Invariants, Screen Flows, Personas and Entities from ANY PRD."""
        content = prd_content or ""
        domain = self.detect_domain(project_name, project_idea, content)

        # 1. Parse User Stories (US01 to USxx)
        us_pattern = re.compile(
            r"(?:^|\n)#{1,4}\s*(US\d{2})[:\s]+([^\n]+)([\s\S]*?)(?=(?:\n#{1,4}\s*US\d{2}|\n##\s|\Z))",
            re.M
        )
        stories = []
        for m in us_pattern.finditer(content):
            us_id = m.group(1).strip()
            title = m.group(2).strip()
            body = m.group(3)

            as_a_m = re.search(r"(?:As a|\*\*As a\*\*|Là một|\*\*Là một\*\*)\s+([^\n,\.]+)", body, re.I)
            as_a = as_a_m.group(1).strip() if as_a_m else "Người dùng hệ thống"

            want_m = re.search(r"(?:I want to|\*\*I want to\*\*|Tôi muốn|\*\*Tôi muốn\*\*)\s+([^\n,\.]+)", body, re.I)
            want = want_m.group(1).strip() if want_m else "Thực hiện thao tác nghiệp vụ"

            so_m = re.search(r"(?:So that|\*\*So that\*\*|Để|\*\*Để\*\*)\s+([^\n\.]+)", body, re.I)
            so = so_m.group(1).strip() if so_m else "Đạt được kết quả mong đợi"

            acs = re.findall(r"(?:-\s*)?\*\*(AC-\d+\.\d+)\*\*:?\s*([^\n]+)", body)
            if not acs:
                acs = re.findall(r"(AC-\d+\.\d+):?\s*([^\n]+)", body)

            stories.append({
                "id": us_id,
                "title": title,
                "persona": as_a,
                "intent": want,
                "benefit": so,
                "criteria": [f"{k}: {v.strip()}" for k, v in acs]
            })

        if not stories:
            if domain == "banking_fintech":
                stories = [
                    {"id": "US01", "title": "Thực Thi & Giám Sát Giao Dịch Thanh Toán", "persona": "Giao dịch viên", "intent": "Khởi tạo lệnh chuyển tiền liên ngân hàng", "benefit": "Giao dịch được đối soát và sinh mã băm SHA-256 tức thời", "criteria": ["AC-01.1: Xử lý giao dịch dưới 1 giây", "AC-01.2: Checksum toàn vẹn SHA-256"]},
                    {"id": "US02", "title": "Truy Vết Kiểm Toán & Toàn Vẹn Khối Hash", "persona": "Kiểm toán viên", "intent": "Kiểm tra chuỗi khối nhật ký giao dịch", "benefit": "Phát hiện lập tức bản ghi bị can thiệp trái phép", "criteria": ["AC-02.1: Chuỗi Append-only", "AC-02.2: Cảnh báo CHAIN_BROKEN"]}
                ]
            elif domain == "devops_tools":
                stories = [
                    {"id": "US01", "title": "Duyệt Repository & Triển Khai Nhanh", "persona": "Developer", "intent": "Chọn branch và bấm triển khai bản demo", "benefit": "Môi trường được cấp phát tự động trong 30 giây", "criteria": ["AC-01.1: Đồng bộ git workspace", "AC-01.2: Cấp phát port độc quyền"]},
                    {"id": "US02", "title": "Giám Sát Tài Nguyên & Chẩn Đoán Sự Cố", "persona": "SRE / QA", "intent": "Xem live log và biểu đồ cgroup metrics", "benefit": "Phát hiện sớm lỗi CrashLoopBackoff", "criteria": ["AC-02.1: Streaming log terminal", "AC-02.2: Cảnh báo quá tải RAM 85%"]}
                ]
            else:
                stories = [
                    {"id": "US01", "title": f"Tra cứu & Tổng quan {project_name}", "persona": "Người dùng", "intent": "Xem dashboard thống kê và chỉ số hoạt động", "benefit": "Nắm bắt bức tranh tổng thể tức thời", "criteria": ["AC-01.1: Tải dữ liệu dưới 1 giây", "AC-01.2: Hiển thị biểu đồ trực quan"]},
                    {"id": "US02", "title": "Tìm kiếm & Lọc dữ liệu thông minh", "persona": "Chuyên viên nghiệp vụ", "intent": "Tìm kiếm nhanh không dấu và lọc đa chiều", "benefit": "Thu hẹp phạm vi tra cứu chính xác", "criteria": ["AC-02.1: Hỗ trợ tiếng Việt", "AC-02.2: Phản hồi tức thì"]},
                    {"id": "US03", "title": "Khởi tạo & Cập nhật bản ghi nghiệp vụ", "persona": "Nhân viên vận hành", "intent": "Nhập form dữ liệu với kiểm tra hợp lệ", "benefit": "Đảm bảo dữ liệu chính xác và đầy đủ", "criteria": ["AC-03.1: Kiểm tra ràng buộc bắt buộc", "AC-03.2: Lưu vết thay đổi"]}
                ]

        # 2. Universal Invariant Parser (Supports tables of 4-5 cols and bullet lists)
        invariants = []
        for line in content.splitlines():
            sline = line.strip()
            # Table format with INV-xx
            if sline.startswith("|") and "INV-" in sline:
                cols = [c.strip() for c in sline.split("|")[1:-1]]
                if len(cols) >= 3:
                    m_id = re.search(r"(INV-\d{2})", cols[0])
                    if m_id:
                        inv_id = m_id.group(1)
                        if len(cols) == 4:
                            rule = re.sub(r"^\*\*([^\*]+)\*\*:?\s*", "", cols[1])
                            name_m = re.search(r"^\*\*([^\*]+)\*\*", cols[1])
                            name = name_m.group(1).strip() if name_m else inv_id
                            invariants.append({
                                "id": inv_id,
                                "name": name,
                                "rule": rule.strip(),
                                "enforcement": cols[2],
                                "violation": cols[3]
                            })
                        elif len(cols) >= 5:
                            name_raw = re.sub(r"\*\*", "", cols[1]).strip().rstrip(":")
                            invariants.append({
                                "id": inv_id,
                                "name": name_raw,
                                "rule": cols[2].strip() if cols[2] else name_raw,
                                "enforcement": cols[3] if len(cols) > 3 else "System Rule",
                                "violation": cols[4] if len(cols) > 4 else "Constraint Broken"
                            })
            # List format: 1. **`INV-01 (Name)`**: Rule or - **INV-01**: Rule
            elif re.search(r"(?:^|\s)(?:-|\d+\.)\s*\*{1,2}`?(INV-\d{2})", sline):
                m = re.search(r"(?:-|\d+\.)\s*\*{1,2}`?(INV-\d{2})(?:\s*\(([^)]+)\))?`?\*{1,2}:?\s*(.*)", sline)
                if m:
                    inv_id = m.group(1)
                    name = m.group(2).strip() if m.group(2) else inv_id
                    rule = m.group(3).strip()
                    invariants.append({
                        "id": inv_id,
                        "name": name,
                        "rule": rule,
                        "enforcement": "Specification Rule",
                        "violation": "Constraint Error"
                    })

        if not invariants:
            if domain == "banking_fintech":
                invariants = [
                    {"id": "INV-01", "name": "Định Danh & Tài Khoản Bắt Buộc", "rule": "Mọi TransactionRecord bắt buộc có transaction_id và account_holder không rỗng.", "enforcement": "Schema Validation", "violation": "Ném lỗi ValueError và hủy giao dịch (Rollback)"},
                    {"id": "INV-02", "name": "Bảo Toàn Toàn Vẹn SHA-256", "rule": "Mọi bản ghi giao dịch luôn có checksum SHA-256 64 ký tự khớp tuyệt đối dữ liệu gốc.", "enforcement": "verify_integrity()", "violation": "Đánh dấu bản ghi TAMPERED và từ chối xử lý"},
                    {"id": "INV-03", "name": "Chuỗi Nhật Ký Append-Only", "rule": "Nhật ký kiểm toán chỉ được ghi nối tiếp, prev_hash bản ghi sau khớp entry_hash bản ghi trước.", "enforcement": "verify_audit_chain()", "violation": "Báo động đỏ CHAIN_BROKEN"},
                    {"id": "INV-04", "name": "An Toàn Phép Tính Thống Kê", "rule": "Các phép tính tỷ lệ và trung bình không bao giờ gây lỗi ZeroDivisionError.", "enforcement": "ReconciliationAnalytics", "violation": "Trả về giá trị an toàn mặc định 0.0"}
                ]
            elif domain == "devops_tools":
                invariants = [
                    {"id": "INV-01", "name": "Port Exclusivity", "rule": "Một cổng mạng P in [30000, 32767] chỉ được gán cho duy nhất 01 container hoạt động.", "enforcement": "PortAllocator", "violation": "Báo lỗi PortRaceCondition, đổi sang port ngẫu nhiên khả dụng"},
                    {"id": "INV-02", "name": "Cgroup Resource Cap", "rule": "Tổng tài nguyên phân bổ cho container không vượt quá 85% tổng RAM/CPU máy chủ.", "enforcement": "CgroupManager", "violation": "Từ chối khởi động container, kích hoạt thu hồi tài nguyên rảnh rỗi"}
                ]
            else:
                invariants = [
                    {"id": "INV-01", "name": "Bảo Toàn Dữ Liệu Hợp Lệ", "rule": "Mọi trường dữ liệu số lượng/giá trị bắt buộc là số nguyên dương và không được để trống.", "enforcement": "Schema Validation & Type Check", "violation": "Từ chối ghi dữ liệu, trả về lỗi 422 Unprocessable Entity"},
                    {"id": "INV-02", "name": "Định Danh Duy Nhất (Uniqueness)", "rule": "Mỗi thực thể nghiệp vụ bắt buộc có mã định danh duy nhất trong toàn hệ thống.", "enforcement": "UNIQUE Database Constraint", "violation": "Báo lỗi DuplicateKeyException, yêu cầu sinh mã mới"},
                    {"id": "INV-03", "name": "Nhật Ký Kiểm Toán Bất Biến (Audit Trail)", "rule": "Mọi hành động thêm/sửa/xóa đều được ghi vết dạng Append-Only kèm thời gian thực.", "enforcement": "Immutable Event Stream", "violation": "Hủy giao dịch nếu không thể ghi nhật ký kiểm toán"}
                ]

        # 3. Universal Screen Parser (Supports 6-col, 7-col, 8-col markdown tables and lists)
        screens = []
        for line in content.splitlines():
            sline = line.strip()
            if not sline.startswith("|") or "SCR-" not in sline:
                continue
            cols = [c.strip() for c in sline.split("|")[1:-1]]
            if len(cols) < 5:
                continue
            m_id = re.search(r"(SCR-\d{2})", cols[0])
            if not m_id:
                continue
            scr_id = m_id.group(1)

            col0_clean = re.sub(r"\*\*", "", cols[0])
            name = ""
            path = "/"
            purpose = ""
            loading = ""
            empty = ""
            error = ""
            success = ""

            # Check if name is in column 1 (7-8 columns table) or column 0 (6 columns table)
            if len(cols) >= 6 and any(k in cols[1] for k in ["Trang Chủ", "Danh Mục", "Chi Tiết", "Modal", "So Sánh", "Back-office", "Browser", "Console", "Dashboard", "Inspector", "("]):
                name_raw = re.sub(r"<br/?>.*", "", cols[1]).strip()
                name_raw = re.sub(r"\*\*", "", name_raw).strip()
                m_path = re.search(r"\((/[^)]*)\)", name_raw)
                if m_path:
                    path = m_path.group(1)
                    name = re.sub(r"\s*\(/[^)]*\)", "", name_raw).strip()
                else:
                    name = name_raw
                purpose = cols[2]
                loading = cols[3]
                empty = cols[4]
                error = cols[5]
                success = cols[6] if len(cols) > 6 else ""
            else:
                # 6-column format: ID & Name in col 0
                name_part = re.sub(r".*SCR-\d{2}[:\s-]*", "", col0_clean).strip()
                name = name_part or f"Screen {scr_id}"
                path = "/" + scr_id.lower()
                purpose = cols[1]
                loading = cols[2]
                empty = cols[3]
                error = cols[4]
                success = cols[5] if len(cols) > 5 else ""

            screens.append({
                "id": scr_id,
                "name": name,
                "path": path,
                "purpose": purpose,
                "loading": loading,
                "empty": empty,
                "error": error,
                "success": success
            })

        if not screens:
            if domain == "banking_fintech":
                screens = [
                    {"id": "SCR-01", "name": "Command Dashboard", "path": "/dashboard", "purpose": "Khởi tạo & giám sát bản ghi giao dịch và đối soát tài chính số", "loading": "Skeleton Shimmer & khóa nút Submit chống bấm đúp", "empty": "Chưa có giao dịch nào phát sinh. Bấm Khởi tạo giao dịch đầu tiên.", "error": "Lỗi kết nối máy chủ đối soát (HTTP 503). Đang sử dụng chế độ retry tự động.", "success": "Cập nhật bảng giao dịch tức thì kèm huy hiệu SHA-256 Verified"},
                    {"id": "SCR-02", "name": "Audit & Integrity Inspector", "path": "/audit", "purpose": "Tra cứu chuỗi kiểm toán & đối soát toàn vẹn dữ liệu", "loading": "Hiển thị tiến trình xác minh chuỗi băm 0% -> 100%", "empty": "Chưa phát sinh sự kiện kiểm toán nào trong phiên làm việc", "error": "Cảnh báo vi phạm toàn vẹn chuỗi (CHAIN_BROKEN)", "success": "Hiển thị chuỗi khối xanh VALID kèm Head Hash chuẩn SHA-256"}
                ]
            elif domain == "devops_tools":
                screens = [
                    {"id": "SCR-01", "name": "Repository & Branch Browser", "path": "/repos", "purpose": "Quản lý source code và chọn branch deploy", "loading": "Skeleton loader dạng bảng 5 dòng", "empty": "Chưa có repo nào được nạp vào Sandbox", "error": "Không thể kết nối Git Workspace cục bộ", "success": "Bảng danh sách branch, commit hash, thời gian update"},
                    {"id": "SCR-02", "name": "Deploy Pipeline Console", "path": "/deploy", "purpose": "Theo dõi tiến trình build image, cấp phát port và khởi động", "loading": "Steppe dạng timeline chạy động kèm thanh tiến trình % build log", "empty": "Chưa có tiến trình deploy nào đang chạy", "error": "Dừng tiến trình, đổi viền đỏ, hiển thị terminal log lỗi kèm nút Retry", "success": "Hiển thị nhãn xanh DEPLOYED, cung cấp URL truy cập trực tiếp"},
                    {"id": "SCR-03", "name": "Instance Resource Dashboard", "path": "/resources", "purpose": "Bảng điều khiển tài nguyên CPU, RAM, Uptime, Ports", "loading": "Biểu đồ Sparkline hiển thị shimmer placeholder", "empty": "Hiện tại không có App Demo nào đang chạy", "error": "Banner cảnh báo đỏ: Không lấy được số liệu cgroup metrics", "success": "Gauge chart hiển thị tổng RAM/CPU đã cấp phát kèm nút Sleep/Terminate"},
                    {"id": "SCR-04", "name": "Diagnostic & Crash Inspector", "path": "/diagnostics", "purpose": "Phân tích sự cố, xem log và chẩn đoán lỗi container", "loading": "Icon quay vòng Analyzing crash dump...", "empty": "Instance hoạt động bình thường, không ghi nhận mã lỗi nào trong 24h", "error": "Box cảnh báo: File log vượt quá 50MB", "success": "Khung Terminal ANSI color, highlight cú pháp lỗi, nút Export Log"}
                ]
            else:
                screens = [
                    {"id": "SCR-01", "name": "Bảng Điều Khiển Trung Tâm", "path": "/dashboard", "purpose": "Tổng quan hoạt động và các chỉ số KPI nghiệp vụ", "loading": "Skeleton Cards shimmer animation", "empty": "Chưa có bản ghi hoạt động nào", "error": "Lỗi kết nối máy chủ dịch vụ", "success": "Hiển thị đầy đủ số liệu và đồ thị thống kê"},
                    {"id": "SCR-02", "name": "Danh Mục Dữ Liệu & Tìm Kiếm", "path": "/catalog", "purpose": "Duyệt danh sách, tìm kiếm không dấu và lọc đa tiêu chí", "loading": "Skeleton Grid dữ liệu kèm bộ lọc", "empty": "Không có bản ghi phù hợp với tiêu chí lọc", "error": "Lỗi nạp danh mục dữ liệu", "success": "Hiển thị danh sách đầy đủ với phân trang và tìm kiếm"},
                    {"id": "SCR-03", "name": "Chi Tiết & Biểu Mẫu Thao Tác", "path": "/details", "purpose": "Xem chi tiết bản ghi và cập nhật theo luật bất biến", "loading": "Skeleton Form nạp thông tin", "empty": "Bản ghi không tồn tại hoặc đã bị lưu trữ", "error": "Cập nhật thất bại do vi phạm ràng buộc dữ liệu", "success": "Form cập nhật mượt mà với kiểm tra tính toàn vẹn (Invariants)"}
                ]

        return {
            "project_name": project_name,
            "project_idea": project_idea,
            "domain": domain,
            "stories": stories,
            "invariants": invariants,
            "screens": screens,
            "raw_prd_length": len(content)
        }

    # =========================================================================
    # 3. UNIVERSAL DYNAMIC SPEC-DRIVEN HTML PROTOTYPE COMPILER
    # =========================================================================

    def _get_screen_icon(self, name: str, scr_id: str, domain: str) -> str:
        n = (name or "").lower()
        if any(k in n for k in ["chủ", "home", "showcase"]): return "fa-solid fa-store"
        if any(k in n for k in ["danh mục", "catalog", "search", "tìm kiếm", "lọc", "filter"]): return "fa-solid fa-filter"
        if any(k in n for k in ["chi tiết", "detail", "pdp"]): return "fa-solid fa-circle-info"
        if any(k in n for k in ["modal", "giữ hàng", "transfer", "chuyển tiền", "reserve"]): return "fa-solid fa-paper-plane"
        if any(k in n for k in ["so sánh", "compare"]): return "fa-solid fa-code-compare"
        if any(k in n for k in ["admin", "quản trị", "dashboard", "command"]): return "fa-solid fa-gauge-high"
        if any(k in n for k in ["audit", "kiểm toán", "inspector", "diagnostic", "chuỗi"]): return "fa-solid fa-shield-halved"
        if any(k in n for k in ["deploy", "pipeline", "build"]): return "fa-solid fa-rocket"
        if any(k in n for k in ["tài nguyên", "resource", "instance"]): return "fa-solid fa-server"
        if any(k in n for k in ["repo", "branch"]): return "fa-solid fa-code-branch"
        return "fa-solid fa-window-maximize"

    def _render_screen_skeleton(self, loading_desc: str) -> str:
        ld = (loading_desc or "").lower()
        desc_label = html.escape(loading_desc or "Đang nạp dữ liệu từ máy chủ...")

        if any(k in ld for k in ["bảng", "table", "datatable", "dòng"]):
            return f"""
            <div class="space-y-4 p-6 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse">
                <div class="flex items-center justify-between">
                    <div class="h-6 w-48 bg-slate-800 rounded-lg"></div>
                    <div class="h-8 w-32 bg-slate-800 rounded-lg"></div>
                </div>
                <div class="text-xs text-blue-400 font-mono flex items-center gap-2">
                    <i class="fa-solid fa-spinner fa-spin"></i> {desc_label}
                </div>
                <div class="space-y-2.5">
                    <div class="h-10 bg-slate-800/80 rounded-xl"></div>
                    <div class="h-12 bg-slate-800/40 rounded-xl"></div>
                    <div class="h-12 bg-slate-800/40 rounded-xl"></div>
                    <div class="h-12 bg-slate-800/40 rounded-xl"></div>
                    <div class="h-12 bg-slate-800/40 rounded-xl"></div>
                </div>
            </div>"""
        elif any(k in ld for k in ["stepper", "timeline", "tiến trình", "build", "pipeline"]):
            return f"""
            <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse space-y-5">
                <div class="flex items-center justify-between border-b border-slate-800 pb-4">
                    <div class="h-5 w-40 bg-slate-800 rounded-lg"></div>
                    <div class="text-xs text-blue-400 font-mono"><i class="fa-solid fa-gear fa-spin"></i> {desc_label}</div>
                </div>
                <div class="grid grid-cols-4 gap-4">
                    <div class="h-16 bg-slate-800/60 rounded-xl"></div>
                    <div class="h-16 bg-slate-800/60 rounded-xl"></div>
                    <div class="h-16 bg-slate-800/60 rounded-xl"></div>
                    <div class="h-16 bg-slate-800/60 rounded-xl"></div>
                </div>
                <div class="h-44 bg-slate-950 rounded-xl border border-slate-800 p-4 space-y-2">
                    <div class="h-4 w-3/4 bg-slate-800/80 rounded"></div>
                    <div class="h-4 w-1/2 bg-slate-800/60 rounded"></div>
                    <div class="h-4 w-2/3 bg-slate-800/70 rounded"></div>
                </div>
            </div>"""
        elif any(k in ld for k in ["biểu đồ", "chart", "sparkline", "metric"]):
            return f"""
            <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse space-y-5">
                <div class="text-xs text-blue-400 font-mono"><i class="fa-solid fa-chart-line fa-beat"></i> {desc_label}</div>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div class="h-28 bg-slate-800/60 rounded-xl"></div>
                    <div class="h-28 bg-slate-800/60 rounded-xl"></div>
                    <div class="h-28 bg-slate-800/60 rounded-xl"></div>
                </div>
                <div class="h-48 bg-slate-800/40 rounded-xl"></div>
            </div>"""
        elif any(k in ld for k in ["card", "grid", "khung", "sản phẩm"]):
            cards = "".join(['<div class="h-60 bg-slate-900/60 border border-slate-800 rounded-2xl p-4 space-y-3"><div class="h-28 bg-slate-800/60 rounded-xl"></div><div class="h-4 bg-slate-800 rounded w-3/4"></div><div class="h-4 bg-slate-800 rounded w-1/2"></div></div>' for _ in range(4)])
            return f"""
            <div class="space-y-4">
                <div class="text-xs text-blue-400 font-mono flex items-center gap-2">
                    <i class="fa-solid fa-spinner fa-spin"></i> {desc_label}
                </div>
                <div class="grid grid-cols-2 md:grid-cols-4 gap-4 animate-pulse">
                    {cards}
                </div>
            </div>"""
        else:
            return f"""
            <div class="p-8 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse space-y-4">
                <div class="h-6 w-1/3 bg-slate-800 rounded-lg"></div>
                <div class="text-xs text-blue-400 font-mono flex items-center gap-2">
                    <i class="fa-solid fa-spinner fa-spin"></i> {desc_label}
                </div>
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div class="h-24 bg-slate-800/50 rounded-xl"></div>
                    <div class="h-24 bg-slate-800/50 rounded-xl"></div>
                    <div class="h-24 bg-slate-800/50 rounded-xl"></div>
                </div>
            </div>"""

    def _render_screen_empty(self, empty_desc: str, screen_name: str) -> str:
        desc_label = html.escape(empty_desc or "Không có dữ liệu trong hệ thống.")
        return f"""
        <div class="p-12 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800 space-y-4">
            <div class="w-16 h-16 rounded-2xl bg-slate-800/60 flex items-center justify-center text-slate-400 text-2xl mx-auto">
                <i class="fa-solid fa-inbox"></i>
            </div>
            <div class="space-y-1">
                <h4 class="font-bold text-white text-base">Trạng Thái Rỗng ({html.escape(screen_name)})</h4>
                <p class="text-xs text-slate-400 max-w-md mx-auto">{desc_label}</p>
            </div>
            <div class="pt-2">
                <button onclick="setScreenState('success')" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-lg shadow-blue-600/20 transition flex items-center gap-2 mx-auto">
                    <i class="fa-solid fa-plus"></i> Khởi tạo dữ liệu mẫu
                </button>
            </div>
        </div>"""

    def _render_screen_error(self, error_desc: str) -> str:
        desc_label = html.escape(error_desc or "Đã xảy ra lỗi kết nối máy chủ hoặc vi phạm bất biến.")
        return f"""
        <div class="p-5 rounded-2xl bg-red-950/30 border border-red-800/50 flex flex-wrap items-center justify-between gap-4">
            <div class="flex items-center gap-3.5">
                <div class="w-10 h-10 rounded-xl bg-red-500/20 text-red-400 flex items-center justify-center text-lg flex-shrink-0">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                </div>
                <div>
                    <div class="font-bold text-sm text-red-300">Cảnh Báo Lỗi / Vi Phạm Hệ Thống (HTTP Error / Invariant Broken)</div>
                    <div class="text-xs text-red-400/90">{desc_label}</div>
                </div>
            </div>
            <div class="flex items-center gap-2">
                <button onclick="setScreenState('success')" class="px-3.5 py-1.5 bg-red-600 hover:bg-red-500 text-white rounded-xl text-xs font-semibold shadow transition flex items-center gap-1.5">
                    <i class="fa-solid fa-rotate-right"></i> Thử lại
                </button>
            </div>
        </div>"""

    def _render_domain_screen_success(self, sc: Dict[str, Any], spec: Dict[str, Any]) -> str:
        """Renders the domain-specific success state view for a given screen."""
        scr_id = sc["id"]
        name = sc["name"]
        domain = spec.get("domain", "general_enterprise")
        p_name = html.escape(spec.get("project_name", "Dự án"))

        # ---------------------------------------------------------------------
        # DOMAIN: BANKING / FINTECH (Instant Settlement, Ledgers, Audit Chain)
        # ---------------------------------------------------------------------
        if domain == "banking_fintech":
            if "audit" in name.lower() or "inspector" in name.lower() or scr_id == "SCR-02":
                return f"""
                <div class="space-y-6">
                    <!-- Head Hash Banner -->
                    <div class="p-5 rounded-2xl bg-slate-900/90 border border-emerald-500/30 flex flex-wrap items-center justify-between gap-4">
                        <div class="flex items-center gap-3">
                            <div class="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center justify-center text-lg">
                                <i class="fa-solid fa-link"></i>
                            </div>
                            <div>
                                <div class="text-xs text-slate-400 font-mono">CURRENT HEAD HASH (SHA-256)</div>
                                <div id="headHashDisplay" class="font-mono text-sm text-emerald-300 font-bold truncate max-w-md">e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855</div>
                            </div>
                        </div>
                        <div class="flex items-center gap-2">
                            <button onclick="verifyChainIntegrity()" class="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-semibold shadow transition flex items-center gap-1.5">
                                <i class="fa-solid fa-shield-check"></i> Xác minh toàn vẹn chuỗi
                            </button>
                            <button onclick="simulateTamperChain()" class="px-3.5 py-2 bg-red-600/30 hover:bg-red-600/50 text-red-300 border border-red-500/30 rounded-xl text-xs font-semibold transition flex items-center gap-1.5">
                                <i class="fa-solid fa-bug"></i> Thử can thiệp dữ liệu
                            </button>
                        </div>
                    </div>

                    <!-- Hash Chain Explorer -->
                    <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
                        <div class="flex items-center justify-between">
                            <h3 class="font-bold text-white text-sm flex items-center gap-2">
                                <i class="fa-solid fa-cubes text-emerald-400"></i> Chuỗi Khối Kiểm Toán Bất Biến (INV-03 Append-Only Ledger)
                            </h3>
                            <span id="chainStatusBadge" class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">CHAIN VALID</span>
                        </div>
                        <div id="chainBlocksContainer" class="space-y-3 font-mono text-xs">
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between">
                                <div>
                                    <span class="text-emerald-400 font-bold">#BLOCK-001</span>: Khởi tạo Settlement Gateway
                                    <div class="text-[10px] text-slate-500">Hash: 8f4e2... | Prev: GENESIS | Trạng thái: CONFIRMED</div>
                                </div>
                                <span class="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[10px]">SHA-256 MATCH</span>
                            </div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between">
                                <div>
                                    <span class="text-emerald-400 font-bold">#BLOCK-002</span>: Giao dịch TX-88291 (12.500.000 VNĐ)
                                    <div class="text-[10px] text-slate-500">Hash: 4a1c9... | Prev: 8f4e2... | T/K: 1029384756</div>
                                </div>
                                <span class="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[10px]">SHA-256 MATCH</span>
                            </div>
                        </div>
                    </div>
                </div>"""
            else:
                return f"""
                <div class="space-y-6">
                    <!-- Metrics Row -->
                    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Tổng Giao Dịch Trong Ngày</div>
                            <div class="text-2xl font-extrabold text-white mt-1">1,482 <span class="text-xs text-emerald-400 font-normal">↑ 14%</span></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Tỷ Lệ Đối Soát Thành Công</div>
                            <div class="text-2xl font-extrabold text-emerald-400 mt-1">100.0% <span class="text-xs text-slate-400 font-normal">(INV-02)</span></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Trạng Thái Settlement Gateway</div>
                            <div class="text-2xl font-extrabold text-blue-400 mt-1 flex items-center gap-2">
                                <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span> ONLINE
                            </div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Độ Trễ Phản Hồi Trung Bình</div>
                            <div class="text-2xl font-extrabold text-purple-400 mt-1">42ms <span class="text-xs text-slate-400 font-normal">(SLA &lt;200ms)</span></div>
                        </div>
                    </div>

                    <!-- Action Bar & Transaction Stream -->
                    <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
                        <div class="flex flex-wrap items-center justify-between gap-3">
                            <div>
                                <h3 class="font-bold text-white text-base">Bản Ghi Giao Dịch & Đối Soát Thời Gian Thực (TransactionRecord Stream)</h3>
                                <p class="text-xs text-slate-400">Kiểm soát chặt chẽ theo luật bất biến INV-01 & INV-02</p>
                            </div>
                            <div class="flex items-center gap-2">
                                <button onclick="promptNewTransaction()" class="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-semibold shadow transition flex items-center gap-1.5">
                                    <i class="fa-solid fa-plus"></i> Khởi tạo Giao Dịch Mới
                                </button>
                                <button onclick="simulateOccBankingConflict()" class="px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold transition flex items-center gap-1.5">
                                    <i class="fa-solid fa-code-fork"></i> Mô phỏng OCC 409
                                </button>
                            </div>
                        </div>

                        <div class="overflow-x-auto rounded-xl border border-slate-800">
                            <table class="w-full text-left text-xs text-slate-300">
                                <thead class="bg-slate-950 text-slate-400 font-semibold border-b border-slate-800">
                                    <tr>
                                        <th class="p-3">MÃ GIAO DỊCH</th>
                                        <th class="p-3">CHỦ TÀI KHOẢN (INV-01)</th>
                                        <th class="p-3">SỐ TIỀN (VNĐ)</th>
                                        <th class="p-3">CHECKSUM SHA-256 (INV-02)</th>
                                        <th class="p-3">TRẠNG THÁI</th>
                                    </tr>
                                </thead>
                                <tbody id="bankingTableBody" class="divide-y divide-slate-800/60 bg-slate-900/30">
                                    <tr>
                                        <td class="p-3 font-mono text-emerald-400 font-bold">TX-990142</td>
                                        <td class="p-3 font-semibold text-white">Nguyễn Văn An</td>
                                        <td class="p-3 font-mono font-bold text-white">50.000.000 đ</td>
                                        <td class="p-3 font-mono text-[11px] text-slate-400">a3f9...d8e1 (64 hex)</td>
                                        <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">SHA-256 VERIFIED</span></td>
                                    </tr>
                                    <tr>
                                        <td class="p-3 font-mono text-emerald-400 font-bold">TX-990141</td>
                                        <td class="p-3 font-semibold text-white">Trần Thị Bích</td>
                                        <td class="p-3 font-mono font-bold text-white">12.500.000 đ</td>
                                        <td class="p-3 font-mono text-[11px] text-slate-400">c7b2...014f (64 hex)</td>
                                        <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">SHA-256 VERIFIED</span></td>
                                    </tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>"""

        # ---------------------------------------------------------------------
        # DOMAIN: DEVOPS / PAAS (Git Browser, Deploy Pipeline, Cgroups, Crash)
        # ---------------------------------------------------------------------
        elif domain == "devops_tools":
            if "deploy" in name.lower() or "pipeline" in name.lower() or scr_id == "SCR-02":
                return f"""
                <div class="space-y-6">
                    <!-- Pipeline Stepper -->
                    <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
                        <div class="flex items-center justify-between">
                            <h3 class="font-bold text-white text-sm flex items-center gap-2">
                                <i class="fa-solid fa-rocket text-indigo-400"></i> Tiến Trình Deploy Sandbox (US01 Happy Path)
                            </h3>
                            <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-indigo-500/10 text-indigo-400 border border-indigo-500/30">RUNNING: JOB #104</span>
                        </div>
                        <div class="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
                            <div class="p-3 rounded-xl bg-slate-950 border border-emerald-500/50 flex items-center gap-2 text-emerald-400 font-medium">
                                <i class="fa-solid fa-check-circle"></i> 1. Clone Workspace
                            </div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-emerald-500/50 flex items-center gap-2 text-emerald-400 font-medium">
                                <i class="fa-solid fa-check-circle"></i> 2. Build Container
                            </div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-indigo-500 flex items-center gap-2 text-indigo-400 font-bold animate-pulse">
                                <i class="fa-solid fa-spinner fa-spin"></i> 3. Cấp Port (INV-01)
                            </div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex items-center gap-2 text-slate-500 font-medium">
                                <i class="fa-solid fa-circle"></i> 4. Health Check
                            </div>
                        </div>
                    </div>

                    <!-- Live Build Log Terminal -->
                    <div class="p-5 rounded-2xl bg-slate-950 border border-slate-800 space-y-3 font-mono text-xs">
                        <div class="flex items-center justify-between text-slate-400 border-b border-slate-800 pb-2">
                            <div class="flex items-center gap-2"><span class="w-3 h-3 rounded-full bg-red-500 inline-block"></span><span class="w-3 h-3 rounded-full bg-yellow-500 inline-block"></span><span class="w-3 h-3 rounded-full bg-green-500 inline-block"></span> terminal - live stream</div>
                            <button onclick="triggerDeployStream()" class="text-[11px] text-indigo-400 hover:text-white transition"><i class="fa-solid fa-play"></i> Chạy Deploy</button>
                        </div>
                        <div id="deployTerminalLogs" class="space-y-1 text-slate-300">
                            <div>[INFO] Initializing workspace clone from local branch 'main'...</div>
                            <div>[INFO] Applying INV-01 port exclusivity check on range [30000, 32767]...</div>
                            <div class="text-emerald-400">[SUCCESS] Port 30412 allocated successfully without conflict.</div>
                            <div class="text-blue-400">[CGROUP] Memory capped at 512MB (INV-02 compliant).</div>
                            <div class="text-indigo-400">[INFO] Application listening on http://localhost:30412</div>
                        </div>
                    </div>
                </div>"""
            else:
                return f"""
                <div class="space-y-6">
                    <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Active Demo Containers</div>
                            <div class="text-2xl font-extrabold text-white mt-1">4 / 10 <span class="text-xs text-indigo-400 font-normal">Active</span></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Cgroup Memory Usage (INV-02)</div>
                            <div class="text-2xl font-extrabold text-emerald-400 mt-1">3.2 GB <span class="text-xs text-slate-400 font-normal">/ 8 GB (40%)</span></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                            <div class="text-[11px] text-slate-400 uppercase font-semibold">Allocated Ports</div>
                            <div class="text-2xl font-extrabold text-purple-400 mt-1">30412, 30415, 30420</div>
                        </div>
                    </div>

                    <!-- Instance Table -->
                    <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
                        <div class="flex items-center justify-between">
                            <h3 class="font-bold text-white text-base">Danh Sách Demo Instance Đang Chạy</h3>
                            <button onclick="promptNewDeployment()" class="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-semibold shadow transition">
                                <i class="fa-solid fa-plus"></i> Deploy Demo Mới
                            </button>
                        </div>
                        <div class="overflow-x-auto rounded-xl border border-slate-800">
                            <table class="w-full text-left text-xs text-slate-300">
                                <thead class="bg-slate-950 text-slate-400 font-semibold border-b border-slate-800">
                                    <tr>
                                        <th class="p-3">INSTANCE ID</th>
                                        <th class="p-3">REPOSITORY</th>
                                        <th class="p-3">PORT</th>
                                        <th class="p-3">MEMORY</th>
                                        <th class="p-3">TRẠNG THÁI</th>
                                        <th class="p-3">THAO TÁC</th>
                                    </tr>
                                </thead>
                                <tbody class="divide-y divide-slate-800/60 bg-slate-900/30 font-mono">
                                    <tr>
                                        <td class="p-3 text-indigo-400 font-bold">inst-8821</td>
                                        <td class="p-3 text-white font-sans font-semibold">tuzy-mobile-web</td>
                                        <td class="p-3">30412</td>
                                        <td class="p-3">210 MB</td>
                                        <td class="p-3 font-sans"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">ACTIVE</span></td>
                                        <td class="p-3 font-sans"><button onclick="showToast('Đã dừng instance!')" class="text-red-400 hover:text-red-300 font-semibold">Terminate</button></td>
                                    </tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>"""

        # ---------------------------------------------------------------------
        # DOMAIN: E-COMMERCE / RETAIL (Tuzy Mobile Store, Products, PDP, O2O)
        # ---------------------------------------------------------------------
        elif domain == "ecommerce":
            if scr_id == "SCR-01":
                return f"""
                <div class="space-y-6">
                    <!-- Hero Banner -->
                    <div class="relative overflow-hidden rounded-3xl bg-gradient-to-r from-blue-900 via-indigo-950 to-slate-900 border border-blue-500/30 p-8">
                        <div class="relative z-10 max-w-xl space-y-4">
                            <span class="px-3 py-1 text-[11px] font-bold uppercase rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/40">Flash Sale O2O • Hạn 24H</span>
                            <h2 class="text-3xl font-extrabold text-white tracking-tight">iPhone 15 Pro Max Titan Tự Nhiên</h2>
                            <p class="text-xs text-slate-300 leading-relaxed">Khám phá siêu phẩm công nghệ với chip A17 Pro mạnh mẽ, camera tiềm vọng quang học 5x. Đặt giữ tại cửa hàng không cần cọc tiền trước.</p>
                            <div class="flex items-center gap-4 pt-2">
                                <button onclick="openPDP('IP15PM-256-NAT')" class="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-lg shadow-blue-600/30 transition flex items-center gap-2">
                                    <i class="fa-solid fa-bolt"></i> Xem Chi Tiết & Giữ Hàng
                                </button>
                                <button onclick="switchScreen('SCR-02')" class="px-5 py-2.5 bg-slate-800/80 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-semibold transition border border-slate-700">
                                    Khám phá danh mục
                                </button>
                            </div>
                        </div>
                    </div>

                    <!-- Top Selling Grid -->
                    <div class="space-y-4">
                        <div class="flex items-center justify-between">
                            <h3 class="font-bold text-white text-base flex items-center gap-2">
                                <i class="fa-solid fa-fire text-amber-500"></i> Sản Phẩm Bán Chạy Nhất (Showcase Featured)
                            </h3>
                            <button onclick="switchScreen('SCR-02')" class="text-xs text-blue-400 hover:text-blue-300 font-medium">Xem tất cả 12 mẫu máy →</button>
                        </div>
                        <div id="homeProductGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                            <!-- Populated by JavaScript -->
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-02":
                return f"""
                <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
                    <!-- Faceted Filter Sidebar (US02) -->
                    <div class="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-5 h-fit">
                        <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                            <h3 class="font-bold text-white text-sm flex items-center gap-2">
                                <i class="fa-solid fa-sliders text-blue-400"></i> Bộ Lọc Đa Tiêu Chí (US02)
                            </h3>
                            <button onclick="resetFilters()" class="text-[11px] text-slate-400 hover:text-white">Đặt lại</button>
                        </div>
                        <div>
                            <label class="block text-slate-300 font-semibold mb-1 text-xs">Tìm kiếm không dấu (US01):</label>
                            <input id="searchInput" type="text" oninput="applyFilters()" placeholder="Ví dụ: 'ip 15 prm', 's24'..." class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-blue-500">
                        </div>
                        <div>
                            <label class="block text-slate-300 font-semibold mb-2 text-xs">Thương hiệu:</label>
                            <div class="space-y-1.5 text-xs">
                                <label class="flex items-center gap-2 text-slate-300 cursor-pointer"><input type="checkbox" name="brand" value="Apple" onchange="applyFilters()" checked class="rounded border-slate-700 text-blue-600"> Apple (iPhone)</label>
                                <label class="flex items-center gap-2 text-slate-300 cursor-pointer"><input type="checkbox" name="brand" value="Samsung" onchange="applyFilters()" checked class="rounded border-slate-700 text-blue-600"> Samsung (Galaxy)</label>
                                <label class="flex items-center gap-2 text-slate-300 cursor-pointer"><input type="checkbox" name="brand" value="Xiaomi" onchange="applyFilters()" checked class="rounded border-slate-700 text-blue-600"> Xiaomi</label>
                            </div>
                        </div>
                    </div>

                    <!-- Products Grid -->
                    <div class="lg:col-span-3 space-y-4">
                        <div class="flex items-center justify-between bg-slate-900/40 p-3 rounded-xl border border-slate-800">
                            <div class="text-xs text-slate-400">Hiển thị <span id="filteredCount" class="font-bold text-white">4</span> sản phẩm</div>
                            <div class="text-xs text-slate-400">Sắp xếp: <span class="text-blue-400 font-medium">Bán chạy nhất</span></div>
                        </div>
                        <div id="catalogGrid" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
                            <!-- Populated by JavaScript -->
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-03":
                return f"""
                <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-6">
                    <div class="grid grid-cols-1 lg:grid-cols-2 gap-8">
                        <!-- Product Gallery -->
                        <div class="space-y-4">
                            <div class="h-80 rounded-2xl bg-slate-950 border border-slate-800 flex items-center justify-center p-6 text-7xl text-blue-500/40">
                                <i class="fa-solid fa-mobile-screen"></i>
                            </div>
                            <div class="flex items-center gap-2">
                                <span class="px-2.5 py-1 rounded-full text-[11px] font-bold bg-blue-500/10 text-blue-400 border border-blue-500/30">Mới 100% Chính Hãng</span>
                                <span class="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">Sẵn hàng 2 chi nhánh</span>
                            </div>
                        </div>

                        <!-- Variant Selectors & Lead CTA (US03 & US04) -->
                        <div class="space-y-5">
                            <div>
                                <h2 id="pdpName" class="text-2xl font-bold text-white tracking-tight">iPhone 15 Pro Max 256GB</h2>
                                <div class="text-xs text-slate-400 mt-1">SKU: <span id="pdpSku" class="font-mono text-blue-400">IP15PM-256-NAT</span></div>
                            </div>
                            <div>
                                <div id="pdpPrice" class="text-3xl font-extrabold text-blue-400 tracking-tight">29.490.000 đ</div>
                                <div class="text-xs text-slate-400 line-through">34.990.000 đ (-15%)</div>
                            </div>

                            <!-- Color Selector -->
                            <div class="space-y-2">
                                <label class="block text-xs font-semibold text-slate-300">Chọn Màu Sắc:</label>
                                <div class="flex items-center gap-3">
                                    <button onclick="selectVariantColor('Titan Tự Nhiên')" class="px-3.5 py-1.5 rounded-xl border border-blue-500 bg-blue-500/20 text-xs font-semibold text-white">Titan Tự Nhiên</button>
                                    <button onclick="selectVariantColor('Titan Xanh')" class="px-3.5 py-1.5 rounded-xl border border-slate-800 bg-slate-950 text-xs text-slate-400 hover:text-white">Titan Xanh</button>
                                    <button onclick="selectVariantColor('Titan Đen')" class="px-3.5 py-1.5 rounded-xl border border-slate-800 bg-slate-950 text-xs text-slate-400 hover:text-white">Titan Đen</button>
                                </div>
                            </div>

                            <!-- Capacity Selector -->
                            <div class="space-y-2">
                                <label class="block text-xs font-semibold text-slate-300">Dung Lượng ROM:</label>
                                <div class="flex items-center gap-3">
                                    <button onclick="selectVariantRom('256GB')" class="px-3.5 py-1.5 rounded-xl border border-blue-500 bg-blue-500/20 text-xs font-semibold text-white">256GB</button>
                                    <button onclick="selectVariantRom('512GB')" class="px-3.5 py-1.5 rounded-xl border border-slate-800 bg-slate-950 text-xs text-slate-400 hover:text-white">512GB</button>
                                    <button onclick="selectVariantRom('1TB')" class="px-3.5 py-1.5 rounded-xl border border-slate-800 bg-slate-950 text-xs text-slate-400 hover:text-white">1TB</button>
                                </div>
                            </div>

                            <!-- O2O Lead CTA Button (US04) -->
                            <div class="pt-4">
                                <button onclick="openModalO2O()" class="w-full py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl text-sm font-bold shadow-lg shadow-blue-600/30 transition flex items-center justify-center gap-2">
                                    <i class="fa-solid fa-store"></i> Giữ Hàng Tại Shop (Không Cọc Tiền)
                                </button>
                                <div class="text-[11px] text-center text-slate-400 mt-2">Hỗ trợ giữ máy 24 giờ tại chi nhánh Cầu Giấy và Quận 1</div>
                            </div>
                        </div>
                    </div>

                    <!-- 8 Module Specs Sheet (AC-03.1) -->
                    <div class="border-t border-slate-800 pt-6 space-y-4">
                        <h3 class="font-bold text-white text-base flex items-center gap-2">
                            <i class="fa-solid fa-microchip text-blue-400"></i> Bảng Thông Số Kỹ Thuật 8 Module Bắt Buộc (AC-03.1)
                        </h3>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">1. Màn hình:</span><span class="font-semibold text-white">OLED 6.7" Super Retina XDR 120Hz</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">2. Vi xử lý (Chipset):</span><span class="font-semibold text-white">Apple A17 Pro (3nm)</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">3. Bộ nhớ RAM:</span><span class="font-semibold text-white">8GB Unified Memory</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">4. Bộ nhớ trong (ROM):</span><span class="font-semibold text-white">256GB / 512GB / 1TB</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">5. Camera sau:</span><span class="font-semibold text-white">48MP Chính + 12MP Tele 5x + 12MP Ultra-wide</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">6. Camera trước:</span><span class="font-semibold text-white">12MP TrueDepth</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">7. Pin & Sạc:</span><span class="font-semibold text-white">4.422 mAh, Sạc nhanh Type-C 27W</span></div>
                            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 flex justify-between"><span class="text-slate-400">8. Hệ điều hành & Thẩm mỹ:</span><span class="font-semibold text-white">iOS 17, New 100% Nguyên Seal</span></div>
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-05":
                return f"""
                <div class="space-y-5">
                    <div class="flex items-center justify-between p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                        <div>
                            <h3 class="font-bold text-white text-base">So Sánh Thông Số Kỹ Thuật Chuyên Sâu (US05)</h3>
                            <p class="text-xs text-slate-400">Đối chiếu 8 nhóm module giữa 2-3 thiết bị được chọn</p>
                        </div>
                        <label class="flex items-center gap-2 text-xs text-slate-300 font-medium cursor-pointer">
                            <input id="diffToggle" type="checkbox" onchange="toggleDiffHighlight(this.checked)" class="rounded text-blue-600 border-slate-700">
                            Chỉ hiển thị điểm khác nhau
                        </label>
                    </div>

                    <div class="overflow-x-auto rounded-2xl border border-slate-800">
                        <table class="w-full text-left text-xs text-slate-300 border-collapse">
                            <thead class="bg-slate-950 text-white font-bold border-b border-slate-800">
                                <tr>
                                    <th class="p-3.5 w-1/4">THÔNG SỐ (8 MODULE)</th>
                                    <th class="p-3.5 w-3/8 text-blue-400">iPhone 15 Pro Max 256GB</th>
                                    <th class="p-3.5 w-3/8 text-emerald-400">Samsung Galaxy S24 Ultra 256GB</th>
                                </tr>
                            </thead>
                            <tbody class="divide-y divide-slate-800/60 bg-slate-900/30">
                                <tr class="diff-row"><td class="p-3 font-semibold text-slate-400">Màn hình</td><td class="p-3">OLED 6.7" (120Hz)</td><td class="p-3">Dynamic AMOLED 2X 6.8" (120Hz)</td></tr>
                                <tr class="diff-row"><td class="p-3 font-semibold text-slate-400">Chip xử lý</td><td class="p-3">Apple A17 Pro (3nm)</td><td class="p-3">Snapdragon 8 Gen 3 for Galaxy</td></tr>
                                <tr class="diff-row"><td class="p-3 font-semibold text-slate-400">RAM</td><td class="p-3">8GB</td><td class="p-3">12GB</td></tr>
                                <tr class="diff-row"><td class="p-3 font-semibold text-slate-400">Pin & Sạc</td><td class="p-3">4.422 mAh (27W)</td><td class="p-3">5.000 mAh (45W)</td></tr>
                                <tr><td class="p-3 font-semibold text-slate-400">Bộ nhớ ROM</td><td class="p-3">256GB</td><td class="p-3">256GB</td></tr>
                            </tbody>
                        </table>
                    </div>
                </div>"""
            elif scr_id == "SCR-06":
                return f"""
                <div class="space-y-6">
                    <div class="flex flex-wrap items-center justify-between gap-3 p-5 rounded-2xl bg-slate-900/60 border border-slate-800">
                        <div>
                            <h3 class="font-bold text-white text-base">Back-office Quản Trị Catalog & Giá Bán (US06 & INV-01)</h3>
                            <p class="text-xs text-slate-400">Kiểm tra giá bán ≥ 10.000 VNĐ (INV-01) và mô phỏng Optimistic Locking OCC (INV-06)</p>
                        </div>
                        <div class="flex items-center gap-2">
                            <button onclick="promptNewSku()" class="px-3.5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow transition">
                                <i class="fa-solid fa-plus"></i> Thêm Mẫu Máy Mới
                            </button>
                            <button onclick="simulateOccConflictModal()" class="px-3.5 py-2 bg-amber-600/30 hover:bg-amber-600/50 text-amber-300 border border-amber-500/30 rounded-xl text-xs font-semibold transition">
                                <i class="fa-solid fa-code-fork"></i> Mô Phỏng Xung Đột 409 OCC
                            </button>
                        </div>
                    </div>

                    <div class="overflow-x-auto rounded-2xl border border-slate-800">
                        <table class="w-full text-left text-xs text-slate-300">
                            <thead class="bg-slate-950 text-slate-400 font-semibold border-b border-slate-800">
                                <tr>
                                    <th class="p-3.5">SKU ID (INV-02)</th>
                                    <th class="p-3.5">TÊN MẪU MÁY</th>
                                    <th class="p-3.5">GIÁ NIÊM YẾT (INV-01)</th>
                                    <th class="p-3.5">TỒN KHO HN / SG</th>
                                    <th class="p-3.5">PHIÊN BẢN (OCC)</th>
                                    <th class="p-3.5">THAO TÁC</th>
                                </tr>
                            </thead>
                            <tbody id="adminTableBody" class="divide-y divide-slate-800/60 bg-slate-900/30 font-mono">
                                <!-- Populated by JavaScript -->
                            </tbody>
                        </table>
                    </div>
                </div>"""
            else:
                return f"""
                <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
                    <h3 class="font-bold text-white text-base">{html.escape(name)}</h3>
                    <p class="text-xs text-slate-400">{html.escape(sc.get('purpose', ''))}</p>
                    <div class="p-4 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-300">
                        Giao diện tương tác đang hoạt động bình thường.
                    </div>
                </div>"""

        # ---------------------------------------------------------------------
        # DOMAIN: GENERAL ENTERPRISE / OTHER DOMAINS (Universal Dynamic Engine)
        # ---------------------------------------------------------------------
        else:
            return f"""
            <div class="space-y-6">
                <!-- Enterprise Dashboard & KPI -->
                <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
                    <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                        <div class="text-[11px] text-slate-400 uppercase font-semibold">Tổng Bản Ghi Hoạt Động</div>
                        <div class="text-2xl font-extrabold text-white mt-1">2,845 <span class="text-xs text-emerald-400 font-normal">↑ 12%</span></div>
                    </div>
                    <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                        <div class="text-[11px] text-slate-400 uppercase font-semibold">Tuân Thủ Bất Biến (Invariants)</div>
                        <div class="text-2xl font-extrabold text-emerald-400 mt-1">100% <span class="text-xs text-slate-400 font-normal">Verified</span></div>
                    </div>
                    <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800">
                        <div class="text-[11px] text-slate-400 uppercase font-semibold">Tình Trạng Hệ Thống</div>
                        <div class="text-2xl font-extrabold text-blue-400 mt-1 flex items-center gap-2">
                            <span class="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse"></span> ACTIVE
                        </div>
                    </div>
                </div>

                <!-- Dynamic Entity Datatable -->
                <div class="p-6 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
                    <div class="flex flex-wrap items-center justify-between gap-3">
                        <div>
                            <h3 class="font-bold text-white text-base">{html.escape(name)}</h3>
                            <p class="text-xs text-slate-400">{html.escape(sc.get('purpose', 'Quản lý bản ghi nghiệp vụ theo đặc tả PRD'))}</p>
                        </div>
                        <div class="flex items-center gap-2">
                            <button onclick="promptGenericRecord()" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow transition flex items-center gap-1.5">
                                <i class="fa-solid fa-plus"></i> Thêm Bản Ghi Mới
                            </button>
                        </div>
                    </div>

                    <div class="overflow-x-auto rounded-xl border border-slate-800">
                        <table class="w-full text-left text-xs text-slate-300">
                            <thead class="bg-slate-950 text-slate-400 font-semibold border-b border-slate-800">
                                <tr>
                                    <th class="p-3">MÃ ĐỊNH DANH</th>
                                    <th class="p-3">TIÊU ĐỀ / ĐỐI TƯỢNG</th>
                                    <th class="p-3">PHÂN LOẠI</th>
                                    <th class="p-3">THỜI GIAN TẠO</th>
                                    <th class="p-3">TRẠNG THÁI</th>
                                    <th class="p-3">THAO TÁC</th>
                                </tr>
                            </thead>
                            <tbody id="genericTableBody" class="divide-y divide-slate-800/60 bg-slate-900/30">
                                <tr>
                                    <td class="p-3 font-mono text-blue-400 font-bold">REC-001</td>
                                    <td class="p-3 font-semibold text-white">Khởi tạo quy trình kiểm toán tự động</td>
                                    <td class="p-3">Hệ thống</td>
                                    <td class="p-3 text-slate-400">10:30:15</td>
                                    <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">APPROVED</span></td>
                                    <td class="p-3"><button onclick="showToast('Đã lưu thay đổi!')" class="text-blue-400 hover:text-white font-medium">Chi tiết</button></td>
                                </tr>
                                <tr>
                                    <td class="p-3 font-mono text-blue-400 font-bold">REC-002</td>
                                    <td class="p-3 font-semibold text-white">Xác nhận phân quyền người dùng</td>
                                    <td class="p-3">Bảo mật</td>
                                    <td class="p-3 text-slate-400">10:31:00</td>
                                    <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">VERIFIED</span></td>
                                    <td class="p-3"><button onclick="showToast('Đã lưu thay đổi!')" class="text-blue-400 hover:text-white font-medium">Chi tiết</button></td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>"""

    def _render_universal_prototype(self, project_id: str, spec: Dict[str, Any]) -> str:
        """Renders an enterprise web application strictly fulfilling PRD Section 2.3 Screen State Flows."""
        p_name = html.escape(spec.get("project_name", project_id))
        p_idea = html.escape(spec.get("project_idea", "") or "Hệ thống quản lý nghiệp vụ trực quan.")
        domain = spec.get("domain", "general_enterprise")
        tokens = spec.get("design_tokens", {}) or {}

        spec_json = json.dumps(spec, ensure_ascii=False)

        # Build dynamic screen tabs
        tabs_html = ""
        screens_html = ""

        screens = spec.get("screens", [])
        if not screens:
            screens = [{"id": "SCR-01", "name": "Bảng Điều Khiển", "path": "/", "purpose": "Tổng quan", "loading": "Shimmer", "empty": "Rỗng", "error": "Lỗi", "success": "Hoàn tất"}]

        first_screen_id = screens[0]["id"]

        for idx, sc in enumerate(screens):
            active_cls = "active" if idx == 0 else ""
            hidden_cls = "" if idx == 0 else "hidden"
            icon = self._get_screen_icon(sc.get("name", ""), sc["id"], domain)
            s_name = html.escape(sc.get("name", sc["id"]))

            tabs_html += f"""
            <button onclick="switchScreen('{sc['id']}')" id="tab-{sc['id']}" class="nav-btn {active_cls} px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="{icon} text-xs"></i> {sc['id']}: {s_name}
            </button>"""

            loading_html = self._render_screen_skeleton(sc.get("loading", ""))
            empty_html = self._render_screen_empty(sc.get("empty", ""), sc.get("name", ""))
            error_html = self._render_screen_error(sc.get("error", ""))
            success_html = self._render_domain_screen_success(sc, spec)

            screens_html += f"""
            <div id="screen-{sc['id']}" class="screen-view {hidden_cls} space-y-6">
                <div class="state-loading hidden">{loading_html}</div>
                <div class="state-empty hidden">{empty_html}</div>
                <div class="state-error hidden">{error_html}</div>
                <div class="state-success space-y-6">{success_html}</div>
            </div>"""

        # Invariants Drawer Items
        inv_items_html = ""
        for inv in spec.get("invariants", []):
            inv_items_html += f"""
            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 space-y-1">
                <div class="flex items-center justify-between">
                    <span class="font-mono text-xs font-bold text-blue-400">{inv['id']}</span>
                    <span class="text-[10px] px-2 py-0.5 rounded bg-blue-500/10 text-blue-300 font-semibold">{html.escape(inv.get('enforcement', 'Constraint'))}</span>
                </div>
                <div class="font-semibold text-white text-xs">{html.escape(inv.get('name', ''))}</div>
                <p class="text-[11px] text-slate-400 leading-relaxed">{html.escape(inv.get('rule', ''))}</p>
                <div class="text-[10px] text-red-400 font-mono mt-1">Vi phạm: {html.escape(inv.get('violation', 'Báo lỗi'))}</div>
            </div>"""

        # Domain-specific modals
        domain_modals_html = ""
        if domain == "ecommerce":
            domain_modals_html = f"""
    <!-- O2O LEAD CAPTURE MODAL (US04) -->
    <div id="modal-SCR-04" class="hidden fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 rounded-3xl max-w-lg w-full p-6 space-y-5 shadow-2xl">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div class="flex items-center gap-2.5">
                    <div class="w-8 h-8 rounded-lg bg-blue-600/20 text-blue-400 flex items-center justify-center font-bold">
                        <i class="fa-solid fa-store"></i>
                    </div>
                    <div>
                        <h3 class="font-bold text-white text-sm">Đặt Giữ Máy Tại Quầy (O2O - US04)</h3>
                        <p class="text-[11px] text-slate-400">Giữ nguyên giá ưu đãi trong 24h, không cần cọc tiền</p>
                    </div>
                </div>
                <button onclick="closeModalO2O()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark text-lg"></i></button>
            </div>

            <form id="o2oForm" onsubmit="submitO2OLead(event)" class="space-y-3.5 text-xs">
                <input type="text" name="honeypot" style="display:none !important;" tabindex="-1" autocomplete="off">
                <div>
                    <label class="block text-slate-300 font-semibold mb-1">Họ Và Tên Khách Hàng:</label>
                    <input id="o2oName" type="text" required placeholder="Ví dụ: Nguyễn Văn An" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500">
                </div>
                <div>
                    <label class="block text-slate-300 font-semibold mb-1">Số Điện Thoại Nhận Mã Giữ Chỗ (SĐT Việt Nam):</label>
                    <input id="o2oPhone" type="tel" required placeholder="Ví dụ: 0912345678" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500">
                    <div id="o2oPhoneError" class="hidden text-[11px] text-red-400 mt-1 flex items-center gap-1 font-medium">
                        <i class="fa-solid fa-circle-exclamation"></i> SĐT không đúng định dạng di động Việt Nam (regex ^0(3|5|7|8|9)\\d{{8}}).
                    </div>
                </div>
                <div>
                    <label class="block text-slate-300 font-semibold mb-1">Chọn Chi Nhánh Nhận Máy (US08):</label>
                    <select id="o2oBranch" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500">
                        <option value="Cầu Giấy">Showroom 1: 182 Cầu Giấy, Hà Nội (Còn 12 máy)</option>
                        <option value="Quận 1">Showroom 2: 92 Nguyễn Trãi, Quận 1, TP.HCM (Còn 18 máy)</option>
                    </select>
                </div>
                <div class="pt-2 flex items-center gap-3">
                    <button type="submit" id="btnSubmitO2O" class="flex-1 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl font-bold transition flex items-center justify-center gap-2">
                        <span>Xác Nhận Giữ Hàng</span>
                    </button>
                    <button type="button" onclick="closeModalO2O()" class="px-4 py-2.5 bg-slate-800 text-slate-300 rounded-xl font-semibold">Hủy</button>
                </div>
            </form>
        </div>
    </div>

    <!-- O2O SUCCESS POPUP (INV-03) -->
    <div id="modalSuccessO2O" class="hidden fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-emerald-500/40 rounded-3xl max-w-md w-full p-6 text-center space-y-4 shadow-2xl">
            <div class="w-14 h-14 rounded-full bg-emerald-500/10 text-emerald-400 flex items-center justify-center text-2xl mx-auto border border-emerald-500/30">
                <i class="fa-solid fa-check"></i>
            </div>
            <div class="space-y-1">
                <h3 class="font-bold text-white text-lg">Giữ Máy Thành Công!</h3>
                <p class="text-xs text-slate-300">Vui lòng đưa mã giữ chỗ này cho nhân viên quầy khi nhận máy:</p>
            </div>
            <div class="p-3.5 rounded-2xl bg-slate-950 border border-slate-800 font-mono text-xl font-extrabold text-blue-400 tracking-wider" id="generatedCodeO2O">
                TZ-918234
            </div>
            <div class="text-[11px] text-slate-400 space-y-1 bg-slate-950/50 p-3 rounded-xl border border-slate-800/80">
                <div>Chi nhánh: <span id="resBranch" class="text-white font-semibold">182 Cầu Giấy, Hà Nội</span></div>
                <div>Thời hạn giữ máy: <span class="text-emerald-400 font-semibold">24 giờ (đến ngày mai)</span></div>
            </div>
            <button onclick="closeSuccessO2O()" class="w-full py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition">Hoàn Tất</button>
        </div>
    </div>"""

        if domain == "ecommerce":
            products_init_js = """
        const mockProducts = [
            { id: 'IP15PM-256-NAT', name: 'iPhone 15 Pro Max 256GB Titan Tự Nhiên', brand: 'Apple', price: 29490000, condition: 'NEW', stockHn: 12, stockSg: 18, version: 1, chip: 'A17 Pro', rom: '256GB' },
            { id: 'S24U-256-GRY', name: 'Samsung Galaxy S24 Ultra 256GB Xám Titan', brand: 'Samsung', price: 27990000, condition: 'NEW', stockHn: 8, stockSg: 14, version: 1, chip: 'Snapdragon 8 Gen 3', rom: '256GB' },
            { id: 'MI14-256-BLK', name: 'Xiaomi 14 256GB Đen Nguyên Seal', brand: 'Xiaomi', price: 18990000, condition: 'NEW', stockHn: 5, stockSg: 7, version: 1, chip: 'Snapdragon 8 Gen 3', rom: '256GB' },
            { id: 'IP14PM-128-PUR', name: 'iPhone 14 Pro Max 128GB Tím Like-new 99%', brand: 'Apple', price: 20490000, condition: '99%', stockHn: 3, stockSg: 5, version: 1, chip: 'A16 Bionic', rom: '128GB' }
        ];
"""
            boot_js = f"renderHomeProducts(); renderCatalog(); renderAdminTable(); switchScreen('{first_screen_id}');"
        else:
            products_init_js = "const mockProducts = [];"
            boot_js = f"switchScreen('{first_screen_id}');"

        return f"""<!DOCTYPE html>
<html lang="vi" class="h-full bg-slate-950 text-slate-100">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{p_name} — Standalone Web Application (PRD 2.3 Verified)</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body {{ font-family: {tokens.get('font_family', "'Plus Jakarta Sans', sans-serif")}, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
        ::-webkit-scrollbar {{ width: 6px; height: 6px; }}
        ::-webkit-scrollbar-track {{ background: #070b14; }}
        ::-webkit-scrollbar-thumb {{ background: #1e293b; border-radius: 3px; }}
        ::-webkit-scrollbar-thumb:hover {{ background: #334155; }}
        .nav-btn.active {{ background: #2563eb; color: #ffffff; font-weight: 600; border-color: #3b82f6; }}
        .diff-highlight {{ background-color: rgba(245, 158, 11, 0.18) !important; border-left: 3px solid #f59e0b !important; }}
        .aisdo-inspect-hover {{
            outline: 2px dashed #38bdf8 !important;
            outline-offset: 2px !important;
            cursor: crosshair !important;
            background-color: rgba(56, 189, 248, 0.08) !important;
        }}
    </style>
</head>
<body class="min-h-full flex flex-col bg-[#070b14] text-slate-100 antialiased selection:bg-blue-600 selection:text-white">

    <!-- PRD SPEC DATA EMBEDDED -->
    <script id="spec-data" type="application/json">
{spec_json}
    </script>

    <!-- HEADER & MULTI-SCREEN NAVIGATOR (PRD 2.3) -->
    <header class="sticky top-0 z-40 border-b border-slate-800/80 bg-slate-900/90 backdrop-blur-md px-4 lg:px-8 py-3 flex flex-wrap items-center justify-between gap-3">
        <!-- Brand & App Identity -->
        <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center text-white font-bold text-lg shadow-lg shadow-blue-500/20">
                <i class="fa-solid fa-shapes"></i>
            </div>
            <div>
                <div class="flex items-center gap-2">
                    <span class="font-bold text-white text-base tracking-tight">{p_name}</span>
                    <span class="px-2.5 py-0.5 text-[10px] font-semibold uppercase rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">PRD 2.3 Verified</span>
                </div>
                <div class="text-xs text-slate-400 truncate max-w-xs md:max-w-md">{p_idea}</div>
            </div>
        </div>

        <!-- DYNAMIC SCREEN TABS -->
        <nav class="flex items-center bg-slate-950 p-1 rounded-xl border border-slate-800 overflow-x-auto max-w-full">
            {tabs_html}
        </nav>

        <!-- Invariants Badge & Status -->
        <div class="flex items-center gap-2">
            <button onclick="toggleInvariantsDrawer()" class="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold border border-slate-700 transition flex items-center gap-1.5">
                <i class="fa-solid fa-scale-balanced text-blue-400"></i> {len(spec.get('invariants', []))} Luật Bất Biến (INV)
            </button>
        </div>
    </header>

    <!-- MAIN MULTI-SCREEN CONTAINER -->
    <main class="flex-1 max-w-7xl w-full mx-auto px-4 lg:px-8 py-6">
        {screens_html}
    </main>

    <!-- INVARIANTS DRAWER -->
    <div id="invariantsDrawer" class="hidden fixed inset-y-0 right-0 z-50 w-full max-w-md bg-slate-900 border-l border-slate-800 p-6 shadow-2xl flex flex-col justify-between overflow-y-auto">
        <div class="space-y-4">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 class="font-bold text-white text-base flex items-center gap-2">
                    <i class="fa-solid fa-scale-balanced text-blue-400"></i> Bảng Luật Bất Biến (Domain Invariants)
                </h3>
                <button onclick="toggleInvariantsDrawer()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark text-lg"></i></button>
            </div>
            <div class="space-y-3">
                {inv_items_html}
            </div>
        </div>
        <div class="pt-4 border-t border-slate-800">
            <button onclick="toggleInvariantsDrawer()" class="w-full py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-xl text-xs font-semibold">Đóng Bảng Tra Cứu</button>
        </div>
    </div>

    {domain_modals_html}

    <!-- OCC CONFLICT 409 MODAL -->
    <div id="modalOCC" class="hidden fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-amber-500/40 rounded-3xl max-w-lg w-full p-6 space-y-4 shadow-2xl">
            <div class="flex items-center gap-3 text-amber-400">
                <div class="w-10 h-10 rounded-xl bg-amber-500/10 flex items-center justify-center text-xl flex-shrink-0 border border-amber-500/30">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                </div>
                <div>
                    <h3 class="font-bold text-white text-base">Xung Đột Cập Nhật Đồng Thời (HTTP 409 Conflict)</h3>
                    <p class="text-xs text-slate-400">Optimistic Concurrency Control Invariant Violated</p>
                </div>
            </div>
            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 text-xs space-y-2">
                <div class="text-slate-300">Bản ghi đã bị cập nhật bởi phiên làm việc khác trong khi bạn đang thao tác:</div>
                <div class="grid grid-cols-2 gap-2 text-[11px]">
                    <div class="p-2 rounded bg-slate-900 border border-slate-800"><span class="text-slate-500">Phiên bản của bạn:</span><div class="font-bold text-red-400">v1.0 (Stale)</div></div>
                    <div class="p-2 rounded bg-slate-900 border border-slate-800"><span class="text-slate-500">Phiên bản hiện hành:</span><div class="font-bold text-emerald-400">v1.1 (Committed)</div></div>
                </div>
            </div>
            <div class="flex items-center gap-2">
                <button onclick="closeModalOCC()" class="flex-1 py-2 bg-amber-600 hover:bg-amber-500 text-white rounded-xl text-xs font-bold transition">Tải Lại Dữ Liệu Mới Nhất</button>
            </div>
        </div>
    </div>

    <!-- TOAST NOTIFICATION -->
    <div id="toast" class="hidden fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-white text-xs font-medium shadow-2xl flex items-center gap-2">
        <i class="fa-solid fa-circle-check text-emerald-400"></i> <span id="toastMsg">Thao tác thành công!</span>
    </div>

    <!-- CLIENT INTERACTIVE ENGINE -->
    <script>
        let currentScreen = '{first_screen_id}';
        let currentSimulationState = 'success';
        const specData = JSON.parse(document.getElementById('spec-data').textContent);

        {products_init_js}

        // Screen Switcher
        function switchScreen(screenId) {{
            currentScreen = screenId;
            document.querySelectorAll('.screen-view').forEach(el => el.classList.add('hidden'));
            document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));

            const target = document.getElementById('screen-' + screenId);
            if (target) target.classList.remove('hidden');

            const tab = document.getElementById('tab-' + screenId);
            if (tab) tab.classList.add('active');

            // Apply current simulation state to the active screen
            setScreenState(currentSimulationState);
        }}

        // PRD 2.3 4-State Simulator (Loading, Empty, Error, Success)
        function setScreenState(state) {{
            currentSimulationState = state;
            const activeView = document.getElementById('screen-' + currentScreen);
            if (!activeView) return;

            activeView.querySelectorAll('.state-loading, .state-empty, .state-error, .state-success').forEach(el => el.classList.add('hidden'));

            if (state === 'loading') {{
                const el = activeView.querySelector('.state-loading');
                if (el) el.classList.remove('hidden');
            }} else if (state === 'empty') {{
                const el = activeView.querySelector('.state-empty');
                if (el) el.classList.remove('hidden');
            }} else if (state === 'error') {{
                const el = activeView.querySelector('.state-error');
                if (el) el.classList.remove('hidden');
            }} else {{
                const el = activeView.querySelector('.state-success');
                if (el) el.classList.remove('hidden');
            }}
        }}

        function toggleInvariantsDrawer() {{
            const d = document.getElementById('invariantsDrawer');
            d.classList.toggle('hidden');
        }}

        // Render e-commerce products
        function renderHomeProducts() {{
            const grid = document.getElementById('homeProductGrid');
            if (!grid) return;
            grid.innerHTML = mockProducts.map(p => `
                <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800 hover:border-blue-500/50 transition group space-y-3">
                    <div class="h-40 rounded-xl bg-slate-950 flex items-center justify-center text-4xl text-blue-500/40 group-hover:scale-105 transition">
                        <i class="fa-solid fa-mobile-screen"></i>
                    </div>
                    <div>
                        <span class="text-[10px] font-bold px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/30">${{p.condition}}</span>
                        <h4 class="font-bold text-white text-xs mt-1 truncate">${{p.name}}</h4>
                        <div class="text-blue-400 font-extrabold text-sm mt-1">${{p.price.toLocaleString('vi-VN')}} đ</div>
                    </div>
                    <button onclick="openPDP('${{p.id}}')" class="w-full py-1.5 bg-blue-600/20 hover:bg-blue-600 text-blue-300 hover:text-white rounded-lg text-xs font-semibold transition">Xem Chi Tiết</button>
                </div>
            `).join('');
        }}

        function renderCatalog() {{
            const grid = document.getElementById('catalogGrid');
            if (!grid) return;
            grid.innerHTML = mockProducts.map(p => `
                <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-3">
                    <div class="h-36 rounded-xl bg-slate-950 flex items-center justify-center text-4xl text-blue-500/40">
                        <i class="fa-solid fa-mobile-screen"></i>
                    </div>
                    <div>
                        <h4 class="font-bold text-white text-xs truncate">${{p.name}}</h4>
                        <div class="text-blue-400 font-extrabold text-sm mt-1">${{p.price.toLocaleString('vi-VN')}} đ</div>
                        <div class="text-[11px] text-slate-400 mt-1">Chip: ${{p.chip}} | ROM: ${{p.rom}}</div>
                    </div>
                    <button onclick="openPDP('${{p.id}}')" class="w-full py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold transition">Chi Tiết & Giữ Hàng</button>
                </div>
            `).join('');
        }}

        function renderAdminTable() {{
            const tbody = document.getElementById('adminTableBody');
            if (!tbody) return;
            tbody.innerHTML = mockProducts.map(p => `
                <tr class="hover:bg-slate-800/30">
                    <td class="p-3.5 text-blue-400 font-bold">${{p.id}}</td>
                    <td class="p-3.5 font-sans font-semibold text-white">${{p.name}}</td>
                    <td class="p-3.5 text-emerald-400 font-bold">${{p.price.toLocaleString('vi-VN')}} đ</td>
                    <td class="p-3.5 text-slate-300">HN: ${{p.stockHn}} | SG: ${{p.stockSg}}</td>
                    <td class="p-3.5"><span class="px-2 py-0.5 rounded bg-slate-800 text-slate-300 text-[10px]">v1.${{p.version}}</span></td>
                    <td class="p-3.5 font-sans">
                        <button onclick="editProductPrice('${{p.id}}')" class="text-blue-400 hover:text-white font-medium mr-2">Sửa Giá</button>
                    </td>
                </tr>
            `).join('');
        }}

        function openPDP(sku) {{
            const p = mockProducts.find(x => x.id === sku) || mockProducts[0];
            const nameEl = document.getElementById('pdpName');
            const skuEl = document.getElementById('pdpSku');
            const priceEl = document.getElementById('pdpPrice');
            if (nameEl) nameEl.innerText = p.name;
            if (skuEl) skuEl.innerText = p.id;
            if (priceEl) priceEl.innerText = p.price.toLocaleString('vi-VN') + ' đ';
            switchScreen('SCR-03');
        }}

        function selectVariantColor(color) {{
            showToast("Đã chọn màu: " + color);
        }}

        function selectVariantRom(rom) {{
            showToast("Đã chọn dung lượng: " + rom);
        }}

        function openModalO2O() {{
            const m = document.getElementById('modal-SCR-04');
            if (m) m.classList.remove('hidden');
        }}

        function closeModalO2O() {{
            const m = document.getElementById('modal-SCR-04');
            if (m) m.classList.add('hidden');
        }}

        function submitO2OLead(e) {{
            e.preventDefault();
            const honeypot = e.target.honeypot ? e.target.honeypot.value : '';
            if (honeypot) return;

            const phone = document.getElementById('o2oPhone').value.trim();
            const phoneError = document.getElementById('o2oPhoneError');
            const vnRegex = /^0(3|5|7|8|9)\\d{{8}}$/;

            if (!vnRegex.test(phone)) {{
                phoneError.classList.remove('hidden');
                return;
            }}
            phoneError.classList.add('hidden');

            const btn = document.getElementById('btnSubmitO2O');
            btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang sinh mã giữ chỗ...';
            btn.disabled = true;

            setTimeout(() => {{
                btn.innerHTML = '<span>Xác Nhận Giữ Hàng</span>';
                btn.disabled = false;
                closeModalO2O();

                const code = 'TZ-' + Math.floor(100000 + Math.random() * 900000);
                const codeEl = document.getElementById('generatedCodeO2O');
                if (codeEl) codeEl.innerText = code;
                const branchEl = document.getElementById('resBranch');
                const selectedBranch = document.getElementById('o2oBranch').value;
                if (branchEl) branchEl.innerText = selectedBranch === 'Cầu Giấy' ? '182 Cầu Giấy, Hà Nội' : '92 Nguyễn Trãi, Quận 1, TP.HCM';

                const sModal = document.getElementById('modalSuccessO2O');
                if (sModal) sModal.classList.remove('hidden');
            }}, 600);
        }}

        function closeSuccessO2O() {{
            const sModal = document.getElementById('modalSuccessO2O');
            if (sModal) sModal.classList.add('hidden');
        }}

        function editProductPrice(id) {{
            const p = mockProducts.find(x => x.id === id);
            if (!p) return;
            const newPriceStr = prompt(`Cập nhật giá niêm yết cho ${{p.name}} (INV-01: Giá phải >= 10.000 VNĐ):`, p.price);
            if (!newPriceStr) return;
            const newPrice = parseInt(newPriceStr.replace(/\\D/g, ''));
            if (isNaN(newPrice) || newPrice < 10000) {{
                alert("❌ VI PHẠM BẤT BIẾN INV-01: Giá niêm yết sản phẩm không được nhỏ hơn 10.000 VNĐ!");
                return;
            }}
            p.price = newPrice;
            p.version += 1;
            renderAdminTable();
            renderHomeProducts();
            showToast("Đã cập nhật giá thành công: " + newPrice.toLocaleString('vi-VN') + " đ");
        }}

        function toggleDiffHighlight(checked) {{
            document.querySelectorAll('.diff-row').forEach(row => {{
                if (checked) row.classList.add('diff-highlight');
                else row.classList.remove('diff-highlight');
            }});
        }}

        function simulateOccConflictModal() {{
            const m = document.getElementById('modalOCC');
            if (m) m.classList.remove('hidden');
        }}

        function closeModalOCC() {{
            const m = document.getElementById('modalOCC');
            if (m) m.classList.add('hidden');
            renderAdminTable();
            showToast("Đã đồng bộ phiên bản v1.1 từ database!");
        }}

        // Banking Functions
        function promptNewTransaction() {{
            const name = prompt("Nhập tên chủ tài khoản nhận (INV-01):");
            if (!name || !name.trim()) {{
                alert("❌ VI PHẠM BẤT BIẾN INV-01: Tên chủ tài khoản không được để trống!");
                return;
            }}
            const amountStr = prompt("Nhập số tiền chuyển khoản VNĐ:");
            if (!amountStr) return;
            const amount = parseInt(amountStr.replace(/\\D/g, ''));
            const tbody = document.getElementById('bankingTableBody');
            if (tbody) {{
                const txId = 'TX-' + Math.floor(100000 + Math.random() * 900000);
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td class="p-3 font-mono text-emerald-400 font-bold">${{txId}}</td>
                    <td class="p-3 font-semibold text-white">${{name}}</td>
                    <td class="p-3 font-mono font-bold text-white">${{amount.toLocaleString('vi-VN')}} đ</td>
                    <td class="p-3 font-mono text-[11px] text-slate-400">b9a1...e4c8 (64 hex)</td>
                    <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">SHA-256 VERIFIED</span></td>
                `;
                tbody.prepend(tr);
                showToast("Đã khởi tạo giao dịch " + txId + " thành công!");
            }}
        }}

        function verifyChainIntegrity() {{
            const b = document.getElementById('chainStatusBadge');
            if (b) {{
                b.innerText = "VERIFYING 100%...";
                setTimeout(() => {{
                    b.innerText = "CHAIN VALID (SHA-256 MATCH)";
                    b.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30";
                    showToast("Toàn bộ chuỗi khối kiểm toán đạt 100% tính toàn vẹn!");
                }}, 400);
            }}
        }}

        function simulateTamperChain() {{
            const b = document.getElementById('chainStatusBadge');
            if (b) {{
                b.innerText = "CHAIN_BROKEN: BLOCK #002 TAMPERED";
                b.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-red-500/20 text-red-400 border border-red-500/40 animate-pulse";
                alert("🚨 BÁO ĐỘNG BẢO MẬT: Phát hiện vi phạm toàn vẹn tại Block #002! Mã hash không khớp với dữ liệu gốc.");
            }}
        }}

        function simulateOccBankingConflict() {{
            simulateOccConflictModal();
        }}

        function promptGenericRecord() {{
            const title = prompt("Nhập tiêu đề bản ghi nghiệp vụ mới:");
            if (!title || !title.trim()) return;
            const tbody = document.getElementById('genericTableBody');
            if (tbody) {{
                const recId = 'REC-00' + (tbody.children.length + 1);
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td class="p-3 font-mono text-blue-400 font-bold">${{recId}}</td>
                    <td class="p-3 font-semibold text-white">${{title}}</td>
                    <td class="p-3">Người dùng</td>
                    <td class="p-3 text-slate-400">Vừa xong</td>
                    <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">CREATED</span></td>
                    <td class="p-3"><button onclick="showToast('Đã lưu thay đổi!')" class="text-blue-400 hover:text-white font-medium">Chi tiết</button></td>
                `;
                tbody.prepend(tr);
                showToast("Đã tạo bản ghi " + recId + " thành công!");
            }}
        }}

        function showToast(msg) {{
            const t = document.getElementById('toast');
            document.getElementById('toastMsg').innerText = msg;
            t.classList.remove('hidden');
            setTimeout(() => t.classList.add('hidden'), 3000);
        }}

        // =====================================================================
        // TWO-WAY HOST BRIDGE (OPEN-DESIGN ARCHITECTURE PATTERN)
        // =====================================================================
        window.__AISDO_BRIDGE__ = {{
            inspectMode: false,
            init() {{
                window.addEventListener('message', (event) => {{
                    const data = event.data;
                    if (!data || typeof data !== 'object') return;
                    if (data.type === 'AISDO_SET_STATE') {{
                        setScreenState(data.state);
                    }} else if (data.type === 'AISDO_SWITCH_SCREEN') {{
                        switchScreen(data.screenId);
                    }} else if (data.type === 'AISDO_TOGGLE_INSPECT') {{
                        this.inspectMode = !!data.enabled;
                        if (!this.inspectMode) {{
                            document.querySelectorAll('.aisdo-inspect-hover').forEach(el => el.classList.remove('aisdo-inspect-hover'));
                        }}
                    }}
                }});

                document.addEventListener('mouseover', (e) => {{
                    if (!this.inspectMode) return;
                    e.stopPropagation();
                    e.target.classList.add('aisdo-inspect-hover');
                }}, true);

                document.addEventListener('mouseout', (e) => {{
                    if (!this.inspectMode) return;
                    e.target.classList.remove('aisdo-inspect-hover');
                }}, true);

                document.addEventListener('click', (e) => {{
                    if (!this.inspectMode) return;
                    e.preventDefault();
                    e.stopPropagation();
                    const el = e.target;
                    el.classList.remove('aisdo-inspect-hover');
                    const tag = el.tagName.toLowerCase();
                    const id = el.id ? '#' + el.id : '';
                    const cls = el.className ? '.' + String(el.className).trim().split(/\\s+/).slice(0, 3).join('.') : '';
                    const preview = (el.innerText || el.textContent || '').trim().slice(0, 60);

                    window.parent.postMessage({{
                        type: 'AISDO_ELEMENT_SELECTED',
                        selector: tag + id + cls,
                        tag: tag,
                        preview: preview
                    }}, '*');
                }}, true);

                window.parent.postMessage({{ type: 'AISDO_BRIDGE_READY' }}, '*');
            }}
        }};
        window.__AISDO_BRIDGE__.init();

        // Boot
        {boot_js}
    </script>
</body>
</html>"""

    # =========================================================================
    # 4. REACT 18 + TAILWIND MODERN SCAFFOLDING GENERATOR
    # =========================================================================

    def scaffold_react_project(self, project_or_id: Any, spec: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Generates a complete modern React 18 + Vite + Tailwind CSS project in workspaces/{project_id}/frontend."""
        if isinstance(project_or_id, dict):
            project_id = project_or_id["id"]
            if spec is None:
                prd_content = ""
                stages = project_or_id.get("stages", {})
                if "2" in stages and isinstance(stages["2"], dict):
                    prd_content = stages["2"].get("content", "")
                spec = self.extract_prd_structure(prd_content, project_or_id.get("name", project_id), project_or_id.get("idea", ""))
        else:
            project_id = str(project_or_id)
            if spec is None:
                spec = self.extract_prd_structure("", project_id, "")

        fe_dir = self.get_frontend_dir(project_id)
        p_name = spec.get("project_name", project_id)
        tokens = spec.get("design_tokens", {}) or {}
        primary = tokens.get("colors", {}).get("primary", "#3b82f6")

        # 1. package.json
        package_json = {
            "name": f"aisdo-{project_id}-frontend",
            "private": True,
            "version": "1.0.0",
            "type": "module",
            "scripts": {
                "dev": "vite",
                "build": "vite build",
                "preview": "vite preview"
            },
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0",
                "lucide-react": "^0.344.0"
            },
            "devDependencies": {
                "@types/react": "^18.2.66",
                "@types/react-dom": "^18.2.22",
                "@vitejs/plugin-react": "^4.2.1",
                "autoprefixer": "^10.4.18",
                "postcss": "^8.4.35",
                "tailwindcss": "^3.4.1",
                "vite": "^5.1.6"
            }
        }
        with open(os.path.join(fe_dir, "package.json"), "w", encoding="utf-8") as f:
            json.dump(package_json, f, indent=2, ensure_ascii=False)

        # 2. vite.config.js
        vite_config = """import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { port: 3000 }
});
"""
        with open(os.path.join(fe_dir, "vite.config.js"), "w", encoding="utf-8") as f:
            f.write(vite_config)

        # 3. tailwind.config.js
        tailwind_config = """/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          500: '__PRIMARY__',
          600: '__PRIMARY__'
        }
      }
    },
  },
  plugins: [],
}
""".replace("__PRIMARY__", primary)
        with open(os.path.join(fe_dir, "tailwind.config.js"), "w", encoding="utf-8") as f:
            f.write(tailwind_config)

        # 4. postcss.config.js
        with open(os.path.join(fe_dir, "postcss.config.js"), "w", encoding="utf-8") as f:
            f.write("export default { plugins: { tailwindcss: {}, autoprefixer: {} } };\n")

        # 5. index.html
        index_html = f"""<!DOCTYPE html>
<html lang="vi" class="h-full bg-slate-950 text-slate-100">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{html.escape(p_name)} — AISDO React Application</title>
  </head>
  <body class="h-full bg-[#070b14] text-slate-100">
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
"""
        with open(os.path.join(fe_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(index_html)

        # 6. src/index.css
        src_dir = os.path.join(fe_dir, "src")
        os.makedirs(src_dir, exist_ok=True)
        with open(os.path.join(src_dir, "index.css"), "w", encoding="utf-8") as f:
            f.write("@tailwind base;\n@tailwind components;\n@tailwind utilities;\n")

        # 7. src/main.jsx
        main_jsx = """import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App.jsx';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
"""
        with open(os.path.join(src_dir, "main.jsx"), "w", encoding="utf-8") as f:
            f.write(main_jsx)

        # 8. src/App.jsx with PRD 2.3 Screen State Machine
        screens = spec.get("screens", [])
        first_screen = screens[0]["id"] if screens else "SCR-01"

        app_jsx = f"""import React, {{ useState, useEffect }} from 'react';

export default function App() {{
  const [activeScreen, setActiveScreen] = useState('{first_screen}');
  const [activeState, setActiveState] = useState('success');

  const screens = {json.dumps(screens, ensure_ascii=False)};
  const invariants = {json.dumps(spec.get("invariants", []), ensure_ascii=False)};

  useEffect(() => {{
    const handler = (event) => {{
      const data = event.data;
      if (!data || typeof data !== 'object') return;
      if (data.type === 'AISDO_SET_STATE') setActiveState(data.state);
      if (data.type === 'AISDO_SWITCH_SCREEN') setActiveScreen(data.screenId);
    }};
    window.addEventListener('message', handler);
    return () => window.removeEventListener('message', handler);
  }}, []);

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col font-sans">
      <header className="border-b border-slate-800 bg-slate-900/80 px-6 py-3 flex items-center justify-between">
        <div>
          <h1 className="text-base font-bold text-white">{html.escape(p_name)}</h1>
          <p className="text-xs text-slate-400">React 18 Scaffold (PRD Section 2.3 Ready)</p>
        </div>
        <div className="flex gap-2">
          {{screens.map(sc => (
            <button
              key={{sc.id}}
              onClick={{() => setActiveScreen(sc.id)}}
              className={{`px-3 py-1.5 rounded-xl text-xs font-semibold ${{activeScreen === sc.id ? 'bg-blue-600 text-white' : 'bg-slate-800 text-slate-400'}}`}}
            >
              {{sc.id}}: {{sc.name}}
            </button>
          ))}}
        </div>
      </header>

      <main className="flex-1 p-6 max-w-7xl w-full mx-auto space-y-4">
        <div className="flex items-center gap-2 bg-slate-900 p-2 rounded-xl text-xs">
          <span className="text-slate-400 font-semibold">Trạng Thái Mô Phỏng:</span>
          {{"['success', 'loading', 'empty', 'error'].map(st => ("}}
            <button
              key={{st}}
              onClick={{() => setActiveState(st)}}
              className={{`px-2.5 py-1 rounded-lg uppercase text-[10px] font-bold ${{activeState === st ? 'bg-blue-600 text-white' : 'bg-slate-800 text-slate-400'}}`}}
            >
              {{st}}
            </button>
          ))}}
        </div>

        {{activeState === 'loading' && (
          <div className="p-8 rounded-2xl bg-slate-900/50 border border-slate-800 animate-pulse text-xs text-blue-400">
            Đang nạp dữ liệu từ máy chủ theo đặc tả PRD 2.3...
          </div>
        )}}

        {{activeState === 'empty' && (
          <div className="p-12 text-center rounded-2xl bg-slate-900/50 border border-dashed border-slate-800 text-slate-400 text-xs">
            Trạng thái rỗng: Chưa có dữ liệu phát sinh.
          </div>
        )}}

        {{activeState === 'error' && (
          <div className="p-4 rounded-2xl bg-red-950/40 border border-red-800 text-red-300 text-xs">
            Lỗi máy chủ hoặc vi phạm quy tắc bất biến. Bấm Thử lại.
          </div>
        )}}

        {{activeState === 'success' && (
          <div className="p-6 rounded-2xl bg-slate-900/50 border border-slate-800 space-y-4">
            <h2 className="text-lg font-bold text-white">Màn hình đang chọn: {{activeScreen}}</h2>
            <div className="text-xs text-slate-400">Giao diện phản ánh chính xác đặc tả nghiệp vụ của dự án.</div>
          </div>
        )}}
      </main>
    </div>
  );
}}
"""
        with open(os.path.join(src_dir, "App.jsx"), "w", encoding="utf-8") as f:
            f.write(app_jsx)
        with open(os.path.join(src_dir, "App.tsx"), "w", encoding="utf-8") as f:
            f.write(app_jsx)

        # Mock data module
        mock_dir = os.path.join(src_dir, "mock")
        os.makedirs(mock_dir, exist_ok=True)
        with open(os.path.join(mock_dir, "data.ts"), "w", encoding="utf-8") as f:
            f.write(f"export const mockSpec = {json.dumps(spec, ensure_ascii=False)};\n")

        # 9. README.md
        readme = f"""# Frontend Client — {p_name}

Scaffolded automatically by AISDO Enterprise UI Prototyper.

## Getting Started
```bash
npm install
npm run dev
npm run build
```
"""
        with open(os.path.join(fe_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write(readme)

        return {"status": "SUCCESS", "frontend_dir": fe_dir}

    # =========================================================================
    # 5. PROTOTYPE GENERATION ORCHESTRATOR
    # =========================================================================

    async def generate_prototype(
        self,
        project: Dict[str, Any],
        use_ai: bool = True,
        custom_feedback: str = ""
    ) -> str:
        """Main entry point: Generates a complete standalone UI prototype for the project."""
        project_id = project["id"]
        project_name = project.get("name", project_id)
        project_idea = project.get("idea", "")

        prd_content = ""
        stages = project.get("stages", {})
        if "2" in stages and isinstance(stages["2"], dict):
            prd_content = stages["2"].get("content", "")

        if not prd_content:
            prd_file = os.path.join(self.workspaces_dir, project_id, "docs", "02_PRD_SPECIFICATION.md")
            if os.path.exists(prd_file):
                try:
                    with open(prd_file, "r", encoding="utf-8") as f:
                        prd_content = f.read()
                except Exception as e:
                    logger.warning(f"[UIPrototyper] Could not read PRD file: {e}")

        spec = self.extract_prd_structure(prd_content, project_name, project_idea)
        design_tokens = self.get_or_create_design_system(project_id, project_name, project_idea, spec["domain"])
        spec["design_tokens"] = design_tokens

        # Scaffold React project in background
        try:
            self.scaffold_react_project(project_id, spec)
        except Exception as e:
            logger.warning(f"[UIPrototyper] React scaffolding warning: {e}")

        skip_ai = os.getenv("AISDO_SKIP_AI_PROTOTYPE") == "1" or project.get("skip_ai_prototype") or not use_ai
        ai_html = None

        if not skip_ai:
            try:
                ai_html = await self._generate_with_ai(project_id, project_name, project_idea, prd_content, spec, custom_feedback)
            except Exception as e:
                logger.warning(f"[UIPrototyper] AI generation exception: {e}")

        if ai_html and self._validate_prototype_html(ai_html, project_name):
            html_code = ai_html
            logger.info(f"[UIPrototyper] Successfully generated prototype via AI Engine ({len(html_code)} bytes)")
        else:
            html_code = self._render_universal_prototype(project_id, spec)
            logger.info(f"[UIPrototyper] Used Universal PRD 2.3 Multi-Screen State Template ({len(html_code)} bytes)")

        target_path = self.get_prototype_file_path(project_id)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(html_code)

        return html_code

    async def _generate_with_ai(
        self,
        project_id: str,
        project_name: str,
        project_idea: str,
        prd_content: str,
        spec: Dict[str, Any],
        custom_feedback: str = ""
    ) -> Optional[str]:
        """Calls the configured AI compute engine to synthesize a complete interactive UI prototype."""
        from app.llm_client import llm_client

        prd_summary = prd_content[:3500] if prd_content else f"Dự án: {project_name}. Ý tưởng: {project_idea}."
        stories_txt = "\n".join([f"- {s['id']}: {s['title']} ({s['persona']})" for s in spec["stories"][:8]])
        inv_txt = "\n".join([f"- {inv['id']}: {inv['name']} ({inv['rule']})" for inv in spec["invariants"][:6]])
        scr_txt = "\n".join([f"- {sc['id']}: {sc['name']} ({sc['path']}) -> Loading: {sc['loading']} | Empty: {sc['empty']} | Error: {sc['error']}" for sc in spec["screens"][:6]])

        design_file_path = os.path.join(self.workspaces_dir, project_id, "docs", "DESIGN.md")
        design_text = ""
        if os.path.exists(design_file_path):
            try:
                with open(design_file_path, "r", encoding="utf-8") as f:
                    design_text = f.read()[:2000]
            except Exception:
                pass

        prompt = f"""DỰ ÁN: {project_name}
LĨNH VỰC / MÔ TẢ: {project_idea}
DOMAIN: {spec['domain']}

QUY CHUẨN THIẾT KẾ:
{design_text or "Theme: Modern High-Density Web Application"}

DANH SÁCH MÀN HÌNH VÀ 4 TRẠNG THÁI GIAO DIỆN (PRD MỤC 2.3):
{scr_txt}

DANH SÁCH USER STORIES:
{stories_txt}

LUẬT BẤT BIẾN NGHIỆP VỤ (INVARIANTS):
{inv_txt}

TRÍCH ĐOẠN ĐẶC TẢ PRD:
{prd_summary}

{f"GÓP Ý HIỆU CHỈNH TRỰC QUAN: {custom_feedback}" if custom_feedback else ""}

HÃY SINH TOÀN BỘ 1 FILE HTML DUY NHẤT DÙNG TAILWIND CSS CDN ĐỂ LÀM ỨNG DỤNG WEB ĐỘC LẬP THEO ĐÚNG DOMAIN '{spec['domain']}':
1. KHÔNG ĐƯỢC HARDCODE SANG ĐIỆN THOẠI NẾU DỰ ÁN KHÔNG PHẢI BÁN ĐIỆN THOẠI. Thiết kế giao diện chuyên nghiệp phản ánh 100% nghiệp vụ và danh sách màn hình của PRD này.
2. MỖI MÀN HÌNH PHẢI CÓ ĐỦ 4 TRẠNG THÁI: .state-loading, .state-empty, .state-error, .state-success.
3. HỖ TRỢ CẦU NỐI window.__AISDO_BRIDGE__ nhận sự kiện postMessage AISDO_SET_STATE, AISDO_SWITCH_SCREEN, AISDO_TOGGLE_INSPECT.
4. Bắt đầu bằng <!DOCTYPE html> và kết thúc bằng </html>.
"""
        system_msg = (
            "Bạn là Chuyên gia Thiết kế UI/UX và Lead Frontend Architect của hệ thống AISDO Enterprise theo chuẩn Open-Design. "
            "Hãy sinh mã HTML Tailwind CSS độc lập, hoàn chỉnh 100%, tuân thủ chính xác từng trạng thái Loading, Empty, Error, Success của từng màn hình trong Mục 2.3 PRD. "
            "Chỉ trả về mã HTML hợp lệ bắt đầu bằng <!DOCTYPE html>."
        )

        raw = await llm_client.chat_completion(
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt}
            ],
            tier="reasoning",
            max_tokens=8192,
            timeout=60.0
        )

        if not raw:
            return None

        clean = raw.strip()
        if "```html" in clean:
            clean = re.sub(r"^.*?```html\s*", "", clean, flags=re.DOTALL)
            clean = re.sub(r"\s*```.*?$", "", clean, flags=re.DOTALL)
        elif "```" in clean:
            clean = re.sub(r"^.*?```\s*", "", clean, flags=re.DOTALL)
            clean = re.sub(r"\s*```.*?$", "", clean, flags=re.DOTALL)

        return clean.strip()

    def _validate_prototype_html(self, html_code: str, project_name: str) -> bool:
        """Validates that generated HTML is complete and satisfies core requirements."""
        if not html_code or len(html_code) < 1500:
            return False
        if "<!DOCTYPE html>" not in html_code and "<html" not in html_code:
            return False
        if "</html>" not in html_code:
            return False

        for req in ["state-loading", "state-empty", "state-error", "state-success"]:
            if req not in html_code:
                return False

        return True


# Global Singleton Instance
ui_prototyper = UIPrototyper()
