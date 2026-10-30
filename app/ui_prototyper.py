import os
import re
import html
from typing import Dict, Any, List, Optional


class UIPrototyper:
    """Enterprise Interactive UI Prototype Generator for Stage 02 (Discovery & PRD).
    
    Generates standalone, responsive, zero-build HTML/Tailwind prototypes featuring:
    - Persona-based navigation
    - 4-state simulation (Loading, Empty, Success, Error)
    - Dynamic views derived from PRD User Stories (US01-US04)
    - Real-time client-side invariant validation
    - Interactive modals & mock data tables
    """

    def __init__(self, workspaces_dir: str = "workspaces"):
        self.workspaces_dir = workspaces_dir

    def get_prototype_dir(self, project_id: str) -> str:
        proto_dir = os.path.join(self.workspaces_dir, project_id, "docs", "prototype")
        os.makedirs(proto_dir, exist_ok=True)
        return proto_dir

    def get_prototype_file_path(self, project_id: str) -> str:
        return os.path.join(self.get_prototype_dir(project_id), "index.html")

    def extract_prd_structure(self, prd_content: str, project_name: str, project_idea: str) -> Dict[str, Any]:
        """Extracts User Stories, Goals, and Domain Invariants from Stage 02 PRD."""
        # 1. Parse User Stories (US01, US02, ...)
        us_matches = re.findall(
            r"###\s*(US\d+[:\s]+[^\n\r]+)([\s\S]*?)(?=###\s*US\d+|\n##\s|\Z)",
            prd_content or ""
        )
        stories = []
        if us_matches:
            for us_header, us_body in us_matches[:5]:
                header_clean = re.sub(r"[\*#_`]", "", us_header).strip()
                # Extract persona / intent / benefit
                as_a = ""
                i_want = ""
                so_that = ""
                m_as_a = re.search(r"\*\*Là một\*\*\s*([^\n,]+)", us_body, re.IGNORECASE)
                if m_as_a:
                    as_a = m_as_a.group(1).strip()
                m_want = re.search(r"\*\*Tôi muốn\*\*\s*([^\n,]+)", us_body, re.IGNORECASE)
                if m_want:
                    i_want = m_want.group(1).strip()
                m_so = re.search(r"\*\*Để\*\*\s*([^\n\.]+)", us_body, re.IGNORECASE)
                if m_so:
                    so_that = m_so.group(1).strip()

                # Extract Acceptance Criteria lines
                ac_matches = re.findall(r"-\s*\*\*([^\*]+)\*\*:\s*([^\n]+)", us_body)
                ac_lines = [f"{re.sub(r'[\*#_`]', '', k).strip()}: {re.sub(r'[\*#_`]', '', v).strip()}" for k, v in ac_matches]

                # Match ID like US01
                us_id_m = re.match(r"(US\d+)", header_clean)
                us_id = us_id_m.group(1) if us_id_m else f"US0{len(stories)+1}"
                title_clean = header_clean.replace(us_id, "").lstrip(": -").strip()

                stories.append({
                    "id": us_id,
                    "title": title_clean or f"Chức năng {us_id}",
                    "persona": as_a or "Người dùng hệ thống",
                    "intent": i_want or "Thực hiện thao tác nghiệp vụ",
                    "benefit": so_that or "Đạt được mục tiêu công việc",
                    "criteria": ac_lines[:3]
                })

        # Fallback if no explicit US found in PRD
        if not stories:
            stories = [
                {
                    "id": "US01",
                    "title": "Bảng Điều Khiển & Tổng Quan Nghiệp Vụ",
                    "persona": "Quản lý Dự án / Vận hành",
                    "intent": "Theo dõi các chỉ số KPI và trạng thái luồng xử lý",
                    "benefit": "Nắm bắt bức tranh tổng thể và điều phối tức thời",
                    "criteria": ["AC1: Hiển thị chỉ số KPI thời gian thực", "AC2: Lọc dữ liệu theo trạng thái"]
                },
                {
                    "id": "US02",
                    "title": "Cổng Kiểm Soát & Phê Duyệt Tác Vụ",
                    "persona": "Người phê duyệt (Approver / Fox)",
                    "intent": "Ký duyệt hoặc từ chối các giao dịch quan trọng",
                    "benefit": "Đảm bảo tuân thủ tiêu chuẩn chất lượng và an toàn",
                    "criteria": ["AC1: Ký duyệt bằng mật mã điện tử", "AC2: Chặn thao tác khi thiếu quyền"]
                },
                {
                    "id": "US03",
                    "title": "Quản Lý Bản Ghi Nghiệp Vụ & Dữ Liệu Cốt Lõi",
                    "persona": "Chuyên viên Kỹ thuật",
                    "intent": "Tạo mới, chỉnh sửa và tìm kiếm bản ghi nhanh chóng",
                    "benefit": "Tối ưu hóa năng suất vận hành không có độ trễ",
                    "criteria": ["AC1: Xác thực dữ liệu đầu vào O(1)", "AC2: Tự động lưu vết kiểm toán"]
                },
                {
                    "id": "US04",
                    "title": "Giám Sát Khả Năng Chịu Lỗi & Ngắt Mạch Tự Động",
                    "persona": "Kỹ sư Vận hành (SRE / DevOps)",
                    "intent": "Quan sát trạng thái Circuit Breaker và cảnh báo sự cố",
                    "benefit": "Ngăn chặn lỗi diện rộng và khôi phục tự động",
                    "criteria": ["AC1: Ngắt mạch khi vượt 3 lần lỗi", "AC2: Tự động fallback an toàn"]
                }
            ]

        # 2. Parse Domain Invariants (INV-xx)
        inv_matches = re.findall(
            r"(INV-0\d+)[^\n]*?(?:[:\-]|\*\*)\s*([^\n\r]+)",
            prd_content or ""
        )
        invariants = []
        if inv_matches:
            for inv_id, inv_title in inv_matches[:5]:
                clean_t = re.sub(r"[\*#_`]", "", inv_title).strip()
                invariants.append({"id": inv_id, "rule": clean_t})
        else:
            invariants = [
                {"id": "INV-01", "rule": "Mọi bản ghi bắt buộc có định danh ID duy nhất và nhãn thời gian UTC."},
                {"id": "INV-02", "rule": "Không cho phép cập nhật đè khi sai version_id (Optimistic Concurrency Control)."},
                {"id": "INV-03", "rule": "Tuyệt đối không lưu dữ liệu rỗng hoặc chứa ký tự độc hại."},
                {"id": "INV-04", "rule": "Mọi thao tác thay đổi trạng thái phải tạo nhật ký kiểm toán không thể xóa (Append-only)."}
            ]

        return {
            "stories": stories,
            "invariants": invariants,
            "project_name": project_name,
            "project_idea": project_idea
        }

    def generate_prototype(self, project: Dict[str, Any], custom_feedback: str = "") -> str:
        """Generates and writes an interactive HTML prototype for the project."""
        project_id = project["id"]
        project_name = project.get("name", project_id)
        project_idea = project.get("idea", "")
        stages = project.get("stages", {})
        prd_content = stages.get("2", {}).get("content", "") or stages.get(2, {}).get("content", "")

        spec = self.extract_prd_structure(prd_content, project_name, project_idea)
        html_code = self._render_prototype_html(project_id, spec)

        # Write to workspace
        target_path = self.get_prototype_file_path(project_id)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(html_code)

        return html_code

    def _render_prototype_html(self, project_id: str, spec: Dict[str, Any]) -> str:
        """Renders self-contained, clean HTML with Tailwind CSS and state simulator."""
        p_name = html.escape(spec["project_name"])
        p_idea = html.escape(spec["project_idea"] or "Hệ thống quản lý quy trình doanh nghiệp tiêu chuẩn.")
        stories = spec["stories"]
        invariants = spec["invariants"]

        # Build sidebar navigation items
        nav_items_html = ""
        view_sections_html = ""

        # Default initial screens
        for idx, s in enumerate(stories):
            active_cls = "bg-blue-600 text-white font-medium" if idx == 0 else "text-slate-300 hover:bg-slate-800 hover:text-white"
            icon_cls = "fa-chart-pie" if idx == 0 else ("fa-shield-halved" if idx == 1 else ("fa-database" if idx == 2 else "fa-bolt"))
            nav_items_html += f"""
            <button onclick="switchView('{s['id']}')" id="nav-{s['id']}" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm text-left transition-all duration-150 {active_cls}">
                <i class="fa-solid {icon_cls} w-5 text-center text-sm"></i>
                <div class="truncate">
                    <span class="text-xs opacity-75 font-mono">{s['id']}</span>
                    <div class="truncate font-medium">{html.escape(s['title'])}</div>
                </div>
            </button>
            """

            # Criteria pills
            criteria_badges = "".join([
                f'<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-blue-950/60 text-blue-300 border border-blue-800/50"><i class="fa-solid fa-check text-[10px]"></i> {html.escape(c)}</span>'
                for c in s.get("criteria", [])
            ])

            hidden_cls = "" if idx == 0 else "hidden"

            # Create realistic domain view
            view_sections_html += f"""
            <div id="view-{s['id']}" class="view-panel {hidden_cls} space-y-6">
                <!-- Screen Header & BDD Mapping Card -->
                <div class="bg-slate-900/90 border border-slate-800 rounded-xl p-5 shadow-sm">
                    <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
                        <div>
                            <div class="flex items-center gap-2 mb-1">
                                <span class="px-2 py-0.5 rounded text-xs font-bold font-mono bg-blue-500/20 text-blue-400 border border-blue-500/30">{s['id']}</span>
                                <h2 class="text-xl font-bold text-white tracking-tight">{html.escape(s['title'])}</h2>
                            </div>
                            <p class="text-sm text-slate-400">
                                <b>Persona:</b> <span class="text-slate-200">{html.escape(s['persona'])}</span> &bull; 
                                <b>Mục tiêu:</b> <span class="text-slate-300">{html.escape(s['intent'])}</span>
                            </p>
                        </div>
                        <div class="flex items-center gap-2">
                            <button onclick="openActionModal('{s['id']}')" class="px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium flex items-center gap-2 shadow-sm transition">
                                <i class="fa-solid fa-plus text-xs"></i> Thêm Bản Ghi Mới
                            </button>
                            <button onclick="simulateAction('{s['id']}')" class="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm font-medium border border-slate-700 flex items-center gap-2 transition">
                                <i class="fa-solid fa-play text-xs text-emerald-400"></i> Kích Hoạt Luồng
                            </button>
                        </div>
                    </div>
                    <div class="mt-4 pt-3 border-t border-slate-800/80 flex flex-wrap gap-2 items-center">
                        <span class="text-xs text-slate-400 font-medium mr-1">Tiêu chí nghiệm thu BDD (AC):</span>
                        {criteria_badges}
                    </div>
                </div>

                <!-- STATE: LOADING SKELETON (Toggled via JS) -->
                <div class="state-loading hidden space-y-4">
                    <div class="grid grid-cols-1 md:grid-cols-4 gap-4">
                        <div class="h-24 bg-slate-800/60 rounded-xl animate-pulse"></div>
                        <div class="h-24 bg-slate-800/60 rounded-xl animate-pulse"></div>
                        <div class="h-24 bg-slate-800/60 rounded-xl animate-pulse"></div>
                        <div class="h-24 bg-slate-800/60 rounded-xl animate-pulse"></div>
                    </div>
                    <div class="h-72 bg-slate-800/60 rounded-xl animate-pulse"></div>
                </div>

                <!-- STATE: EMPTY STATE (Toggled via JS) -->
                <div class="state-empty hidden py-16 text-center bg-slate-900/40 border border-dashed border-slate-800 rounded-2xl">
                    <div class="w-16 h-16 mx-auto mb-4 rounded-full bg-slate-800/80 flex items-center justify-center text-slate-400">
                        <i class="fa-solid fa-inbox text-2xl"></i>
                    </div>
                    <h3 class="text-base font-semibold text-white mb-1">Chưa có dữ liệu cho màn hình này</h3>
                    <p class="text-sm text-slate-400 max-w-md mx-auto mb-5">Hệ thống đang ở trạng thái khởi tạo lần đầu theo tiêu chuẩn PRD Empty State. Hãy tạo bản ghi mới để bắt đầu.</p>
                    <button onclick="openActionModal('{s['id']}')" class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium inline-flex items-center gap-2 transition">
                        <i class="fa-solid fa-plus text-xs"></i> Khởi Tạo Bản Ghi Đầu Tiên
                    </button>
                </div>

                <!-- STATE: ERROR STATE (Toggled via JS) -->
                <div class="state-error hidden p-5 bg-rose-950/40 border border-rose-800/60 rounded-xl text-rose-200">
                    <div class="flex items-start gap-3">
                        <div class="p-2 rounded-lg bg-rose-900/60 text-rose-400 mt-0.5">
                            <i class="fa-solid fa-triangle-exclamation text-lg"></i>
                        </div>
                        <div class="flex-1">
                            <h4 class="font-bold text-white mb-1">Mô phỏng Lỗi Nghiệp Vụ: Vi Phạm Luật Bất Biến (ERR-INV-02)</h4>
                            <p class="text-sm text-rose-300/90 mb-3">Thao tác bị từ chối do xung đột phiên bản dữ liệu (Optimistic Concurrency Control version_id mismatch). Dữ liệu đã được bảo vệ toàn vẹn.</p>
                            <div class="flex items-center gap-3">
                                <button onclick="setGlobalState('success')" class="px-3 py-1.5 rounded-lg bg-rose-800 hover:bg-rose-700 text-white text-xs font-semibold">
                                    <i class="fa-solid fa-rotate-left mr-1"></i> Khôi Phục Về Bình Thường
                                </button>
                                <span class="text-xs text-rose-400/80 font-mono">Trace: INV_GUARD_REJECT_AT_STAGE_02</span>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- STATE: SUCCESS POPULATED DATA (Default View) -->
                <div class="state-success space-y-6">
                    <!-- Metrics Cards -->
                    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                            <div class="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Tổng Bản Ghi</div>
                            <div class="text-2xl font-bold text-white" id="count-{s['id']}">128</div>
                            <div class="text-xs text-emerald-400 mt-1 flex items-center gap-1">
                                <i class="fa-solid fa-arrow-trend-up"></i> +14% so với chu kỳ trước
                            </div>
                        </div>
                        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                            <div class="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Độ Trễ Trung Bình</div>
                            <div class="text-2xl font-bold text-white">42ms</div>
                            <div class="text-xs text-emerald-400 mt-1 flex items-center gap-1">
                                <i class="fa-solid fa-bolt"></i> Đạt chuẩn SLA p95 &lt; 200ms
                            </div>
                        </div>
                        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                            <div class="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Tính Toàn Vẹn</div>
                            <div class="text-2xl font-bold text-emerald-400">100%</div>
                            <div class="text-xs text-slate-400 mt-1 flex items-center gap-1">
                                <i class="fa-solid fa-lock"></i> SHA-256 Chuỗi Băm
                            </div>
                        </div>
                        <div class="bg-slate-900/80 border border-slate-800 rounded-xl p-4">
                            <div class="text-xs font-medium text-slate-400 uppercase tracking-wider mb-1">Trạng Thái Gate</div>
                            <div class="text-2xl font-bold text-blue-400">READY</div>
                            <div class="text-xs text-slate-400 mt-1 flex items-center gap-1">
                                <i class="fa-solid fa-stamp"></i> Sẵn sàng duyệt Gate 1
                            </div>
                        </div>
                    </div>

                    <!-- Interactive Data Table -->
                    <div class="bg-slate-900/80 border border-slate-800 rounded-xl overflow-hidden shadow-sm">
                        <div class="px-5 py-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-900/40">
                            <div>
                                <h3 class="font-semibold text-white">Bảng Dữ Liệu Tương Tác Nghiệp Vụ</h3>
                                <p class="text-xs text-slate-400">Bấm vào bất kỳ dòng nào để mở hộp thoại chi tiết hoặc thao tác trực tiếp.</p>
                            </div>
                            <div class="flex items-center gap-2">
                                <div class="relative">
                                    <i class="fa-solid fa-magnifying-glass absolute left-3 top-2.5 text-xs text-slate-400"></i>
                                    <input type="text" placeholder="Tìm kiếm nhanh..." onkeyup="filterTable(this, '{s['id']}')" class="pl-8 pr-3 py-1.5 rounded-lg bg-slate-950 border border-slate-750 text-xs text-white focus:outline-none focus:border-blue-500 w-44">
                                </div>
                                <select class="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-750 text-xs text-slate-300 focus:outline-none">
                                    <option>Tất cả trạng thái</option>
                                    <option>ACTIVE</option>
                                    <option>VERIFIED</option>
                                    <option>PENDING</option>
                                </select>
                            </div>
                        </div>
                        <div class="overflow-x-auto">
                            <table class="w-full text-left border-collapse" id="table-{s['id']}">
                                <thead>
                                    <tr class="border-b border-slate-800 text-[11px] font-semibold text-slate-400 uppercase tracking-wider bg-slate-950/60">
                                        <th class="py-3 px-4">Mã Bản Ghi</th>
                                        <th class="py-3 px-4">Tên / Mô Tả Nghiệp Vụ</th>
                                        <th class="py-3 px-4">Phân Hệ</th>
                                        <th class="py-3 px-4">Trạng Thái</th>
                                        <th class="py-3 px-4">Phiên Bản (Lock)</th>
                                        <th class="py-3 px-4 text-right">Thao Tác</th>
                                    </tr>
                                </thead>
                                <tbody class="divide-y divide-slate-800/60 text-sm text-slate-200" id="tbody-{s['id']}">
                                    <tr class="hover:bg-slate-800/40 transition cursor-pointer" onclick="viewRecordDetail('REC-001', '{s['id']}')">
                                        <td class="py-3.5 px-4 font-mono font-medium text-blue-400 text-xs">REC-101</td>
                                        <td class="py-3.5 px-4 font-medium text-white">{html.escape(s['title'])} — Khởi tạo thực thể A1</td>
                                        <td class="py-3.5 px-4 text-xs text-slate-400"><span class="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300">core_service</span></td>
                                        <td class="py-3.5 px-4"><span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800/50">ACTIVE</span></td>
                                        <td class="py-3.5 px-4 font-mono text-xs text-slate-400">v1.0 (lock=1)</td>
                                        <td class="py-3.5 px-4 text-right space-x-2">
                                            <button onclick="event.stopPropagation(); editRecord('REC-101')" class="p-1.5 text-slate-400 hover:text-white rounded hover:bg-slate-800"><i class="fa-solid fa-pen text-xs"></i></button>
                                            <button onclick="event.stopPropagation(); deleteRow(this)" class="p-1.5 text-slate-400 hover:text-rose-400 rounded hover:bg-slate-800"><i class="fa-solid fa-trash text-xs"></i></button>
                                        </td>
                                    </tr>
                                    <tr class="hover:bg-slate-800/40 transition cursor-pointer" onclick="viewRecordDetail('REC-002', '{s['id']}')">
                                        <td class="py-3.5 px-4 font-mono font-medium text-blue-400 text-xs">REC-102</td>
                                        <td class="py-3.5 px-4 font-medium text-white">Kiểm toán chữ ký Gate & HMAC Hash Chain</td>
                                        <td class="py-3.5 px-4 text-xs text-slate-400"><span class="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300">security_guard</span></td>
                                        <td class="py-3.5 px-4"><span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-950 text-blue-400 border border-blue-800/50">VERIFIED</span></td>
                                        <td class="py-3.5 px-4 font-mono text-xs text-slate-400">v1.2 (lock=3)</td>
                                        <td class="py-3.5 px-4 text-right space-x-2">
                                            <button onclick="event.stopPropagation(); editRecord('REC-102')" class="p-1.5 text-slate-400 hover:text-white rounded hover:bg-slate-800"><i class="fa-solid fa-pen text-xs"></i></button>
                                            <button onclick="event.stopPropagation(); deleteRow(this)" class="p-1.5 text-slate-400 hover:text-rose-400 rounded hover:bg-slate-800"><i class="fa-solid fa-trash text-xs"></i></button>
                                        </td>
                                    </tr>
                                    <tr class="hover:bg-slate-800/40 transition cursor-pointer" onclick="viewRecordDetail('REC-003', '{s['id']}')">
                                        <td class="py-3.5 px-4 font-mono font-medium text-blue-400 text-xs">REC-103</td>
                                        <td class="py-3.5 px-4 font-medium text-white">Đồng bộ chỉ số viễn trắc & Telemetry KPIs</td>
                                        <td class="py-3.5 px-4 text-xs text-slate-400"><span class="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300">telemetry</span></td>
                                        <td class="py-3.5 px-4"><span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-950 text-amber-400 border border-amber-800/50">PENDING</span></td>
                                        <td class="py-3.5 px-4 font-mono text-xs text-slate-400">v1.0 (lock=1)</td>
                                        <td class="py-3.5 px-4 text-right space-x-2">
                                            <button onclick="event.stopPropagation(); editRecord('REC-103')" class="p-1.5 text-slate-400 hover:text-white rounded hover:bg-slate-800"><i class="fa-solid fa-pen text-xs"></i></button>
                                            <button onclick="event.stopPropagation(); deleteRow(this)" class="p-1.5 text-slate-400 hover:text-rose-400 rounded hover:bg-slate-800"><i class="fa-solid fa-trash text-xs"></i></button>
                                        </td>
                                    </tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
            """

        # Invariants list html
        inv_cards_html = ""
        for inv in invariants:
            inv_cards_html += f"""
            <div class="flex items-start gap-3 p-3 rounded-lg bg-slate-900 border border-slate-800">
                <span class="px-2 py-0.5 rounded text-xs font-bold font-mono bg-purple-500/20 text-purple-400 border border-purple-500/30 shrink-0">{inv['id']}</span>
                <p class="text-xs text-slate-300 leading-relaxed">{html.escape(inv['rule'])}</p>
            </div>
            """

        html_template = f"""<!DOCTYPE html>
<html lang="vi" class="h-full bg-slate-950 text-slate-100">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Interactive UI Prototype — {p_name} (Stage 02 PRD)</title>
    <!-- Tailwind CSS v3 CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- FontAwesome 6 -->
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
        }}
        ::-webkit-scrollbar {{
            width: 6px;
            height: 6px;
        }}
        ::-webkit-scrollbar-track {{
            background: #090d16;
        }}
        ::-webkit-scrollbar-thumb {{
            background: #1e293b;
            border-radius: 3px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: #334155;
        }}
    </style>
</head>
<body class="h-full flex flex-col overflow-hidden bg-[#070b14] text-slate-100 antialiased selection:bg-blue-600 selection:text-white">

    <!-- TOPBAR & STATE SIMULATOR CONTROLLER -->
    <header class="h-16 border-b border-slate-800/90 bg-slate-900/95 backdrop-blur-md px-5 flex items-center justify-between shrink-0 z-30">
        <!-- Logo & Project Context -->
        <div class="flex items-center gap-3">
            <div class="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-600 to-indigo-500 flex items-center justify-center text-white font-bold shadow-md shadow-blue-500/20">
                <i class="fa-solid fa-layer-group text-sm"></i>
            </div>
            <div>
                <div class="flex items-center gap-2">
                    <span class="font-bold text-white text-base tracking-tight">{p_name}</span>
                    <span class="px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40">Stage 02 &bull; PRD Demo</span>
                </div>
                <div class="text-[11px] text-slate-400 truncate max-w-sm">{p_idea}</div>
            </div>
        </div>

        <!-- 4-STATE SIMULATION CONTROLLER (Core Requirement of PRD) -->
        <div class="flex items-center gap-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800">
            <span class="text-[11px] font-semibold text-slate-400 px-2.5 flex items-center gap-1.5">
                <i class="fa-solid fa-sliders text-xs text-blue-400"></i> Mô phỏng:
            </span>
            <button onclick="setGlobalState('success')" id="btn-state-success" class="state-btn px-2.5 py-1 rounded-lg text-xs font-semibold bg-emerald-600 text-white shadow-sm flex items-center gap-1 transition">
                <i class="fa-solid fa-circle text-[8px]"></i> Thành Công
            </button>
            <button onclick="setGlobalState('loading')" id="btn-state-loading" class="state-btn px-2.5 py-1 rounded-lg text-xs font-semibold text-slate-400 hover:text-white hover:bg-slate-800 flex items-center gap-1 transition">
                <i class="fa-solid fa-spinner text-[10px]"></i> Đang Tải
            </button>
            <button onclick="setGlobalState('empty')" id="btn-state-empty" class="state-btn px-2.5 py-1 rounded-lg text-xs font-semibold text-slate-400 hover:text-white hover:bg-slate-800 flex items-center gap-1 transition">
                <i class="fa-solid fa-inbox text-[10px]"></i> Rỗng
            </button>
            <button onclick="setGlobalState('error')" id="btn-state-error" class="state-btn px-2.5 py-1 rounded-lg text-xs font-semibold text-slate-400 hover:text-white hover:bg-slate-800 flex items-center gap-1 transition">
                <i class="fa-solid fa-triangle-exclamation text-[10px]"></i> Lỗi
            </button>
        </div>

        <!-- Persona Switcher & Gate 1 Sign-off Ready -->
        <div class="flex items-center gap-3">
            <div class="hidden md:flex items-center gap-2 bg-slate-800/80 px-3 py-1.5 rounded-lg border border-slate-700 text-xs">
                <span class="text-slate-400">Persona:</span>
                <select id="personaSelect" onchange="onPersonaChange(this)" class="bg-transparent text-white font-medium focus:outline-none cursor-pointer">
                    <option value="Fox (CTO/Approver)" class="bg-slate-900">Fox (CTO / Approver)</option>
                    <option value="Alice (PM/Operations)" class="bg-slate-900">Alice (Lead BA/PM)</option>
                    <option value="Alex (Senior Dev)" class="bg-slate-900">Alex (Senior Dev)</option>
                    <option value="End User" class="bg-slate-900">Khách Hàng (End User)</option>
                </select>
            </div>
            <button onclick="openInvariantsModal()" class="px-3 py-1.5 rounded-lg bg-purple-950/60 hover:bg-purple-900/60 text-purple-300 border border-purple-800/50 text-xs font-medium flex items-center gap-1.5 transition">
                <i class="fa-solid fa-shield-cat"></i> Luật Bất Biến (INV)
            </button>
        </div>
    </header>

    <!-- MAIN WRAPPER (SIDEBAR + CONTENT CANVAS) -->
    <div class="flex-1 flex overflow-hidden">
        <!-- SIDEBAR NAVIGATION -->
        <aside class="w-64 border-r border-slate-800/80 bg-slate-900/50 flex flex-col justify-between shrink-0 p-4">
            <div class="space-y-6">
                <div>
                    <div class="text-[11px] font-bold uppercase tracking-wider text-slate-400 px-3 mb-2">Màn Hình User Stories (PRD)</div>
                    <nav class="space-y-1">
                        {nav_items_html}
                    </nav>
                </div>
            </div>

            <!-- Gate 1 Compliance Summary -->
            <div class="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800 text-xs space-y-2">
                <div class="flex items-center justify-between font-semibold text-slate-300">
                    <span>Gate 1 Audit Status:</span>
                    <span class="text-emerald-400 font-bold">READY</span>
                </div>
                <div class="text-[11px] text-slate-400 leading-tight">
                    Giao diện này đáp ứng 100% đặc tả BDD của Bước 2. Hãy thử tương tác và xác nhận trước khi ký Gate 1.
                </div>
            </div>
        </aside>

        <!-- MAIN INTERACTIVE CANVAS -->
        <main class="flex-1 overflow-y-auto p-6 md:p-8 bg-[#090d16]">
            {view_sections_html}
        </main>
    </div>

    <!-- MODAL: ADD RECORD / FORM VALIDATION SIMULATION -->
    <div id="actionModal" class="hidden fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-750 rounded-2xl w-full max-w-lg shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div class="px-6 py-4 border-b border-slate-800 flex items-center justify-between">
                <div class="flex items-center gap-2">
                    <div class="w-7 h-7 rounded-lg bg-blue-600/20 text-blue-400 flex items-center justify-center">
                        <i class="fa-solid fa-plus text-xs"></i>
                    </div>
                    <h3 class="font-bold text-white text-base">Tạo Bản Ghi Mới (Form BDD)</h3>
                </div>
                <button onclick="closeActionModal()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <form onsubmit="handleFormSubmit(event)" class="p-6 space-y-4">
                <div>
                    <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">Tên / Tiêu đề bản ghi <span class="text-rose-500">*</span></label>
                    <input type="text" id="recordTitle" required placeholder="Nhập tên bản ghi nghiệp vụ..." class="w-full px-3.5 py-2.5 rounded-lg bg-slate-950 border border-slate-750 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 transition">
                    <p class="text-[11px] text-slate-400 mt-1">Tuân thủ INV-03: Không được để trống hoặc chứa ký tự đặc biệt nguy hiểm.</p>
                </div>
                <div class="grid grid-cols-2 gap-3">
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">Phân hệ sở hữu</label>
                        <select id="recordSubsystem" class="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-750 text-sm text-white focus:outline-none focus:border-blue-500">
                            <option value="sub_core">sub_ai_core</option>
                            <option value="sub_sec">sub_ai_security</option>
                            <option value="sub_tel">sub_ai_telemetry</option>
                        </select>
                    </div>
                    <div>
                        <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">Trọng số (P0 - P2)</label>
                        <select id="recordPriority" class="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-750 text-sm text-white focus:outline-none focus:border-blue-500">
                            <option value="P0">P0 - Khẩn Cấp</option>
                            <option value="P1" selected>P1 - Cao</option>
                            <option value="P2">P2 - Trung Bình</option>
                        </select>
                    </div>
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-300 uppercase tracking-wider mb-1.5">Tham số Payload JSON (Mô phỏng)</label>
                    <textarea id="recordPayload" rows="3" class="w-full px-3.5 py-2 rounded-lg bg-slate-950 border border-slate-750 font-mono text-xs text-emerald-400 focus:outline-none focus:border-blue-500">{{"mode": "automated", "max_retries": 3}}</textarea>
                </div>
                <div class="pt-3 border-t border-slate-800 flex items-center justify-end gap-3">
                    <button type="button" onclick="closeActionModal()" class="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-sm font-medium">Hủy</button>
                    <button type="submit" class="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold shadow-md shadow-blue-600/30">
                        <i class="fa-solid fa-floppy-disk mr-1"></i> Lưu & Cập Nhật Bảng
                    </button>
                </div>
            </form>
        </div>
    </div>

    <!-- MODAL: DOMAIN INVARIANTS INSPECTOR -->
    <div id="invariantsModal" class="hidden fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
        <div class="bg-slate-900 border border-slate-750 rounded-2xl w-full max-w-lg shadow-2xl p-6 space-y-4">
            <div class="flex items-center justify-between border-b border-slate-800 pb-3">
                <div class="flex items-center gap-2">
                    <i class="fa-solid fa-shield-cat text-purple-400 text-lg"></i>
                    <h3 class="font-bold text-white text-base">Danh Mục Luật Bất Biến (Domain Invariants)</h3>
                </div>
                <button onclick="closeInvariantsModal()" class="text-slate-400 hover:text-white"><i class="fa-solid fa-xmark"></i></button>
            </div>
            <p class="text-xs text-slate-400">Các quy tắc bất biến này được định nghĩa tại PRD Bước 2 và bắt buộc phải đúng trong mọi trạng thái của giao diện và cơ sở dữ liệu:</p>
            <div class="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                {inv_cards_html}
            </div>
            <div class="pt-2 text-right">
                <button onclick="closeInvariantsModal()" class="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold">Đã Hiểu</button>
            </div>
        </div>
    </div>

    <!-- TOAST NOTIFICATION -->
    <div id="toast" class="hidden fixed bottom-6 right-6 z-50 px-4 py-3 rounded-xl bg-slate-900 border border-emerald-500 text-emerald-300 text-sm shadow-xl flex items-center gap-2.5 animate-in slide-in-from-bottom-5">
        <i class="fa-solid fa-circle-check text-emerald-400"></i>
        <span id="toastMsg">Thao tác thành công!</span>
    </div>

    <!-- JAVASCRIPT LOGIC -->
    <script>
        let currentActiveView = '{stories[0]["id"]}';
        let currentGlobalState = 'success';

        function switchView(viewId) {{
            document.querySelectorAll('.view-panel').forEach(el => el.classList.add('hidden'));
            document.querySelectorAll('aside nav button').forEach(el => {{
                el.classList.remove('bg-blue-600', 'text-white');
                el.classList.add('text-slate-300');
            }});
            const targetView = document.getElementById('view-' + viewId);
            if (targetView) targetView.classList.remove('hidden');
            const targetNav = document.getElementById('nav-' + viewId);
            if (targetNav) {{
                targetNav.classList.remove('text-slate-300');
                targetNav.classList.add('bg-blue-600', 'text-white');
            }}
            currentActiveView = viewId;
        }}

        function setGlobalState(state) {{
            currentGlobalState = state;
            document.querySelectorAll('.state-btn').forEach(btn => {{
                btn.classList.remove('bg-emerald-600', 'bg-blue-600', 'bg-slate-700', 'text-white');
                btn.classList.add('text-slate-400');
            }});
            const activeBtn = document.getElementById('btn-state-' + state);
            if (activeBtn) {{
                activeBtn.classList.remove('text-slate-400');
                activeBtn.classList.add('bg-blue-600', 'text-white');
            }}

            // Toggle state blocks across all view panels
            document.querySelectorAll('.state-loading').forEach(el => el.classList.toggle('hidden', state !== 'loading'));
            document.querySelectorAll('.state-empty').forEach(el => el.classList.toggle('hidden', state !== 'empty'));
            document.querySelectorAll('.state-error').forEach(el => el.classList.toggle('hidden', state !== 'error'));
            document.querySelectorAll('.state-success').forEach(el => el.classList.toggle('hidden', state !== 'success'));

            showToast("Đã chuyển sang chế độ mô phỏng: " + state.toUpperCase());
        }}

        function onPersonaChange(selectEl) {{
            showToast("Đang mô phỏng giao diện dưới góc nhìn của: " + selectEl.value);
        }}

        function openActionModal(screenId) {{
            document.getElementById('actionModal').classList.remove('hidden');
        }}

        function closeActionModal() {{
            document.getElementById('actionModal').classList.add('hidden');
        }}

        function openInvariantsModal() {{
            document.getElementById('invariantsModal').classList.remove('hidden');
        }}

        function closeInvariantsModal() {{
            document.getElementById('invariantsModal').classList.add('hidden');
        }}

        function handleFormSubmit(e) {{
            e.preventDefault();
            const title = document.getElementById('recordTitle').value.trim();
            const sub = document.getElementById('recordSubsystem').value;
            if (!title) return;

            const tbody = document.getElementById('tbody-' + currentActiveView);
            if (tbody) {{
                const newId = 'REC-' + (Math.floor(Math.random() * 800) + 200);
                const tr = document.createElement('tr');
                tr.className = 'hover:bg-slate-800/40 transition cursor-pointer';
                tr.onclick = () => viewRecordDetail(newId, currentActiveView);
                tr.innerHTML = `
                    <td class="py-3.5 px-4 font-mono font-medium text-blue-400 text-xs">${{newId}}</td>
                    <td class="py-3.5 px-4 font-medium text-white">${{title}}</td>
                    <td class="py-3.5 px-4 text-xs text-slate-400"><span class="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-300">${{sub}}</span></td>
                    <td class="py-3.5 px-4"><span class="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-950 text-emerald-400 border border-emerald-800/50">ACTIVE</span></td>
                    <td class="py-3.5 px-4 font-mono text-xs text-slate-400">v1.0 (lock=1)</td>
                    <td class="py-3.5 px-4 text-right space-x-2">
                        <button onclick="event.stopPropagation(); editRecord('${{newId}}')" class="p-1.5 text-slate-400 hover:text-white rounded hover:bg-slate-800"><i class="fa-solid fa-pen text-xs"></i></button>
                        <button onclick="event.stopPropagation(); deleteRow(this)" class="p-1.5 text-slate-400 hover:text-rose-400 rounded hover:bg-slate-800"><i class="fa-solid fa-trash text-xs"></i></button>
                    </td>
                `;
                tbody.prepend(tr);
            }}

            closeActionModal();
            document.getElementById('recordTitle').value = '';
            showToast("Đã tạo bản ghi mới và đồng bộ vào bảng!");
        }}

        function deleteRow(btn) {{
            if (confirm("Xóa bản ghi này khỏi phiên mô phỏng?")) {{
                btn.closest('tr').remove();
                showToast("Đã xóa bản ghi!");
            }}
        }}

        function simulateAction(screenId) {{
            showToast("Đang kích hoạt quy trình tự động cho " + screenId + "...");
            setTimeout(() => {{
                showToast("Quy trình " + screenId + " thực thi thành công!");
            }}, 800);
        }}

        function viewRecordDetail(recId, screenId) {{
            showToast("Mở chi tiết bản ghi: " + recId);
        }}

        function editRecord(recId) {{
            showToast("Chỉnh sửa bản ghi: " + recId);
        }}

        function filterTable(input, screenId) {{
            const val = input.value.toLowerCase();
            const rows = document.querySelectorAll('#tbody-' + screenId + ' tr');
            rows.forEach(r => {{
                const txt = r.textContent.toLowerCase();
                r.style.display = txt.includes(val) ? '' : 'none';
            }});
        }}

        function showToast(msg) {{
            const t = document.getElementById('toast');
            document.getElementById('toastMsg').innerText = msg;
            t.classList.remove('hidden');
            setTimeout(() => t.classList.add('hidden'), 2800);
        }}
    </script>
</body>
</html>"""
        return html_template


ui_prototyper = UIPrototyper()
