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
import errno
import re
import json
import html
import logging
import secrets
import stat
from contextlib import contextmanager
from typing import Dict, Any, List, Optional

logger = logging.getLogger("aisdo.prototyper")
MAX_PROTOTYPE_HTML_BYTES = 5_000_000


def _json_for_javascript(value: Any) -> str:
    """Serialize data as a JavaScript literal safe for both source and script elements."""
    return (
        json.dumps(value, ensure_ascii=False, allow_nan=False)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


class PrototypeFileTooLargeError(ValueError):
    pass


class UIPrototyper:
    r"""Universal Domain-Agnostic UI Prototype Engine for AISDO Enterprise (Stage 02 Discovery & PRD)."""

    def __init__(self, workspaces_dir: str = "workspaces"):
        self.workspaces_dir = workspaces_dir

    def _safe_project_path(self, project_id: str, *parts: str) -> str:
        if (not isinstance(project_id, str) or not project_id
                or any(not (char.isalnum() or char in "_-") for char in project_id)):
            raise ValueError("Invalid project ID")
        base_dir = os.path.realpath(self.workspaces_dir)
        project_dir = os.path.join(base_dir, project_id)
        if (os.path.islink(project_dir)
                or os.path.commonpath((base_dir, os.path.realpath(project_dir))) != base_dir):
            raise ValueError("Project path must stay inside the workspace root")
        lexical_target = os.path.abspath(os.path.join(project_dir, *parts))
        current = base_dir
        for component in os.path.relpath(lexical_target, base_dir).split(os.sep):
            current = os.path.join(current, component)
            if os.path.islink(current):
                raise ValueError("Prototype paths must not traverse workspace symlinks")
        target = os.path.realpath(lexical_target)
        try:
            contained = os.path.commonpath((project_dir, target)) == project_dir
        except ValueError:
            contained = False
        if not contained:
            raise ValueError("Prototype path must stay inside the project workspace")
        return target

    def _read_project_file(self, project_id: str, *parts: str, max_bytes: int = MAX_PROTOTYPE_HTML_BYTES) -> str:
        if not parts or any(
            not isinstance(part, str) or not part or part in (".", "..")
            or "/" in part or "\\" in part or "\x00" in part
            for part in parts
        ):
            raise ValueError("Invalid project file path")
        self._safe_project_path(project_id, *parts)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        parent_fd = None
        try:
            base_dir = os.path.realpath(self.workspaces_dir)
            if os.open in getattr(os, "supports_dir_fd", set()) and hasattr(os, "O_DIRECTORY"):
                directory_flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0)
                parent_fd = os.open(base_dir, directory_flags)
                for component in (project_id, *parts[:-1]):
                    next_fd = os.open(component, directory_flags, dir_fd=parent_fd)
                    os.close(parent_fd)
                    parent_fd = next_fd
                fd = os.open(parts[-1], flags, dir_fd=parent_fd)
            else:
                # Linux uses the descriptor-relative path above. On platforms
                # without dir_fd support, recheck all components immediately
                # before opening while retaining O_NOFOLLOW for the final file.
                target_path = self._safe_project_path(project_id, *parts)
                fd = os.open(target_path, flags)
        except OSError as exc:
            if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                raise ValueError("Project file path must not traverse symlinks") from exc
            raise
        finally:
            if parent_fd is not None:
                os.close(parent_fd)
        with os.fdopen(fd, "rb") as source:
            file_stat = os.fstat(source.fileno())
            if not stat.S_ISREG(file_stat.st_mode):
                raise ValueError("Project file must be a regular file")
            if file_stat.st_size > max_bytes:
                raise PrototypeFileTooLargeError(f"Project file exceeds the {max_bytes}-byte limit")
            raw = source.read(max_bytes + 1)
            if len(raw) > max_bytes:
                raise PrototypeFileTooLargeError(f"Project file exceeds the {max_bytes}-byte limit")
        return raw.decode("utf-8", errors="replace")

    def _ensure_project_directory(self, project_id: str, *parts: str) -> str:
        """Create a project directory by descriptor so a swapped symlink is never traversed."""
        self._safe_project_path(project_id, *parts)
        if any(not part or part in (".", "..") or "/" in part or "\\" in part or "\x00" in part for part in parts):
            raise ValueError("Invalid project directory path")
        base_dir = os.path.realpath(self.workspaces_dir)
        if os.open in getattr(os, "supports_dir_fd", set()) and hasattr(os, "O_DIRECTORY"):
            flags = os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0)
            current_fd = os.open(base_dir, flags)
            try:
                for component in (project_id, *parts):
                    try:
                        next_fd = os.open(component, flags, dir_fd=current_fd)
                    except FileNotFoundError:
                        try:
                            os.mkdir(component, 0o700, dir_fd=current_fd)
                        except FileExistsError:
                            pass
                        next_fd = os.open(component, flags, dir_fd=current_fd)
                    os.close(current_fd)
                    current_fd = next_fd
            finally:
                os.close(current_fd)
        else:
            target = self._safe_project_path(project_id, *parts)
            os.makedirs(target, exist_ok=True)
        return self._safe_project_path(project_id, *parts)

    @contextmanager
    def _open_project_file_for_write(self, project_id: str, *parts: str):
        """Stage project output and atomically replace the destination after writing."""
        if not parts or any(
            not isinstance(part, str) or not part or part in (".", "..")
            or "/" in part or "\\" in part or "\x00" in part
            for part in parts
        ):
            raise ValueError("Invalid project file path")
        self._safe_project_path(project_id, *parts)

        base_dir = os.path.realpath(self.workspaces_dir)
        dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        file_flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        if os.open in getattr(os, "supports_dir_fd", set()) and hasattr(os, "O_DIRECTORY"):
            parent_fd = os.open(base_dir, dir_flags)
            try:
                for component in (project_id, *parts[:-1]):
                    try:
                        next_fd = os.open(component, dir_flags, dir_fd=parent_fd)
                    except FileNotFoundError:
                        try:
                            os.mkdir(component, 0o700, dir_fd=parent_fd)
                        except FileExistsError:
                            pass
                        next_fd = os.open(component, dir_flags, dir_fd=parent_fd)
                    os.close(parent_fd)
                    parent_fd = next_fd
                try:
                    existing = os.stat(parts[-1], dir_fd=parent_fd, follow_symlinks=False)
                except FileNotFoundError:
                    existing = None
                if existing is not None and (
                    not stat.S_ISREG(existing.st_mode) or existing.st_nlink > 1
                ):
                    raise ValueError("Project output must be a regular, unlinked file")
                temp_leaf = f".aisdo-write-{secrets.token_hex(16)}.tmp"
                fd = os.open(temp_leaf, file_flags, 0o600, dir_fd=parent_fd)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as output:
                        yield output
                        output.flush()
                        os.fsync(output.fileno())
                    os.replace(temp_leaf, parts[-1], src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
                finally:
                    try:
                        os.unlink(temp_leaf, dir_fd=parent_fd)
                    except FileNotFoundError:
                        pass
            finally:
                os.close(parent_fd)
        else:
            target = self._safe_project_path(project_id, *parts)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            target = self._safe_project_path(project_id, *parts)
            if os.path.lexists(target):
                existing = os.lstat(target)
                if not stat.S_ISREG(existing.st_mode) or existing.st_nlink > 1:
                    raise ValueError("Project output must be a regular, unlinked file")
            temp_path = target + f".aisdo-write-{secrets.token_hex(16)}.tmp"
            fd = os.open(temp_path, file_flags, 0o600)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    yield output
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temp_path, target)
            finally:
                try:
                    os.unlink(temp_path)
                except FileNotFoundError:
                    pass

    def get_prototype_dir(self, project_id: str) -> str:
        return self._ensure_project_directory(project_id, "docs", "prototype")

    def get_prototype_file_path(self, project_id: str) -> str:
        prototype_dir = self.get_prototype_dir(project_id)
        candidate = os.path.join(prototype_dir, "index.html")
        if os.path.islink(candidate):
            raise ValueError("Prototype file must not be a symlink")
        return self._safe_project_path(project_id, "docs", "prototype", "index.html")

    def read_prototype_file(self, project_id: str) -> str:
        """Read a bounded regular prototype file without following a final symlink."""
        self.get_prototype_file_path(project_id)
        return self._read_project_file(project_id, "docs", "prototype", "index.html")

    def get_frontend_dir(self, project_id: str) -> str:
        return self._ensure_project_directory(project_id, "frontend")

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
        docs_dir = self._ensure_project_directory(project_id, "docs")
        design_path = self._safe_project_path(project_id, "docs", "DESIGN.md")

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
                with self._open_project_file_for_write(project_id, "docs", "DESIGN.md") as f:
                    f.write(design_md_content)
            except Exception as e:
                logger.warning(f"[UIPrototyper] Could not write DESIGN.md ({type(e).__name__})")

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

    def extract_prd_structure(self, prd_content: str, project_name: str, project_idea: str, project_id: str = "") -> Dict[str, Any]:
        """Extracts User Stories, Domain Invariants, Screen Flows, Personas and Entities from ANY PRD or SQLite DB."""
        if project_id:
            try:
                from app.storage import project_storage
                db_items = project_storage.get_spec_items(project_id)
                if db_items:
                    from app.spec_registry import items_to_prototype_spec
                    proto = items_to_prototype_spec(db_items)
                    domain = self.detect_domain(project_name, project_idea, prd_content)
                    return {
                        "domain": domain,
                        "project_name": project_name,
                        "project_idea": project_idea,
                        "stories": proto["stories"],
                        "invariants": proto["invariants"],
                        "screens": proto["screens"],
                        "entities": ["Product", "Variant", "Lead", "AuditLog"],
                        "design_tokens": {}
                    }
            except Exception as _e:
                logger.warning(f"[UIPrototyper] Failed reading DB spec items ({type(_e).__name__})")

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
                name_raw = re.sub(r"<br/?>.*", "", cols[1], flags=re.I).strip()
                name_raw = re.sub(r"\*\*", "", name_raw).strip()
                m_path = re.search(r"\((/[^)]*)\)", name_raw)
                path = m_path.group(1).strip() if m_path else "/"
                name_clean = re.sub(r"\s*\([^\)]*\)", "", name_raw)
                name_clean = re.sub(r"[`\*]", "", name_clean).strip()
                name = name_clean or name_raw
                purpose = cols[2]
                loading = cols[3]
                empty = cols[4]
                error = cols[5]
                success = cols[6] if len(cols) > 6 else ""
            else:
                # 6-column format: ID & Name in col 0
                name_part = re.sub(r".*SCR-\d{2}[:\s-]*", "", col0_clean).strip()
                name_part = re.sub(r"\s*\([^\)]*\)", "", name_part)
                name_part = re.sub(r"[`\*]", "", name_part).strip()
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
                <div class="space-y-8">
                    <!-- Hero Showcase Banner -->
                    <div class="relative overflow-hidden rounded-3xl bg-gradient-to-r from-blue-950 via-slate-900 to-indigo-950 border border-blue-500/30 p-8 lg:p-12 shadow-2xl">
                        <div class="grid grid-cols-1 lg:grid-cols-2 gap-8 items-center relative z-10">
                            <div class="space-y-5">
                                <div class="flex flex-wrap items-center gap-2">
                                    <span class="px-3 py-1 text-[11px] font-bold uppercase rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/40 flex items-center gap-1.5">
                                        <i class="fa-solid fa-bolt text-amber-400"></i> Flash Sale O2O • Hạn 24H
                                    </span>
                                    <span class="px-3 py-1 text-[11px] font-semibold rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                                        Chính Hãng VN/A
                                    </span>
                                </div>
                                <h2 class="text-3xl lg:text-4xl font-extrabold text-white tracking-tight leading-tight">
                                    iPhone 15 Pro Max <span class="bg-gradient-to-r from-blue-400 to-indigo-300 bg-clip-text text-transparent">Titan Tự Nhiên</span>
                                </h2>
                                <p class="text-xs lg:text-sm text-slate-300 leading-relaxed max-w-lg">
                                    Chip A17 Pro tiến trình 3nm đột phá, khung titan cấp hàng không vũ trụ siêu nhẹ, hệ thống camera tele tiềm vọng 5x đỉnh cao. Trải nghiệm trực tiếp tại quầy — giữ máy không cần cọc trước.
                                </p>
                                <div class="flex items-baseline gap-3 pt-1">
                                    <span class="text-3xl font-extrabold text-blue-400 tracking-tight">29.490.000 ₫</span>
                                    <span class="text-sm text-slate-400 line-through">34.990.000 ₫</span>
                                    <span class="px-2 py-0.5 rounded-lg bg-red-500/20 text-red-400 text-xs font-bold">-15%</span>
                                </div>
                                <div class="flex flex-wrap items-center gap-3 pt-2">
                                    <button onclick="openPDP('IP15PM-256-NAT')" class="px-6 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl text-xs font-bold shadow-lg shadow-blue-600/30 transition flex items-center gap-2">
                                        <i class="fa-solid fa-store"></i> Xem Chi Tiết & Giữ Máy
                                    </button>
                                    <button onclick="switchScreen('SCR-02')" class="px-5 py-3 bg-slate-900/80 hover:bg-slate-800 text-slate-300 rounded-xl text-xs font-semibold transition border border-slate-700">
                                        Khám Phá Toàn Bộ Danh Mục →
                                    </button>
                                </div>
                            </div>
                            <div class="relative flex items-center justify-center">
                                <div class="absolute inset-0 bg-blue-500/10 rounded-full blur-3xl"></div>
                                <img src="https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=700&q=80" alt="iPhone 15 Pro Max" class="relative z-10 max-h-80 object-contain filter drop-shadow-2xl hover:scale-105 transition-transform duration-500">
                            </div>
                        </div>
                    </div>

                    <!-- Trust Badges Bar -->
                    <div class="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
                        <div class="p-4 rounded-2xl bg-slate-900/40 border border-white/[0.06] flex items-center gap-3">
                            <div class="w-10 h-10 rounded-xl bg-blue-500/10 text-blue-400 flex items-center justify-center text-lg flex-shrink-0"><i class="fa-solid fa-shield-check"></i></div>
                            <div><div class="font-bold text-white">Chính Hãng 100%</div><div class="text-[11px] text-slate-400">Bảo hành 12 tháng 1 đổi 1</div></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/40 border border-white/[0.06] flex items-center gap-3">
                            <div class="w-10 h-10 rounded-xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center text-lg flex-shrink-0"><i class="fa-solid fa-truck-fast"></i></div>
                            <div><div class="font-bold text-white">Giao Ngay 1 Giờ</div><div class="text-[11px] text-slate-400">Nội thành Hà Nội & TP.HCM</div></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/40 border border-white/[0.06] flex items-center gap-3">
                            <div class="w-10 h-10 rounded-xl bg-amber-500/10 text-amber-400 flex items-center justify-center text-lg flex-shrink-0"><i class="fa-solid fa-hand-holding-dollar"></i></div>
                            <div><div class="font-bold text-white">Giữ Giá 24H (O2O)</div><div class="text-[11px] text-slate-400">Không cọc, trải nghiệm tại quầy</div></div>
                        </div>
                        <div class="p-4 rounded-2xl bg-slate-900/40 border border-white/[0.06] flex items-center gap-3">
                            <div class="w-10 h-10 rounded-xl bg-purple-500/10 text-purple-400 flex items-center justify-center text-lg flex-shrink-0"><i class="fa-solid fa-arrows-rotate"></i></div>
                            <div><div class="font-bold text-white">Thu Cũ Đổi Mới</div><div class="text-[11px] text-slate-400">Trợ giá lên đến 2.000.000 ₫</div></div>
                        </div>
                    </div>

                    <!-- Top Selling Showcase Grid -->
                    <div class="space-y-4">
                        <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                            <div>
                                <h3 class="font-bold text-white text-base flex items-center gap-2">
                                    <i class="fa-solid fa-fire text-amber-500"></i> Top Điện Thoại Bán Chạy Nhất (Showcase Featured)
                                </h3>
                                <p class="text-xs text-slate-400">Cập nhật theo doanh số thời gian thực tại các showroom Tuzy</p>
                            </div>
                            <button onclick="switchScreen('SCR-02')" class="text-xs text-blue-400 hover:text-blue-300 font-semibold flex items-center gap-1">
                                Xem tất cả danh mục <i class="fa-solid fa-arrow-right text-[10px]"></i>
                            </button>
                        </div>
                        <div id="homeProductGrid" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
                            <!-- Rendered dynamically by JavaScript -->
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-02":
                return f"""
                <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
                    <!-- Faceted Filter Sidebar (US02) -->
                    <div class="p-5 rounded-2xl bg-slate-900/50 backdrop-blur-md border border-white/[0.08] space-y-5 h-fit shadow-xl">
                        <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                            <h3 class="font-bold text-white text-sm flex items-center gap-2">
                                <i class="fa-solid fa-sliders text-blue-400"></i> Bộ Lọc Đa Tiêu Chí (US02)
                            </h3>
                            <button onclick="resetFilters()" class="text-[11px] text-blue-400 hover:underline font-medium">Đặt lại</button>
                        </div>
                        <div>
                            <label class="block text-slate-300 font-semibold mb-1.5 text-xs">Tìm kiếm không dấu (US01):</label>
                            <div class="relative">
                                <i class="fa-solid fa-magnifying-glass absolute left-3 top-2.5 text-slate-500 text-xs"></i>
                                <input id="searchInput" type="text" oninput="applyFilters()" placeholder="Nhập 'ip 15 prm', 's24'..." class="w-full bg-slate-950 border border-slate-800 rounded-xl pl-8 pr-3 py-2 text-xs text-white focus:outline-none focus:border-blue-500">
                            </div>
                        </div>
                        <div>
                            <label class="block text-slate-300 font-semibold mb-2 text-xs">Hãng Sản Xuất:</label>
                            <div class="space-y-1.5 text-xs">
                                <label class="flex items-center justify-between text-slate-300 cursor-pointer hover:text-white"><span class="flex items-center gap-2"><input type="checkbox" name="brand" value="Apple" onchange="applyFilters()" checked class="rounded border-slate-700 text-blue-600"> Apple (iPhone)</span><span class="text-[10px] text-slate-500">8 mẫu</span></label>
                                <label class="flex items-center justify-between text-slate-300 cursor-pointer hover:text-white"><span class="flex items-center gap-2"><input type="checkbox" name="brand" value="Samsung" onchange="applyFilters()" checked class="rounded border-slate-700 text-blue-600"> Samsung (Galaxy)</span><span class="text-[10px] text-slate-500">6 mẫu</span></label>
                                <label class="flex items-center justify-between text-slate-300 cursor-pointer hover:text-white"><span class="flex items-center gap-2"><input type="checkbox" name="brand" value="Xiaomi" onchange="applyFilters()" checked class="rounded border-slate-700 text-blue-600"> Xiaomi</span><span class="text-[10px] text-slate-500">4 mẫu</span></label>
                            </div>
                        </div>
                        <div>
                            <label class="block text-slate-300 font-semibold mb-2 text-xs">Dung Lượng Bộ Nhớ (ROM):</label>
                            <div class="flex flex-wrap gap-1.5 text-xs">
                                <button onclick="filterRom('ALL', this)" class="rom-filter-btn px-2.5 py-1 rounded-lg bg-blue-600 text-white text-[11px] font-semibold">Tất cả</button>
                                <button onclick="filterRom('128GB', this)" class="rom-filter-btn px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 text-[11px] hover:text-white">128GB</button>
                                <button onclick="filterRom('256GB', this)" class="rom-filter-btn px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 text-[11px] hover:text-white">256GB</button>
                                <button onclick="filterRom('512GB', this)" class="rom-filter-btn px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 text-[11px] hover:text-white">512GB</button>
                            </div>
                        </div>
                        <div>
                            <label class="block text-slate-300 font-semibold mb-2 text-xs">Khoảng Giá:</label>
                            <div class="space-y-1.5 text-xs text-slate-300">
                                <label class="flex items-center gap-2 cursor-pointer"><input type="radio" name="priceRange" value="ALL" onchange="applyFilters()" checked class="text-blue-600"> Tất cả phân khúc</label>
                                <label class="flex items-center gap-2 cursor-pointer"><input type="radio" name="priceRange" value="UNDER_20" onchange="applyFilters()" class="text-blue-600"> Dưới 20 triệu</label>
                                <label class="flex items-center gap-2 cursor-pointer"><input type="radio" name="priceRange" value="OVER_20" onchange="applyFilters()" class="text-blue-600"> Trên 20 triệu (Cao cấp)</label>
                            </div>
                        </div>
                    </div>

                    <!-- Products Grid -->
                    <div class="lg:col-span-3 space-y-4">
                        <div class="flex items-center justify-between bg-slate-900/40 p-3 rounded-xl border border-white/[0.06]">
                            <div class="text-xs text-slate-300">Hiển thị <span id="filteredCount" class="font-bold text-blue-400">4</span> mẫu máy phù hợp</div>
                            <div class="flex items-center gap-2 text-xs text-slate-400">
                                <span>Sắp xếp:</span>
                                <select onchange="sortProducts(this.value)" class="bg-slate-950 border border-slate-800 text-white rounded-lg px-2.5 py-1 text-xs focus:outline-none">
                                    <option value="featured">Phổ biến nhất</option>
                                    <option value="price_asc">Giá tăng dần</option>
                                    <option value="price_desc">Giá giảm dần</option>
                                </select>
                            </div>
                        </div>
                        <div id="catalogGrid" class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-5">
                            <!-- Rendered dynamically by JavaScript -->
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-03":
                return f"""
                <div class="p-6 lg:p-8 rounded-3xl bg-slate-900/40 backdrop-blur-xl border border-white/[0.08] space-y-8 shadow-2xl">
                    <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
                        <!-- Product Gallery (4 cols) -->
                        <div class="lg:col-span-5 space-y-4">
                            <div class="h-96 rounded-3xl bg-gradient-to-b from-slate-950 to-slate-900 border border-white/[0.08] overflow-hidden flex items-center justify-center p-6 shadow-2xl relative">
                                <img id="pdpMainImg" src="https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=800&q=80" alt="Phone" class="h-full object-contain filter drop-shadow-2xl transition-all duration-300">
                                <div class="absolute top-4 left-4 flex gap-2">
                                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-blue-500/20 text-blue-400 border border-blue-500/30">Mới 100% Nguyên Seal</span>
                                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">VN/A Chính Hãng</span>
                                </div>
                            </div>
                            <div class="grid grid-cols-4 gap-3">
                                <button onclick="changePdpImg('https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=800&q=80', this)" class="pdp-thumb border-2 border-blue-500 rounded-xl h-20 bg-slate-950 p-1 flex items-center justify-center overflow-hidden transition"><img src="https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=200&q=80" class="h-full object-contain"></button>
                                <button onclick="changePdpImg('https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=800&q=80', this)" class="pdp-thumb border border-slate-800 rounded-xl h-20 bg-slate-950 p-1 flex items-center justify-center overflow-hidden transition"><img src="https://images.unsplash.com/photo-1510557880182-3d4d3cba35a5?auto=format&fit=crop&w=200&q=80" class="h-full object-contain"></button>
                                <button onclick="changePdpImg('https://images.unsplash.com/photo-1591337676887-a217a6970a8a?auto=format&fit=crop&w=800&q=80', this)" class="pdp-thumb border border-slate-800 rounded-xl h-20 bg-slate-950 p-1 flex items-center justify-center overflow-hidden transition"><img src="https://images.unsplash.com/photo-1591337676887-a217a6970a8a?auto=format&fit=crop&w=200&q=80" class="h-full object-contain"></button>
                                <button onclick="changePdpImg('https://images.unsplash.com/photo-1592750475338-74b7b21085ab?auto=format&fit=crop&w=800&q=80', this)" class="pdp-thumb border border-slate-800 rounded-xl h-20 bg-slate-950 p-1 flex items-center justify-center overflow-hidden transition"><img src="https://images.unsplash.com/photo-1592750475338-74b7b21085ab?auto=format&fit=crop&w=200&q=80" class="h-full object-contain"></button>
                            </div>
                        </div>

                        <!-- Variant Selectors & Lead CTA (7 cols) -->
                        <div class="lg:col-span-7 space-y-6">
                            <div>
                                <div class="flex items-center gap-2 text-xs text-slate-400">
                                    <span>Thương hiệu: <strong class="text-white">Apple</strong></span>
                                    <span>•</span>
                                    <span>SKU: <span id="pdpSku" class="font-mono text-blue-400 font-bold">IP15PM-256-NAT</span></span>
                                </div>
                                <h2 id="pdpName" class="text-2xl lg:text-3xl font-extrabold text-white tracking-tight mt-1">iPhone 15 Pro Max 256GB Titan Tự Nhiên</h2>
                                <div class="flex items-center gap-3 mt-2 text-xs">
                                    <div class="flex items-center text-amber-400 gap-1 font-bold">
                                        <i class="fa-solid fa-star"></i><i class="fa-solid fa-star"></i><i class="fa-solid fa-star"></i><i class="fa-solid fa-star"></i><i class="fa-solid fa-star"></i>
                                        <span class="text-white ml-1">4.9</span>
                                    </div>
                                    <span class="text-slate-500">•</span>
                                    <span class="text-slate-400">142 đánh giá xác thực</span>
                                    <span class="text-slate-500">•</span>
                                    <span class="text-emerald-400 font-semibold">Đã bán 580+ máy</span>
                                </div>
                            </div>

                            <div class="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 flex items-baseline justify-between">
                                <div>
                                    <div class="text-[11px] text-slate-400">Giá Niêm Yết Đã Bao Gồm VAT:</div>
                                    <div id="pdpPrice" class="text-3xl font-extrabold text-blue-400 tracking-tight">29.490.000 ₫</div>
                                </div>
                                <div class="text-right">
                                    <div class="text-xs text-slate-400 line-through">34.990.000 ₫</div>
                                    <div class="text-[11px] text-red-400 font-bold">Tiết kiệm 5.500.000 ₫ (-15%)</div>
                                </div>
                            </div>

                            <!-- Color Selector (Swatches with active indicator) -->
                            <div class="space-y-2">
                                <label class="block text-xs font-semibold text-slate-300">Màu Sắc Phiên Bản (Color Swatch):</label>
                                <div class="flex items-center gap-3">
                                    <button onclick="selectVariantColor('Titan Tự Nhiên', '#9A958D', this)" class="color-swatch ring-2 ring-blue-500 ring-offset-2 ring-offset-slate-950 w-8 h-8 rounded-full border-2 border-slate-900 shadow transition-transform hover:scale-110" style="background-color: #9A958D;" title="Titan Tự Nhiên"></button>
                                    <button onclick="selectVariantColor('Titan Xanh', '#3B4454', this)" class="color-swatch w-8 h-8 rounded-full border-2 border-slate-900 shadow transition-transform hover:scale-110" style="background-color: #3B4454;" title="Titan Xanh"></button>
                                    <button onclick="selectVariantColor('Titan Đen', '#363638', this)" class="color-swatch w-8 h-8 rounded-full border-2 border-slate-900 shadow transition-transform hover:scale-110" style="background-color: #363638;" title="Titan Đen"></button>
                                    <button onclick="selectVariantColor('Titan Trắng', '#E3E4E5', this)" class="color-swatch w-8 h-8 rounded-full border-2 border-slate-900 shadow transition-transform hover:scale-110" style="background-color: #E3E4E5;" title="Titan Trắng"></button>
                                    <span id="activeColorLabel" class="text-xs text-slate-300 font-bold ml-2">Titan Tự Nhiên</span>
                                </div>
                            </div>

                            <!-- Capacity Selector -->
                            <div class="space-y-2">
                                <label class="block text-xs font-semibold text-slate-300">Dung Lượng Bộ Nhớ Trong (ROM):</label>
                                <div class="flex flex-wrap gap-3">
                                    <button onclick="selectVariantRom('256GB', 29490000, this)" class="rom-pill px-4 py-2.5 rounded-xl border-2 border-blue-500 bg-blue-500/20 text-xs font-bold text-white transition text-left">256GB <span class="block text-[10px] text-blue-300 font-normal">29.490.000 ₫</span></button>
                                    <button onclick="selectVariantRom('512GB', 34490000, this)" class="rom-pill px-4 py-2.5 rounded-xl border border-slate-800 bg-slate-950 text-xs font-semibold text-slate-400 hover:text-white transition text-left">512GB <span class="block text-[10px] text-slate-500 font-normal">34.490.000 ₫</span></button>
                                    <button onclick="selectVariantRom('1TB', 40490000, this)" class="rom-pill px-4 py-2.5 rounded-xl border border-slate-800 bg-slate-950 text-xs font-semibold text-slate-400 hover:text-white transition text-left">1TB <span class="block text-[10px] text-slate-500 font-normal">40.490.000 ₫</span></button>
                                </div>
                            </div>

                            <!-- Store Stock Status (US08) -->
                            <div class="p-3.5 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2 text-xs">
                                <div class="text-slate-300 font-semibold flex items-center gap-1.5"><i class="fa-solid fa-location-dot text-red-400"></i> Trạng thái sẵn hàng tại showroom Tuzy (US08):</div>
                                <div class="flex items-center justify-between"><span class="text-slate-300">Showroom 1: 182 Cầu Giấy, Hà Nội</span><span class="text-emerald-400 font-bold flex items-center gap-1"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span> Còn 12 máy</span></div>
                                <div class="flex items-center justify-between"><span class="text-slate-300">Showroom 2: 92 Nguyễn Trãi, Quận 1, TP.HCM</span><span class="text-emerald-400 font-bold flex items-center gap-1"><span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span> Còn 18 máy</span></div>
                            </div>

                            <!-- O2O Lead CTA Button (US04) -->
                            <div class="pt-2 flex flex-wrap gap-3">
                                <button onclick="openModalO2O()" class="flex-1 py-3.5 bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl text-sm font-bold shadow-xl shadow-blue-600/30 transition flex items-center justify-center gap-2">
                                    <i class="fa-solid fa-store"></i> Giữ Hàng Tại Shop (Không Cọc Tiền)
                                </button>
                                <button onclick="addToCompare('IP15PM-256-NAT')" class="px-5 py-3.5 bg-slate-950 hover:bg-slate-800 text-slate-300 rounded-xl text-xs font-semibold border border-slate-800 transition flex items-center gap-2">
                                    <i class="fa-solid fa-code-compare"></i> Thêm So Sánh
                                </button>
                            </div>
                        </div>
                    </div>

                    <!-- 8 Module Specs Sheet (AC-03.1) -->
                    <div class="border-t border-slate-800 pt-6 space-y-4">
                        <div class="flex items-center justify-between">
                            <h3 class="font-bold text-white text-base flex items-center gap-2">
                                <i class="fa-solid fa-microchip text-blue-400"></i> Bảng Thông Số Kỹ Thuật 8 Module Bắt Buộc (AC-03.1)
                            </h3>
                            <span class="text-xs text-slate-400">Đầy đủ 8 trường kỹ thuật</span>
                        </div>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-3.5 text-xs">
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-display text-blue-400"></i> 1. Màn hình:</span><span class="font-semibold text-white">OLED 6.7" Super Retina XDR 120Hz</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-microchip text-purple-400"></i> 2. Vi xử lý (Chipset):</span><span class="font-semibold text-white">Apple A17 Pro (3nm GPU 6 lõi)</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-memory text-emerald-400"></i> 3. Bộ nhớ RAM:</span><span class="font-semibold text-white">8GB Unified Memory</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-hard-drive text-amber-400"></i> 4. Bộ nhớ trong (ROM):</span><span class="font-semibold text-white">256GB / 512GB / 1TB</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-camera text-red-400"></i> 5. Camera sau:</span><span class="font-semibold text-white">48MP Chính + 12MP Tele 5x + 12MP Ultra-wide</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-video text-teal-400"></i> 6. Camera trước:</span><span class="font-semibold text-white">12MP TrueDepth Autofocus</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-solid fa-battery-full text-green-400"></i> 7. Pin & Sạc:</span><span class="font-semibold text-white">4.422 mAh, Sạc nhanh Type-C 27W</span></div>
                            <div class="p-3.5 rounded-xl bg-slate-950 border border-slate-800 flex justify-between items-center"><span class="text-slate-400 flex items-center gap-2"><i class="fa-brands fa-apple text-slate-300"></i> 8. Hệ điều hành & Thẩm mỹ:</span><span class="font-semibold text-white">iOS 17, New 100% Nguyên Seal</span></div>
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-04":
                return f"""
                <div class="space-y-6">
                    <div class="p-6 rounded-3xl bg-slate-900/40 backdrop-blur-xl border border-white/[0.08] shadow-2xl">
                        <div class="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-5">
                            <div>
                                <div class="flex items-center gap-2">
                                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-blue-500/20 text-blue-400 border border-blue-500/30">MÀN HÌNH CHÍNH THỨC US04 & INV-03</span>
                                    <span class="px-2.5 py-1 rounded-full text-[10px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">O2O ZERO-DEPOSIT</span>
                                </div>
                                <h3 class="text-xl font-bold text-white mt-1.5 flex items-center gap-2">
                                    <i class="fa-solid fa-store text-blue-400"></i> Quy Trình Đặt Giữ Hàng Showroom 24H (Lead Capture)
                                </h3>
                                <p class="text-xs text-slate-400">Khách hàng giữ máy tại showroom không cần cọc tiền, cam kết giữ nguyên giá niêm yết trong 24 giờ</p>
                            </div>
                            <div class="flex items-center gap-2">
                                <button onclick="openModalO2O()" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition flex items-center gap-1.5 shadow-md shadow-blue-500/20">
                                    <i class="fa-solid fa-up-right-from-square"></i> Mở Popup Modal
                                </button>
                            </div>
                        </div>

                        <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 pt-6">
                            <!-- Left: Form Đặt Giữ -->
                            <div class="lg:col-span-7 space-y-4">
                                <div class="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 space-y-2">
                                    <div class="text-[11px] text-slate-400 font-semibold uppercase">Thiết Bị Đang Giữ Chỗ:</div>
                                    <div class="flex items-center gap-3">
                                        <img src="https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=120&q=80" class="w-12 h-12 object-contain rounded-xl bg-slate-900 p-1 border border-slate-800">
                                        <div>
                                            <div class="text-sm font-bold text-white">iPhone 15 Pro Max 256GB - Titan Tự Nhiên</div>
                                            <div class="text-xs text-blue-400 font-mono font-bold">29.490.000 ₫ • SKU: IP15PM-256-NAT</div>
                                        </div>
                                    </div>
                                </div>

                                <form onsubmit="submitO2OLeadDirect(event)" class="space-y-4 text-xs">
                                    <input type="text" name="honeypot" style="display:none !important;" tabindex="-1" autocomplete="off">
                                    <div>
                                        <label class="block text-slate-300 font-semibold mb-1">Họ Và Tên Khách Hàng <span class="text-red-400">*</span>:</label>
                                        <input id="o2oDirectName" type="text" required value="Trần Hoàng Long" placeholder="Nhập họ và tên..." class="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500 transition">
                                    </div>
                                    <div>
                                        <label class="block text-slate-300 font-semibold mb-1">Số Điện Thoại Nhận SMS Mã Giữ Chỗ <span class="text-red-400">*</span>:</label>
                                        <input id="o2oDirectPhone" type="tel" required value="0918234567" placeholder="Ví dụ: 0918234567" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500 transition">
                                        <div id="o2oDirectPhoneError" class="hidden text-[11px] text-red-400 mt-1.5 flex items-center gap-1 font-medium">
                                            <i class="fa-solid fa-circle-exclamation"></i> SĐT không đúng định dạng di động Việt Nam (regex ^0(3|5|7|8|9)\\d{{8}}).
                                        </div>
                                        <div class="text-[11px] text-slate-500 mt-1">Định dạng chuẩn: 10 chữ số, đầu số 03, 05, 07, 08, 09 (AC-04.1)</div>
                                    </div>
                                    <div>
                                        <label class="block text-slate-300 font-semibold mb-1">Chi Nhánh Showroom Nhận Máy (US08) <span class="text-red-400">*</span>:</label>
                                        <select id="o2oDirectBranch" class="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-xs text-white focus:outline-none focus:border-blue-500 transition">
                                            <option value="Cầu Giấy">Showroom 1: 182 Cầu Giấy, Hà Nội (Tồn kho: 12 máy khả dụng)</option>
                                            <option value="Quận 1">Showroom 2: 92 Nguyễn Trãi, Quận 1, TP.HCM (Tồn kho: 18 máy khả dụng)</option>
                                        </select>
                                    </div>

                                    <div class="flex items-center gap-3 pt-2">
                                        <button type="submit" id="btnSubmitO2ODirect" class="flex-1 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl font-bold transition shadow-lg shadow-blue-500/25 flex items-center justify-center gap-2">
                                            <i class="fa-solid fa-ticket"></i>
                                            <span>Xác Nhận Giữ Hàng 24h & Sinh Mã TZ</span>
                                        </button>
                                    </div>

                                    <!-- Quick testing presets -->
                                    <div class="pt-2 border-t border-slate-800 flex items-center gap-2 flex-wrap">
                                        <span class="text-[11px] text-slate-500 font-semibold">Test nhanh:</span>
                                        <button type="button" onclick="testO2OPhone('0987654321')" class="px-2.5 py-1 bg-slate-950 hover:bg-slate-800 text-slate-300 rounded-lg text-[10px] border border-slate-800 transition">SĐT Đúng (098...)</button>
                                        <button type="button" onclick="testO2OPhone('0123456789')" class="px-2.5 py-1 bg-slate-950 hover:bg-slate-800 text-slate-300 rounded-lg text-[10px] border border-slate-800 transition">SĐT Sai (012...)</button>
                                        <button type="button" onclick="testO2OSpam()" class="px-2.5 py-1 bg-slate-950 hover:bg-slate-800 text-slate-300 rounded-lg text-[10px] border border-slate-800 transition">Giả lập Bot Spam</button>
                                    </div>
                                </form>
                            </div>

                            <!-- Right: Live Voucher Ticket & Invariants Enforcement -->
                            <div class="lg:col-span-5 space-y-4">
                                <div class="p-5 rounded-2xl bg-gradient-to-b from-blue-950/40 via-slate-950 to-slate-950 border border-blue-500/30 space-y-4 shadow-xl relative overflow-hidden">
                                    <div class="flex items-center justify-between">
                                        <span class="text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-blue-500/20 text-blue-400 border border-blue-500/30 flex items-center gap-1.5">
                                            <span class="w-1.5 h-1.5 rounded-full bg-blue-400 animate-pulse"></span> INV-03 VERIFIED
                                        </span>
                                        <span class="text-[11px] font-mono text-slate-400"><i class="fa-regular fa-clock"></i> 23:59:59</span>
                                    </div>
                                    <div>
                                        <div class="text-[11px] text-slate-400">Mã Đặt Giữ Chỗ (Unique O2O Code):</div>
                                        <div id="voucherCodeDirect" class="text-3xl font-extrabold font-mono text-emerald-400 tracking-wider mt-1">TZ-849201</div>
                                    </div>
                                    <div class="space-y-2 text-xs border-t border-slate-800/80 pt-3 text-slate-300">
                                        <div class="flex justify-between"><span class="text-slate-400">Khách hàng:</span> <span id="voucherNameDirect" class="font-semibold text-white">Trần Hoàng Long</span></div>
                                        <div class="flex justify-between"><span class="text-slate-400">Số điện thoại:</span> <span id="voucherPhoneDirect" class="font-mono font-semibold text-white">0918 234 567</span></div>
                                        <div class="flex justify-between"><span class="text-slate-400">Chi nhánh nhận máy:</span> <span id="voucherBranchDirect" class="font-semibold text-white">182 Cầu Giấy, Hà Nội</span></div>
                                        <div class="flex justify-between"><span class="text-slate-400">Giá cam kết (INV-01):</span> <span class="font-bold text-blue-400">29.490.000 ₫</span></div>
                                        <div class="flex justify-between"><span class="text-slate-400">Trạng thái:</span> <span class="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 font-bold text-[10px]">ĐÃ XÁC NHẬN GIỮ HÀNG</span></div>
                                    </div>
                                    <div class="pt-2">
                                        <button onclick="copyVoucherCode()" class="w-full py-2 bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white rounded-xl text-xs font-semibold border border-slate-800 transition flex items-center justify-center gap-1.5">
                                            <i class="fa-regular fa-copy"></i> Sao Chép Mã Giữ Chỗ
                                        </button>
                                    </div>
                                </div>

                                <div class="p-4 rounded-2xl bg-slate-950/60 border border-slate-800 space-y-2 text-xs">
                                    <div class="font-bold text-white flex items-center gap-1.5 text-xs">
                                        <i class="fa-solid fa-shield-halved text-blue-400"></i> Ràng Buộc Kỹ Thuật (PRD AC-04)
                                    </div>
                                    <ul class="space-y-1.5 text-[11px] text-slate-400 list-disc list-inside">
                                        <li><strong class="text-slate-300">AC-04.1:</strong> SĐT hợp lệ theo chuẩn viễn thông VN (đầu số 03, 05, 07, 08, 09).</li>
                                        <li><strong class="text-slate-300">AC-04.2:</strong> Rate limit chống spam tối đa 3 lần/10 phút theo SĐT + IP.</li>
                                        <li><strong class="text-slate-300">AC-04.3:</strong> Mã TZ-[0-9A-Z]{{6}} duy nhất, kiểm tra va chạm trước khi cấp.</li>
                                        <li><strong class="text-slate-300">AC-04.4:</strong> Tự động hoàn lại tồn kho nếu quá thời hạn 24 giờ chưa nhận.</li>
                                    </ul>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>"""
            elif scr_id == "SCR-05":
                return f"""
                <div class="space-y-6">
                    <div class="flex flex-wrap items-center justify-between gap-4 p-5 rounded-2xl bg-slate-900/60 border border-white/[0.08] shadow-xl">
                        <div>
                            <h3 class="font-bold text-white text-base flex items-center gap-2">
                                <i class="fa-solid fa-code-compare text-blue-400"></i> So Sánh Thông Số Kỹ Thuật Chuyên Sâu (US05)
                            </h3>
                            <p class="text-xs text-slate-400">Đối chiếu 8 nhóm module kỹ thuật giữa 2-3 thiết bị đầu bảng</p>
                        </div>
                        <label class="flex items-center gap-2.5 text-xs text-slate-200 font-semibold cursor-pointer p-2 rounded-xl bg-slate-950 border border-slate-800 hover:border-slate-700">
                            <input id="diffToggle" type="checkbox" onchange="toggleDiffHighlight(this.checked)" class="rounded text-blue-600 border-slate-700">
                            Chỉ hiển thị các điểm khác biệt cấu hình
                        </label>
                    </div>

                    <div class="overflow-x-auto rounded-3xl border border-white/[0.08] shadow-2xl">
                        <table class="w-full text-left text-xs text-slate-300 border-collapse">
                            <thead class="bg-slate-950 text-white font-bold border-b border-slate-800">
                                <tr>
                                    <th class="p-4 w-1/4">THÔNG SỐ (8 MODULE)</th>
                                    <th class="p-4 w-3/8 text-blue-400 font-extrabold text-sm">
                                        iPhone 15 Pro Max 256GB
                                        <div class="text-xs text-slate-400 font-normal mt-0.5">29.490.000 ₫</div>
                                    </th>
                                    <th class="p-4 w-3/8 text-emerald-400 font-extrabold text-sm">
                                        Samsung Galaxy S24 Ultra 256GB
                                        <div class="text-xs text-slate-400 font-normal mt-0.5">27.990.000 ₫</div>
                                    </th>
                                </tr>
                            </thead>
                            <tbody class="divide-y divide-slate-800/60 bg-slate-900/30">
                                <tr class="diff-row"><td class="p-3.5 font-semibold text-slate-400">1. Màn hình</td><td class="p-3.5">OLED 6.7" Super Retina XDR (120Hz)</td><td class="p-3.5">Dynamic AMOLED 2X 6.8" Quad HD+ (120Hz)</td></tr>
                                <tr class="diff-row"><td class="p-3.5 font-semibold text-slate-400">2. Vi xử lý (Chipset)</td><td class="p-3.5">Apple A17 Pro (3nm, GPU 6 lõi)</td><td class="p-3.5">Snapdragon 8 Gen 3 for Galaxy (4nm)</td></tr>
                                <tr class="diff-row"><td class="p-3.5 font-semibold text-slate-400">3. Bộ nhớ RAM</td><td class="p-3.5">8GB Unified Memory</td><td class="p-3.5">12GB LPDDR5X</td></tr>
                                <tr><td class="p-3.5 font-semibold text-slate-400">4. Bộ nhớ trong (ROM)</td><td class="p-3.5">256GB NVMe</td><td class="p-3.5">256GB UFS 4.0</td></tr>
                                <tr class="diff-row"><td class="p-3.5 font-semibold text-slate-400">5. Camera sau</td><td class="p-3.5">48MP + 12MP Tele 5x + 12MP Ultra-wide</td><td class="p-3.5">200MP + 50MP 5x + 10MP 3x + 12MP Ultra-wide</td></tr>
                                <tr class="diff-row"><td class="p-3.5 font-semibold text-slate-400">6. Pin & Sạc</td><td class="p-3.5">4.422 mAh (Sạc 27W, MagSafe 15W)</td><td class="p-3.5">5.000 mAh (Sạc 45W, Không dây 15W)</td></tr>
                                <tr class="diff-row"><td class="p-3.5 font-semibold text-slate-400">7. Hệ điều hành</td><td class="p-3.5">iOS 17 (Cập nhật 5 năm)</td><td class="p-3.5">One UI 6.1, Android 14 (Hỗ trợ AI 7 năm)</td></tr>
                                <tr><td class="p-3.5 font-semibold text-slate-400">8. Tình trạng máy</td><td class="p-3.5">New 100% Nguyên Seal Hộp</td><td class="p-3.5">New 100% Nguyên Seal Hộp</td></tr>
                            </tbody>
                        </table>
                    </div>
                </div>"""
            elif scr_id == "SCR-06":
                return f"""
                <div class="space-y-6">
                    <div class="flex flex-wrap items-center justify-between gap-4 p-5 rounded-2xl bg-slate-900/60 border border-white/[0.08] shadow-xl">
                        <div>
                            <h3 class="font-bold text-white text-base">Back-office Quản Trị Catalog & Giá Bán (US06 & INV-01)</h3>
                            <p class="text-xs text-slate-400">Kiểm tra giá bán ≥ 10.000 VNĐ (INV-01) và mô phỏng Optimistic Locking OCC (INV-06)</p>
                        </div>
                        <div class="flex items-center gap-2">
                            <button onclick="promptNewSku()" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold shadow transition flex items-center gap-1.5">
                                <i class="fa-solid fa-plus"></i> Thêm Mẫu Máy Mới
                            </button>
                            <button onclick="simulateOccConflictModal()" class="px-3.5 py-2 bg-amber-600/30 hover:bg-amber-600/50 text-amber-300 border border-amber-500/30 rounded-xl text-xs font-semibold transition flex items-center gap-1.5">
                                <i class="fa-solid fa-code-fork"></i> Mô Phỏng Xung Đột 409 OCC
                            </button>
                        </div>
                    </div>

                    <div class="overflow-x-auto rounded-3xl border border-white/[0.08] shadow-2xl">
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
                                <!-- Rendered dynamically by JavaScript -->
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

        spec_json = _json_for_javascript(spec)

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

            screen_id = str(sc.get("id", ""))
            screen_id_html = html.escape(screen_id, quote=True)
            screen_id_js = _json_for_javascript(screen_id)
            tabs_html += f"""
            <button onclick="switchScreen({html.escape(screen_id_js, quote=True)})" id="tab-{screen_id_html}" class="nav-btn {active_cls} px-3 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-white transition whitespace-nowrap flex items-center gap-1.5">
                <i class="{icon} text-xs"></i> {screen_id_html}: {s_name}
            </button>"""

            loading_html = self._render_screen_skeleton(sc.get("loading", ""))
            empty_html = self._render_screen_empty(sc.get("empty", ""), sc.get("name", ""))
            error_html = self._render_screen_error(sc.get("error", ""))
            success_html = self._render_domain_screen_success(sc, spec)

            screens_html += f"""
            <div id="screen-{screen_id_html}" class="screen-view {hidden_cls} space-y-6">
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
                    <span class="font-mono text-xs font-bold text-blue-400">{html.escape(str(inv.get('id', '')))}</span>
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
            {
                id: 'IP15PM-256-NAT',
                name: 'iPhone 15 Pro Max 256GB Titan Tự Nhiên',
                brand: 'Apple',
                price: 29490000,
                oldPrice: 34990000,
                condition: 'NEW',
                stockHn: 12,
                stockSg: 18,
                version: 1,
                chip: 'A17 Pro (3nm)',
                rom: '256GB',
                rating: '4.9',
                reviews: 142,
                image: 'https://images.unsplash.com/photo-1695048133142-1a20484d2569?auto=format&fit=crop&w=600&q=80'
            },
            {
                id: 'S24U-256-GRY',
                name: 'Samsung Galaxy S24 Ultra 256GB Xám Titan',
                brand: 'Samsung',
                price: 27990000,
                oldPrice: 31990000,
                condition: 'NEW',
                stockHn: 8,
                stockSg: 14,
                version: 1,
                chip: 'Snapdragon 8 Gen 3',
                rom: '256GB',
                rating: '4.8',
                reviews: 98,
                image: 'https://images.unsplash.com/photo-1610945265064-0e34e5519bbf?auto=format&fit=crop&w=600&q=80'
            },
            {
                id: 'MI14-256-BLK',
                name: 'Xiaomi 14 256GB Đen Nguyên Seal Hộp',
                brand: 'Xiaomi',
                price: 18990000,
                oldPrice: 22990000,
                condition: 'NEW',
                stockHn: 5,
                stockSg: 7,
                version: 1,
                chip: 'Snapdragon 8 Gen 3',
                rom: '256GB',
                rating: '4.7',
                reviews: 64,
                image: 'https://images.unsplash.com/photo-1598327105666-5b89351aff97?auto=format&fit=crop&w=600&q=80'
            },
            {
                id: 'IP14PM-128-PUR',
                name: 'iPhone 14 Pro Max 128GB Tím Like-new 99%',
                brand: 'Apple',
                price: 20490000,
                oldPrice: 25490000,
                condition: '99%',
                stockHn: 3,
                stockSg: 5,
                version: 1,
                chip: 'A16 Bionic',
                rom: '128GB',
                rating: '4.9',
                reviews: 110,
                image: 'https://images.unsplash.com/photo-1663499482523-1c0c1bae4ce1?auto=format&fit=crop&w=600&q=80'
            }
        ];
