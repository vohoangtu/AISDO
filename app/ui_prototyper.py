import os
import re
import html
import json
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("aisdo.prototyper")


class UIPrototyper:
    """Universal Domain-Agnostic UI Prototype Engine for AISDO Enterprise (Stage 02 Discovery & PRD).
    
    Inspired by open-design (nexu-io/open-design) architecture:
    1. Multi-pattern Parser for PRD Specifications (Stories US01-USxx, Invariants INV-01-xx, Screens SCR-01-xx).
    2. Automatic Domain Classifier (FinTech, E-Commerce, SaaS/CRM, Healthcare, Logistics, DevOps, General Enterprise).
    3. Design System Token Provider (workspaces/{project_id}/docs/DESIGN.md) preventing AI-slop.
    4. Two-way Host <-> Iframe Bridge (window.__AISDO_BRIDGE__) for live state simulation & visual click-to-inspect feedback.
    5. Standalone Zero-Build Web Application Generator (Clean HTML5 + Tailwind CSS v3 CDN + Vanilla Reactive JS).
    6. Full Modern Framework Scaffold Generator (Complete Vite + React 18 + TypeScript + Tailwind project in workspace/frontend).
    7. Pure Separation of Concerns: Application Under Test is 100% clean; BDD validation & Refinement reside in external inspector.
    """

    def __init__(self, workspaces_dir: str = "workspaces"):
        self.workspaces_dir = workspaces_dir

    def get_prototype_dir(self, project_id: str) -> str:
        proto_dir = os.path.join(self.workspaces_dir, project_id, "docs", "prototype")
        os.makedirs(proto_dir, exist_ok=True)
        return proto_dir

    def get_prototype_file_path(self, project_id: str) -> str:
        return os.path.join(self.get_prototype_dir(project_id), "index.html")

    def get_frontend_project_dir(self, project_id: str) -> str:
        fe_dir = os.path.join(self.workspaces_dir, project_id, "frontend")
        os.makedirs(fe_dir, exist_ok=True)
        return fe_dir

    # =========================================================================
    # 1. DESIGN.MD DESIGN SYSTEM SPECIFICATION (OPEN-DESIGN PATTERN)
    # =========================================================================

    def get_or_create_design_system(
        self,
        project_id: str,
        project_name: str,
        project_idea: str,
        domain: str
    ) -> Dict[str, Any]:
        """Loads or auto-generates brand design tokens in workspaces/{project_id}/docs/DESIGN.md."""
        docs_dir = os.path.join(self.workspaces_dir, project_id, "docs")
        os.makedirs(docs_dir, exist_ok=True)
        design_path = os.path.join(docs_dir, "DESIGN.md")

        domain_defaults = {
            "ecommerce": {
                "brand_theme": "Modern Premium Retail (TopZone / Apple-inspired)",
                "primary": "#2563eb",
                "surface_dark": "#070b14",
                "card_bg": "#0f172a",
                "accent": "#f59e0b",
                "font_family": "'Plus Jakarta Sans', sans-serif",
                "border_radius": "1rem",
                "anti_slop_guidelines": "Realistic SKU codes, VND currency prices, variant chips (Color/RAM/ROM), branch stock badges."
            },
            "banking_fintech": {
                "brand_theme": "High-Trust Financial Gateway (Institutional Precision)",
                "primary": "#0284c7",
                "surface_dark": "#050811",
                "card_bg": "#0e1526",
                "accent": "#10b981",
                "font_family": "'Inter', monospace, sans-serif",
                "border_radius": "0.75rem",
                "anti_slop_guidelines": "Tabular monospace currency, latency SLA < 200ms, HMAC hash verification, dual-entry approval."
            },
            "healthcare": {
                "brand_theme": "Clinical Medical Care (Empathetic & Highly Accessible)",
                "primary": "#0d9488",
                "surface_dark": "#041416",
                "card_bg": "#0b262a",
                "accent": "#0284c7",
                "font_family": "'Plus Jakarta Sans', sans-serif",
                "border_radius": "1rem",
                "anti_slop_guidelines": "Patient ID, triage status, doctor specialty badges, prescription digital signatures."
            },
            "logistics": {
                "brand_theme": "Fleet & Supply Chain Fleet Operations",
                "primary": "#d97706",
                "surface_dark": "#0a0a0c",
                "card_bg": "#18181b",
                "accent": "#3b82f6",
                "font_family": "'Plus Jakarta Sans', sans-serif",
                "border_radius": "0.75rem",
                "anti_slop_guidelines": "Waybill tracking, route coordinates, payload metric tons, on-time SLA."
            },
            "saas_crm": {
                "brand_theme": "Enterprise Sales Pipeline & CRM Hub",
                "primary": "#6366f1",
                "surface_dark": "#08071a",
                "card_bg": "#12102e",
                "accent": "#10b981",
                "font_family": "'Plus Jakarta Sans', sans-serif",
                "border_radius": "0.875rem",
                "anti_slop_guidelines": "Deal stage pipeline, lead source attribution, win-rate metrics, customer avatars."
            },
            "devops_tools": {
                "brand_theme": "Cloud Infrastructure & Engineering Workspace",
                "primary": "#3b82f6",
                "surface_dark": "#070b14",
                "card_bg": "#0f172a",
                "accent": "#8b5cf6",
                "font_family": "'JetBrains Mono', 'Plus Jakarta Sans', monospace",
                "border_radius": "0.75rem",
                "anti_slop_guidelines": "Pipeline health, AST syntax nodes, git sha-commit badges, circuit breaker state."
            }
        }
        tokens = domain_defaults.get(domain, {
            "brand_theme": "Enterprise Management Platform",
            "primary": "#2563eb",
            "surface_dark": "#070b14",
            "card_bg": "#0f172a",
            "accent": "#f59e0b",
            "font_family": "'Plus Jakarta Sans', sans-serif",
            "border_radius": "1rem",
            "anti_slop_guidelines": "Semantic data fields, responsive layout, clear status badges, audit logs."
        })

        if not os.path.exists(design_path):
            content = f"""# Design System Specification — {project_name}

> Auto-generated by AISDO Open-Design Architecture for Domain: **{domain}**
> Adheres to anti-AI-slop design system tokens and visual ergonomics.

## 1. Brand Tokens & Color Palette
- **Brand Theme**: {tokens['brand_theme']}
- **Primary Accent**: `{tokens['primary']}`
- **Surface Dark**: `{tokens['surface_dark']}`
- **Card Background**: `{tokens['card_bg']}`
- **Text Primary**: `#f8fafc` (Slate 50)
- **Text Secondary**: `#94a3b8` (Slate 400)
- **Border Default**: `#1e293b` (Slate 800)
- **Accent Indicator**: `{tokens['accent']}`

## 2. Typography & Spatial Density
- **Font Family**: `{tokens['font_family']}`
- **Header Weights**: `700 (Bold)` / `800 (ExtraBold)`
- **Body Weight**: `400 (Regular)` / `500 (Medium)`
- **Border Radius**: `{tokens['border_radius']}`

## 3. Anti-AI-Slop Directives
1. **Domain Fidelity**: {tokens['anti_slop_guidelines']}
2. **Explicit Interaction Feedback**: Every clickable element must have hover, active, and focus states.
3. **Four Semantic View States**: Must maintain explicit markup for `state-loading`, `state-empty`, `state-error`, and `state-success`.
4. **Invariant Protection**: Direct CRUD actions must visually reflect business invariants and failure states.
"""
            try:
                with open(design_path, "w", encoding="utf-8") as f:
                    f.write(content)
            except Exception as e:
                logger.warning(f"Could not write DESIGN.md: {e}")

        return tokens

    # =========================================================================
    # 2. UNIVERSAL PRD EXTRACTION & DOMAIN CLASSIFIER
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
            "banking_fintech": ["ngân hàng", "banking", "bank", "tài chính", "fintech", "liên ngân hàng", "settlement", "gateway", "ví điện tử", "chuyển tiền", "tài khoản nguồn", "stk"],
            "healthcare": ["bệnh viện", "y tế", "khám bệnh", "bác sĩ", "bệnh nhân", "healthcare", "phòng khám", "toa thuốc", "clinic", "bệnh án", "viện phí"],
            "logistics": ["vận tải", "kho vận", "logistics", "vận chuyển", "kho bãi", "giao hàng", "chuyến xe", "fleet", "warehouse", "vận đơn"],
            "saas_crm": ["khách hàng", "crm", "lead", "cơ hội", "sales", "doanh số", "deal", "pipeline", "chăm sóc khách"],
            "devops_tools": ["git", "pipeline", "ci/cd", "devops", "mã nguồn", "docker", "orchestrator", "automation", "kubernetes", "ast", "compiler"]
        }

        for domain, kw_list in keywords.items():
            for kw in kw_list:
                # 5 points if matched in Project Name or Idea
                if kw in name_idea:
                    scores[domain] += 5
                # 1 point if matched in PRD content
                if kw in content:
                    scores[domain] += 1

        top_domain = max(scores, key=scores.get)
        if scores[top_domain] >= 3:
            return top_domain
        return "general_enterprise"

    def extract_prd_structure(self, prd_content: str, project_name: str, project_idea: str) -> Dict[str, Any]:
        """Extracts User Stories, Domain Invariants, Screen Flows, Personas and Entities from PRD."""
        content = prd_content or ""
        domain = self.detect_domain(project_name, project_idea, content)

        # 1. Parse User Stories (US01, US02, ...)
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

        # Generic stories fallback if PRD has no US headings
        if not stories:
            stories = [
                {"id": "US01", "title": f"Tra cứu & Tổng quan {project_name}", "persona": "Người dùng", "intent": "Xem dashboard thống kê và chỉ số hoạt động", "benefit": "Nắm bắt bức tranh tổng thể tức thời", "criteria": ["AC-01.1: Tải dữ liệu dưới 1 giây", "AC-01.2: Hiển thị biểu đồ trực quan"]},
                {"id": "US02", "title": "Tìm kiếm & Lọc dữ liệu thông minh", "persona": "Chuyên viên nghiệp vụ", "intent": "Tìm kiếm nhanh không dấu và lọc đa chiều", "benefit": "Thu hẹp phạm vi tra cứu chính xác", "criteria": ["AC-02.1: Hỗ trợ tiếng Việt", "AC-02.2: Phản hồi tức thì"]},
                {"id": "US03", "title": "Khởi tạo & Cập nhật bản ghi nghiệp vụ", "persona": "Nhân viên vận hành", "intent": "Nhập form dữ liệu với kiểm tra hợp lệ", "benefit": "Đảm bảo dữ liệu chính xác và đầy đủ", "criteria": ["AC-03.1: Kiểm tra ràng buộc bắt buộc", "AC-03.2: Lưu vết thay đổi"]},
                {"id": "US04", "title": "Thực thi quy trình & Phê duyệt trạng thái", "persona": "Quản lý / Approver", "intent": "Kiểm tra và xác nhận chuyển bước quy trình", "benefit": "Đảm bảo tuân thủ tiêu chuẩn chất lượng", "criteria": ["AC-04.1: Xác thực thẩm quyền", "AC-04.2: Thông báo tự động"]}
            ]

        # 2. Parse Domain Invariants (INV-01, INV-02, ...)
        invariants = []
        inv_pattern = re.compile(
            r"\|\s*\*\*(INV-\d{2})\*\*\s*\|\s*\*\*([^\*]+)\*\*:?\s*([^\|]+)\|\s*([^\|]+)\|\s*([^\|]+)\|"
        )
        for m in inv_pattern.finditer(content):
            invariants.append({
                "id": m.group(1).strip(),
                "name": m.group(2).strip().rstrip(":"),
                "rule": m.group(3).strip(),
                "enforcement": m.group(4).strip(),
                "violation": m.group(5).strip()
            })

        if not invariants:
            simple_inv = re.findall(r"(INV-0\d+)[^\n]*?(?:[:\-]|\*\*)\s*([^\n\r]+)", content)
            for sid, srule in simple_inv:
                invariants.append({
                    "id": sid,
                    "name": "Bất biến nghiệp vụ cốt lõi",
                    "rule": srule.strip(),
                    "enforcement": "Schema & Business Logic Constraint",
                    "violation": "Từ chối transaction, báo lỗi vi phạm"
                })

        if not invariants:
            invariants = [
                {"id": "INV-01", "name": "Bảo Toàn Dữ Liệu Hợp Lệ", "rule": "Mọi trường dữ liệu số lượng/giá trị bắt buộc là số nguyên dương và không được để trống.", "enforcement": "Schema Validation & Type Check", "violation": "Từ chối ghi dữ liệu, trả về lỗi 422 Unprocessable Entity"},
                {"id": "INV-02", "name": "Định Danh Duy Nhất (Uniqueness)", "rule": "Mỗi thực thể nghiệp vụ bắt buộc có mã định danh duy nhất trong toàn hệ thống.", "enforcement": "UNIQUE Database Constraint", "violation": "Báo lỗi DuplicateKeyException, yêu cầu sinh mã mới"},
                {"id": "INV-03", "name": "Nhật Ký Kiểm Toán Bất Biến (Audit Trail)", "rule": "Mọi hành động thêm/sửa/xóa đều được ghi vết dạng Append-Only kèm thời gian thực.", "enforcement": "Immutable Event Stream", "violation": "Hủy giao dịch nếu không thể ghi nhật ký kiểm toán"}
            ]

        # 3. Parse Screens (SCR-01, SCR-02, ...)
        screens = []
        scr_pattern = re.compile(
            r"\|\s*\*\*(SCR-\d{2})\*\*\s*\|\s*\*\*([^\*]+)\*\*\s*(?:\(([^)]+)\))?\s*\|\s*([^\|]+)\|\s*([^\|]+)\|\s*([^\|]+)\|\s*([^\|]+)\|\s*([^\|]+)\|"
        )
        for m in scr_pattern.finditer(content):
            screens.append({
                "id": m.group(1).strip(),
                "name": m.group(2).strip(),
                "path": m.group(3).strip() if m.group(3) else "/",
                "purpose": m.group(4).strip(),
                "loading": m.group(5).strip(),
                "empty": m.group(6).strip(),
                "error": m.group(7).strip(),
                "success": m.group(8).strip()
            })

        if not screens:
            simple_scr = re.findall(r"(SCR-0\d+)[^\n]*?(?:[:\-]|\*\*)\s*([^\n\r]+)", content)
            for sid, sname in simple_scr:
                screens.append({
                    "id": sid,
                    "name": sname.strip(),
                    "path": f"/{sid.lower()}",
                    "purpose": f"Giao diện màn hình {sname.strip()}",
                    "loading": "Hiển thị khung xương (Skeleton loading shimmer)",
                    "empty": "Hiển thị thông báo không có dữ liệu",
                    "error": "Hiển thị banner cảnh báo lỗi và nút thử lại",
                    "success": "Hiển thị toàn bộ dữ liệu nghiệp vụ"
                })

        if not screens:
            screens = [
                {"id": "SCR-01", "name": "Tổng Quan & Chỉ Số", "path": "/", "purpose": "Bảng điều khiển trung tâm và tổng hợp chỉ số KPI", "loading": "Shimmer", "empty": "No data", "error": "Alert error", "success": "Loaded"},
                {"id": "SCR-02", "name": "Quản Trị Dữ Liệu", "path": "/data", "purpose": "Khám phá danh sách, tìm kiếm, lọc và phân trang", "loading": "Shimmer", "empty": "Empty table", "error": "Alert error", "success": "Data ready"},
                {"id": "SCR-03", "name": "Chi Tiết & Quy Trình", "path": "/details", "purpose": "Xem chi tiết đối tượng và thực thi chuyển bước nghiệp vụ", "loading": "Shimmer", "empty": "Not found", "error": "Alert error", "success": "Loaded"},
                {"id": "SCR-04", "name": "Giám Sát Bất Biến (Invariants)", "path": "/governance", "purpose": "Bảng kiểm soát thực thi luật nghiệp vụ và nhật ký kiểm toán", "loading": "Shimmer", "empty": "No logs", "error": "Alert error", "success": "Audit active"}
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
    # 3. UNIVERSAL DOMAIN MOCK GENERATOR
    # =========================================================================

    def _get_domain_mock_profile(self, domain: str, project_name: str) -> Dict[str, Any]:
        """Provides realistic entity schemas, mock records, and KPIs tailored to the domain."""
        if domain == "banking_fintech":
            return {
                "entity_name": "Giao Dịch Thanh Toán",
                "entity_label_plural": "Danh Sách Giao Dịch Liên Ngân Hàng",
                "kpis": [
                    {"label": "Tổng Hạn Mức Luân Chuyển", "value": "12.850.000.000 ₫", "sub": "+14.2% so với hôm qua", "color": "emerald", "icon": "fa-wallet"},
                    {"label": "Giao Dịch Thành Công", "value": "1.428 GD", "sub": "Tỷ lệ SLA đạt 99.98%", "color": "blue", "icon": "fa-circle-check"},
                    {"label": "Đang Xử Lý (In-Flight)", "value": "24 GD", "sub": "Độ trễ trung bình 180ms", "color": "amber", "icon": "fa-clock"},
                    {"label": "Cảnh Báo Gian Lận (OCC)", "value": "0 Sự cố", "sub": "100% tuân thủ INV-01", "color": "purple", "icon": "fa-shield-halved"}
                ],
                "columns": ["Mã Giao Dịch", "Tài Khoản Nguồn", "Người Thụ Hưởng", "Số Tiền (VNĐ)", "Thời Gian", "Trạng Thái"],
                "records": [
                    {"id": "TX-990182", "name": "0982391029 (Võ Hoàng Tú)", "party": "109829301 (Tuzy Tech Corp)", "val": 45000000, "status": "HOÀN TẤT", "time": "17:28:10", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "TX-990183", "name": "0384918274 (Nguyễn Văn An)", "party": "882910394 (Techcombank HN)", "val": 15200000, "status": "HOÀN TẤT", "time": "17:25:44", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "TX-990184", "name": "0912839485 (Lê Minh Khôi)", "party": "993819284 (Vietcombank SG)", "val": 89000000, "status": "CHỜ XỬ LÝ", "time": "17:21:02", "badge": "bg-amber-500/20 text-amber-400 border-amber-500/40"},
                    {"id": "TX-990185", "name": "0977283940 (Phạm Thị Mai)", "party": "118293847 (VPBank Cầu Giấy)", "val": 5000000, "status": "HOÀN TẤT", "time": "17:15:39", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"}
                ],
                "form_fields": [
                    {"name": "code", "label": "Mã Giao Dịch", "type": "text", "placeholder": "Tự động sinh (TX-...)"},
                    {"name": "party", "label": "Người Thụ Hưởng / Đơn Vị", "type": "text", "placeholder": "Ví dụ: 109829301 (Công ty A)"},
                    {"name": "val", "label": "Số Tiền Chuyển (VNĐ >= 10.000)", "type": "number", "placeholder": "Tối thiểu 10,000 ₫"},
                    {"name": "memo", "label": "Nội Dung Giao Dịch", "type": "text", "placeholder": "Ghi chú giao dịch..."}
                ]
            }
        elif domain == "ecommerce":
            return {
                "entity_name": "Sản Phẩm & Biến Thể",
                "entity_label_plural": "Danh Mục Sản Phẩm & Tồn Kho Chi Nhánh",
                "kpis": [
                    {"label": "Doanh Thu Trong Ngày", "value": "184.500.000 ₫", "sub": "+21.5% so với mục tiêu", "color": "emerald", "icon": "fa-chart-line"},
                    {"label": "Sản Phẩm Đang Bán", "value": "86 Mẫu máy", "sub": "Tất cả chi nhánh sẵn hàng", "color": "blue", "icon": "fa-boxes-stacked"},
                    {"label": "Đơn Đặt Chỗ (O2O)", "value": "34 Đơn", "sub": "Hạn giữ hàng trong 24h", "color": "amber", "icon": "fa-handshake"},
                    {"label": "Tuân Thủ Bất Biến (INV)", "value": "100%", "sub": "Giá niêm yết >= 10.000₫", "color": "purple", "icon": "fa-shield-halved"}
                ],
                "columns": ["Mã SKU", "Tên Sản Phẩm", "Dung Lượng / Màu", "Giá Bán (VNĐ)", "Tồn Kho", "Trạng Thái"],
                "records": [
                    {"id": "IP15PM-256-NAT", "name": "iPhone 15 Pro Max 256GB", "party": "Titan Tự Nhiên / 256GB", "val": 29490000, "status": "SẴN HÀNG", "time": "Kho Q.1: 18 | Cầu Giấy: 12", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "SS-S24U-512-GRY", "name": "Samsung Galaxy S24 Ultra", "party": "Xám Titan / 512GB", "val": 31990000, "status": "SẴN HÀNG", "time": "Kho Q.1: 8 | Cầu Giấy: 14", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "XM-14P-256-BLK", "name": "Xiaomi 14 Pro 5G", "party": "Đen Ceramic / 256GB", "val": 18990000, "status": "SẮP HẾT", "time": "Kho Q.1: 2 | Cầu Giấy: 1", "badge": "bg-amber-500/20 text-amber-400 border-amber-500/40"},
                    {"id": "IP13-128-BLU", "name": "iPhone 13 128GB Like New 99%", "party": "Xanh Blue / 128GB", "val": 11490000, "status": "SẴN HÀNG", "time": "Kho Q.1: 20 | Cầu Giấy: 15", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"}
                ],
                "form_fields": [
                    {"name": "code", "label": "Mã SKU", "type": "text", "placeholder": "Ví dụ: IP16-256-BLK"},
                    {"name": "party", "label": "Tên Sản Phẩm & Phân Loại", "type": "text", "placeholder": "Tên sản phẩm..."},
                    {"name": "val", "label": "Giá Niêm Yết (VNĐ >= 10.000)", "type": "number", "placeholder": "Giá tiền..."},
                    {"name": "memo", "label": "Chi Nhánh & Ghi Chú", "type": "text", "placeholder": "Số lượng nhập..."}
                ]
            }
        elif domain == "healthcare":
            return {
                "entity_name": "Hồ Sơ Bệnh Án & Lịch Khám",
                "entity_label_plural": "Danh Sách Bệnh Nhân & Ca Khám",
                "kpis": [
                    {"label": "Ca Khám Trong Ngày", "value": "142 Ca", "sub": "92 ca đã hoàn tất khám", "color": "blue", "icon": "fa-user-doctor"},
                    {"label": "Bệnh Nhân Đang Chờ", "value": "18 Người", "sub": "Thời gian chờ TB: 12 phút", "color": "amber", "icon": "fa-hospital-user"},
                    {"label": "Giường Bệnh Khả Dụng", "value": "45 / 120", "sub": "Khu điều trị nội trú", "color": "emerald", "icon": "fa-bed"},
                    {"label": "Toa Thuốc Điện Tử", "value": "100%", "sub": "Xác thực chữ ký số bác sĩ", "color": "purple", "icon": "fa-prescription-bottle-medical"}
                ],
                "columns": ["Mã Bệnh Án", "Họ Tên Bệnh Nhân", "Bác Sĩ Phụ Trách", "Chi Phí Khám (VNĐ)", "Thời Gian Hẹn", "Trạng Thái"],
                "records": [
                    {"id": "BA-88291", "name": "Trần Thị Ánh Tuyết (1988)", "party": "BS. Lê Hoàng Long (Khoa Tim Mạch)", "val": 350000, "status": "ĐÃ KHÁM", "time": "08:30 Sáng", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "BA-88292", "name": "Nguyễn Trọng Hùng (1975)", "party": "BS. Mai Thu Trang (Khoa Nội)", "val": 250000, "status": "ĐANG KHÁM", "time": "09:15 Sáng", "badge": "bg-blue-500/20 text-blue-400 border-blue-500/40"},
                    {"id": "BA-88293", "name": "Vũ Đình Toàn (1995)", "party": "BS. Nguyễn Văn Hậu (Khoa Ngoại)", "val": 600000, "status": "CHỜ KẾT QUẢ", "time": "10:00 Sáng", "badge": "bg-amber-500/20 text-amber-400 border-amber-500/40"}
                ],
                "form_fields": [
                    {"name": "code", "label": "Mã Bệnh Án", "type": "text", "placeholder": "BA-..."},
                    {"name": "party", "label": "Họ Tên Bệnh Nhân", "type": "text", "placeholder": "Họ và tên..."},
                    {"name": "val", "label": "Viện Phí Tạm Ứng (VNĐ)", "type": "number", "placeholder": "Chi phí..."},
                    {"name": "memo", "label": "Triệu Chứng & Chẩn Đoán", "type": "text", "placeholder": "Ghi chú bệnh trạng..."}
                ]
            }
        else:
            return {
                "entity_name": "Bản Ghi Dữ Liệu & Quy Trình",
                "entity_label_plural": f"Hệ Thống Quản Trị {project_name}",
                "kpis": [
                    {"label": "Tổng Bản Ghi Hoạt Động", "value": "3.520 Mục", "sub": "+8.4% tuần này", "color": "blue", "icon": "fa-database"},
                    {"label": "Tác Vụ Hoàn Tất", "value": "98.6%", "sub": "Đạt chỉ tiêu SLA", "color": "emerald", "icon": "fa-circle-check"},
                    {"label": "Đang Xử Lý", "value": "14 Hạng mục", "sub": "Theo luồng workflow", "color": "amber", "icon": "fa-arrows-spin"},
                    {"label": "Luật Bất Biến (INV)", "value": "Bảo Toàn", "sub": "Không có vi phạm ghi nhận", "color": "purple", "icon": "fa-shield-halved"}
                ],
                "columns": ["Mã Định Danh", "Tiêu Đề / Đối Tượng", "Người Phụ Trách", "Giá Trị Định Lượng", "Thời Gian", "Trạng Thái"],
                "records": [
                    {"id": "REC-1001", "name": "Bản ghi cấu hình hệ thống core", "party": "Admin Quản Trị", "val": 100000, "status": "HOÀN TẤT", "time": "Hôm nay", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "REC-1002", "name": "Quy trình xác thực dữ liệu đầu vào", "party": "Hệ thống tự động", "val": 250000, "status": "HOÀN TẤT", "time": "Hôm nay", "badge": "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"},
                    {"id": "REC-1003", "name": "Kiểm tra phiên bản OCC đồng thời", "party": "Chuyên viên phân tích", "val": 750000, "status": "CHỜ PHÊ DUYỆT", "time": "14:10", "badge": "bg-amber-500/20 text-amber-400 border-amber-500/40"}
                ],
                "form_fields": [
                    {"name": "code", "label": "Mã Bản Ghi", "type": "text", "placeholder": "REC-..."},
                    {"name": "party", "label": "Tiêu Đề / Người Phụ Trách", "type": "text", "placeholder": "Nhập tên..."},
                    {"name": "val", "label": "Chỉ Số Định Lượng (Số >= 10.000)", "type": "number", "placeholder": "Nhập số lượng/giá trị..."},
                    {"name": "memo", "label": "Ghi Chú Nghiệp Vụ", "type": "text", "placeholder": "Mô tả chi tiết..."}
                ]
            }

    # =========================================================================
    # 4. UNIVERSAL STANDALONE WEB APPLICATION GENERATOR (WITH HOST BRIDGE)
    # =========================================================================

    def _render_universal_prototype(self, project_id: str, spec: Dict[str, Any]) -> str:
        """Renders a clean, standalone, responsive modern web application for any domain."""
        p_name = html.escape(spec.get("project_name", project_id))
        p_idea = html.escape(spec.get("project_idea", "") or "Hệ thống quản lý nghiệp vụ trực quan.")
        domain = spec.get("domain", "general_enterprise")
        profile = self._get_domain_mock_profile(domain, p_name)
        tokens = spec.get("design_tokens", {}) or {}

        spec_json = json.dumps(spec, ensure_ascii=False)
        profile_json = json.dumps(profile, ensure_ascii=False)

        # Domain title badges
        domain_labels = {
            "banking_fintech": "FinTech & Banking Gateway",
            "ecommerce": "E-Commerce & Retail Storefront",
            "healthcare": "Healthcare & Medical ERP",
            "logistics": "Logistics & Supply Chain Hub",
            "saas_crm": "Enterprise SaaS & CRM",
            "devops_tools": "DevOps & Engineering Cloud",
            "general_enterprise": "Enterprise Management System"
        }
        domain_badge = domain_labels.get(domain, "Enterprise Platform")

        return f"""<!DOCTYPE html>
<html lang="vi" class="h-full bg-slate-950 text-slate-100">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{p_name} — Standalone Web Application (Interactive Prototype)</title>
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
        .nav-link.active {{ background: #2563eb; color: #ffffff; font-weight: 600; }}
        .state-loading, .state-empty, .state-error, .state-success {{ transition: all 0.2s ease-in-out; }}
        /* AISDO Visual Inspect Mode (Inspired by open-design) */
        .aisdo-inspect-hover {{
            outline: 2px dashed #3b82f6 !important;
            outline-offset: 2px !important;
            cursor: crosshair !important;
            background-color: rgba(59, 130, 246, 0.08) !important;
        }}
    </style>
</head>
<body class="min-h-full flex flex-col bg-[#070b14] text-slate-100 antialiased selection:bg-blue-600 selection:text-white">

    <!-- PRD SPEC DATA EMBEDDED FOR ISOLATED INSPECTION -->
    <script id="spec-data" type="application/json">
{spec_json}
    </script>
    <script id="profile-data" type="application/json">
{profile_json}
    </script>

    <!-- CLEAN APPLICATION HEADER -->
    <header class="sticky top-0 z-40 border-b border-slate-800/80 bg-slate-900/90 backdrop-blur-md px-4 lg:px-8 py-3 flex items-center justify-between gap-4">
        <!-- Brand & App Identity -->
        <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center text-white font-bold text-lg shadow-lg shadow-blue-500/20">
                <i class="fa-solid fa-cube"></i>
            </div>
            <div>
                <div class="flex items-center gap-2">
                    <span class="font-bold text-white text-base tracking-tight">{p_name}</span>
                    <span class="px-2.5 py-0.5 text-[10px] font-semibold uppercase rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/30">{domain_badge}</span>
                </div>
                <div class="text-xs text-slate-400 truncate max-w-sm lg:max-w-md">{p_idea}</div>
            </div>
        </div>

        <!-- DYNAMIC SCREEN NAVIGATOR -->
        <nav id="dynamicNav" class="hidden md:flex items-center bg-slate-950 p-1 rounded-xl border border-slate-800">
            <!-- Injected dynamically by JS -->
        </nav>

        <!-- SEARCH & ACTIONS -->
        <div class="flex items-center gap-2.5">
            <div class="relative hidden sm:block">
                <i class="fa-solid fa-magnifying-glass absolute left-3 top-2.5 text-slate-500 text-xs"></i>
                <input id="searchInput" type="text" onkeyup="handleSearch(this.value)" placeholder="Tìm kiếm nhanh..." class="bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-blue-500 transition w-44 lg:w-60">
            </div>
            <button onclick="openCreateModal()" class="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white flex items-center gap-1.5 shadow-md shadow-blue-600/20 transition">
                <i class="fa-solid fa-plus text-xs"></i> <span class="hidden sm:inline">Thêm Mới</span>
            </button>
        </div>
    </header>

    <!-- MAIN APPLICATION CONTAINER -->
    <main class="flex-1 max-w-7xl w-full mx-auto p-4 lg:p-8 space-y-6">

        <!-- 4-STATE SIMULATION HOOKS -->
        <div id="loadingShimmer" class="state-loading hidden p-6 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse space-y-4">
            <div class="h-6 bg-slate-800 rounded w-1/4"></div>
            <div class="grid grid-cols-4 gap-4">
                <div class="h-24 bg-slate-800/60 rounded-xl"></div>
                <div class="h-24 bg-slate-800/60 rounded-xl"></div>
                <div class="h-24 bg-slate-800/60 rounded-xl"></div>
                <div class="h-24 bg-slate-800/60 rounded-xl"></div>
            </div>
            <div class="h-48 bg-slate-800/40 rounded-xl"></div>
        </div>

        <div id="emptyView" class="state-empty hidden p-12 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800">
            <div class="w-16 h-16 mx-auto mb-4 rounded-2xl bg-slate-800/50 flex items-center justify-center text-slate-500 text-2xl">
                <i class="fa-solid fa-folder-open"></i>
            </div>
            <h3 class="text-base font-bold text-slate-200">Không tìm thấy bản ghi nào</h3>
            <p class="text-xs text-slate-400 mt-1 max-w-md mx-auto">Chưa có dữ liệu phù hợp với điều kiện tìm kiếm hoặc danh mục trống. Hãy thêm bản ghi mới để bắt đầu.</p>
            <button onclick="openCreateModal()" class="mt-4 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-medium transition">Thêm Mới Ngay</button>
        </div>

        <div id="errorView" class="state-error hidden p-6 rounded-2xl bg-red-950/20 border border-red-800/50 flex items-start gap-4">
            <div class="w-10 h-10 rounded-xl bg-red-900/40 text-red-400 flex items-center justify-center text-lg shrink-0">
                <i class="fa-solid fa-triangle-exclamation"></i>
            </div>
            <div class="flex-1">
                <h4 class="text-sm font-bold text-red-300">Cảnh Báo Gián Đoạn Kết Nối Nghiệp Vụ</h4>
                <p class="text-xs text-red-400/80 mt-1">Hệ thống đang chạy chế độ dự phòng độc lập. Vui lòng thử lại hoặc tải lại trang.</p>
                <button onclick="refreshData()" class="mt-3 px-3 py-1 bg-red-800/40 hover:bg-red-800/60 border border-red-700/60 text-red-200 rounded text-xs transition">Tải Lại Màn Hình</button>
            </div>
        </div>

        <!-- SUCCESS VIEW CONTAINER (ACTIVE SCREEN CONTENT) -->
        <div id="successView" class="state-success space-y-6">

            <!-- SECTION 1: EXECUTIVE KPI OVERVIEW -->
            <section id="kpiContainer" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <!-- Dynamically populated by JS -->
            </section>

            <!-- SECTION 2: DATA TABLE / MAIN WORKSPACE -->
            <section class="bg-slate-900/70 border border-slate-800/90 rounded-2xl overflow-hidden shadow-xl backdrop-blur-sm">
                <!-- Table Header & Controls -->
                <div class="p-4 lg:p-5 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-3">
                    <div>
                        <h2 id="tableTitle" class="text-base font-bold text-white tracking-tight">{profile["entity_label_plural"]}</h2>
                        <p class="text-xs text-slate-400 mt-0.5">Dữ liệu được cập nhật tự động và kiểm soát bởi các luật bất biến hệ thống.</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <select id="statusFilter" onchange="applyFilters()" class="bg-slate-950 border border-slate-800 text-slate-300 text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-blue-500">
                            <option value="ALL">Tất cả trạng thái</option>
                            <option value="HOÀN TẤT">Hoàn Tất</option>
                            <option value="SẴN HÀNG">Sẵn Hàng</option>
                            <option value="CHỜ XỬ LÝ">Đang Chờ</option>
                        </select>
                        <button onclick="refreshData()" class="p-1.5 px-2.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-xs transition" title="Làm mới dữ liệu">
                            <i class="fa-solid fa-arrows-rotate"></i>
                        </button>
                    </div>
                </div>

                <!-- Table Content -->
                <div class="overflow-x-auto">
                    <table class="w-full text-left border-collapse text-xs">
                        <thead>
                            <tr id="tableHeadRow" class="bg-slate-950/70 text-slate-400 border-b border-slate-800/80 font-semibold uppercase tracking-wider text-[11px]">
                                <!-- Columns dynamically injected -->
                            </tr>
                        </thead>
                        <tbody id="tableBody" class="divide-y divide-slate-800/50">
                            <!-- Rows dynamically injected -->
                        </tbody>
                    </table>
                </div>

                <!-- Table Footer -->
                <div class="p-3.5 px-5 bg-slate-950/40 border-t border-slate-800/80 flex items-center justify-between text-xs text-slate-400">
                    <div>Hiển thị <span id="recordCount" class="font-bold text-slate-200">0</span> bản ghi thực tế</div>
                    <div class="flex items-center gap-1">
                        <button class="px-2.5 py-1 rounded bg-slate-800/60 hover:bg-slate-800 text-slate-300 transition">Trước</button>
                        <button class="px-2.5 py-1 rounded bg-blue-600 text-white font-bold">1</button>
                        <button class="px-2.5 py-1 rounded bg-slate-800/60 hover:bg-slate-800 text-slate-300 transition">Sau</button>
                    </div>
                </div>
            </section>

            <!-- SECTION 3: INVARIANTS & GOVERNANCE MONITOR -->
            <section class="bg-slate-900/50 border border-slate-800/80 rounded-2xl p-5 space-y-4">
                <div class="flex items-center justify-between">
                    <div class="flex items-center gap-2.5">
                        <div class="w-7 h-7 rounded-lg bg-purple-500/10 text-purple-400 flex items-center justify-center text-sm border border-purple-500/20">
                            <i class="fa-solid fa-scale-balanced"></i>
                        </div>
                        <div>
                            <h3 class="text-sm font-bold text-white">Giám Sát Ràng Buộc Bất Biến Nghiệp Vụ (Invariants Monitor)</h3>
                            <p class="text-[11px] text-slate-400">Các quy tắc được định nghĩa trong PRD và cưỡng chế kiểm tra trước mọi thao tác ghi.</p>
                        </div>
                    </div>
                    <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center gap-1">
                        <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span> INV Enforcement Active
                    </span>
                </div>

                <div id="invariantsList" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                    <!-- Invariants cards injected dynamically -->
                </div>
            </section>
        </div>
    </main>

    <!-- CREATE RECORD MODAL -->
    <div id="createModal" class="hidden fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                    <i class="fa-solid fa-plus-circle text-blue-500"></i> Thêm Bản Ghi Mới ({profile["entity_name"]})
                </h3>
                <button onclick="closeCreateModal()" class="text-slate-400 hover:text-white transition"><i class="fa-solid fa-xmark"></i></button>
            </div>

            <form id="createForm" onsubmit="handleCreateRecord(event)" class="space-y-3.5 text-xs">
                <div id="formFieldsContainer" class="space-y-3">
                    <!-- Dynamic form inputs -->
                </div>

                <div class="p-3 rounded-xl bg-purple-950/20 border border-purple-800/40 text-[11px] text-purple-300 flex items-start gap-2">
                    <i class="fa-solid fa-shield-halved text-purple-400 mt-0.5"></i>
                    <span><b>Kiểm tra INV-01:</b> Giá trị nhập liệu bắt buộc là số nguyên dương lớn hơn hoặc bằng 10.000 (val >= 10000). Hệ thống sẽ tự động từ chối nếu không hợp lệ.</span>
                </div>

                <div class="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
                    <button type="button" onclick="closeCreateModal()" class="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 font-medium transition">Hủy</button>
                    <button type="submit" class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-semibold shadow-md shadow-blue-600/30 transition">Lưu & Thực Thi</button>
                </div>
            </form>
        </div>
    </div>

    <!-- TOAST NOTIFICATION -->
    <div id="toast" class="hidden fixed bottom-6 right-6 z-50 bg-slate-900 border border-slate-700 text-white px-4 py-3 rounded-xl shadow-2xl flex items-center gap-3 transition">
        <div id="toastIcon" class="text-emerald-400 text-base"><i class="fa-solid fa-circle-check"></i></div>
        <div id="toastMsg" class="text-xs font-medium">Thao tác thành công.</div>
    </div>

    <!-- CLIENT RUNTIME LOGIC & TWO-WAY HOST BRIDGE -->
    <script>
        const spec = JSON.parse(document.getElementById('spec-data').textContent);
        const profile = JSON.parse(document.getElementById('profile-data').textContent);

        let records = [...profile.records];
        let currentScreen = spec.screens && spec.screens.length > 0 ? spec.screens[0].id : 'SCR-01';

        function formatCurrency(val) {{
            if (typeof val !== 'number') return val;
            return new Intl.NumberFormat('vi-VN', {{ style: 'currency', currency: 'VND' }}).format(val);
        }}

        // Render Top Navigation dynamically from screens
        function renderNav() {{
            const nav = document.getElementById('dynamicNav');
            if (!nav || !spec.screens) return;

            nav.innerHTML = spec.screens.map((sc, i) => `
                <button onclick="switchScreen('${{sc.id}}')" id="btn-scr-${{sc.id}}" class="nav-link px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap ${{i === 0 ? 'active' : ''}}">
                    ${{sc.name}}
                </button>
            `).join('');
        }}

        function switchScreen(screenId) {{
            currentScreen = screenId;
            document.querySelectorAll('.nav-link').forEach(btn => btn.classList.remove('active'));
            const activeBtn = document.getElementById('btn-scr-' + screenId);
            if (activeBtn) activeBtn.classList.add('active');

            const sc = spec.screens.find(s => s.id === screenId);
            if (sc) {{
                document.getElementById('tableTitle').innerText = sc.name + ' — ' + (sc.purpose || profile.entity_label_plural);
                showToast("Đang hiển thị màn hình: " + sc.name);
            }}
        }}

        // Render KPI Cards
        function renderKpis() {{
            const container = document.getElementById('kpiContainer');
            if (!container || !profile.kpis) return;

            container.innerHTML = profile.kpis.map(k => `
                <div class="p-4 rounded-2xl bg-slate-900/70 border border-slate-800/80 shadow-md">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-semibold text-slate-400">${{k.label}}</span>
                        <div class="w-7 h-7 rounded-lg bg-${{k.color}}-500/10 text-${{k.color}}-400 flex items-center justify-center text-xs">
                            <i class="fa-solid ${{k.icon}}"></i>
                        </div>
                    </div>
                    <div class="text-xl font-extrabold text-white tracking-tight">${{k.value}}</div>
                    <div class="text-[11px] text-${{k.color}}-400/90 mt-1">${{k.sub}}</div>
                </div>
            `).join('');
        }}

        // Render Data Table
        function renderTable(data = records) {{
            const thead = document.getElementById('tableHeadRow');
            const tbody = document.getElementById('tableBody');
            document.getElementById('recordCount').innerText = data.length;

            if (thead && profile.columns) {{
                thead.innerHTML = profile.columns.map(c => `<th class="py-3 px-4">${{c}}</th>`).join('') + '<th class="py-3 px-4 text-right">Thao Tác</th>';
            }}

            if (!tbody) return;

            if (data.length === 0) {{
                tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-500">Không có bản ghi nào phù hợp.</td></tr>`;
                return;
            }}

            tbody.innerHTML = data.map(r => `
                <tr class="hover:bg-slate-800/30 transition">
                    <td class="py-3 px-4 font-mono font-bold text-blue-400">${{r.id}}</td>
                    <td class="py-3 px-4 font-semibold text-slate-100">${{r.name}}</td>
                    <td class="py-3 px-4 text-slate-300">${{r.party}}</td>
                    <td class="py-3 px-4 font-mono text-emerald-400 font-bold">${{typeof r.val === 'number' ? formatCurrency(r.val) : r.val}}</td>
                    <td class="py-3 px-4 text-slate-400">${{r.time}}</td>
                    <td class="py-3 px-4">
                        <span class="px-2 py-0.5 rounded-full text-[10px] font-bold border ${{r.badge}}">${{r.status}}</span>
                    </td>
                    <td class="py-3 px-4 text-right">
                        <button onclick="editRecord('${{r.id}}')" class="px-2.5 py-1 bg-slate-800 hover:bg-blue-600 text-slate-300 hover:text-white rounded text-[11px] transition">
                            <i class="fa-solid fa-pen-to-square"></i> Sửa
                        </button>
                    </td>
                </tr>
            `).join('');
        }}

        // Render Invariants Cards
        function renderInvariants() {{
            const list = document.getElementById('invariantsList');
            if (!list || !spec.invariants) return;

            list.innerHTML = spec.invariants.map(inv => `
                <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/90 flex flex-col justify-between">
                    <div>
                        <div class="flex items-center justify-between mb-1">
                            <span class="font-mono font-bold text-xs text-purple-400">${{inv.id}}</span>
                            <span class="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">${{inv.name || 'Luật Bất Biến'}}</span>
                        </div>
                        <p class="text-xs text-slate-200 leading-relaxed mb-2">${{inv.rule}}</p>
                    </div>
                    <div class="pt-2 border-t border-slate-800/60 text-[10px] text-amber-300/90 bg-amber-950/20 px-2 py-1 rounded">
                        <b>Cơ chế cưỡng chế:</b> ${{inv.enforcement || 'Database Schema Check'}}
                    </div>
                </div>
            `).join('');
        }}

        // Dynamic Form Fields for Create Modal
        function renderFormFields() {{
            const container = document.getElementById('formFieldsContainer');
            if (!container || !profile.form_fields) return;

            container.innerHTML = profile.form_fields.map(f => `
                <div>
                    <label class="block text-slate-300 font-medium mb-1">${{f.label}}</label>
                    <input id="field_${{f.name}}" type="${{f.type}}" placeholder="${{f.placeholder}}" required class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-blue-500 transition">
                </div>
            `).join('');
        }}

        // Handle Add Record with Invariant Check
        function handleCreateRecord(e) {{
            e.preventDefault();
            const valInput = document.getElementById('field_val');
            const val = parseInt(valInput.value.replace(/[^0-9]/g, ''), 10);

            // INV-01 Enforcement: Value must be >= 10,000
            if (isNaN(val) || val < 10000) {{
                alert("❌ VI PHẠM LUẬT BẤT BIẾN INV-01:\nGiá trị nhập liệu bắt buộc là số nguyên dương lớn hơn hoặc bằng 10.000 VNĐ. Thao tác bị từ chối!");
                return;
            }}

            const codeInput = document.getElementById('field_code');
            const partyInput = document.getElementById('field_party');
            const memoInput = document.getElementById('field_memo');

            const newRec = {{
                id: codeInput.value || ('REC-' + Math.floor(1000 + Math.random() * 9000)),
                name: partyInput.value || 'Bản ghi mới',
                party: memoInput ? memoInput.value : 'Vận hành trực tuyến',
                val: val,
                status: 'HOÀN TẤT',
                time: new Date().toTimeString().split(' ')[0],
                badge: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40'
            }};

            records.unshift(newRec);
            renderTable();
            closeCreateModal();
            showToast("Đã lưu bản ghi " + newRec.id + " thành công!");
        }}

        // Handle Edit Record with Invariant Check
        function editRecord(id) {{
            const rec = records.find(r => r.id === id);
            if (!rec) return;

            const input = prompt("[INV-01 Validation] Nhập giá trị mới cho " + rec.id + " (hiện tại: " + rec.val + "):", rec.val);
            if (input === null) return;

            const newVal = parseInt(input.replace(/[^0-9]/g, ''), 10);
            if (isNaN(newVal) || newVal < 10000) {{
                alert("❌ VI PHẠM LUẬT BẤT BIẾN INV-01:\nGiá trị cập nhật bắt buộc >= 10.000 VNĐ. Thao tác bị từ chối!");
                return;
            }}

            rec.val = newVal;
            renderTable();
            showToast("Đã cập nhật giá trị mới cho " + rec.id);
        }}

        // Unaccent Search
        function handleSearch(q) {{
            if (!q) {{
                renderTable(records);
                return;
            }}
            const cleanQ = q.toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").trim();
            const filtered = records.filter(r => {{
                const target = (r.id + ' ' + r.name + ' ' + r.party).toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "");
                return target.includes(cleanQ);
            }});
            renderTable(filtered);
        }}

        function applyFilters() {{
            const st = document.getElementById('statusFilter').value;
            if (st === 'ALL') {{
                renderTable(records);
            }} else {{
                renderTable(records.filter(r => r.status.includes(st)));
            }}
        }}

        function refreshData() {{
            showToast("Đã đồng bộ dữ liệu mới nhất.");
            renderTable();
        }}

        // Modal Controls
        function openCreateModal() {{
            document.getElementById('createModal').classList.remove('hidden');
        }}

        function closeCreateModal() {{
            document.getElementById('createModal').classList.add('hidden');
        }}

        function showToast(msg) {{
            const t = document.getElementById('toast');
            document.getElementById('toastMsg').innerText = msg;
            t.classList.remove('hidden');
            setTimeout(() => t.classList.add('hidden'), 3000);
        }}

        // =========================================================================
        // TWO-WAY HOST BRIDGE (OPEN-DESIGN ARCHITECTURE PATTERN)
        // =========================================================================
        window.__AISDO_BRIDGE__ = {{
            inspectMode: false,
            init() {{
                window.addEventListener('message', (event) => {{
                    const data = event.data;
                    if (!data || typeof data !== 'object') return;
                    if (data.type === 'AISDO_SET_STATE') {{
                        const st = data.state;
                        document.querySelectorAll('.state-loading').forEach(el => el.classList.toggle('hidden', st !== 'loading'));
                        document.querySelectorAll('.state-empty').forEach(el => el.classList.toggle('hidden', st !== 'empty'));
                        document.querySelectorAll('.state-error').forEach(el => el.classList.toggle('hidden', st !== 'error'));
                        document.querySelectorAll('.state-success').forEach(el => el.classList.toggle('hidden', st !== 'success'));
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

        // Initialize App
        renderNav();
        renderKpis();
        renderTable();
        renderInvariants();
        renderFormFields();
    </script>
</body>
</html>"""

    # =========================================================================
    # 5. FULL REACT PROJECT SCAFFOLDER (VITE + REACT 18 + TAILWIND)
    # =========================================================================

    def scaffold_react_project(self, project: Dict[str, Any]) -> Dict[str, Any]:
        """Scaffolds a complete standalone Vite + React 18 + Tailwind project in workspaces/{project_id}/frontend/."""
        project_id = project["id"]
        project_name = project.get("name", project_id)
        project_idea = project.get("idea", "")
        stages = project.get("stages", {})
        prd_content = stages.get("2", {}).get("content", "") or stages.get("02", {}).get("content", "")

        spec = self.extract_prd_structure(prd_content, project_name, project_idea)
        domain = spec.get("domain", "general_enterprise")
        profile = self._get_domain_mock_profile(domain, project_name)
        tokens = self.get_or_create_design_system(project_id, project_name, project_idea, domain)

        fe_dir = self.get_frontend_project_dir(project_id)
        src_dir = os.path.join(fe_dir, "src")
        comp_dir = os.path.join(src_dir, "components")
        types_dir = os.path.join(src_dir, "types")
        mock_dir = os.path.join(src_dir, "mock")
        os.makedirs(comp_dir, exist_ok=True)
        os.makedirs(types_dir, exist_ok=True)
        os.makedirs(mock_dir, exist_ok=True)

        # 1. package.json
        pkg_json = {
            "name": f"frontend-{project_id.replace('_', '-')}",
            "private": True,
            "version": "1.0.0",
            "type": "module",
            "scripts": {
                "dev": "vite",
                "build": "tsc && vite build",
                "preview": "vite preview"
            },
            "dependencies": {
                "react": "^18.3.1",
                "react-dom": "^18.3.1",
                "lucide-react": "^0.344.0"
            },
            "devDependencies": {
                "@types/react": "^18.3.1",
                "@types/react-dom": "^18.3.1",
                "@vitejs/plugin-react": "^4.2.1",
                "autoprefixer": "^10.4.18",
                "postcss": "^8.4.35",
                "tailwindcss": "^3.4.1",
                "typescript": "^5.2.2",
                "vite": "^5.1.4"
            }
        }
        with open(os.path.join(fe_dir, "package.json"), "w", encoding="utf-8") as f:
            json.dump(pkg_json, f, indent=2, ensure_ascii=False)

        # 2. vite.config.ts
        vite_config = """import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    open: true
  }
});
"""
        with open(os.path.join(fe_dir, "vite.config.ts"), "w", encoding="utf-8") as f:
            f.write(vite_config)

        # 3. tailwind.config.js & postcss.config.js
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
          primary: "__PRIMARY__",
          surface: "__SURFACE__",
          card: "__CARD__",
          accent: "__ACCENT__",
        }
      }
    },
  },
  plugins: [],
}
""".replace("__PRIMARY__", tokens.get('primary', '#2563eb')).replace("__SURFACE__", tokens.get('surface_dark', '#070b14')).replace("__CARD__", tokens.get('card_bg', '#0f172a')).replace("__ACCENT__", tokens.get('accent', '#f59e0b'))
        with open(os.path.join(fe_dir, "tailwind.config.js"), "w", encoding="utf-8") as f:
            f.write(tailwind_config)

        with open(os.path.join(fe_dir, "postcss.config.js"), "w", encoding="utf-8") as f:
            f.write("export default { plugins: { tailwindcss: {}, autoprefixer: {} } };\n")

        # 4. tsconfig.json
        tsconfig = {
            "compilerOptions": {
                "target": "ES2020",
                "useDefineForClassFields": True,
                "lib": ["ES2020", "DOM", "DOM.Iterable"],
                "module": "ESNext",
                "skipLibCheck": True,
                "moduleResolution": "bundler",
                "allowImportingTsExtensions": True,
                "resolveJsonModule": True,
                "isolatedModules": True,
                "noEmit": True,
                "jsx": "react-jsx",
                "strict": True,
                "noUnusedLocals": True,
                "noUnusedParameters": True,
                "noFallthroughCasesInSwitch": True
            },
            "include": ["src"]
        }
        with open(os.path.join(fe_dir, "tsconfig.json"), "w", encoding="utf-8") as f:
            json.dump(tsconfig, f, indent=2)

        # 5. index.html
        index_html = f"""<!DOCTYPE html>
