import os
import re
import html
import json
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("aisdo.prototyper")


class UIPrototyper:
    r"""Universal Domain-Agnostic UI Prototype Engine for AISDO Enterprise (Stage 02 Discovery & PRD).
    
    Fully conforms to PRD Section 2.3: Screen State Flow Specification:
    1. Multi-Screen Router: Renders dedicated views for every screen specified in the PRD (SCR-01 to SCR-06).
    2. 4-State Screen Simulation: Every individual screen has its own Loading (Skeleton Shimmer), Empty State,
       Error State (Banner/Alert with Retry), and Success State exactly as defined in PRD Section 2.3.
    3. High-Fidelity Domain Views:
       - SCR-01: Showcase Homepage (Hero banner, brand carousel, top sellers, flash sale).
       - SCR-02: Faceted Search & Catalog (Brand, RAM, ROM, Price filters, unaccent search).
       - SCR-03: Product Detail Page - PDP (Gallery, variant selectors updating price/stock, 8-module specs sheet).
       - SCR-04: O2O Lead Capture Modal (Vietnamese phone regex ^0(3|5|7|8|9)\d{8}$, honeypot, branch stock, TZ-XXXXXX code).
       - SCR-05: Comparison Matrix (2-3 phone specs head-to-head across 8 modules with difference highlighter).
       - SCR-06: Back-office Catalog Management (SKU datatable, INV-01 price validation >= 10.000 VNĐ, OCC HTTP 409 simulation, append-only audit trail).
    4. Two-Way Host Bridge (window.__AISDO_BRIDGE__) for live host-to-iframe state switching & click-to-inspect feedback.
    5. React Scaffold Generator (Vite + React 18 + Tailwind project in workspace/frontend).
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
    # 1. DESIGN SYSTEM SPECIFICATION (DESIGN.MD)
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
                if kw in name_idea:
                    scores[domain] += 5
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
            stories = [
                {"id": "US01", "title": f"Tra cứu & Tổng quan {project_name}", "persona": "Người dùng", "intent": "Xem dashboard thống kê và chỉ số hoạt động", "benefit": "Nắm bắt bức tranh tổng thể tức thời", "criteria": ["AC-01.1: Tải dữ liệu dưới 1 giây", "AC-01.2: Hiển thị biểu đồ trực quan"]},
                {"id": "US02", "title": "Tìm kiếm & Lọc dữ liệu thông minh", "persona": "Chuyên viên nghiệp vụ", "intent": "Tìm kiếm nhanh không dấu và lọc đa chiều", "benefit": "Thu hẹp phạm vi tra cứu chính xác", "criteria": ["AC-02.1: Hỗ trợ tiếng Việt", "AC-02.2: Phản hồi tức thì"]},
                {"id": "US03", "title": "Khởi tạo & Cập nhật bản ghi nghiệp vụ", "persona": "Nhân viên vận hành", "intent": "Nhập form dữ liệu với kiểm tra hợp lệ", "benefit": "Đảm bảo dữ liệu chính xác và đầy đủ", "criteria": ["AC-03.1: Kiểm tra ràng buộc bắt buộc", "AC-03.2: Lưu vết thay đổi"]},
                {"id": "US04", "title": "Thực thi quy trình & Phê duyệt trạng thái", "persona": "Quản lý / Approver", "intent": "Kiểm tra và xác nhận chuyển bước quy trình", "benefit": "Đảm bảo tuân thủ tiêu chuẩn chất lượng", "criteria": ["AC-04.1: Xác thực thẩm quyền", "AC-04.2: Thông báo tự động"]}
            ]

        # 2. Parse Domain Invariants (INV-01 to INV-xx)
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
            # Try bullet list format: - **INV-01**: Rule or - **INV-01** Name: Rule
            inv_bullet_pattern = re.compile(
                r"(?:^|\n)\s*-\s*\*\*(INV-\d{2})\*\*(?::|\s+([^\n:]+):?)\s*([^\n]+)"
            )
            for m in inv_bullet_pattern.finditer(content):
                inv_id = m.group(1).strip()
                name = m.group(2).strip() if m.group(2) else inv_id
                rule = m.group(3).strip()
                invariants.append({
                    "id": inv_id,
                    "name": name,
                    "rule": rule,
                    "enforcement": "System Constraint",
                    "violation": "Validation Error"
                })

        if not invariants:
            invariants = [
                {"id": "INV-01", "name": "Bảo Toàn Dữ Liệu Hợp Lệ", "rule": "Mọi trường dữ liệu số lượng/giá trị bắt buộc là số nguyên dương và không được để trống.", "enforcement": "Schema Validation & Type Check", "violation": "Từ chối ghi dữ liệu, trả về lỗi 422 Unprocessable Entity"},
                {"id": "INV-02", "name": "Định Danh Duy Nhất (Uniqueness)", "rule": "Mỗi thực thể nghiệp vụ bắt buộc có mã định danh duy nhất trong toàn hệ thống.", "enforcement": "UNIQUE Database Constraint", "violation": "Báo lỗi DuplicateKeyException, yêu cầu sinh mã mới"},
                {"id": "INV-03", "name": "Nhật Ký Kiểm Toán Bất Biến (Audit Trail)", "rule": "Mọi hành động thêm/sửa/xóa đều được ghi vết dạng Append-Only kèm thời gian thực.", "enforcement": "Immutable Event Stream", "violation": "Hủy giao dịch nếu không thể ghi nhật ký kiểm toán"}
            ]

        # 3. Parse Screens (SCR-01 to SCR-xx) with Section 2.3 Screen State Flows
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
            screens = [
                {"id": "SCR-01", "name": "Trang Chủ Showcase", "path": "/", "purpose": "Bảng điều khiển trung tâm và tổng hợp sản phẩm", "loading": "Skeleton Card shimmer animation", "empty": "Không có sản phẩm nào", "error": "Lỗi kết nối máy chủ", "success": "Hiển thị trọn vẹn Grid sản phẩm"},
                {"id": "SCR-02", "name": "Danh Mục & Lọc", "path": "/products", "purpose": "Khám phá danh sách, tìm kiếm và lọc đa tiêu chí", "loading": "Skeleton Grid kèm bộ lọc", "empty": "Không có sản phẩm phù hợp", "error": "Lỗi nạp dữ liệu bộ lọc", "success": "Grid danh sách hiển thị đầy đủ"},
                {"id": "SCR-03", "name": "Chi Tiết Sản Phẩm (PDP)", "path": "/products/:slug", "purpose": "Xem chi tiết thông số kỹ thuật và chọn biến thể", "loading": "Skeleton Gallery ảnh và Specs", "empty": "Màn hình 404 không tìm thấy", "error": "Không thể lấy thông tin giá mới nhất", "success": "Hiển thị đầy đủ ảnh, giá và specs 8 module"},
                {"id": "SCR-04", "name": "Modal Giữ Hàng O2O", "path": "/modal-o2o", "purpose": "Thu thập thông tin đặt giữ máy tại quầy", "loading": "Nút xác nhận hiển thị spinner", "empty": "N/A", "error": "Thông báo lỗi inline sai regex SĐT", "success": "Sinh mã giữ chỗ TZ-XXXXXX và hạn 24h"},
                {"id": "SCR-05", "name": "So Sánh Sản Phẩm", "path": "/compare", "purpose": "Đối chiếu bảng thông số kỹ thuật giữa 2-3 mẫu máy", "loading": "Bảng ma trận shimmer 3 cột", "empty": "Chưa có sản phẩm nào trong bộ so sánh", "error": "Không thể tải dữ liệu so sánh", "success": "Bảng ma trận đối chiếu bôi đậm điểm khác biệt"},
                {"id": "SCR-06", "name": "Back-office Quản Trị Catalog", "path": "/admin/products", "purpose": "Quản trị viên cập nhật giá và tồn kho SKU", "loading": "Bảng dữ liệu shimmer 10 dòng", "empty": "Chưa có sản phẩm nào trong hệ thống", "error": "Flash message đỏ cập nhật thất bại", "success": "Bảng dữ liệu render đủ, cập nhật giá và OCC"}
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
    # 3. HIGH-FIDELITY MULTI-SCREEN RENDERER CONFORMING TO PRD 2.3
    # =========================================================================

    def _render_universal_prototype(self, project_id: str, spec: Dict[str, Any]) -> str:
        """Renders an enterprise web application strictly fulfilling PRD Section 2.3 Screen State Flows."""
        p_name = html.escape(spec.get("project_name", project_id))
        p_idea = html.escape(spec.get("project_idea", "") or "Hệ thống quản lý nghiệp vụ trực quan.")
        domain = spec.get("domain", "general_enterprise")
        tokens = spec.get("design_tokens", {}) or {}

        spec_json = json.dumps(spec, ensure_ascii=False)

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

    <!-- HEADER & 6-SCREEN NAVIGATOR (PRD 2.3) -->
    <header class="sticky top-0 z-40 border-b border-slate-800/80 bg-slate-900/90 backdrop-blur-md px-4 lg:px-8 py-3 flex flex-wrap items-center justify-between gap-3">
        <!-- Brand & App Identity -->
        <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center text-white font-bold text-lg shadow-lg shadow-blue-500/20">
                <i class="fa-solid fa-mobile-screen-button"></i>
            </div>
            <div>
                <div class="flex items-center gap-2">
                    <span class="font-bold text-white text-base tracking-tight">{p_name}</span>
                    <span class="px-2.5 py-0.5 text-[10px] font-semibold uppercase rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">PRD 2.3 Verified</span>
                </div>
                <div class="text-xs text-slate-400 truncate max-w-xs md:max-w-md">{p_idea}</div>
            </div>
        </div>

        <!-- SCREEN TABS (SCR-01 to SCR-06) -->
        <nav class="flex items-center bg-slate-950 p-1 rounded-xl border border-slate-800 overflow-x-auto max-w-full">
            <button onclick="switchScreen('SCR-01')" id="tab-SCR-01" class="nav-btn active px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="fa-solid fa-store text-xs"></i> SCR-01 Trang Chủ
            </button>
            <button onclick="switchScreen('SCR-02')" id="tab-SCR-02" class="nav-btn px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="fa-solid fa-filter text-xs"></i> SCR-02 Danh Mục & Lọc
            </button>
            <button onclick="switchScreen('SCR-03')" id="tab-SCR-03" class="nav-btn px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="fa-solid fa-file-lines text-xs"></i> SCR-03 Chi Tiết PDP
            </button>
            <button onclick="switchScreen('SCR-05')" id="tab-SCR-05" class="nav-btn px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="fa-solid fa-scale-balanced text-xs"></i> SCR-05 So Sánh (<span id="compareBadgeNav">2</span>)
            </button>
            <button onclick="switchScreen('SCR-06')" id="tab-SCR-06" class="nav-btn px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="fa-solid fa-shield-halved text-xs text-indigo-400"></i> SCR-06 Quản Trị Catalog
            </button>
        </nav>

        <!-- SEARCH & MODAL TRIGGER -->
        <div class="flex items-center gap-2.5">
            <button onclick="openO2OModal()" class="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white flex items-center gap-1.5 shadow-md shadow-emerald-600/20 transition">
                <i class="fa-solid fa-handshake text-xs"></i> <span>SCR-04 Đặt Giữ O2O</span>
            </button>
        </div>
    </header>

    <!-- MAIN CONTAINER -->
    <main class="flex-1 max-w-7xl w-full mx-auto p-4 lg:p-8">

        <!-- ================================================================= -->
        <!-- SCREEN SCR-01: TRANG CHỦ SHOWCASE (/)                             -->
        <!-- ================================================================= -->
        <div id="screen-SCR-01" class="screen-view space-y-6">
            <!-- 1. LOADING: Skeleton Card 8 khung sản phẩm shimmer animation xám nhạt -->
            <div class="state-loading hidden space-y-6">
                <div class="h-64 rounded-2xl bg-slate-800/40 animate-pulse border border-slate-800"></div>
                <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <div class="h-72 rounded-2xl bg-slate-800/50 animate-pulse p-4 space-y-3" v-for="i in 8">
                        <div class="h-36 bg-slate-700/40 rounded-xl"></div>
                        <div class="h-4 bg-slate-700/50 rounded w-3/4"></div>
                        <div class="h-3 bg-slate-700/40 rounded w-1/2"></div>
                        <div class="h-6 bg-slate-700/60 rounded w-2/3"></div>
                    </div>
                </div>
            </div>

            <!-- 2. EMPTY: N/A - Trang tĩnh có fallback block danh mục mặc định -->
            <div class="state-empty hidden p-8 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800">
                <p class="text-sm text-slate-400">Đang hiển thị danh mục mặc định dự phòng của cửa hàng.</p>
            </div>

            <!-- 3. ERROR: Banner thông báo lỗi kết nối: "Không thể tải danh sách sản phẩm" + nút Thử lại -->
            <div class="state-error hidden p-5 rounded-2xl bg-red-950/30 border border-red-800/50 flex items-center justify-between gap-4">
                <div class="flex items-center gap-3">
                    <i class="fa-solid fa-triangle-exclamation text-red-400 text-lg"></i>
                    <div>
                        <div class="text-sm font-bold text-red-200">Không thể tải danh sách sản phẩm</div>
                        <div class="text-xs text-red-400/80">Kết nối máy chủ bị gián đoạn hoặc quá tải API.</div>
                    </div>
                </div>
                <button onclick="setScreenState('success')" class="px-4 py-1.5 bg-red-800 hover:bg-red-700 text-white rounded-lg text-xs font-medium transition">Thử Lại</button>
            </div>

            <!-- 4. SUCCESS: Hiển thị trọn vẹn Grid sản phẩm, Carousel Banner tương tác mượt mà, bộ đếm khuyến mãi -->
            <div class="state-success space-y-6">
                <!-- Hero Promo Banner -->
                <div class="relative rounded-3xl overflow-hidden bg-gradient-to-r from-blue-900/60 via-indigo-900/40 to-slate-900 border border-slate-800 p-6 md:p-10 flex flex-col md:flex-row items-center justify-between gap-6 shadow-2xl">
                    <div class="space-y-3 max-w-xl">
                        <span class="px-3 py-1 rounded-full text-xs font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">🔥 Flash Sale Giờ Vàng — Giảm Đến 3.000.000₫</span>
                        <h1 class="text-2xl md:text-4xl font-extrabold text-white tracking-tight">iPhone 15 Pro Max & Galaxy S24 Ultra</h1>
                        <p class="text-xs md:text-sm text-slate-300 leading-relaxed">Trải nghiệm titan chuẩn hàng không vũ trụ và trí tuệ nhân tạo Galaxy AI đột phá. Đặt giữ trước tại shop không cần đặt cọc trong 24 giờ.</p>
                        <div class="flex items-center gap-3 pt-2">
                            <button onclick="switchScreen('SCR-03')" class="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold shadow-lg shadow-blue-600/30 transition flex items-center gap-2">
                                <i class="fa-solid fa-eye"></i> Xem Chi Tiết PDP
                            </button>
                            <button onclick="switchScreen('SCR-02')" class="px-5 py-2.5 bg-slate-800/80 hover:bg-slate-800 text-slate-200 rounded-xl text-xs font-semibold border border-slate-700 transition">
                                Khám Phá Danh Mục
                            </button>
                        </div>
                    </div>
                    <div class="w-48 h-48 md:w-60 md:h-60 rounded-2xl bg-gradient-to-tr from-blue-600/20 to-purple-600/20 flex items-center justify-center border border-slate-700/50 shadow-inner">
                        <i class="fa-solid fa-mobile-screen text-7xl text-blue-400/80"></i>
                    </div>
                </div>

                <!-- Brand Filter Shortcuts -->
                <div class="flex items-center gap-3 overflow-x-auto pb-1">
                    <span class="text-xs font-semibold text-slate-400 shrink-0">Hãng nổi bật:</span>
                    <button onclick="filterByBrand('Apple')" class="px-4 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs font-semibold text-slate-200 flex items-center gap-2 transition">
                        <i class="fa-brands fa-apple text-sm"></i> Apple
                    </button>
                    <button onclick="filterByBrand('Samsung')" class="px-4 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs font-semibold text-slate-200 flex items-center gap-2 transition">
                        <i class="fa-solid fa-bolt text-sm text-blue-400"></i> Samsung
                    </button>
                    <button onclick="filterByBrand('Xiaomi')" class="px-4 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 text-xs font-semibold text-slate-200 flex items-center gap-2 transition">
                        <i class="fa-solid fa-fire text-sm text-amber-400"></i> Xiaomi
                    </button>
                </div>

                <!-- Top Selling Grid (8 products) -->
                <div>
                    <div class="flex items-center justify-between mb-4">
                        <h2 class="text-lg font-bold text-white tracking-tight flex items-center gap-2">
                            <i class="fa-solid fa-crown text-amber-400"></i> Top Điện Thoại Bán Chạy Nhất
                        </h2>
                        <button onclick="switchScreen('SCR-02')" class="text-xs text-blue-400 hover:text-blue-300 font-semibold">Xem tất cả <i class="fa-solid fa-arrow-right text-[10px]"></i></button>
                    </div>
                    <div id="homeProductsGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                        <!-- Populated dynamically -->
                    </div>
                </div>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- SCREEN SCR-02: DANH MỤC & TÌM KIẾM (/products)                   -->
        <!-- ================================================================= -->
        <div id="screen-SCR-02" class="screen-view hidden space-y-6">
            <!-- 1. LOADING: Skeleton Grid 12 sản phẩm kèm bộ lọc xám Shimmer -->
            <div class="state-loading hidden grid grid-cols-1 md:grid-cols-4 gap-6 animate-pulse">
                <div class="h-96 rounded-2xl bg-slate-800/40 border border-slate-800 p-4 space-y-3">
                    <div class="h-5 bg-slate-700/60 rounded w-1/2"></div>
                    <div class="h-4 bg-slate-700/40 rounded"></div>
                    <div class="h-4 bg-slate-700/40 rounded"></div>
                </div>
                <div class="md:col-span-3 grid grid-cols-3 gap-4">
                    <div class="h-64 rounded-2xl bg-slate-800/40" v-for="i in 6"></div>
                </div>
            </div>

            <!-- 2. EMPTY: Minh họa hộp rỗng + thông điệp "Không có sản phẩm phù hợp" + nút "Đặt lại bộ lọc" -->
            <div class="state-empty hidden p-12 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800 space-y-3">
                <div class="w-16 h-16 mx-auto rounded-2xl bg-slate-800 flex items-center justify-center text-slate-500 text-3xl">
                    <i class="fa-solid fa-box-open"></i>
                </div>
                <h3 class="text-base font-bold text-slate-200">Không có sản phẩm phù hợp</h3>
                <p class="text-xs text-slate-400 max-w-md mx-auto">Không tìm thấy mẫu điện thoại nào thỏa mãn tất cả tiêu chí lọc đã chọn. Vui lòng nới lỏng bộ lọc hoặc tìm với từ khóa khác.</p>
                <button onclick="resetFilters()" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-md transition">Đặt Lại Bộ Lọc</button>
            </div>

            <!-- 3. ERROR: Alert đỏ: "Lỗi nạp dữ liệu bộ lọc. Đang chuyển sang chế độ offline cache" -->
            <div class="state-error hidden p-5 rounded-2xl bg-red-950/30 border border-red-800/50 flex items-center justify-between gap-4">
                <div class="flex items-center gap-3">
                    <i class="fa-solid fa-circle-exclamation text-red-400 text-lg"></i>
                    <div>
                        <div class="text-sm font-bold text-red-200">Lỗi nạp dữ liệu bộ lọc</div>
                        <div class="text-xs text-red-400/80">Hệ thống đang chuyển sang chế độ offline cache. Một số bộ lọc động tạm thời không khả dụng.</div>
                    </div>
                </div>
                <button onclick="setScreenState('success')" class="px-4 py-1.5 bg-red-800 hover:bg-red-700 text-white rounded-lg text-xs font-medium transition">Thử Lại</button>
            </div>

            <!-- 4. SUCCESS: Grid danh sách thẻ sản phẩm hiển thị đầy đủ hình ảnh, giá bán, tag tình trạng New/99%, badge sale -->
            <div class="state-success grid grid-cols-1 lg:grid-cols-4 gap-6">
                <!-- Faceted Search Sidebar -->
                <aside class="space-y-5 bg-slate-900/60 border border-slate-800 rounded-2xl p-5 h-fit">
                    <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                        <span class="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                            <i class="fa-solid fa-sliders text-blue-400"></i> Bộ Lọc Tìm Kiếm
                        </span>
                        <button onclick="resetFilters()" class="text-[11px] text-slate-400 hover:text-white">Đặt lại</button>
                    </div>

                    <!-- Search Input Unaccent -->
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 mb-1.5">Tìm Kiếm Model (Gõ không dấu):</label>
                        <div class="relative">
                            <i class="fa-solid fa-magnifying-glass absolute left-3 top-2.5 text-slate-500 text-xs"></i>
                            <input id="catSearchInput" type="text" oninput="handleCatalogSearch(this.value)" placeholder="Ví dụ: ip 15 prm, s24 ultra..." class="w-full bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-blue-500">
                        </div>
                    </div>

                    <!-- Brand Filter -->
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 mb-1.5">Thương Hiệu:</label>
                        <select id="filterBrand" onchange="applyFacetedFilter()" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200">
                            <option value="ALL">Tất cả thương hiệu</option>
                            <option value="Apple">Apple (iPhone)</option>
                            <option value="Samsung">Samsung (Galaxy)</option>
                            <option value="Xiaomi">Xiaomi</option>
                        </select>
                    </div>

                    <!-- Price Filter -->
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 mb-1.5">Mức Giá:</label>
                        <select id="filterPrice" onchange="applyFacetedFilter()" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200">
                            <option value="ALL">Mọi mức giá</option>
                            <option value="UNDER_15">Dưới 15.000.000₫</option>
                            <option value="15_TO_25">15.000.000₫ - 25.000.000₫</option>
                            <option value="OVER_25">Trên 25.000.000₫</option>
                        </select>
                    </div>

                    <!-- Condition Filter -->
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 mb-1.5">Tình Trạng Máy:</label>
                        <select id="filterCondition" onchange="applyFacetedFilter()" class="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200">
                            <option value="ALL">Tất cả tình trạng</option>
                            <option value="NEW">Mới 100% Chính Hãng</option>
                            <option value="LIKE_NEW">Like New 99%</option>
                        </select>
                    </div>
                </aside>

                <!-- Products Grid 12 items -->
                <div class="lg:col-span-3 space-y-4">
                    <div class="flex items-center justify-between text-xs text-slate-400">
                        <div>Tìm thấy <span id="catalogCount" class="font-bold text-white">0</span> sản phẩm phù hợp</div>
                        <div class="flex items-center gap-2">
                            <span>Sắp xếp:</span>
                            <select class="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1 text-xs text-slate-300">
                                <option>Giá tăng dần</option>
                                <option>Giá giảm dần</option>
                                <option>Mới nhất</option>
                            </select>
                        </div>
                    </div>
                    <div id="catalogGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                        <!-- Populated dynamically -->
                    </div>
                </div>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- SCREEN SCR-03: CHI TIẾT SẢN PHẨM PDP (/products/:slug)            -->
        <!-- ================================================================= -->
        <div id="screen-SCR-03" class="screen-view hidden space-y-6">
            <!-- 1. LOADING: Skeleton Header + Skeleton Gallery ảnh + Bảng Specs shimmer -->
            <div class="state-loading hidden space-y-6 animate-pulse">
                <div class="grid grid-cols-1 md:grid-cols-2 gap-8">
                    <div class="h-96 bg-slate-800/40 rounded-3xl"></div>
                    <div class="space-y-4">
                        <div class="h-8 bg-slate-800/60 rounded w-3/4"></div>
                        <div class="h-6 bg-slate-800/40 rounded w-1/3"></div>
                        <div class="h-24 bg-slate-800/30 rounded-2xl"></div>
                    </div>
                </div>
            </div>

            <!-- 2. EMPTY: Màn hình 404: "Sản phẩm không tồn tại hoặc đã ngừng kinh doanh" + nút "Về trang chủ" -->
            <div class="state-empty hidden p-12 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800 space-y-3">
                <div class="w-16 h-16 mx-auto rounded-2xl bg-slate-800 flex items-center justify-center text-slate-500 text-3xl">
                    <i class="fa-solid fa-circle-question"></i>
                </div>
                <h3 class="text-base font-bold text-slate-200">Màn hình 404: Sản phẩm không tồn tại hoặc đã ngừng kinh doanh</h3>
                <p class="text-xs text-slate-400 max-w-md mx-auto">Đường dẫn sản phẩm không hợp lệ hoặc model máy này đã kết thúc vòng đời thương mại tại hệ thống Tuzy.</p>
                <button onclick="switchScreen('SCR-01')" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-md transition">Về Trang Chủ</button>
            </div>

            <!-- 3. ERROR: Alert đỏ: "Không thể lấy thông tin giá mới nhất, vui lòng tải lại trang sau ít phút" -->
            <div class="state-error hidden p-5 rounded-2xl bg-red-950/30 border border-red-800/50 flex items-center justify-between gap-4">
                <div class="flex items-center gap-3">
                    <i class="fa-solid fa-triangle-exclamation text-red-400 text-lg"></i>
                    <div>
                        <div class="text-sm font-bold text-red-200">Không thể lấy thông tin giá mới nhất</div>
                        <div class="text-xs text-red-400/80">Vui lòng tải lại trang sau ít phút hoặc liên hệ tổng đài hỗ trợ kỹ thuật.</div>
                    </div>
                </div>
                <button onclick="setScreenState('success')" class="px-4 py-1.5 bg-red-800 hover:bg-red-700 text-white rounded-lg text-xs font-medium transition">Thử Lại</button>
            </div>

            <!-- 4. SUCCESS: Hiển thị đầy đủ ảnh zoom, giá bán chuẩn theo SKU, specs 8 nhóm, CTA giữ hàng kích hoạt -->
            <div class="state-success space-y-8">
                <!-- PDP Main Showcase -->
                <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 bg-slate-900/50 border border-slate-800 rounded-3xl p-6 lg:p-8">
                    <!-- Gallery HD -->
                    <div class="space-y-4">
                        <div class="w-full h-80 rounded-2xl bg-slate-950 border border-slate-800 flex items-center justify-center relative overflow-hidden group">
                            <i id="pdpMainIcon" class="fa-solid fa-mobile-screen text-8xl text-slate-400 group-hover:scale-105 transition-transform duration-300"></i>
                            <span id="pdpBadgeTag" class="absolute top-4 left-4 px-3 py-1 rounded-full text-xs font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">Mới 100% Chính Hãng</span>
                        </div>
                        <div class="flex items-center gap-3 justify-center">
                            <button onclick="changePdpColor('Titan Tự Nhiên')" class="px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-200">Titan Tự Nhiên</button>
                            <button onclick="changePdpColor('Titan Đen')" class="px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-200">Titan Đen</button>
                            <button onclick="changePdpColor('Titan Xanh')" class="px-3 py-1.5 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-200">Titan Xanh</button>
                        </div>
                    </div>

                    <!-- PDP Info & Variants -->
                    <div class="space-y-5">
                        <div>
                            <span class="text-xs text-blue-400 font-bold uppercase tracking-wider">Flagship Cao Cấp • Apple VN/A</span>
                            <h1 id="pdpTitle" class="text-2xl font-extrabold text-white mt-1">iPhone 15 Pro Max 256GB Titan Tự Nhiên</h1>
                            <div class="flex items-center gap-3 mt-2">
                                <span id="pdpPrice" class="text-3xl font-extrabold text-emerald-400 font-mono tracking-tight">29.490.000 ₫</span>
                                <span class="text-xs text-slate-400 line-through">34.990.000 ₫</span>
                                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-red-500/20 text-red-400 border border-red-500/30">-15%</span>
                            </div>
                        </div>

                        <!-- Capacity Variant Selectors -->
                        <div>
                            <label class="block text-xs font-semibold text-slate-300 mb-2">Chọn dung lượng bộ nhớ:</label>
                            <div class="flex items-center gap-3">
                                <button onclick="selectPdpCapacity('256GB', 29490000)" id="cap-256" class="capacity-btn px-4 py-2 rounded-xl border border-blue-500 bg-blue-600/20 text-white font-bold text-xs">256GB</button>
                                <button onclick="selectPdpCapacity('512GB', 34990000)" id="cap-512" class="capacity-btn px-4 py-2 rounded-xl border border-slate-800 bg-slate-950 text-slate-400 text-xs">512GB</button>
                                <button onclick="selectPdpCapacity('1TB', 41990000)" id="cap-1tb" class="capacity-btn px-4 py-2 rounded-xl border border-slate-800 bg-slate-950 text-slate-400 text-xs">1TB</button>
                            </div>
                        </div>

                        <!-- Multi-Branch Inventory Visibility (US08) -->
                        <div class="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 space-y-2">
                            <span class="text-xs font-bold text-white flex items-center gap-2">
                                <i class="fa-solid fa-store text-blue-400"></i> Trạng Thái Sẵn Hàng Theo Chi Nhánh (US08):
                            </span>
                            <div class="grid grid-cols-2 gap-2 text-xs">
                                <div class="p-2.5 rounded-xl bg-slate-900 border border-slate-800">
                                    <div class="font-semibold text-slate-200">Chi nhánh Cầu Giấy (HN)</div>
                                    <div class="text-emerald-400 text-[11px] font-bold mt-0.5"><i class="fa-solid fa-check"></i> Còn 12 máy sẵn tại shop</div>
                                </div>
                                <div class="p-2.5 rounded-xl bg-slate-900 border border-slate-800">
                                    <div class="font-semibold text-slate-200">Chi nhánh Quận 1 (TP.HCM)</div>
                                    <div class="text-emerald-400 text-[11px] font-bold mt-0.5"><i class="fa-solid fa-check"></i> Còn 18 máy sẵn tại shop</div>
                                </div>
                            </div>
                        </div>

                        <!-- CTA Actions -->
                        <div class="pt-2 flex items-center gap-3">
                            <button id="pdpReserveBtn" onclick="openO2OModal()" class="flex-1 py-3 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-bold shadow-lg shadow-emerald-600/30 transition flex items-center justify-center gap-2">
                                <i class="fa-solid fa-handshake"></i> Giữ Hàng Tại Shop (24h Không Cọc)
                            </button>
                            <button onclick="addToCompare('IP15PM-256')" class="px-4 py-3 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-semibold border border-slate-700 transition" title="So sánh với máy khác">
                                <i class="fa-solid fa-scale-balanced"></i>
                            </button>
                        </div>
                    </div>
                </div>

                <!-- 8-Module Specs Sheet Component (AC-03.1) -->
                <div class="bg-slate-900/50 border border-slate-800 rounded-3xl p-6 lg:p-8 space-y-4">
                    <h2 class="text-lg font-bold text-white tracking-tight flex items-center gap-2">
                        <i class="fa-solid fa-list-check text-blue-400"></i> Bảng Thông Số Kỹ Thuật Chi Tiết (8 Modules Chuẩn AC-03.1)
                    </h2>
                    <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-microchip text-blue-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">1. Vi Xử Lý (CPU/GPU):</b><p class="text-slate-400 mt-0.5">Apple A17 Pro (3nm), 6 lõi CPU, 6 lõi GPU Ray-Tracing.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-display text-emerald-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">2. Màn Hình & Tần Số Quét:</b><p class="text-slate-400 mt-0.5">Super Retina XDR OLED 6.7 inch, 120Hz ProMotion, Dynamic Island, 2000 nits.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-camera text-purple-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">3. Camera Sau:</b><p class="text-slate-400 mt-0.5">Chính 48MP OIS Sensor-shift, Telephoto 5x 12MP, Siêu rộng 12MP.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-camera-rotate text-pink-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">4. Camera Trước:</b><p class="text-slate-400 mt-0.5">TrueDepth 12MP f/1.9 tự động lấy nét, quay phim 4K HDR Dolby Vision.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-memory text-amber-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">5. RAM & Bộ Nhớ Trong:</b><p class="text-slate-400 mt-0.5">RAM 8GB LPDDR5, ROM 256GB / 512GB / 1TB NVMe tốc độ cao.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-battery-full text-teal-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">6. Dung Lượng Pin & Sạc:</b><p class="text-slate-400 mt-0.5">4.422 mAh, Sạc nhanh Type-C USB 3 (10Gbps), MagSafe 15W.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-brands fa-apple text-slate-300 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">7. Hệ Điều Hành:</b><p class="text-slate-400 mt-0.5">iOS 17, cam kết cập nhật bảo mật tối thiểu 5 năm.</p></div>
                        </div>
                        <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800/80 flex items-start gap-3">
                            <i class="fa-solid fa-award text-yellow-400 text-base mt-0.5"></i>
                            <div><b class="text-slate-200">8. Tình Trạng Thẩm Mỹ & Xuất Xứ:</b><p class="text-slate-400 mt-0.5">Mới 100% nguyên seal chưa kích hoạt, mã phân phối VN/A chính ngạch.</p></div>
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- SCREEN SCR-05: SO SÁNH SẢN PHẨM (/compare)                        -->
        <!-- ================================================================= -->
        <div id="screen-SCR-05" class="screen-view hidden space-y-6">
            <!-- 1. LOADING: Bảng ma trận Shimmer 3 cột với 8 hàng thông số -->
            <div class="state-loading hidden p-6 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse space-y-4">
                <div class="h-8 bg-slate-800 rounded w-1/3"></div>
                <div class="grid grid-cols-3 gap-4">
                    <div class="h-64 bg-slate-800/40 rounded-xl"></div>
                    <div class="h-64 bg-slate-800/40 rounded-xl"></div>
                    <div class="h-64 bg-slate-800/40 rounded-xl"></div>
                </div>
            </div>

            <!-- 2. EMPTY: "Chưa có sản phẩm nào trong bộ so sánh. Hãy quay lại danh mục để chọn sản phẩm" -->
            <div class="state-empty hidden p-12 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800 space-y-3">
                <div class="w-16 h-16 mx-auto rounded-2xl bg-slate-800 flex items-center justify-center text-slate-500 text-3xl">
                    <i class="fa-solid fa-scale-balanced"></i>
                </div>
                <h3 class="text-base font-bold text-slate-200">Chưa có sản phẩm nào trong bộ so sánh</h3>
                <p class="text-xs text-slate-400 max-w-md mx-auto">Hãy quay lại danh mục sản phẩm và bấm nút 'Thêm so sánh' trên các mẫu máy để đối chiếu cấu hình song song.</p>
                <button onclick="switchScreen('SCR-02')" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-md transition">Quay Lại Danh Mục</button>
            </div>

            <!-- 3. ERROR: Alert lỗi: "Không thể tải dữ liệu sản phẩm để so sánh. Vui lòng thử lại" -->
            <div class="state-error hidden p-5 rounded-2xl bg-red-950/30 border border-red-800/50 flex items-center justify-between gap-4">
                <div class="flex items-center gap-3">
                    <i class="fa-solid fa-circle-exclamation text-red-400 text-lg"></i>
                    <div>
                        <div class="text-sm font-bold text-red-200">Không thể tải dữ liệu sản phẩm để so sánh</div>
                        <div class="text-xs text-red-400/80">Lỗi kết nối bộ đệm so sánh. Vui lòng thử lại sau.</div>
                    </div>
                </div>
                <button onclick="setScreenState('success')" class="px-4 py-1.5 bg-red-800 hover:bg-red-700 text-white rounded-lg text-xs font-medium transition">Thử Lại</button>
            </div>

            <!-- 4. SUCCESS: Bảng ma trận so sánh đầy đủ 8 module, tự động bôi đậm các hàng có sự khác biệt cấu hình -->
            <div class="state-success space-y-5">
                <div class="flex flex-wrap items-center justify-between gap-4 bg-slate-900/60 p-5 rounded-2xl border border-slate-800">
                    <div>
                        <h2 class="text-lg font-bold text-white tracking-tight flex items-center gap-2">
                            <i class="fa-solid fa-scale-balanced text-blue-400"></i> Ma Trận Đối Chiếu Thông Số Kỹ Thuật (2–3 Mẫu Máy)
                        </h2>
                        <p class="text-xs text-slate-400 mt-0.5">Tối đa 3 thiết bị cùng lúc. Bật chế độ bôi đậm để nhận diện ngay sự vượt trội về cấu hình.</p>
                    </div>
                    <div class="flex items-center gap-3">
                        <label class="flex items-center gap-2 text-xs font-semibold text-amber-300 cursor-pointer bg-amber-950/30 px-3 py-1.5 rounded-xl border border-amber-800/40">
                            <input id="toggleDiffCheck" type="checkbox" onchange="toggleDiffHighlight(this.checked)" class="accent-amber-500">
                            <span>Chỉ bôi đậm điểm khác biệt</span>
                        </label>
                        <button onclick="switchScreen('SCR-02')" class="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium rounded-xl transition">
                            <i class="fa-solid fa-plus"></i> Chọn Thêm Máy
                        </button>
                    </div>
                </div>

                <!-- Comparison Table -->
                <div class="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/70 shadow-xl">
                    <table class="w-full text-left border-collapse text-xs">
                        <thead>
                            <tr class="bg-slate-950 text-slate-200 border-b border-slate-800">
                                <th class="p-4 w-1/4">Thuộc Tính / Module</th>
                                <th class="p-4 w-3/8 font-bold text-blue-400 text-sm">iPhone 15 Pro Max 256GB</th>
                                <th class="p-4 w-3/8 font-bold text-emerald-400 text-sm">Samsung Galaxy S24 Ultra</th>
                            </tr>
                        </thead>
                        <tbody class="divide-y divide-slate-800/50">
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">Giá Niêm Yết</td>
                                <td class="p-4 font-mono font-bold text-emerald-400">29.490.000 ₫</td>
                                <td class="p-4 font-mono font-bold text-emerald-400">31.990.000 ₫</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">1. Vi Xử Lý</td>
                                <td class="p-4 text-slate-200">Apple A17 Pro (3nm, 6 lõi CPU, GPU Ray-Tracing)</td>
                                <td class="p-4 text-slate-200">Snapdragon 8 Gen 3 for Galaxy (4nm, GPU Adreno 750)</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">2. Màn Hình</td>
                                <td class="p-4 text-slate-200">6.7" Super Retina XDR OLED, 120Hz ProMotion, 2000 nits</td>
                                <td class="p-4 text-slate-200">6.8" Dynamic AMOLED 2X, 120Hz, 2600 nits, Kính Gorilla Armor chống chói</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">3. Camera Sau</td>
                                <td class="p-4 text-slate-200">Chính 48MP + 12MP Ultra-wide + 12MP Tele 5x</td>
                                <td class="p-4 text-slate-200">Chính 200MP + 50MP Periscope 5x + 10MP Tele 3x + 12MP Ultra-wide</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">4. Camera Trước</td>
                                <td class="p-4 text-slate-200">12MP TrueDepth tự động lấy nét</td>
                                <td class="p-4 text-slate-200">12MP Dual Pixel PDAF</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">5. RAM & ROM</td>
                                <td class="p-4 text-slate-200">8GB RAM • 256GB ROM</td>
                                <td class="p-4 text-slate-200">12GB RAM • 512GB ROM</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">6. Pin & Sạc</td>
                                <td class="p-4 text-slate-200">4.422 mAh, Type-C 20W, MagSafe 15W</td>
                                <td class="p-4 text-slate-200">5.000 mAh, Sạc nhanh 45W, Không dây 15W, Sạc ngược không dây</td>
                            </tr>
                            <tr class="diff-row">
                                <td class="p-4 font-semibold text-slate-300">7. Hệ Điều Hành</td>
                                <td class="p-4 text-slate-200">iOS 17 (Apple Ecosystem)</td>
                                <td class="p-4 text-slate-200">Android 14, One UI 6.1 (Tích hợp Galaxy AI)</td>
                            </tr>
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- ================================================================= -->
        <!-- SCREEN SCR-06: BACK-OFFICE QUẢN TRỊ CATALOG (/admin/products)     -->
        <!-- ================================================================= -->
        <div id="screen-SCR-06" class="screen-view hidden space-y-6">
            <!-- 1. LOADING: Bảng dữ liệu Shimmer 10 dòng (Datatable Skeleton) -->
            <div class="state-loading hidden p-6 rounded-2xl bg-slate-900/60 border border-slate-800 animate-pulse space-y-3">
                <div class="h-6 bg-slate-800 rounded w-1/4"></div>
                <div class="h-10 bg-slate-800/40 rounded" v-for="i in 6"></div>
            </div>

            <!-- 2. EMPTY: "Chưa có sản phẩm nào trong hệ thống. Bấm nút Thêm sản phẩm để bắt đầu" -->
            <div class="state-empty hidden p-12 text-center rounded-2xl bg-slate-900/40 border border-dashed border-slate-800 space-y-3">
                <div class="w-16 h-16 mx-auto rounded-2xl bg-slate-800 flex items-center justify-center text-slate-500 text-3xl">
                    <i class="fa-solid fa-boxes-packing"></i>
                </div>
                <h3 class="text-base font-bold text-slate-200">Chưa có sản phẩm nào trong hệ thống</h3>
                <p class="text-xs text-slate-400 max-w-md mx-auto">Cơ sở dữ liệu danh mục hiện đang rỗng. Quản trị viên vui lòng bấm nút Thêm sản phẩm để nhập SKU mới.</p>
                <button onclick="promptNewSku()" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-md transition">Thêm Sản Phẩm Mới</button>
            </div>

            <!-- 3. ERROR: Flash message đỏ đầu bảng: "Cập nhật thất bại: [Chi tiết lỗi từ Backend]" -->
            <div class="state-error hidden p-5 rounded-2xl bg-red-950/30 border border-red-800/50 flex items-center justify-between gap-4">
                <div class="flex items-center gap-3">
                    <i class="fa-solid fa-circle-exclamation text-red-400 text-lg"></i>
                    <div>
                        <div class="text-sm font-bold text-red-200">Cập nhật thất bại: Vi phạm luật bất biến hoặc xung đột OCC</div>
                        <div class="text-xs text-red-400/80">Yêu cầu ghi bị từ chối bởi cơ chế kiểm soát toàn vẹn dữ liệu.</div>
                    </div>
                </div>
                <button onclick="setScreenState('success')" class="px-4 py-1.5 bg-red-800 hover:bg-red-700 text-white rounded-lg text-xs font-medium transition">Thử Lại</button>
            </div>

            <!-- 4. SUCCESS: Bảng dữ liệu render đủ thông tin, hiển thị toast xanh "Cập nhật thành công" trong 3s -->
            <div class="state-success space-y-6">
                <!-- Admin Header & Actions -->
                <div class="flex flex-wrap items-center justify-between gap-4 bg-slate-900/70 p-5 rounded-2xl border border-slate-800 shadow-md">
                    <div>
                        <h2 class="text-base font-bold text-white tracking-tight flex items-center gap-2">
                            <i class="fa-solid fa-shield-halved text-indigo-400"></i> Quản Trị Catalog & Giá Niêm Yết Thời Gian Thực (US06, US07, US08)
                        </h2>
                        <p class="text-xs text-slate-400 mt-0.5">Kiểm soát chặt chẽ giá niêm yết (INV-01 >= 10.000₫), Optimistic Locking (HTTP 409) và Audit Trail.</p>
                    </div>
                    <div class="flex items-center gap-2.5">
                        <button onclick="simulateOccConflictModal()" class="px-3.5 py-1.5 bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 rounded-xl text-xs font-semibold transition flex items-center gap-1.5">
                            <i class="fa-solid fa-code-compare"></i> Mô Phỏng Xung Đột 409
                        </button>
                        <button onclick="promptNewSku()" class="px-3.5 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow-md transition flex items-center gap-1.5">
                            <i class="fa-solid fa-plus"></i> Thêm Mẫu Mới
                        </button>
                    </div>
                </div>

                <!-- Admin SKU Datatable -->
                <div class="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/60 shadow-xl">
                    <table class="w-full text-left border-collapse text-xs">
                        <thead>
                            <tr class="bg-slate-950 text-slate-400 font-semibold border-b border-slate-800">
                                <th class="p-3.5 px-4">Mã SKU</th>
                                <th class="p-3.5 px-4">Tên Sản Phẩm & Biến Thể</th>
                                <th class="p-3.5 px-4">Giá Niêm Yết (VNĐ)</th>
                                <th class="p-3.5 px-4">Tồn Kho (Cầu Giấy / Q.1)</th>
                                <th class="p-3.5 px-4">Phiên Bản (OCC)</th>
                                <th class="p-3.5 px-4 text-right">Thao Tác</th>
                            </tr>
                        </thead>
                        <tbody id="adminSkuBody" class="divide-y divide-slate-800/60">
                            <!-- Populated dynamically -->
                        </tbody>
                    </table>
                </div>

                <!-- Immutable Audit Trail (INV-04) -->
                <div class="bg-slate-900/50 border border-slate-800 rounded-2xl p-5 space-y-3">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                            <i class="fa-solid fa-fingerprint text-purple-400"></i> Nhật Ký Kiểm Toán Bất Biến (Audit Trail Append-Only — INV-04)
                        </span>
                        <span class="text-[11px] text-purple-400 font-mono">SHA-256 Ledger Active</span>
                    </div>
                    <div id="auditLogList" class="space-y-2 text-xs">
                        <!-- Populated dynamically -->
                    </div>
                </div>
            </div>
        </div>

    </main>

    <!-- ===================================================================== -->
    <!-- MODAL SCR-04: ĐẶT GIỮ HÀNG O2O (24H TẠI SHOP)                         -->
    <!-- ===================================================================== -->
    <div id="modal-SCR-04" class="hidden fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-800 rounded-3xl max-w-lg w-full p-6 shadow-2xl space-y-5">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div>
                    <h3 class="text-base font-bold text-white flex items-center gap-2">
                        <i class="fa-solid fa-handshake text-emerald-400"></i> SCR-04 Đặt Giữ Hàng O2O Tại Shop
                    </h3>
                    <p class="text-[11px] text-slate-400 mt-0.5">Giữ máy trong 24 giờ tại quầy vật lý, hoàn toàn không cần đặt cọc trước.</p>
                </div>
                <button onclick="closeO2OModal()" class="text-slate-400 hover:text-white transition"><i class="fa-solid fa-xmark text-lg"></i></button>
            </div>

            <form id="o2oForm" onsubmit="submitO2OReservation(event)" class="space-y-4 text-xs">
                <!-- Honeypot Bot Field (Hidden) -->
                <input type="text" id="o2oHoneypot" class="hidden" tabindex="-1" autocomplete="off">

                <div>
                    <label class="block text-slate-300 font-semibold mb-1">Họ và Tên Khách Hàng:</label>
                    <input id="o2oName" type="text" required placeholder="Ví dụ: Nguyễn Văn An" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500">
                </div>

                <div>
                    <label class="block text-slate-300 font-semibold mb-1">Số Điện Thoại Nhận Mã Giữ Chỗ (SĐT Việt Nam):</label>
                    <input id="o2oPhone" type="tel" required placeholder="Ví dụ: 0912345678" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500">
                    <div id="o2oPhoneError" class="hidden text-[11px] text-red-400 mt-1 flex items-center gap-1 font-medium">
                        <i class="fa-solid fa-circle-exclamation"></i> SĐT không đúng định dạng di động Việt Nam (regex ^0(3|5|7|8|9)\\d{8}).
                    </div>
                </div>

                <div>
                    <label class="block text-slate-300 font-semibold mb-1">Chọn Chi Nhánh Nhận Máy (US08):</label>
                    <select id="o2oBranch" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500">
                        <option value="Cầu Giấy">Showroom 1: 182 Cầu Giấy, Hà Nội (Còn 12 máy)</option>
                        <option value="Quận 1">Showroom 2: 92 Nguyễn Trãi, Quận 1, TP.HCM (Còn 18 máy)</option>
                    </select>
                </div>

                <div class="p-3 rounded-xl bg-emerald-950/20 border border-emerald-800/40 text-[11px] text-emerald-300">
                    <i class="fa-solid fa-shield-check text-emerald-400"></i> Mã đặt chỗ <b>TZ-XXXXXX</b> duy nhất sẽ được kích hoạt ngay lập tức. Sau 24h nếu khách không tới, suất giữ sẽ tự động giải phóng.
                </div>

                <div class="flex items-center justify-end gap-2 pt-2 border-t border-slate-800">
                    <button type="button" onclick="closeO2OModal()" class="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 font-medium transition">Hủy</button>
                    <button id="o2oSubmitBtn" type="submit" class="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold shadow-lg shadow-emerald-600/30 transition flex items-center gap-1.5">
                        <span id="o2oBtnText">Xác Nhận Giữ Hàng</span>
                    </button>
                </div>
            </form>
        </div>
    </div>

    <!-- MODAL OCC 409 CONFLICT SIMULATION -->
    <div id="modalOCC" class="hidden fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-amber-500/50 rounded-3xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div class="w-12 h-12 rounded-2xl bg-amber-500/20 text-amber-400 flex items-center justify-center text-2xl mx-auto border border-amber-500/30">
                <i class="fa-solid fa-triangle-exclamation"></i>
            </div>
            <div class="text-center space-y-1">
                <h3 class="text-base font-bold text-white">Xung Đột Đồng Thời (HTTP 409 Conflict)</h3>
                <p class="text-xs text-slate-300 leading-relaxed">
                    SKU <b>IP15PM-256-NAT</b> vừa được một quản trị viên khác cập nhật lên phiên bản <code>v1.1</code>. Yêu cầu ghi trên phiên bản <code>v1.0</code> của bạn đã bị chặn để chống ghi đè dữ liệu (Optimistic Locking Concurrency — INV-06).
                </p>
            </div>
            <div class="p-3 rounded-xl bg-slate-950 border border-slate-800 text-[11px] font-mono text-slate-400 space-y-1">
                <div>Client version_id: <b>v1.0</b></div>
                <div>Database version_id: <b class="text-amber-400">v1.1</b></div>
                <div>Status: <span class="text-red-400 font-bold">409 CONFLICT REJECTED</span></div>
            </div>
            <button onclick="closeModalOCC()" class="w-full py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition">Tải Lại Phiên Bản Mới Nhất (v1.1)</button>
        </div>
    </div>

    <!-- TOAST NOTIFICATION -->
    <div id="toast" class="hidden fixed bottom-6 right-6 z-50 bg-slate-900 border border-slate-700 text-white px-4 py-3 rounded-xl shadow-2xl flex items-center gap-3 transition">
        <div id="toastIcon" class="text-emerald-400 text-base"><i class="fa-solid fa-circle-check"></i></div>
        <div id="toastMsg" class="text-xs font-medium">Thao tác thành công.</div>
    </div>

    <!-- CLIENT RUNTIME LOGIC & PRD 2.3 STATE ROUTER -->
    <script>
        const spec = JSON.parse(document.getElementById('spec-data').textContent);

        // Mock Database conforming to PRD 8 User Stories & 6 Screens
        const mockProducts = [
            {{ id: 'IP15PM-256-NAT', name: 'iPhone 15 Pro Max 256GB', brand: 'Apple', price: 29490000, condition: 'NEW', stockHn: 12, stockSg: 18, version: 1, chip: 'A17 Pro', rom: '256GB' }},
            {{ id: 'SS-S24U-512-GRY', name: 'Samsung Galaxy S24 Ultra', brand: 'Samsung', price: 31990000, condition: 'NEW', stockHn: 14, stockSg: 8, version: 1, chip: 'Snapdragon 8 Gen 3', rom: '512GB' }},
            {{ id: 'XM-14P-256-BLK', name: 'Xiaomi 14 Pro 5G', brand: 'Xiaomi', price: 18990000, condition: 'NEW', stockHn: 4, stockSg: 2, version: 1, chip: 'Snapdragon 8 Gen 3', rom: '256GB' }},
            {{ id: 'IP13-128-BLU', name: 'iPhone 13 128GB Like New 99%', brand: 'Apple', price: 11490000, condition: 'LIKE_NEW', stockHn: 15, stockSg: 20, version: 1, chip: 'A15 Bionic', rom: '128GB' }},
            {{ id: 'SS-ZFLIP5-256', name: 'Samsung Galaxy Z Flip5', brand: 'Samsung', price: 15990000, condition: 'NEW', stockHn: 6, stockSg: 5, version: 1, chip: 'Snapdragon 8 Gen 2', rom: '256GB' }},
            {{ id: 'XM-REDMI-NOTE13', name: 'Xiaomi Redmi Note 13', brand: 'Xiaomi', price: 4490000, condition: 'NEW', stockHn: 25, stockSg: 30, version: 1, chip: 'Snapdragon 685', rom: '128GB' }}
        ];

        let activeScreenId = 'SCR-01';
        let currentScreenState = 'success'; // 'success' | 'loading' | 'empty' | 'error'
        let compareTray = ['IP15PM-256-NAT', 'SS-S24U-512-GRY'];
        let auditLogs = [
            {{ time: '17:28:10', actor: 'Hệ thống tự động', action: 'INIT_CATALOG', detail: 'Khởi tạo 6 mẫu máy chính hãng', hash: '8f2910ab...sha256' }},
            {{ time: '17:29:45', actor: 'Tuấn (Admin Kho)', action: 'PRICE_UPDATE', detail: 'Cập nhật giá niêm yết iPhone 15 Pro Max', hash: 'c90184ef...sha256' }}
        ];

        function formatVND(val) {{
            return new Intl.NumberFormat('vi-VN', {{ style: 'currency', currency: 'VND' }}).format(val);
        }}

        // =====================================================================
        // SCREEN SWITCHER (SCR-01 .. SCR-06)
        // =====================================================================
        function switchScreen(screenId) {{
            activeScreenId = screenId;
            document.querySelectorAll('.screen-view').forEach(el => el.classList.add('hidden'));
            document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));

            const target = document.getElementById('screen-' + screenId);
            const tabBtn = document.getElementById('tab-' + screenId);
            if (target) target.classList.remove('hidden');
            if (tabBtn) tabBtn.classList.add('active');

            // Apply current simulation state to active screen
            applyStateToScreen(screenId, currentScreenState);
            showToast("Đang hiển thị màn hình: " + screenId);
        }}

        function setScreenState(state) {{
            currentScreenState = state;
            applyStateToScreen(activeScreenId, state);
            showToast("Đang mô phỏng [" + activeScreenId + "] ở trạng thái: " + state.toUpperCase());
        }}

        function applyStateToScreen(screenId, state) {{
            const screenEl = document.getElementById('screen-' + screenId);
            if (!screenEl) return;

            screenEl.querySelectorAll('.state-loading').forEach(el => el.classList.toggle('hidden', state !== 'loading'));
            screenEl.querySelectorAll('.state-empty').forEach(el => el.classList.toggle('hidden', state !== 'empty'));
            screenEl.querySelectorAll('.state-error').forEach(el => el.classList.toggle('hidden', state !== 'error'));
            screenEl.querySelectorAll('.state-success').forEach(el => el.classList.toggle('hidden', state !== 'success'));
        }}

        // =====================================================================
        // RENDERERS FOR DOMAIN VIEWS
        // =====================================================================
        function renderHomeProducts() {{
            const container = document.getElementById('homeProductsGrid');
            if (!container) return;
            container.innerHTML = mockProducts.map(p => `
                <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800 hover:border-blue-500/50 transition-all flex flex-col justify-between group">
                    <div class="space-y-3">
                        <div class="h-40 rounded-xl bg-slate-950 flex items-center justify-center group-hover:scale-105 transition-transform">
                            <i class="fa-solid fa-mobile-screen text-5xl text-slate-500 group-hover:text-blue-400 transition-colors"></i>
                        </div>
                        <div>
                            <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/30">${{p.brand}}</span>
                            <h3 class="text-xs font-bold text-white mt-1.5 group-hover:text-blue-300 transition">${{p.name}}</h3>
                            <div class="text-sm font-extrabold text-emerald-400 font-mono mt-1">${{formatVND(p.price)}}</div>
                        </div>
                    </div>
                    <div class="pt-3 border-t border-slate-800/80 flex items-center justify-between gap-2">
                        <button onclick="switchScreen('SCR-03')" class="flex-1 py-1.5 bg-blue-600/20 hover:bg-blue-600 text-blue-300 hover:text-white rounded-lg text-[11px] font-semibold transition">
                            Xem Chi Tiết
                        </button>
                        <button onclick="addToCompare('${{p.id}}')" class="p-1.5 px-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-xs" title="So sánh">
                            <i class="fa-solid fa-scale-balanced"></i>
                        </button>
                    </div>
                </div>
            `).join('');
        }}

        function renderCatalog(items = mockProducts) {{
            const grid = document.getElementById('catalogGrid');
            const count = document.getElementById('catalogCount');
            if (count) count.innerText = items.length;
            if (!grid) return;

            if (items.length === 0) {{
                applyStateToScreen('SCR-02', 'empty');
                return;
            }} else {{
                applyStateToScreen('SCR-02', 'success');
            }}

            grid.innerHTML = items.map(p => `
                <div class="p-4 rounded-2xl bg-slate-900/60 border border-slate-800 flex flex-col justify-between">
                    <div class="space-y-2">
                        <div class="h-36 rounded-xl bg-slate-950 flex items-center justify-center">
                            <i class="fa-solid fa-mobile-screen text-4xl text-slate-500"></i>
                        </div>
                        <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-800 text-slate-300">${{p.condition === 'NEW' ? 'Mới 100%' : 'Like New 99%'}}</span>
                        <h4 class="text-xs font-bold text-white">${{p.name}}</h4>
                        <div class="text-sm font-bold text-emerald-400 font-mono">${{formatVND(p.price)}}</div>
                        <div class="text-[11px] text-slate-400">Tồn: HN (${{p.stockHn}}) | SG (${{p.stockSg}})</div>
                    </div>
                    <button onclick="switchScreen('SCR-03')" class="mt-3 w-full py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold transition">
                        Chi Tiết PDP
                    </button>
                </div>
            `).join('');
        }}

        function renderAdminTable() {{
            const tbody = document.getElementById('adminSkuBody');
            if (!tbody) return;

            tbody.innerHTML = mockProducts.map(p => `
                <tr class="hover:bg-slate-800/40 transition">
                    <td class="p-3.5 px-4 font-mono font-bold text-blue-400">${{p.id}}</td>
                    <td class="p-3.5 px-4 font-semibold text-slate-200">${{p.name}}</td>
                    <td class="p-3.5 px-4 font-mono font-bold text-emerald-400">${{formatVND(p.price)}}</td>
                    <td class="p-3.5 px-4 text-slate-300">HN: ${{p.stockHn}} | SG: ${{p.stockSg}}</td>
                    <td class="p-3.5 px-4 font-mono text-purple-400 font-semibold">v${{p.version}}.0</td>
                    <td class="p-3.5 px-4 text-right">
                        <button onclick="editSkuPrice('${{p.id}}')" class="px-2.5 py-1 bg-slate-800 hover:bg-blue-600 text-slate-300 hover:text-white rounded text-[11px] transition">
                            <i class="fa-solid fa-pen-to-square"></i> Đổi Giá
                        </button>
                    </td>
                </tr>
            `).join('');

            const auditList = document.getElementById('auditLogList');
            if (auditList) {{
                auditList.innerHTML = auditLogs.map(l => `
                    <div class="p-2.5 rounded-xl bg-slate-950 border border-slate-800/80 flex items-center justify-between">
                        <div>
                            <span class="font-bold text-blue-400 mr-2">[${{l.time}}]</span>
                            <span class="text-slate-300">${{l.detail}}</span>
                            <span class="text-slate-500 text-[10px] ml-2">(${{l.actor}})</span>
                        </div>
                        <span class="font-mono text-[10px] text-purple-400">${{l.hash}}</span>
                    </div>
                `).join('');
            }}
        }}

        // Edit Price with INV-01 Enforcement (>= 10.000 VNĐ)
        function editSkuPrice(id) {{
            const p = mockProducts.find(x => x.id === id);
            if (!p) return;

            const input = prompt("[INV-01 Validation] Nhập giá niêm yết mới cho " + p.id + " (hiện tại: " + p.price + "):", p.price);
            if (input === null) return;

            const newPrice = parseInt(input.replace(/[^0-9]/g, ''), 10);
            if (isNaN(newPrice) || newPrice < 10000) {{
                alert("❌ VI PHẠM LUẬT BẤT BIẾN INV-01:\nGiá bán của mọi biến thể sản phẩm công khai luôn luôn là số nguyên dương lớn hơn hoặc bằng 10.000 VNĐ. Thao tác bị từ chối!");
                return;
            }}

            p.price = newPrice;
            p.version += 1;
            auditLogs.unshift({{
                time: new Date().toTimeString().split(' ')[0],
                actor: 'Admin Tuzy',
                action: 'PRICE_UPDATE',
                detail: 'Đổi giá ' + p.id + ' thành ' + formatVND(newPrice) + ' (v' + p.version + '.0)',
                hash: Math.random().toString(16).substring(2, 10) + '...sha256'
            }});

            renderAdminTable();
            renderHomeProducts();
            showToast("Đã cập nhật giá mới thành công: " + formatVND(newPrice));
        }}

        // Faceted Filter & Unaccent Search (SCR-02)
        function handleCatalogSearch(q) {{
            if (!q) {{
                renderCatalog(mockProducts);
                return;
            }}
            const clean = q.toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").trim();
            const filtered = mockProducts.filter(p => {{
                const target = (p.id + ' ' + p.name + ' ' + p.chip).toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g, "");
                return target.includes(clean);
            }});
            renderCatalog(filtered);
        }}

        function applyFacetedFilter() {{
            const brand = document.getElementById('filterBrand').value;
            const price = document.getElementById('filterPrice').value;
            const cond = document.getElementById('filterCondition').value;

            let res = mockProducts;
            if (brand !== 'ALL') res = res.filter(p => p.brand === brand);
            if (cond !== 'ALL') res = res.filter(p => p.condition === cond);
            if (price === 'UNDER_15') res = res.filter(p => p.price < 15000000);
            else if (price === '15_TO_25') res = res.filter(p => p.price >= 15000000 && p.price <= 25000000);
            else if (price === 'OVER_25') res = res.filter(p => p.price > 25000000);

            renderCatalog(res);
        }}

        function resetFilters() {{
            document.getElementById('catSearchInput').value = '';
            document.getElementById('filterBrand').value = 'ALL';
            document.getElementById('filterPrice').value = 'ALL';
            document.getElementById('filterCondition').value = 'ALL';
            renderCatalog(mockProducts);
        }}

        function filterByBrand(b) {{
            switchScreen('SCR-02');
            document.getElementById('filterBrand').value = b;
            applyFacetedFilter();
        }}

        // PDP Variant Selectors (SCR-03)
        function changePdpColor(color) {{
            document.getElementById('pdpTitle').innerText = "iPhone 15 Pro Max 256GB " + color;
            showToast("Đã chọn màu: " + color);
        }}

        function selectPdpCapacity(cap, price) {{
            document.querySelectorAll('.capacity-btn').forEach(btn => {{
                btn.className = 'capacity-btn px-4 py-2 rounded-xl border border-slate-800 bg-slate-950 text-slate-400 text-xs';
            }});
            const activeBtn = document.getElementById(cap === '256GB' ? 'cap-256' : (cap === '512GB' ? 'cap-512' : 'cap-1tb'));
            if (activeBtn) activeBtn.className = 'capacity-btn px-4 py-2 rounded-xl border border-blue-500 bg-blue-600/20 text-white font-bold text-xs';
            document.getElementById('pdpPrice').innerText = formatVND(price);
            showToast("Đã cập nhật dung lượng: " + cap);
        }}

        // O2O Lead Capture Modal (SCR-04)
        function openO2OModal() {{
            document.getElementById('modal-SCR-04').classList.remove('hidden');
        }}

        function closeO2OModal() {{
            document.getElementById('modal-SCR-04').classList.add('hidden');
        }}

        function submitO2OReservation(e) {{
            e.preventDefault();
            // Honeypot check
            if (document.getElementById('o2oHoneypot').value) return;

            const phone = document.getElementById('o2oPhone').value.trim();
            const vnRegex = /^0(3|5|7|8|9)\\d{{8}}$/;
            if (!vnRegex.test(phone)) {{
                document.getElementById('o2oPhoneError').classList.remove('hidden');
                return;
            }}
            document.getElementById('o2oPhoneError').classList.add('hidden');

            const btn = document.getElementById('o2oSubmitBtn');
            btn.disabled = true;
            document.getElementById('o2oBtnText').innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang xác nhận...';

            setTimeout(() => {{
                btn.disabled = false;
                document.getElementById('o2oBtnText').innerText = 'Xác Nhận Giữ Hàng';
                closeO2OModal();
                const code = 'TZ-' + Math.floor(100000 + Math.random() * 900000);
                alert("🎉 ĐẶT GIỮ HÀNG THÀNH CÔNG (SCR-04)!\n\nMã đặt chỗ: " + code + "\nHạn giữ máy: 24 giờ kể từ lúc đặt.\nĐịa điểm: " + document.getElementById('o2oBranch').value + "\n\nQuý khách chỉ cần đọc mã này tại quầy để nhận máy!");
            }}, 600);
        }}

        // Compare Functions (SCR-05)
        function addToCompare(id) {{
            if (!compareTray.includes(id)) {{
                if (compareTray.length >= 3) {{
                    alert("⚠️ Giới hạn so sánh tối đa 3 thiết bị cùng lúc!");
                    return;
                }}
                compareTray.push(id);
                document.getElementById('compareBadgeNav').innerText = compareTray.length;
                showToast("Đã thêm vào khay so sánh!");
            }}
            switchScreen('SCR-05');
        }}

        function toggleDiffHighlight(checked) {{
            document.querySelectorAll('.diff-row').forEach(row => {{
                if (checked) row.classList.add('diff-highlight');
                else row.classList.remove('diff-highlight');
            }});
        }}

        // OCC 409 Conflict Simulation (SCR-06)
        function simulateOccConflictModal() {{
            document.getElementById('modalOCC').classList.remove('hidden');
        }}

        function closeModalOCC() {{
            document.getElementById('modalOCC').classList.add('hidden');
            renderAdminTable();
            showToast("Đã đồng bộ phiên bản v1.1 từ database!");
        }}

        function promptNewSku() {{
            const id = prompt("Nhập mã SKU mới (ví dụ: IP16-128-PNK):");
            if (!id) return;
            mockProducts.unshift({{
                id: id,
                name: 'iPhone 16 128GB Pink',
                brand: 'Apple',
                price: 22990000,
                condition: 'NEW',
                stockHn: 10,
                stockSg: 10,
                version: 1,
                chip: 'A18',
                rom: '128GB'
            }});
            renderAdminTable();
            renderHomeProducts();
            showToast("Đã thêm SKU mới: " + id);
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
        renderHomeProducts();
        renderCatalog();
        renderAdminTable();
        switchScreen('SCR-01');
    </script>
</body>
</html>"""

    # =========================================================================
    # 4. FULL REACT PROJECT SCAFFOLDER (VITE + REACT 18 + TAILWIND)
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
        types_ts = """export interface ScreenSpec {
  id: string;
  name: string;
  path: string;
  purpose: string;
  loading: string;
  empty: string;
  error: string;
  success: string;
}

export interface InvariantRule {
  id: string;
  name: string;
  rule: string;
  enforcement: string;
  violation: string;
}
"""
        with open(os.path.join(types_dir, "index.ts"), "w", encoding="utf-8") as f:
            f.write(types_ts)

        # 7. src/mock/data.ts
        mock_data_ts = f"""import {{ ScreenSpec, InvariantRule }} from '../types';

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
import { SCREENS, INVARIANTS } from './mock/data';

export default function App() {
  const [activeScreen, setActiveScreen] = useState(SCREENS[0]?.id || 'SCR-01');
  const [screenState, setScreenState] = useState<'success' | 'loading' | 'empty' | 'error'>('success');

  const current = SCREENS.find(s => s.id === activeScreen) || SCREENS[0];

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
            <p className="text-xs text-slate-400">PRD 2.3 Screen State Flows • React 18 + Vite</p>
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
              {sc.id} {sc.name}
            </button>
          ))}
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6">
        {/* State Controller */}
        <div className="flex items-center justify-between bg-slate-900/60 p-4 rounded-2xl border border-slate-800">
          <div>
            <h2 className="text-sm font-bold text-white">{current.name} ({current.path})</h2>
            <p className="text-xs text-slate-400 mt-0.5">{current.purpose}</p>
          </div>
          <div className="flex items-center gap-2">
            {(['success', 'loading', 'empty', 'error'] as const).map(st => (
              <button
                key={st}
                onClick={() => setScreenState(st)}
                className={`px-3 py-1 rounded-lg text-xs font-semibold capitalize transition ${screenState === st ? 'bg-emerald-600 text-white' : 'bg-slate-800 text-slate-400 hover:text-white'}`}
              >
                {st}
              </button>
            ))}
          </div>
        </div>

        {/* Screen State Content conforming to PRD 2.3 */}
        <div className="p-8 rounded-3xl bg-slate-900/40 border border-slate-800 min-h-[360px] flex items-center justify-center">
          {screenState === 'loading' && (
            <div className="text-center space-y-3">
              <div className="w-12 h-12 mx-auto rounded-xl bg-blue-500/20 text-blue-400 flex items-center justify-center text-xl animate-spin">
                ⏳
              </div>
              <h3 className="font-bold text-white text-sm">Trạng Thái Loading (PRD 2.3)</h3>
              <p className="text-xs text-slate-400 max-w-md">{current.loading}</p>
            </div>
          )}
          {screenState === 'empty' && (
            <div className="text-center space-y-3">
              <div className="w-12 h-12 mx-auto rounded-xl bg-amber-500/20 text-amber-400 flex items-center justify-center text-xl">
                📭
              </div>
              <h3 className="font-bold text-white text-sm">Trạng Thái Empty (PRD 2.3)</h3>
              <p className="text-xs text-slate-400 max-w-md">{current.empty}</p>
            </div>
          )}
          {screenState === 'error' && (
            <div className="text-center space-y-3">
              <div className="w-12 h-12 mx-auto rounded-xl bg-red-500/20 text-red-400 flex items-center justify-center text-xl">
                ⚠️
              </div>
              <h3 className="font-bold text-white text-sm">Trạng Thái Error (PRD 2.3)</h3>
              <p className="text-xs text-red-400 max-w-md">{current.error}</p>
            </div>
          )}
          {screenState === 'success' && (
            <div className="text-center space-y-3">
              <div className="w-12 h-12 mx-auto rounded-xl bg-emerald-500/20 text-emerald-400 flex items-center justify-center text-xl">
                ✅
              </div>
              <h3 className="font-bold text-white text-sm">Trạng Thái Success (PRD 2.3)</h3>
              <p className="text-xs text-emerald-400 max-w-md">{current.success}</p>
            </div>
          )}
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
Tuân thủ toàn bộ 4 trạng thái màn hình theo Mục 2.3 PRD.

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
    # 5. PUBLIC DISPATCHER & LIFECYCLE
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

QUY CHUẨN THIẾT KẾ (DESIGN SYSTEM TOKENS - THEO OPEN-DESIGN):
{design_text or "Theme: Modern High-Density Web Application"}

DANH SÁCH MÀN HÌNH VÀ 4 TRẠNG THÁI GIAO DIỆN (PRD MỤC 2.3 ĐẶC TẢ LUỒNG TRẠNG THÁI MÀN HÌNH):
{scr_txt}

DANH SÁCH USER STORIES (BƯỚC 02 PRD):
{stories_txt}

LUẬT BẤT BIẾN NGHIỆP VỤ (INVARIANTS):
{inv_txt}

TRÍCH ĐOẠN ĐẶC TẢ PRD:
{prd_summary}

{f"GÓP Ý HIỆU CHỈNH TRỰC QUAN (VISUAL FEEDBACK TỪ INSPECTOR): {custom_feedback}" if custom_feedback else ""}

HÃY SINH TOÀN BỘ 1 FILE HTML DUY NHẤT (Single-file Zero-build HTML) DÙNG TAILWIND CSS CDN ĐỂ LÀM ỨNG DỤNG WEB ĐỘC LẬP TUÂN THỦ 100% BẢNG 2.3 PRD:
1. MỖI MÀN HÌNH (SCR-01 .. SCR-06) PHẢI CÓ ĐỦ 4 TRẠNG THÁI RIÊNG BIỆT ĐƯỢC ĐẶC TẢ Ở MỤC 2.3:
   - Trạng thái Loading: Chứa đúng Skeleton/Shimmer tương ứng của màn hình đó.
   - Trạng thái Empty: Chứa đúng thông điệp/hình minh họa rỗng của màn hình đó.
   - Trạng thái Error: Chứa đúng banner cảnh báo lỗi và nút Thử lại của màn hình đó.
   - Trạng thái Success: Giao diện đầy đủ, sống động của màn hình đó.
2. CÓ BỘ CHUYỂN MÀN HÌNH MƯỢT MÀ:
   - Nhấn vào tab SCR-01..SCR-06 chuyển đổi tức thì giữa các view.
   - Cầu nối window.__AISDO_BRIDGE__ nhận sự kiện AISDO_SET_STATE (loading/empty/error/success) để chuyển đổi trạng thái của màn hình đang active.
3. YÊU CẦU KỸ THUẬT:
   - Dùng Tailwind CSS v3: <script src="https://cdn.tailwindcss.com"></script>
   - Dùng FontAwesome 6: <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
   - Bắt đầu bằng <!DOCTYPE html> và kết thúc bằng </html>.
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