"""
            boot_js = f"renderHomeProducts(); renderCatalog(); renderAdminTable(); switchScreen({_json_for_javascript(first_screen_id)});"
            domain_js = """        // Render e-commerce products
        function renderHomeProducts() {
            const grid = document.getElementById('homeProductGrid');
            if (!grid) return;
            grid.innerHTML = mockProducts.map(p => `
                <div class="p-4 rounded-3xl bg-slate-900/40 backdrop-blur-md border border-white/[0.08] hover:border-blue-500/50 hover:shadow-2xl hover:shadow-blue-500/10 transition-all duration-300 group space-y-3.5 flex flex-col justify-between">
                    <div class="h-48 rounded-2xl bg-gradient-to-b from-slate-950 to-slate-900/60 overflow-hidden relative flex items-center justify-center p-3 border border-white/[0.04]">
                        <img src="${p.image}" alt="${p.name}" class="h-full object-contain filter drop-shadow-xl group-hover:scale-105 transition-transform duration-500">
                        <div class="absolute top-2.5 left-2.5">
                            <span class="text-[10px] font-bold px-2.5 py-0.5 rounded-full ${p.condition === 'NEW' ? 'bg-blue-500/20 text-blue-400 border border-blue-500/30' : 'bg-amber-500/20 text-amber-400 border border-amber-500/30'}">${p.condition === 'NEW' ? 'MỚI 100%' : 'LIKE-NEW 99%'}</span>
                        </div>
                        <div class="absolute top-2.5 right-2.5">
                            <span class="px-2 py-0.5 rounded-full text-[10px] font-bold bg-black/60 backdrop-blur-md text-amber-400 border border-amber-500/30 flex items-center gap-1">
                                <i class="fa-solid fa-star text-[9px]"></i> ${p.rating}
                            </span>
                        </div>
                    </div>
                    <div class="space-y-1.5 flex-1">
                        <div class="text-[11px] text-slate-400 font-medium">${p.brand} • ${p.chip} • ${p.rom}</div>
                        <h4 class="font-bold text-white text-xs leading-snug line-clamp-2">${p.name}</h4>
                        <div class="flex items-baseline gap-2 pt-1">
                            <span class="text-blue-400 font-extrabold text-base">${p.price.toLocaleString('vi-VN')} ₫</span>
                            <span class="text-xs text-slate-500 line-through">${p.oldPrice.toLocaleString('vi-VN')} ₫</span>
                        </div>
                        <div class="text-[10px] text-emerald-400 font-semibold flex items-center gap-1">
                            <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span> Sẵn hàng: HN (${p.stockHn}) | HCM (${p.stockSg})
                        </div>
                    </div>
                    <div class="pt-2 flex gap-2">
                        <button onclick="openPDP('${p.id}')" class="flex-1 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white rounded-xl text-xs font-bold transition shadow-md shadow-blue-500/20">Chi Tiết</button>
                        <button onclick="addToCompare('${p.id}')" class="px-3 py-2 bg-slate-950 hover:bg-slate-800 text-slate-400 hover:text-white rounded-xl text-xs border border-slate-800 transition" title="So sánh"><i class="fa-solid fa-code-compare"></i></button>
                    </div>
                </div>
            `).join('');
        }

        let selectedRomFilter = 'ALL';
        function filterRom(rom, btn) {
            selectedRomFilter = rom;
            document.querySelectorAll('.rom-filter-btn').forEach(b => {
                b.className = 'rom-filter-btn px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 text-[11px] hover:text-white';
            });
            if (btn) btn.className = 'rom-filter-btn px-2.5 py-1 rounded-lg bg-blue-600 text-white text-[11px] font-semibold';
            applyFilters();
        }

        function resetFilters() {
            document.getElementById('searchInput').value = '';
            document.querySelectorAll('input[name="brand"]').forEach(cb => cb.checked = true);
            const allRadio = document.querySelector('input[name="priceRange"][value="ALL"]');
            if (allRadio) allRadio.checked = true;
            filterRom('ALL', document.querySelector('.rom-filter-btn'));
            applyFilters();
        }

        function applyFilters() {
            const query = (document.getElementById('searchInput')?.value || '').toLowerCase().trim();
            const checkedBrands = Array.from(document.querySelectorAll('input[name="brand"]:checked')).map(cb => cb.value);
            const priceRadio = document.querySelector('input[name="priceRange"]:checked')?.value || 'ALL';

            // Unaccent function
            const unaccent = (str) => str.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
            const cleanQuery = unaccent(query);

            const filtered = mockProducts.filter(p => {
                if (checkedBrands.length && !checkedBrands.includes(p.brand)) return false;
                if (selectedRomFilter !== 'ALL' && p.rom !== selectedRomFilter) return false;
                if (priceRadio === 'UNDER_20' && p.price >= 20000000) return false;
                if (priceRadio === 'OVER_20' && p.price < 20000000) return false;

                if (cleanQuery) {
                    const normName = unaccent(p.name);
                    const normSku = p.id.toLowerCase();
                    // Aliases
                    const isIpMatch = cleanQuery.includes('ip') && p.brand === 'Apple';
                    const isS24Match = cleanQuery.includes('s24') && p.name.includes('S24');
                    const matchText = normName.includes(cleanQuery) || normSku.includes(cleanQuery) || isIpMatch || isS24Match;
                    if (!matchText) return false;
                }
                return true;
            });

            const countEl = document.getElementById('filteredCount');
            if (countEl) countEl.innerText = filtered.length;

            const grid = document.getElementById('catalogGrid');
            if (!grid) return;
            if (filtered.length === 0) {
                grid.innerHTML = `
                    <div class="col-span-full p-12 text-center rounded-3xl bg-slate-900/40 border border-dashed border-slate-800 space-y-3">
                        <div class="text-3xl text-slate-500"><i class="fa-solid fa-box-open"></i></div>
                        <div class="font-bold text-white text-sm">Không tìm thấy sản phẩm phù hợp</div>
                        <p class="text-xs text-slate-400">Hãy thử xóa từ khóa tìm kiếm hoặc điều chỉnh lại bộ lọc.</p>
                        <button onclick="resetFilters()" class="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-semibold">Đặt Lại Bộ Lọc</button>
                    </div>
                `;
                return;
            }

            grid.innerHTML = filtered.map(p => `
                <div class="p-4 rounded-3xl bg-slate-900/40 backdrop-blur-md border border-white/[0.08] hover:border-blue-500/50 hover:shadow-2xl transition duration-300 space-y-3 flex flex-col justify-between">
                    <div class="h-44 rounded-2xl bg-slate-950 p-2 flex items-center justify-center relative overflow-hidden">
                        <img src="${p.image}" alt="${p.name}" class="h-full object-contain filter drop-shadow-xl hover:scale-105 transition-transform duration-300">
                        <span class="absolute top-2 left-2 px-2 py-0.5 rounded-full text-[10px] font-bold ${p.condition === 'NEW' ? 'bg-blue-500/20 text-blue-400' : 'bg-amber-500/20 text-amber-400'}">${p.condition}</span>
                    </div>
                    <div class="space-y-1">
                        <div class="text-[11px] text-slate-400 font-medium">${p.brand} • ${p.chip} • ${p.rom}</div>
                        <h4 class="font-bold text-white text-xs leading-snug line-clamp-2">${p.name}</h4>
                        <div class="text-blue-400 font-extrabold text-sm pt-1">${p.price.toLocaleString('vi-VN')} ₫</div>
                    </div>
                    <div class="pt-2 flex gap-2">
                        <button onclick="openPDP('${p.id}')" class="flex-1 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition">Chi Tiết & Giữ Máy</button>
                    </div>
                </div>
            `).join('');
        }

        function renderCatalog() {
            applyFilters();
        }

        function renderAdminTable() {
            const tbody = document.getElementById('adminTableBody');
            if (!tbody) return;
            tbody.innerHTML = mockProducts.map(p => `
                <tr class="hover:bg-slate-800/40 transition">
                    <td class="p-3.5 text-blue-400 font-bold font-mono">${p.id}</td>
                    <td class="p-3.5 font-sans font-semibold text-white flex items-center gap-2">
                        <img src="${p.image}" class="w-8 h-8 rounded-lg object-contain bg-slate-950 p-0.5 border border-slate-800">
                        ${p.name}
                    </td>
                    <td class="p-3.5 text-emerald-400 font-bold font-mono">${p.price.toLocaleString('vi-VN')} ₫</td>
                    <td class="p-3.5 text-slate-300">HN: ${p.stockHn} | SG: ${p.stockSg}</td>
                    <td class="p-3.5"><span class="px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 text-[10px]">v1.${p.version}</span></td>
                    <td class="p-3.5 font-sans">
                        <button onclick="editProductPrice('${p.id}')" class="px-2.5 py-1 bg-blue-600/20 hover:bg-blue-600 text-blue-300 hover:text-white rounded-lg text-xs font-semibold transition">Sửa Giá</button>
                    </td>
                </tr>
            `).join('');
        }

        function openPDP(sku) {
            const p = mockProducts.find(x => x.id === sku) || mockProducts[0];
            const nameEl = document.getElementById('pdpName');
            const skuEl = document.getElementById('pdpSku');
            const priceEl = document.getElementById('pdpPrice');
            const imgEl = document.getElementById('pdpMainImg');
            if (nameEl) nameEl.innerText = p.name;
            if (skuEl) skuEl.innerText = p.id;
            if (priceEl) priceEl.innerText = p.price.toLocaleString('vi-VN') + ' ₫';
            if (imgEl && p.image) imgEl.src = p.image;
            switchScreen('SCR-03');
        }

        function changePdpImg(url, btn) {
            const imgEl = document.getElementById('pdpMainImg');
            if (imgEl) {
                imgEl.style.opacity = '0.5';
                setTimeout(() => {
                    imgEl.src = url;
                    imgEl.style.opacity = '1';
                }, 150);
            }
            document.querySelectorAll('.pdp-thumb').forEach(b => {
                b.className = 'pdp-thumb border border-slate-800 rounded-xl h-20 bg-slate-950 p-1 flex items-center justify-center overflow-hidden transition';
            });
            if (btn) btn.className = 'pdp-thumb border-2 border-blue-500 rounded-xl h-20 bg-slate-950 p-1 flex items-center justify-center overflow-hidden transition';
        }

        function selectVariantColor(color, hex, btn) {
            const label = document.getElementById('activeColorLabel');
            if (label) label.innerText = color;
            document.querySelectorAll('.color-swatch').forEach(b => {
                b.classList.remove('ring-2', 'ring-blue-500', 'ring-offset-2', 'ring-offset-slate-950');
            });
            if (btn) btn.classList.add('ring-2', 'ring-blue-500', 'ring-offset-2', 'ring-offset-slate-950');
            showToast("Đã chọn màu: " + color);
        }

        function selectVariantRom(rom, price, btn) {
            const priceEl = document.getElementById('pdpPrice');
            if (priceEl) priceEl.innerText = price.toLocaleString('vi-VN') + ' ₫';
            document.querySelectorAll('.rom-pill').forEach(b => {
                b.className = 'rom-pill px-4 py-2.5 rounded-xl border border-slate-800 bg-slate-950 text-xs font-semibold text-slate-400 hover:text-white transition text-left';
            });
            if (btn) btn.className = 'rom-pill px-4 py-2.5 rounded-xl border-2 border-blue-500 bg-blue-500/20 text-xs font-bold text-white transition text-left';
            showToast("Đã đổi phiên bản: " + rom);
        }

        function openModalO2O() {
            const m = document.getElementById('modal-SCR-04');
            if (m) m.classList.remove('hidden');
        }

        function closeModalO2O() {
            const m = document.getElementById('modal-SCR-04');
            if (m) m.classList.add('hidden');
        }

        function submitO2OLead(e) {
            e.preventDefault();
            const honeypot = e.target.honeypot ? e.target.honeypot.value : '';
            if (honeypot) return;

            const phone = document.getElementById('o2oPhone').value.trim();
            const phoneError = document.getElementById('o2oPhoneError');
            const vnRegex = /^0(3|5|7|8|9)\\d{8}$/;

            if (!vnRegex.test(phone)) {
                phoneError.classList.remove('hidden');
                return;
            }
            phoneError.classList.add('hidden');

            const btn = document.getElementById('btnSubmitO2O');
            btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang sinh mã giữ chỗ...';
            btn.disabled = true;

            setTimeout(() => {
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
            }, 600);
        }

        function closeSuccessO2O() {
            const sModal = document.getElementById('modalSuccessO2O');
            if (sModal) sModal.classList.add('hidden');
        }

        function submitO2OLeadDirect(e) {
            e.preventDefault();
            const honeypot = e.target.honeypot ? e.target.honeypot.value : '';
            if (honeypot) {
                alert("🛡️ Phát hiện truy cập tự động bất thường (Honeypot Triggered). Yêu cầu đã bị hủy an toàn.");
                return;
            }

            const phone = document.getElementById('o2oDirectPhone').value.trim();
            const phoneError = document.getElementById('o2oDirectPhoneError');
            const vnRegex = /^0(3|5|7|8|9)\\d{8}$/;

            if (!vnRegex.test(phone)) {
                if (phoneError) phoneError.classList.remove('hidden');
                return;
            }
            if (phoneError) phoneError.classList.add('hidden');

            const name = document.getElementById('o2oDirectName').value.trim();
            const branch = document.getElementById('o2oDirectBranch').value;
            const branchFull = branch === 'Cầu Giấy' ? '182 Cầu Giấy, Hà Nội' : '92 Nguyễn Trãi, Quận 1, TP.HCM';

            const btn = document.getElementById('btnSubmitO2ODirect');
            if (btn) {
                btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang xác thực bất biến & sinh mã TZ...';
                btn.disabled = true;
            }

            setTimeout(() => {
                if (btn) {
                    btn.innerHTML = '<i class="fa-solid fa-ticket"></i> <span>Xác Nhận Giữ Hàng 24h & Sinh Mã TZ</span>';
                    btn.disabled = false;
                }

                const chars = '0123456789ABCDEFGHJKLMNPQRSTUVWXYZ';
                let randPart = '';
                for (let i = 0; i < 6; i++) randPart += chars.charAt(Math.floor(Math.random() * chars.length));
                const code = 'TZ-' + randPart;

                const vCode = document.getElementById('voucherCodeDirect');
                const vName = document.getElementById('voucherNameDirect');
                const vPhone = document.getElementById('voucherPhoneDirect');
                const vBranch = document.getElementById('voucherBranchDirect');

                if (vCode) vCode.innerText = code;
                if (vName) vName.innerText = name;
                if (vPhone) vPhone.innerText = phone;
                if (vBranch) vBranch.innerText = branchFull;

                showToast("✅ Đã cấp mã giữ chỗ: " + code + " (Hiệu lực 24h)");
            }, 500);
        }

        function testO2OPhone(val) {
            const input = document.getElementById('o2oDirectPhone');
            if (input) input.value = val;
            const err = document.getElementById('o2oDirectPhoneError');
            if (err) err.classList.add('hidden');
            showToast("Đã điền số thử nghiệm: " + val);
        }

        function testO2OSpam() {
            const form = document.querySelector('#screen-SCR-04 form');
            if (form && form.honeypot) {
                form.honeypot.value = 'bot_spam_payload_123';
                showToast("Đã kích hoạt giả lập Bot điền trường ẩn honeypot");
                form.dispatchEvent(new Event('submit', { cancelable: true }));
                form.honeypot.value = '';
            }
        }

        function copyVoucherCode() {
            const codeEl = document.getElementById('voucherCodeDirect') || document.getElementById('generatedCodeO2O');
            if (!codeEl) return;
            const text = codeEl.innerText.trim();
            navigator.clipboard.writeText(text).then(() => {
                showToast("Đã sao chép mã " + text + " vào clipboard!");
            }).catch(() => {
                showToast("Mã giữ chỗ: " + text);
            });
        }

        function editProductPrice(id) {
            const p = mockProducts.find(x => x.id === id);
            if (!p) return;
            const newPriceStr = prompt(`Cập nhật giá niêm yết cho ${p.name} (INV-01: Giá phải >= 10.000 VNĐ):`, p.price);
            if (!newPriceStr) return;
            const newPrice = parseInt(newPriceStr.replace(/\\D/g, ''));
            if (isNaN(newPrice) || newPrice < 10000) {
                alert("❌ VI PHẠM BẤT BIẾN INV-01: Giá niêm yết sản phẩm không được nhỏ hơn 10.000 VNĐ!");
                return;
            }
            p.price = newPrice;
            p.version += 1;
            renderAdminTable();
            renderHomeProducts();
            showToast("Đã cập nhật giá thành công: " + newPrice.toLocaleString('vi-VN') + " đ");
        }

        function toggleDiffHighlight(checked) {
            document.querySelectorAll('.diff-row').forEach(row => {
                if (checked) row.classList.add('diff-highlight');
                else row.classList.remove('diff-highlight');
            });
        }

        function simulateOccConflictModal() {
            const m = document.getElementById('modalOCC');
            if (m) m.classList.remove('hidden');
        }

        function closeModalOCC() {
            const m = document.getElementById('modalOCC');
            if (m) m.classList.add('hidden');
            renderAdminTable();
            showToast("Đã đồng bộ phiên bản v1.1 từ database!");
        }