<html lang="vi" class="h-full bg-slate-950 text-slate-100">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{html.escape(project_name)} — React Application</title>
  </head>
  <body class="h-full">
    <div id="root" class="h-full"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
"""
        with open(os.path.join(fe_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(index_html)

        # 6. src/types/index.ts
        types_ts = f"""export interface RecordItem {{
  id: string;
  name: string;
  party: string;
  val: number;
  status: string;
  time: string;
  badge: string;
}}

export interface InvariantRule {{
  id: string;
  name: string;
  rule: string;
  enforcement: string;
  violation: string;
}}

export interface ScreenSpec {{
  id: string;
  name: string;
  path: string;
  purpose: string;
}}
"""
        with open(os.path.join(types_dir, "index.ts"), "w", encoding="utf-8") as f:
            f.write(types_ts)

        # 7. src/mock/data.ts
        mock_data_ts = f"""import {{ RecordItem, InvariantRule, ScreenSpec }} from '../types';

export const INITIAL_RECORDS: RecordItem[] = {json.dumps(profile["records"], indent=2, ensure_ascii=False)};

export const INVARIANTS: InvariantRule[] = {json.dumps(spec["invariants"], indent=2, ensure_ascii=False)};

export const SCREENS: ScreenSpec[] = {json.dumps(spec["screens"], indent=2, ensure_ascii=False)};
"""
        with open(os.path.join(mock_dir, "data.ts"), "w", encoding="utf-8") as f:
            f.write(mock_data_ts)

        # 8. src/index.css
        with open(os.path.join(src_dir, "index.css"), "w", encoding="utf-8") as f:
            f.write("@tailwind base;\n@tailwind components;\n@tailwind utilities;\n")

        # 9. src/main.tsx
        main_tsx = """import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import './index.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