"""
        elif domain == "banking_fintech":
            products_init_js = "const mockProducts = [];"
            boot_js = f"switchScreen({_json_for_javascript(first_screen_id)});"
            domain_js = """        // Banking Functions
        function promptNewTransaction() {
            const name = prompt("Nhập tên chủ tài khoản nhận (INV-01):");
            if (!name || !name.trim()) {
                alert("❌ VI PHẠM BẤT BIẾN INV-01: Tên chủ tài khoản không được để trống!");
                return;
            }
            const amountStr = prompt("Nhập số tiền chuyển khoản VNĐ:");
            if (!amountStr) return;
            const amount = parseInt(amountStr.replace(/\\D/g, ''));
            const tbody = document.getElementById('bankingTableBody');
            if (tbody) {
                const txId = 'TX-' + Math.floor(100000 + Math.random() * 900000);
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td class="p-3 font-mono text-emerald-400 font-bold">${txId}</td>
                    <td class="p-3 font-semibold text-white">${escapeHtml(name)}</td>
                    <td class="p-3 font-mono font-bold text-white">${amount.toLocaleString('vi-VN')} đ</td>
                    <td class="p-3 font-mono text-[11px] text-slate-400">b9a1...e4c8 (64 hex)</td>
                    <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">SHA-256 VERIFIED</span></td>
                `;
                tbody.prepend(tr);
                showToast("Đã khởi tạo giao dịch " + txId + " thành công!");
            }
        }

        function verifyChainIntegrity() {
            const b = document.getElementById('chainStatusBadge');
            if (b) {
                b.innerText = "VERIFYING 100%...";
                setTimeout(() => {
                    b.innerText = "CHAIN VALID (SHA-256 MATCH)";
                    b.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30";
                    showToast("Toàn bộ chuỗi khối kiểm toán đạt 100% tính toàn vẹn!");
                }, 400);
            }
        }

        function simulateTamperChain() {
            const b = document.getElementById('chainStatusBadge');
            if (b) {
                b.innerText = "CHAIN_BROKEN: BLOCK #002 TAMPERED";
                b.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-red-500/20 text-red-400 border border-red-500/40 animate-pulse";
                alert("🚨 BÁO ĐỘNG BẢO MẬT: Phát hiện vi phạm toàn vẹn tại Block #002! Mã hash không khớp với dữ liệu gốc.");
            }
        }

        function simulateOccBankingConflict() {
            simulateOccConflictModal();
        }

"""
        else:
            products_init_js = "const mockProducts = [];"
            boot_js = f"switchScreen({_json_for_javascript(first_screen_id)});"
            domain_js = """        function promptGenericRecord() {
            const title = prompt("Nhập tiêu đề bản ghi nghiệp vụ mới:");
            if (!title || !title.trim()) return;
            const tbody = document.getElementById('genericTableBody');
            if (tbody) {
                const recId = 'REC-00' + (tbody.children.length + 1);
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td class="p-3 font-mono text-blue-400 font-bold">${recId}</td>
                    <td class="p-3 font-semibold text-white">${escapeHtml(title)}</td>
                    <td class="p-3">Người dùng</td>
                    <td class="p-3 text-slate-400">Vừa xong</td>
                    <td class="p-3"><span class="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-bold">CREATED</span></td>
                    <td class="p-3"><button onclick="showToast('Đã lưu thay đổi!')" class="text-blue-400 hover:text-white font-medium">Chi tiết</button></td>
                `;
                tbody.prepend(tr);
                showToast("Đã tạo bản ghi " + recId + " thành công!");
            }
        }

"""

        html_template = """<!DOCTYPE html>
<html lang="vi" class="h-full bg-slate-950 text-slate-100">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>__P_NAME__ — Standalone Web Application (PRD 2.3 Verified)</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        body { font-family: __FONT_FAMILY__, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #070b14; }
        ::-webkit-scrollbar-thumb { background: #1e293b; border-radius: 3px; }
        ::-webkit-scrollbar-thumb:hover { background: #334155; }
        .nav-btn.active { background: #2563eb; color: #ffffff; font-weight: 600; border-color: #3b82f6; }
        .diff-highlight { background-color: rgba(245, 158, 11, 0.18) !important; border-left: 3px solid #f59e0b !important; }
        .aisdo-inspect-hover {
            outline: 2px dashed #38bdf8 !important;
            outline-offset: 2px !important;
            cursor: crosshair !important;
            background-color: rgba(56, 189, 248, 0.08) !important;
        }
    </style>
</head>
<body class="min-h-full flex flex-col bg-[#070b14] text-slate-100 antialiased selection:bg-blue-600 selection:text-white">

    <!-- PRD SPEC DATA EMBEDDED -->
    <script id="spec-data" type="application/json">
__SPEC_JSON__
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
                    <span class="font-bold text-white text-base tracking-tight">__P_NAME__</span>
                    <span class="px-2.5 py-0.5 text-[10px] font-semibold uppercase rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">PRD 2.3 Verified</span>
                </div>
                <div class="text-xs text-slate-400 truncate max-w-xs md:max-w-md">__P_IDEA__</div>
            </div>
        </div>

        <!-- DYNAMIC SCREEN TABS -->
        <nav class="flex items-center bg-slate-950 p-1 rounded-xl border border-slate-800 overflow-x-auto max-w-full">
            __TABS_HTML__
        </nav>

        <!-- Invariants Badge & Status -->
        <div class="flex items-center gap-2">
            <button onclick="toggleInvariantsDrawer()" class="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold border border-slate-700 transition flex items-center gap-1.5">
                <i class="fa-solid fa-scale-balanced text-blue-400"></i> __INV_COUNT__ Luật Bất Biến (INV)
            </button>
        </div>
    </header>

    <!-- MAIN MULTI-SCREEN CONTAINER -->
    <main class="flex-1 max-w-7xl w-full mx-auto px-4 lg:px-8 py-6">
        __SCREENS_HTML__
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
                __INV_ITEMS_HTML__
            </div>
        </div>
        <div class="pt-4 border-t border-slate-800">
            <button onclick="toggleInvariantsDrawer()" class="w-full py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-xl text-xs font-semibold">Đóng Bảng Tra Cứu</button>
        </div>
    </div>

    __DOMAIN_MODALS_HTML__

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
        let currentScreen = __FIRST_SCREEN_ID__;
        let currentSimulationState = 'success';
        const specData = JSON.parse(document.getElementById('spec-data').textContent);
        function escapeHtml(value) {
            return String(value).replace(/[&<>"']/g, (char) => ({
                '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
            })[char]);
        }

        __PRODUCTS_INIT_JS__

        // Screen Switcher
        function switchScreen(screenId) {
            currentScreen = screenId;
            document.querySelectorAll('.screen-view').forEach(el => el.classList.add('hidden'));
            document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active'));

            const target = document.getElementById('screen-' + screenId);
            if (target) target.classList.remove('hidden');

            const tab = document.getElementById('tab-' + screenId);
            if (tab) tab.classList.add('active');

            // Apply current simulation state to the active screen
            setScreenState(currentSimulationState);
        }

        // PRD 2.3 4-State Simulator (Loading, Empty, Error, Success)
        function setScreenState(state) {
            currentSimulationState = state;
            const activeView = document.getElementById('screen-' + currentScreen);
            if (!activeView) return;

            activeView.querySelectorAll('.state-loading, .state-empty, .state-error, .state-success').forEach(el => el.classList.add('hidden'));

            if (state === 'loading') {
                const el = activeView.querySelector('.state-loading');
                if (el) el.classList.remove('hidden');
            } else if (state === 'empty') {
                const el = activeView.querySelector('.state-empty');
                if (el) el.classList.remove('hidden');
            } else if (state === 'error') {
                const el = activeView.querySelector('.state-error');
                if (el) el.classList.remove('hidden');
            } else {
                const el = activeView.querySelector('.state-success');
                if (el) el.classList.remove('hidden');
            }
        }

        function toggleInvariantsDrawer() {
            const d = document.getElementById('invariantsDrawer');
            d.classList.toggle('hidden');
        }

        __DOMAIN_JS__
        function showToast(msg) {
            const t = document.getElementById('toast');
            document.getElementById('toastMsg').innerText = msg;
            t.classList.remove('hidden');
            setTimeout(() => t.classList.add('hidden'), 3000);
        }

        // =====================================================================
        // TWO-WAY HOST BRIDGE (OPEN-DESIGN ARCHITECTURE PATTERN)
        // =====================================================================
        window.__AISDO_BRIDGE__ = {
            inspectMode: false,
            init() {
                window.addEventListener('message', (event) => {
                    if (event.source !== window.parent || window.parent === window) return;
                    const data = event.data;
                    if (!data || typeof data !== 'object') return;
                    if (data.type === 'AISDO_SET_STATE') {
                        setScreenState(data.state);
                    } else if (data.type === 'AISDO_SWITCH_SCREEN') {
                        switchScreen(data.screenId);
                    } else if (data.type === 'AISDO_TOGGLE_INSPECT') {
                        this.inspectMode = !!data.enabled;
                        if (!this.inspectMode) {
                            document.querySelectorAll('.aisdo-inspect-hover').forEach(el => el.classList.remove('aisdo-inspect-hover'));
                        }
                    }
                });

                document.addEventListener('mouseover', (e) => {
                    if (!this.inspectMode) return;
                    e.stopPropagation();
                    e.target.classList.add('aisdo-inspect-hover');
                }, true);

                document.addEventListener('mouseout', (e) => {
                    if (!this.inspectMode) return;
                    e.target.classList.remove('aisdo-inspect-hover');
                }, true);

                document.addEventListener('click', (e) => {
                    if (!this.inspectMode) return;
                    e.preventDefault();
                    e.stopPropagation();
                    const el = e.target;
                    el.classList.remove('aisdo-inspect-hover');
                    const tag = el.tagName.toLowerCase();
                    const id = el.id ? '#' + el.id : '';
                    const cls = el.className ? '.' + String(el.className).trim().split(/\\s+/).slice(0, 3).join('.') : '';
                    const preview = (el.innerText || el.textContent || '').trim().slice(0, 60);

                    window.parent.postMessage({
                        type: 'AISDO_ELEMENT_SELECTED',
                        selector: tag + id + cls,
                        tag: tag,
                        preview: preview
                    }, '*');
                }, true);

                window.parent.postMessage({ type: 'AISDO_SPEC_DATA', spec: specData }, '*');
                window.parent.postMessage({ type: 'AISDO_BRIDGE_READY' }, '*');
            }
        };
        window.__AISDO_BRIDGE__.init();

        // Boot
        __BOOT_JS__
    </script>
</body>
</html>"""

        replacements = {
            "__P_NAME__": p_name,
            "__FONT_FAMILY__": tokens.get('font_family', "'Plus Jakarta Sans', sans-serif"),
            "__SPEC_JSON__": spec_json,
            "__P_IDEA__": p_idea,
            "__TABS_HTML__": tabs_html,
            "__INV_COUNT__": str(len(spec.get('invariants', []))),
            "__SCREENS_HTML__": screens_html,
            "__INV_ITEMS_HTML__": inv_items_html,
            "__DOMAIN_MODALS_HTML__": domain_modals_html,
            "__FIRST_SCREEN_ID__": _json_for_javascript(first_screen_id),
            "__PRODUCTS_INIT_JS__": products_init_js,
            "__BOOT_JS__": boot_js,
            "__DOMAIN_JS__": domain_js,
        }
        for k, v in replacements.items():
            html_template = html_template.replace(k, str(v))
        return html_template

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
        with self._open_project_file_for_write(project_id, "frontend", "package.json") as f:
            json.dump(package_json, f, indent=2, ensure_ascii=False)

        # 2. vite.config.js
        vite_config = """import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { port: 3000 }
});
"""
        with self._open_project_file_for_write(project_id, "frontend", "vite.config.js") as f:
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
          500: __PRIMARY__,
          600: __PRIMARY__
        }
      }
    },
  },
  plugins: [],
}
        """.replace("__PRIMARY__", _json_for_javascript(str(primary)))
        with self._open_project_file_for_write(project_id, "frontend", "tailwind.config.js") as f:
            f.write(tailwind_config)

        # 4. postcss.config.js
        with self._open_project_file_for_write(project_id, "frontend", "postcss.config.js") as f:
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
        with self._open_project_file_for_write(project_id, "frontend", "index.html") as f:
            f.write(index_html)

        # 6. src/index.css
        src_dir = self._ensure_project_directory(project_id, "frontend", "src")
        with self._open_project_file_for_write(project_id, "frontend", "src", "index.css") as f:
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
        with self._open_project_file_for_write(project_id, "frontend", "src", "main.jsx") as f:
            f.write(main_jsx)

        # 8. src/App.jsx with PRD 2.3 Screen State Machine
        screens = spec.get("screens", [])
        first_screen = screens[0]["id"] if screens else "SCR-01"

        app_jsx = f"""import React, {{ useState, useEffect }} from 'react';

export default function App() {{
  const [activeScreen, setActiveScreen] = useState({_json_for_javascript(first_screen)});
  const [activeState, setActiveState] = useState('success');

  const screens = {_json_for_javascript(screens)};
  const invariants = {_json_for_javascript(spec.get("invariants", []))};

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
        with self._open_project_file_for_write(project_id, "frontend", "src", "App.jsx") as f:
            f.write(app_jsx)
        with self._open_project_file_for_write(project_id, "frontend", "src", "App.tsx") as f:
            f.write(app_jsx)

        # Mock data module
        mock_dir = self._ensure_project_directory(project_id, "frontend", "src", "mock")
        with self._open_project_file_for_write(project_id, "frontend", "src", "mock", "data.ts") as f:
            f.write(f"export const mockSpec = {_json_for_javascript(spec)};\n")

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
        with self._open_project_file_for_write(project_id, "frontend", "README.md") as f:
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
            prd_file = self._safe_project_path(project_id, "docs", "02_PRD_SPECIFICATION.md")
            if os.path.exists(prd_file):
                try:
                    prd_content = self._read_project_file(project_id, "docs", "02_PRD_SPECIFICATION.md")
                except Exception as e:
                    logger.warning(f"[UIPrototyper] Could not read PRD file ({type(e).__name__})")

        spec = self.extract_prd_structure(prd_content, project_name, project_idea, project_id=project_id)
        design_tokens = self.get_or_create_design_system(project_id, project_name, project_idea, spec["domain"])
        spec["design_tokens"] = design_tokens

        # Scaffold React project in background
        try:
            self.scaffold_react_project(project_id, spec)
        except Exception as e:
            logger.warning(f"[UIPrototyper] React scaffolding warning ({type(e).__name__})")

        skip_ai = os.getenv("AISDO_SKIP_AI_PROTOTYPE") == "1" or project.get("skip_ai_prototype") or not use_ai
        ai_html = None

        if not skip_ai:
            try:
                ai_html = await self._generate_with_ai(project_id, project_name, project_idea, prd_content, spec, custom_feedback)
            except Exception as e:
                logger.warning(f"[UIPrototyper] AI generation exception ({type(e).__name__})")

        if ai_html and self._validate_prototype_html(ai_html, project_name):
            html_code = ai_html
            logger.info(f"[UIPrototyper] Successfully generated prototype via AI Engine ({len(html_code)} bytes)")
        else:
            html_code = self._render_universal_prototype(project_id, spec)
            logger.info(f"[UIPrototyper] Used Universal PRD 2.3 Multi-Screen State Template ({len(html_code)} bytes)")

        target_path = self.get_prototype_file_path(project_id)
        if len(html_code.encode("utf-8")) > MAX_PROTOTYPE_HTML_BYTES:
            raise PrototypeFileTooLargeError(
                f"Generated prototype exceeds the {MAX_PROTOTYPE_HTML_BYTES}-byte limit"
            )
        with self._open_project_file_for_write(project_id, "docs", "prototype", "index.html") as f:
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

        design_file_path = self._safe_project_path(project_id, "docs", "DESIGN.md")
        design_text = ""
        if os.path.exists(design_file_path):
            try:
                design_text = self._read_project_file(project_id, "docs", "DESIGN.md")[:2000]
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