"""
        with open(os.path.join(src_dir, "main.tsx"), "w", encoding="utf-8") as f:
            f.write(main_tsx)

        # 10. src/App.tsx
        app_tsx = """import React, { useState } from 'react';
import { INITIAL_RECORDS, INVARIANTS, SCREENS } from './mock/data';
import { RecordItem } from './types';

export default function App() {
  const [records, setRecords] = useState<RecordItem[]>(INITIAL_RECORDS);
  const [activeScreen, setActiveScreen] = useState(SCREENS[0]?.id || 'SCR-01');
  const [search, setSearch] = useState('');

  const filteredRecords = records.filter(r => 
    (r.id + ' ' + r.name + ' ' + r.party).toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-800 bg-slate-900/90 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-600 flex items-center justify-center font-bold text-white shadow-lg">
            ⚡
          </div>
          <div>
            <h1 className="font-bold text-lg text-white">__PROJECT_NAME__</h1>
            <p className="text-xs text-slate-400">Standalone React 18 + Vite Application</p>
          </div>
        </div>

        {/* Screen Tabs */}
        <nav className="flex items-center bg-slate-950 p-1 rounded-xl border border-slate-800">
          {SCREENS.map(sc => (
            <button
              key={sc.id}
              onClick={() => setActiveScreen(sc.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${activeScreen === sc.id ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white'}`}
            >
              {sc.name}
            </button>
          ))}
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6">
        <div className="flex items-center justify-between">
          <input
            type="text"
            placeholder="Tìm kiếm nhanh..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="bg-slate-900 border border-slate-800 rounded-lg px-4 py-2 text-xs w-72 focus:outline-none focus:border-blue-500"
          />
          <div className="text-xs text-slate-400">
            Tổng cộng: <b className="text-white">{filteredRecords.length}</b> bản ghi
          </div>
        </div>

        {/* Data Table */}
        <div className="bg-slate-900/80 border border-slate-800 rounded-2xl overflow-hidden shadow-xl">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400 font-semibold border-b border-slate-800">
              <tr>
                <th className="py-3 px-4">Mã</th>
                <th className="py-3 px-4">Tên / Đối tượng</th>
                <th className="py-3 px-4">Mô tả / Ghi chú</th>
                <th className="py-3 px-4">Giá trị (VNĐ)</th>
                <th className="py-3 px-4">Trạng thái</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {filteredRecords.map(r => (
                <tr key={r.id} className="hover:bg-slate-800/40">
                  <td className="py-3 px-4 font-mono font-bold text-blue-400">{r.id}</td>
                  <td className="py-3 px-4 text-white font-medium">{r.name}</td>
                  <td className="py-3 px-4 text-slate-300">{r.party}</td>
                  <td className="py-3 px-4 text-emerald-400 font-mono font-bold">{r.val.toLocaleString('vi-VN')} ₫</td>
                  <td className="py-3 px-4">
                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold border ${r.badge}`}>
                      {r.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
""".replace("__PROJECT_NAME__", html.escape(project_name))

        with open(os.path.join(src_dir, "App.tsx"), "w", encoding="utf-8") as f:
            f.write(app_tsx)

        # 11. README.md
        readme = f"""# {project_name} — Frontend Application (React + Vite)

Dự án giao diện người dùng độc lập được sinh tự động bởi AISDO Enterprise Orchestrator (Stage 02 Discovery & PRD).

## Hướng Dẫn Cài Đặt & Chạy

1. Chuyển vào thư mục frontend:
```bash
cd workspaces/{project_id}/frontend
```

2. Cài đặt thư viện dependencies:
```bash
npm install
```

3. Khởi động máy chủ phát triển (Dev Server):
```bash
npm run dev
```

Ứng dụng sẽ tự động chạy tại `http://localhost:3000`.

## Đóng Gói (Build Production)
```bash
npm run build
```
"""
        with open(os.path.join(fe_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write(readme)

        logger.info(f"[UIPrototyper] Scaffolded complete React project in {fe_dir}")
        return {
            "status": "SUCCESS",
            "frontend_dir": fe_dir,
            "project_id": project_id,
            "domain": domain
        }

    # =========================================================================
    # 6. PUBLIC DISPATCHER & LIFECYCLE
    # =========================================================================

    async def generate_prototype(
        self,
        project: Dict[str, Any],
        custom_feedback: str = "",
        use_ai: bool = True
    ) -> str:
        """Generates the interactive prototype for the given project using Open-Design patterns."""
        project_id = project["id"]
        project_name = project.get("name", project_id)
        project_idea = project.get("idea", "")
        stages = project.get("stages", {})
        prd_content = stages.get("2", {}).get("content", "") or stages.get("02", {}).get("content", "") or stages.get(2, {}).get("content", "")

        spec = self.extract_prd_structure(prd_content, project_name, project_idea)
        domain = spec.get("domain", "general_enterprise")

        # Load or generate brand design tokens (DESIGN.md)
        design_tokens = self.get_or_create_design_system(project_id, project_name, project_idea, domain)
        spec["design_tokens"] = design_tokens

        # 1. Try AI-powered interactive generation first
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
            logger.info(f"[UIPrototyper] Used Universal Domain-Tailored Template with Host Bridge ({len(html_code)} bytes)")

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
        scr_txt = "\n".join([f"- {sc['id']}: {sc['name']} ({sc['path']})" for sc in spec["screens"][:6]])

        # Read active DESIGN.md if present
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

QUY CHUẨN THIẾT KẾ (DESIGN SYSTEM TOKENS - THEO OPEN-DESIGN):
{design_text or "Theme: Modern High-Density Web Application"}

DANH SÁCH USER STORIES (BƯỚC 02 PRD):
{stories_txt}

LUẬT BẤT BIẾN NGHIỆP VỤ (INVARIANTS):
{inv_txt}

DANH SÁCH MÀN HÌNH (SCREENS):
{scr_txt}

TRÍCH ĐOẠN ĐẶC TẢ PRD:
{prd_summary}

{f"GÓP Ý HIỆU CHỈNH TRỰC QUAN (VISUAL FEEDBACK TỪ INSPECTOR): {custom_feedback}" if custom_feedback else ""}

HÃY SINH TOÀN BỘ 1 FILE HTML DUY NHẤT (Single-file Zero-build HTML) DÙNG TAILWIND CSS CDN ĐỂ LÀM ỨNG DỤNG WEB ĐỘC LẬP (STANDALONE WEB APPLICATION):
1. PHẢN ÁNH CHÍNH XÁC VÀ ĐỘC LẬP THEO ĐÚNG DOMAIN CỦA DỰ ÁN NÀY (Không gán ghép sang cửa hàng điện thoại nếu dự án không phải là bán điện thoại):
   - Thiết kế giao diện chuyên nghiệp, đẳng cấp, bố cục chuẩn theo phong cách hiện đại (Clean Modern Dark/Light Palette).
   - Thanh điều hướng trên cùng (Navbar) phản ánh các màn hình trong PRD.
   - Bảng dữ liệu / Danh mục với tìm kiếm unaccent, bộ lọc trạng thái, form thêm mới có validate theo luật bất biến (Invariants).
   - Tuyệt đối KHÔNG nhúng các nhãn debug kỹ thuật AISDO vào giao diện web của sản phẩm.
2. CÁC CLASS MÔ PHỎNG TRẠNG THÁI & CẦU NỐI BRIDGE:
   - Bao gồm các khối có class state-loading, state-empty, state-error, state-success.
   - Hỗ trợ script bridge xử lý postMessage (AISDO_SET_STATE, AISDO_TOGGLE_INSPECT).
3. YÊU CẦU KỸ THUẬT:
   - Dùng Tailwind CSS v3: <script src="https://cdn.tailwindcss.com"></script>
   - Dùng FontAwesome 6: <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
   - Bắt đầu bằng <!DOCTYPE html> và kết thúc bằng </html>.
"""
        system_msg = (
            "Bạn là Chuyên gia Thiết kế UI/UX và Lead Frontend Architect của hệ thống AISDO Enterprise theo chuẩn Open-Design. "
            "Hãy sinh mã HTML Tailwind CSS độc lập, hoàn chỉnh 100%, sống động và tương tác mượt mà. "
            "Chỉ trả về mã HTML hợp lệ bắt đầu bằng <!DOCTYPE html>."
        )

        raw = await llm_client.chat_completion(
            messages=[
                {"role": "system", "content": system_msg},
                {"role": "user", "content": prompt}
            ],
            tier="reasoning",
            max_tokens=4000,
            timeout=50.0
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
