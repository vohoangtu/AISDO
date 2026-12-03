"""Engagement scenarios for company software delivery.

`project_type` stays the SDLC rigor (enterprise, standard_agile, hotfix,
maintenance). `delivery_scenario` says how the company entered the work:
building from scratch, continuing an existing codebase, or taking over a
half-finished project. The living dossier is `docs/ENGAGEMENT/CONTEXT.md`.
"""

from __future__ import annotations

import os
import re
import stat
from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.memory_ledger import rank_facts
from app.wayfinder import (
    apply_wayfinder_action,
    frontier_tickets,
    map_index,
    overdue_milestones,
    open_wave,
    project_decisions,
    remember_decision_ticket,
    render_map_markdown,
    seed_wayfinder,
)

ENGAGEMENT_DOC_REL = "docs/ENGAGEMENT/CONTEXT.md"
SCENARIO_ORDER = ("greenfield", "brownfield", "migration")

_SKIP_DIRS = {
    ".git", ".svn", ".hg", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", "target", ".aisdo", "workspaces", "releases",
}
_MARKER_NAMES = {
    "readme", "readme.md", "readme.txt",
    "pyproject.toml", "requirements.txt", "setup.py", "pipfile",
    "package.json", "go.mod", "cargo.toml", "composer.json", "pom.xml",
    "build.gradle", "build.gradle.kts", "gemfile", "dockerfile",
    "docker-compose.yml", "docker-compose.yaml",
}
_PROGRESS = {"PLANNED", "IN_PROGRESS", "DONE", "BLOCKED"}
_DECISION = {"PROPOSED", "ACCEPTED", "SUPERSEDED"}
_GAP = {"OPEN", "ACCEPTED", "DEFERRED", "CLOSED"}
_DEBT = {"OPEN", "MITIGATING", "ACCEPTED", "CLOSED"}
_QUESTION = {"OPEN", "ANSWERED"}
_ASSESSMENT = {"DRAFT", "IN_REVIEW", "ACCEPTED"}
_SEVERITY = {"P0", "P1", "P2"}
_ID_RE = re.compile(r"^(DEC|MS|OB|GAP|DEBT|WAVE|Q|HF|PAR|RISK|TEAM|RT|AN)-\d{1,4}$")
_ALIASES = {
    "": "",
    "greenfield": "greenfield",
    "greenfield_long_lived": "greenfield",
    "xay_moi": "greenfield",
    "brownfield": "brownfield",
    "brownfield_continue": "brownfield",
    "existing": "brownfield",
    "migration": "migration",
    "takeover": "migration",
    "migration_takeover": "migration",
}


def _guidance(*lines: str) -> Dict[int, str]:
    return {index + 1: line for index, line in enumerate(lines)}


DELIVERY_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "greenfield": {
        "id": "greenfield",
        "name": "Xây mới dài hạn",
        "tagline": "Dự án lớn làm từ đầu, sống nhiều tháng, giữ quyết định và lộ trình.",
        "use_when": (
            "Dùng khi công ty bắt đầu một sản phẩm chưa có mã nguồn. "
            "AISDO mở workspace trống, đi đủ 9 giai đoạn và lưu ADR cùng cột mốc để đội còn đọc lại sau nhiều tháng."
        ),
        "requires_repo": False,
        "forbids_repo": True,
        "horizon": "months",
        "repo_required_message": "",
        "repo_forbidden_message": (
            "Kịch bản xây mới dài hạn khởi tạo workspace trống. "
            "Hãy chọn brownfield hoặc migration khi đã có Git repository."
        ),
        "stage_guidance": _guidance(
            "Phân tích bài toán mới, phạm vi nhiều tháng, giả định và rủi ro. Chưa có mã nguồn để bám.",
            "PRD theo từng cột mốc có thể phát hành. Sprint đầu chỉ nhận lát cắt dọc nhỏ nhất của tầm nhìn.",
            "Mỗi ADR ghi bối cảnh, phương án đã xét, quyết định và hệ quả trong nhiều tháng. Giữ tech stack đã chốt.",
            "WBS gắn với MS-01 đến MS-04. Việc của sprint hiện tại tách khỏi lộ trình các tháng sau.",
            "Lập trình đúng lát cắt của cột mốc đang mở, kèm unit test.",
            "Kiểm thử theo cột mốc đang mở và các invariant đã chốt.",
            "Hồ sơ phát hành ghi phiên bản, checksum và cách rollback của lát cắt này.",
            "Runbook vận hành cho lát cắt vừa phát hành, để chu kỳ sau còn đọc lại.",
            "Tổng kết quyết định còn hiệu lực, cột mốc đã xong và bài học đưa vào hồ sơ sống.",
        ),
    },
    "brownfield": {
        "id": "brownfield",
        "name": "Phát triển tiếp mã có sẵn",
        "tagline": "Vào một codebase đang chạy, hiểu nó, rồi thêm tính năng mà không phá hành vi cũ.",
        "use_when": (
            "Dùng khi công ty nhận một hệ thống đã có Git repository và phải phát triển tiếp. "
            "AISDO chụp baseline, lập checklist onboard và xếp test bảo vệ trước tính năng mới."
        ),
        "requires_repo": True,
        "forbids_repo": False,
        "horizon": "living_system",
        "repo_required_message": "Kịch bản phát triển tiếp mã có sẵn cần đường dẫn gốc của Git repository đang chạy.",
        "repo_forbidden_message": "",
        "stage_guidance": _guidance(
            "Mô tả hệ thống đang chạy từ baseline (cây thư mục, marker, codemap). Tách hành vi đã có và việc sắp thêm.",
            "Mỗi user story mới nêu hành vi cũ phải giữ nguyên.",
            "Kiến trúc mở rộng trên ranh giới module hiện có. ADR ghi vùng không được đụng.",
            "WBS xếp task tìm hiểu và test bảo vệ trước task tính năng. Module cũ dùng action MODIFY.",
            "Sửa hẹp trong module đã hiểu. Test cũ phải còn chạy.",
            "Chạy regression của hành vi cũ trước khi nhận xét tính năng mới.",
            "Phát hành nhỏ, có đường lùi về commit baseline.",
            "Runbook ghi lệnh test và cách phát hiện hồi quy trên hệ thống đang sống.",
            "Cập nhật codemap và các câu hỏi onboard đã trả lời vào hồ sơ sống.",
        ),
    },
    "migration": {
        "id": "migration",
        "name": "Tiếp quản dự án dở dang",
        "tagline": "Nhận việc giữa chừng: đánh giá hiện trạng, khoảng trống, nợ kỹ thuật, rồi cắt chuyển từng wave.",
        "use_when": (
            "Dùng khi một đội khác để lại sản phẩm làm dở, hoặc công ty phải chuyển stack mà không tắt hệ thống một lần. "
            "AISDO lập phiếu hiện trạng, sổ nợ và bốn wave cắt chuyển tăng dần."
        ),
        "requires_repo": True,
        "forbids_repo": False,
        "horizon": "cutover",
        "repo_required_message": "Kịch bản tiếp quản dự án dở dang cần đường dẫn gốc của Git repository hiện tại.",
        "repo_forbidden_message": "",
        "stage_guidance": _guidance(
            "Lập hiện trạng: phần đang chạy, phần dở, khoảng trống và nợ. Chưa lập kế hoạch viết lại toàn bộ.",
            "PRD chỉ đặc tả lát cắt của wave đang mở. Phần chưa cắt chuyển ghi là chưa chuyển.",
            "Kiến trúc strangler: façade tương thích, dữ liệu phải giữ, rollback từng wave. ADR keep-or-rewrite cho từng vùng.",
            "WBS nằm trong wave hiện tại. Wave sau chờ tiêu chí thoát của wave trước.",
            "Chỉ sinh mã cho wave đang mở.",
            "Kiểm thử tương thích với hành vi cũ của phần vừa cắt.",
            "Hồ sơ phát hành của wave gồm kế hoạch quay lại stack nguồn.",
            "Vận hành song song trong lúc cutover: cách biết traffic còn đi stack cũ.",
            "Ghi wave đã xong, nợ còn mở và quyết định rút stack cũ.",
        ),
    },
}


def list_delivery_scenarios() -> List[Dict[str, Any]]:
    return [public_profile(scenario_id) for scenario_id in SCENARIO_ORDER]


def public_profile(scenario_id: str) -> Dict[str, Any]:
    profile = DELIVERY_SCENARIOS[scenario_id]
    return {
        "id": profile["id"],
        "name": profile["name"],
        "tagline": profile["tagline"],
        "use_when": profile["use_when"],
        "requires_repo": profile["requires_repo"],
        "forbids_repo": profile["forbids_repo"],
        "horizon": profile["horizon"],
        "stage_guidance": {str(key): value for key, value in profile["stage_guidance"].items()},
    }


def resolve_delivery_scenario(raw: str, *, has_repo: bool) -> str:
    key = (raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in _ALIASES:
        raise ValueError("Kịch bản bàn giao không hợp lệ. Chọn greenfield, brownfield hoặc migration.")
    scenario = _ALIASES[key] or ("brownfield" if has_repo else "greenfield")
    profile = DELIVERY_SCENARIOS[scenario]
    if profile["requires_repo"] and not has_repo:
        raise ValueError(profile["repo_required_message"])
    if profile["forbids_repo"] and has_repo:
        raise ValueError(profile["repo_forbidden_message"])
    return scenario


def summarize_source_repo(repo_path: str) -> Dict[str, Any]:
    """Filename inventory inside a validated Git root. Does not read file contents or follow symlinks."""
    empty = {
        "file_count": 0,
        "dir_count": 0,
        "truncated": False,
        "top_level": [],
        "extensions": [],
        "markers": [],
    }
    root = os.path.realpath(os.path.expanduser((repo_path or "").strip()))
    if not root or not os.path.isdir(root):
        return empty

    stack = [(root, 0)]
    seen = 0
    ext_counts: Dict[str, int] = {}
    markers: List[str] = []
    top_level: List[str] = []
    file_count = 0
    dir_count = 0
    truncated = False
    while stack and not truncated:
        current, depth = stack.pop()
        try:
            iterator = os.scandir(current)
        except OSError:
            continue
        with iterator:
            for entry in iterator:
                seen += 1
                if seen > 4000:
                    truncated = True
                    break
                try:
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISLNK(info.st_mode):
                    continue
                candidate = os.path.realpath(os.path.join(current, entry.name))
                if candidate != root and not candidate.startswith(root + os.sep):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if entry.name.casefold() in _SKIP_DIRS:
                        continue
                    dir_count += 1
                    if depth == 0 and len(top_level) < 40:
                        top_level.append(entry.name + "/")
                    if depth < 6:
                        stack.append((candidate, depth + 1))
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                file_count += 1
                if depth == 0 and len(top_level) < 40:
                    top_level.append(entry.name)
                extension = os.path.splitext(entry.name)[1].lower() or "(none)"
                ext_counts[extension] = ext_counts.get(extension, 0) + 1
                if entry.name.casefold() in _MARKER_NAMES or entry.name.lower().endswith(".csproj"):
                    relative = os.path.relpath(candidate, root)
                    if len(markers) < 30:
                        markers.append(relative)
    extensions = [
        {"ext": ext, "count": count}
        for ext, count in sorted(ext_counts.items(), key=lambda item: (-item[1], item[0]))[:8]
    ]
    return {
        "file_count": file_count,
        "dir_count": dir_count,
        "truncated": truncated,
        "top_level": top_level,
        "extensions": extensions,
        "markers": markers,
    }


def _clip(value: Any, limit: int, *, required: bool = False, label: str = "nội dung") -> str:
    text = "" if value is None else str(value)
    text = text.replace("\x00", "").strip()
    if required and not text:
        raise ValueError(f"Thiếu {label}.")
    if len(text) > limit:
        raise ValueError(f"{label} vượt quá {limit} ký tự.")
    return text


def _now() -> str:
    return datetime.now().isoformat()


def _record(record_id: str, **fields: Any) -> Dict[str, Any]:
    fields["id"] = record_id
    return fields


def _greenfield_milestones() -> List[Dict[str, Any]]:
    rows = [
        (2, "MS-01", "Chốt Intake và PRD", "Gate 1 đã ký, phạm vi lát cắt đầu đã khóa."),
        (3, "MS-02", "Chốt kiến trúc và ADR", "Gate 2 đã ký, các quyết định kiến trúc còn hiệu lực."),
        (5, "MS-03", "Lát cắt dọc đầu tiên", "Một luồng nghiệp vụ chạy được trong workspace, có unit test."),
        (7, "MS-04", "Phát hành vận hành", "Gate 3 đã ký và runbook của lát cắt này đã lưu."),
    ]
    return [
        _record(code, title=title, status="PLANNED", target="", stage_anchor=stage, outcome=outcome)
        for stage, code, title, outcome in rows
    ]


def _brownfield_onboarding(imported_count: int) -> List[Dict[str, Any]]:
    rows = [
        ("OB-01", "Khóa baseline mã nguồn và codemap", "DONE",
         f"Đã chụp lúc khởi tạo. Python đã nhập: {max(int(imported_count), 0)} file."),
        ("OB-02", "Đọc luồng chính và ranh giới module", "PLANNED", ""),
        ("OB-03", "Ghi hành vi hiện có trước khi sửa", "PLANNED", ""),
        ("OB-04", "Thêm tính năng sau một lớp kiểm thử bảo vệ", "PLANNED", ""),
    ]
    return [
        _record(code, title=title, status=status, notes=notes)
        for code, title, status, notes in rows
    ]


def _migration_waves() -> List[Dict[str, Any]]:
    rows = [
        ("WAVE-0", "Kiểm kê hiện trạng và điểm dừng an toàn", "inventory",
         "Có danh mục module, lệnh test đang chạy và nợ kỹ thuật P0."),
        ("WAVE-1", "Dựng mặt tiền tương thích", "strangler",
         "Luồng đọc đi qua façade mới, luồng ghi cũ vẫn sống, rollback được."),
        ("WAVE-2", "Cắt chuyển tăng dần theo lát dọc", "incremental",
         "Một nghiệp vụ P0 chạy trên stack đích và có kế hoạch quay lại."),
        ("WAVE-3", "Rút stack cũ", "decommission",
         "Không còn traffic production trên stack nguồn. Runbook đã cập nhật."),
    ]
    return [
        _record(code, title=title, strategy=strategy, status="PLANNED", exit_criteria=criteria, notes="")
        for code, title, strategy, criteria in rows
    ]


def build_initial_context(
    *,
    scenario: str,
    idea: str,
    tech_stack: str,
    source_repo: str,
    in_place: bool,
    import_info: Dict[str, Any] | None,
    repo_summary: Dict[str, Any] | None,
    source_stack: str,
    takeover_notes: str,
    now_iso: str,
) -> Dict[str, Any]:
    profile = DELIVERY_SCENARIOS[scenario]
    imported = import_info or {}
    imported_files = [str(name) for name in (imported.get("imported_files") or [])][:20]
    summary = repo_summary or {}
    idea_clip = _clip((idea or "")[:500], 500)
    context: Dict[str, Any] = {
        "scenario": scenario,
        "legacy_inferred": False,
        "doc_path": ENGAGEMENT_DOC_REL,
        "notes": "",
        "open_questions": [],
        "decisions": [],
        "milestones": [],
        "onboarding": [],
        "gaps": [],
        "tech_debt": [],
        "cutover_waves": [],
        "assessment": {},
        "baseline": {},
        "release_line": {"version": "v1.0.0", "channel": "main", "open_hotfix_id": ""},
        "hotfixes": [],
        "parity_checks": [],
        "risks": [],
        "teams": [],
        "release_trains": [],
        "analysis_items": [],
        "analysis_overlays": {},
        "updated_at": now_iso,
    }
    if scenario == "greenfield":
        context["milestones"] = _greenfield_milestones()
        context["decisions"].append(_record(
            "DEC-001",
            title="Chọn kịch bản xây mới dài hạn",
            status="ACCEPTED",
            context=idea_clip,
            decision="Đi đủ 9 giai đoạn trên workspace trống. Giữ ADR và cột mốc MS-01 đến MS-04 suốt vòng đời.",
            consequences="Chưa có hành vi cũ để bảo toàn. Mọi phạm vi mới đi qua Change Request sau lát cắt đầu.",
            actor="AISDO",
            created_at=now_iso,
        ))
        context["baseline"] = {"workspace": "empty", "captured_at": now_iso}
        context["notes"] = "Ghi quyết định kiến trúc vào DEC và cập nhật trạng thái cột mốc khi Gate tương ứng được ký."
    elif scenario == "brownfield":
        context["milestones"] = [
            _record("MS-01", title="Hiểu và ghi baseline", status="PLANNED", target="", stage_anchor=1,
                    outcome="Checklist onboard OB-01 đến OB-03 đã xong."),
            _record("MS-02", title="Tính năng mới có test bảo vệ", status="PLANNED", target="", stage_anchor=5,
                    outcome="Một thay đổi MODIFY đã qua regression."),
            _record("MS-03", title="Phát hành trên hệ thống đang sống", status="PLANNED", target="", stage_anchor=7,
                    outcome="Có đường lùi về commit baseline."),
        ]
        context["onboarding"] = _brownfield_onboarding(int(imported.get("imported_count") or 0))
        context["open_questions"] = [
            _record("Q-01", question="Hành vi nào là bất biến, không được đổi khi thêm tính năng?", status="OPEN", answer=""),
            _record("Q-02", question="Lệnh test và môi trường nào đội hiện tại đang dùng?", status="OPEN", answer=""),
        ]
        context["baseline"] = _baseline(source_repo, in_place, imported, imported_files, summary, now_iso)
        context["notes"] = (
            "Đồ thị mã cục bộ (Graphify, chỉ AST) là cách hiểu codebase. "
            "Khi graphifyy chưa được cài, AISDO dùng kiểm kê tên file và không đọc nội dung. "
            "Bản sao vào workspace cô lập vẫn giới hạn 20 file Python."
        )
    else:
        source = _clip(source_stack, 128) or "chưa xác định"
        target = _clip(tech_stack, 128) or "python-fastapi"
        context["milestones"] = [
            _record("MS-01", title="Chốt hiện trạng WAVE-0", status="PLANNED", target="", stage_anchor=1,
                    outcome="Phiếu đánh giá rời trạng thái DRAFT."),
            _record("MS-02", title="Façade WAVE-1 chạy song song", status="PLANNED", target="", stage_anchor=5,
                    outcome="Luồng đọc mới, luồng ghi cũ, rollback được."),
            _record("MS-03", title="Một lát dọc WAVE-2 trên stack đích", status="PLANNED", target="", stage_anchor=7,
                    outcome="Một nghiệp vụ P0 đã cắt và có đường lùi."),
        ]
        context["cutover_waves"] = _migration_waves()
        context["assessment"] = {
            "status": "DRAFT",
            "source_stack": source,
            "target_stack": target,
            "takeover_notes": _clip(takeover_notes, 4000),
            "summary": "Chưa đánh giá. Stage 01 lập phần đang chạy, phần dở và dữ liệu phải giữ.",
        }
        context["open_questions"] = [
            _record("Q-01", question="Phần nào đã chạy production, phần nào chỉ là dở dang?", status="OPEN", answer=""),
            _record("Q-02", question="Dữ liệu nào phải giữ nguyên trong suốt cutover?", status="OPEN", answer=""),
        ]
        context["decisions"].append(_record(
            "DEC-001",
            title="Giữ cắt chuyển tăng dần, chưa viết lại toàn bộ",
            status="PROPOSED",
            context=idea_clip,
            decision=f"Đi từ stack nguồn `{source}` sang stack đích `{target}` theo WAVE-0 đến WAVE-3.",
            consequences="Wave sau chỉ mở khi tiêu chí thoát của wave trước đạt.",
            actor="AISDO",
            created_at=now_iso,
        ))
        context["baseline"] = _baseline(source_repo, in_place, imported, imported_files, summary, now_iso)
        context["notes"] = "Cập nhật phiếu hiện trạng, sổ khoảng trống và sổ nợ trước khi mở WAVE-1."
    seed_wayfinder(context, scenario, idea)
    return context


def _baseline(source_repo: str, in_place: bool, imported: Dict[str, Any], imported_files: List[str],
              summary: Dict[str, Any], now_iso: str) -> Dict[str, Any]:
    return {
        "source_repo_path": source_repo,
        "in_place": bool(in_place),
        "imported_count": int(imported.get("imported_count") or len(imported_files)),
        "imported_files": imported_files,
        "python_import_truncated": int(imported.get("imported_count") or 0) >= 20,
        "codemap_path": "docs/CODEMAPS/INDEX.md",
        "summary": summary,
        "captured_at": now_iso,
    }


def legacy_greenfield_context(project: Dict[str, Any]) -> Dict[str, Any]:
    now_iso = _now()
    context = build_initial_context(
        scenario="greenfield",
        idea=str(project.get("idea") or ""),
        tech_stack=str(project.get("tech_stack") or ""),
        source_repo="",
        in_place=False,
        import_info=None,
        repo_summary=None,
        source_stack="",
        takeover_notes="",
        now_iso=now_iso,
    )
    context["legacy_inferred"] = True
    context["decisions"] = []
    wayfinder = context.get("wayfinder") or {}
    wayfinder["tickets"] = []
    wayfinder["fog"] = []
    wayfinder["out_of_scope"] = []
    context["wayfinder"] = wayfinder
    context["notes"] = "Dự án tạo trước khi có kịch bản bàn giao. Lưu một mục sẽ ghi nhận kịch bản xây mới dài hạn."
    return context


def engagement_view(project: Dict[str, Any]) -> Dict[str, Any]:
    scenario = str(project.get("delivery_scenario") or "").strip().lower()
    stored = project.get("project_context") if isinstance(project.get("project_context"), dict) else None
    inferred = scenario not in DELIVERY_SCENARIOS or stored is None
    if inferred:
        scenario = "greenfield"
        context = legacy_greenfield_context(project)
    else:
        context = deepcopy(stored)
        context["scenario"] = scenario
    view_project = dict(project)
    view_project["delivery_scenario"] = scenario
    view_project["project_context"] = context
    return {
        "scenario": scenario,
        "inferred": inferred or bool(context.get("legacy_inferred")),
        "profile": public_profile(scenario),
        "context": context,
        "frontier": frontier_tickets(context),
        "map_index": map_index(context),
        "overdue_milestones": overdue_milestones(context),
        "doc_path": ENGAGEMENT_DOC_REL,
        "markdown": render_engagement_markdown(view_project),
    }


def _plain_payload(payload: Dict[str, Any]) -> Dict[str, str]:
    if not isinstance(payload, dict):
        raise ValueError("payload phải là object.")
    if len(payload) > 20:
        raise ValueError("payload có quá nhiều trường.")
    clean: Dict[str, str] = {}
    for key, value in payload.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-z_]{1,32}", key):
            raise ValueError("Tên trường payload không hợp lệ.")
        if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
            raise ValueError("payload chỉ nhận chuỗi.")
        if not isinstance(value, str):
            raise ValueError("payload chỉ nhận chuỗi.")
        clean[key] = value
    return clean


def _next_id(items: List[Dict[str, Any]], prefix: str) -> str:
    numbers = []
    for item in items:
        match = re.fullmatch(rf"{prefix}-(\d+)", str(item.get("id") or ""))
        if match:
            numbers.append(int(match.group(1)))
    return f"{prefix}-{(max(numbers) if numbers else 0) + 1:02d}"


def _find(items: List[Dict[str, Any]], record_id: str) -> Dict[str, Any]:
    if not _ID_RE.fullmatch(record_id or ""):
        raise ValueError("Mã bản ghi không hợp lệ.")
    for item in items:
        if item.get("id") == record_id:
            return item
    raise ValueError(f"Không tìm thấy {record_id}.")


def _require(context: Dict[str, Any], *scenarios: str, message: str) -> None:
    if context.get("scenario") not in scenarios:
        raise ValueError(message)


def apply_engagement_mutation(context: Dict[str, Any], action: str, payload: Dict[str, Any], actor: str = "Fox (CTO)") -> Dict[str, Any]:
    if not isinstance(context, dict) or context.get("scenario") not in DELIVERY_SCENARIOS:
        raise ValueError("Bối cảnh kịch bản không hợp lệ.")
    ctx = deepcopy(context)
    data = _plain_payload(payload or {})
    who = _clip(actor, 128) or "Fox (CTO)"
    name = (action or "").strip()
    from app.company_access import ACTION_ROLES, authorize_action
    if name in ACTION_ROLES:
        authorize_action(ctx, who, ACTION_ROLES[name])
    if name == "add_decision":
        decision = _record(
            _next_id(ctx["decisions"], "DEC"),
            title=_clip(data.get("title"), 200, required=True, label="tiêu đề quyết định"),
            status=_status(data.get("status") or "PROPOSED", _DECISION),
            context=_clip(data.get("context"), 4000),
            decision=_clip(data.get("decision"), 4000, required=True, label="nội dung quyết định"),
            consequences=_clip(data.get("consequences"), 4000),
            actor=who,
            created_at=_now(),
        )
        _append_limited(ctx, "decisions", 200, decision)
        remember_decision_ticket(ctx, decision)
        project_decisions(ctx)
    elif name == "update_decision":
        item = _find(ctx["decisions"], _clip(data.get("id"), 16, required=True, label="mã quyết định"))
        _assign_text(item, data, {"title": 200, "context": 4000, "decision": 4000, "consequences": 4000})
        if "status" in data:
            item["status"] = _status(data["status"], _DECISION)
    elif name == "add_milestone":
        _append_limited(ctx, "milestones", 40, _record(
            _next_id(ctx["milestones"], "MS"),
            title=_clip(data.get("title"), 200, required=True, label="tên cột mốc"),
            status=_status(data.get("status") or "PLANNED", _PROGRESS),
            target=_clip(data.get("target"), 64),
            stage_anchor=_stage_anchor(data.get("stage_anchor") or "1"),
            outcome=_clip(data.get("outcome"), 2000),
        ))
    elif name == "update_milestone":
        item = _find(ctx["milestones"], _clip(data.get("id"), 16, required=True, label="mã cột mốc"))
        _assign_text(item, data, {"title": 200, "target": 64, "outcome": 2000})
        if "status" in data:
            item["status"] = _status(data["status"], _PROGRESS)
        if "stage_anchor" in data:
            item["stage_anchor"] = _stage_anchor(data["stage_anchor"])
    elif name == "add_question":
        _append_limited(ctx, "open_questions", 100, _record(
            _next_id(ctx["open_questions"], "Q"),
            question=_clip(data.get("question"), 2000, required=True, label="câu hỏi"),
            status="OPEN",
            answer="",
        ))
    elif name == "update_question":
        item = _find(ctx["open_questions"], _clip(data.get("id"), 16, required=True, label="mã câu hỏi"))
        if "question" in data:
            item["question"] = _clip(data["question"], 2000, required=True, label="câu hỏi")
        if "answer" in data:
            item["answer"] = _clip(data["answer"], 4000)
        if "status" in data:
            item["status"] = _status(data["status"], _QUESTION)
    elif name == "set_notes":
        ctx["notes"] = _clip(data.get("notes"), 8000)
    elif name == "update_onboarding":
        _require(ctx, "brownfield", message="Checklist onboard thuộc kịch bản phát triển tiếp mã có sẵn.")
        item = _find(ctx["onboarding"], _clip(data.get("id"), 16, required=True, label="mã onboard"))
        if "notes" in data:
            item["notes"] = _clip(data["notes"], 2000)
        if "status" in data:
            item["status"] = _status(data["status"], _PROGRESS)
    elif name == "add_gap":
        _require_gap_scenario(ctx)
        _append_limited(ctx, "gaps", 200, _record(
            _next_id(ctx["gaps"], "GAP"),
            title=_clip(data.get("title"), 200, required=True, label="tiêu đề khoảng trống"),
            detail=_clip(data.get("detail"), 4000),
            severity=_status(data.get("severity") or "P1", _SEVERITY),
            status="OPEN",
        ))
    elif name == "update_gap":
        _require_gap_scenario(ctx)
        item = _find(ctx["gaps"], _clip(data.get("id"), 16, required=True, label="mã khoảng trống"))
        _assign_text(item, data, {"title": 200, "detail": 4000})
        if "status" in data:
            item["status"] = _status(data["status"], _GAP)
        if "severity" in data:
            item["severity"] = _status(data["severity"], _SEVERITY)
    elif name == "add_debt":
        _require_gap_scenario(ctx)
        _append_limited(ctx, "tech_debt", 200, _record(
            _next_id(ctx["tech_debt"], "DEBT"),
            title=_clip(data.get("title"), 200, required=True, label="tiêu đề nợ kỹ thuật"),
            detail=_clip(data.get("detail"), 4000),
            severity=_status(data.get("severity") or "P1", _SEVERITY),
            status="OPEN",
        ))
    elif name == "update_debt":
        _require_gap_scenario(ctx)
        item = _find(ctx["tech_debt"], _clip(data.get("id"), 16, required=True, label="mã nợ kỹ thuật"))
        _assign_text(item, data, {"title": 200, "detail": 4000})
        if "status" in data:
            item["status"] = _status(data["status"], _DEBT)
        if "severity" in data:
            item["severity"] = _status(data["severity"], _SEVERITY)
    elif name == "update_wave":
        _require(ctx, "migration", message="Wave cắt chuyển thuộc kịch bản tiếp quản dự án dở dang.")
        item = _find(ctx["cutover_waves"], _clip(data.get("id"), 16, required=True, label="mã wave"))
        _assign_text(item, data, {"notes": 2000, "exit_criteria": 2000})
        if "status" in data:
            proposed = _status(data["status"], _PROGRESS)
            if proposed == "DONE":
                from app.company_operating import blocking_parity
                blocked = blocking_parity(ctx, str(item.get("id") or ""))
                if blocked:
                    raise ValueError(
                        "Chưa đóng được wave: kiểm tra tương đương chưa khớp " + ", ".join(blocked) + "."
                    )
            item["status"] = proposed
    elif name == "open_hotfix":
        from app.company_operating import ensure_operating_fields
        line = ensure_operating_fields(ctx)
        if line.get("channel") == "hotfix" or any(item.get("status") == "OPEN" for item in ctx["hotfixes"]):
            raise ValueError("Đã có một vá nóng đang mở. Đóng vá đó trước khi mở vá mới.")
        hotfix = _record(
            _next_id(ctx["hotfixes"], "HF"),
            title=_clip(data.get("title"), 200, required=True, label="tiêu đề vá nóng"),
            reason=_clip(data.get("reason"), 2000, required=True, label="lý do vá nóng"),
            base_version=line["version"],
            status="OPEN",
            resolution="",
        )
        _append_limited(ctx, "hotfixes", 100, hotfix)
        line["channel"] = "hotfix"
        line["open_hotfix_id"] = hotfix["id"]
        trains = ctx.get("release_trains") or []
        target = next((item for item in trains if item.get("status") == "FROZEN"), None)
        target = target or next((item for item in trains if item.get("status") == "PLANNED"), None)
        target = target or next((item for item in reversed(trains) if item.get("status") == "SHIPPED"), None)
        if target is not None:
            linked = target.setdefault("hotfix_ids", [])
            if hotfix["id"] not in linked:
                linked.append(hotfix["id"])
    elif name == "close_hotfix":
        from app.company_operating import bump_patch, ensure_operating_fields
        line = ensure_operating_fields(ctx)
        hotfix = _find(ctx["hotfixes"], _clip(data.get("id"), 16, required=True, label="mã vá nóng"))
        if hotfix.get("status") != "OPEN":
            raise ValueError("Chỉ đóng được vá nóng đang mở.")
        hotfix["resolution"] = _clip(data.get("resolution"), 4000, required=True, label="cách đóng vá nóng")
        hotfix["status"] = "CLOSED"
        line["version"] = bump_patch(str(line.get("version") or "v1.0.0"))
        line["channel"] = "main"
        line["open_hotfix_id"] = ""
    elif name == "add_parity_check":
        _require(
            ctx, "brownfield", "migration",
            message="Kiểm tra tương đương hành vi dùng cho mã có sẵn hoặc tiếp quản.",
        )
        from app.company_operating import ensure_operating_fields
        ensure_operating_fields(ctx)
        required = _clip(data.get("required") or "true", 8).lower() != "false"
        _append_limited(ctx, "parity_checks", 200, _record(
            _next_id(ctx["parity_checks"], "PAR"),
            behavior=_clip(data.get("behavior"), 500, required=True, label="hành vi"),
            witness=_clip(data.get("witness"), 500, required=True, label="bằng chứng"),
            wave_id=_clip(data.get("wave_id") or "", 16),
            required=required,
            before="",
            after="",
            verdict="OPEN",
        ))
    elif name == "record_parity":
        _require(
            ctx, "brownfield", "migration",
            message="Kiểm tra tương đương hành vi dùng cho mã có sẵn hoặc tiếp quản.",
        )
        from app.company_operating import ensure_operating_fields
        ensure_operating_fields(ctx)
        item = _find(ctx["parity_checks"], _clip(data.get("id"), 16, required=True, label="mã kiểm tra"))
        item["before"] = _clip(data.get("before"), 2000, required=True, label="kết quả trước")
        item["after"] = _clip(data.get("after"), 2000, required=True, label="kết quả sau")
        item["verdict"] = "MATCH" if item["before"] == item["after"] else "DIFF"
    elif name == "add_team":
        from app.company_access import authorize_project_change
        authorize_project_change(ctx, who)
        from app.company_operating import ensure_operating_fields
        ensure_operating_fields(ctx)
        _append_limited(ctx, "teams", 40, _record(
            _next_id(ctx["teams"], "TEAM"),
            name=_clip(data.get("name"), 120, required=True, label="tên team"),
            members=[],
        ))
    elif name == "add_team_member":
        from app.company_access import PROJECT_ROLES, authorize_project_change
        authorize_project_change(ctx, who)
        from app.company_operating import ensure_operating_fields
        ensure_operating_fields(ctx)
        team = _find(ctx["teams"], _clip(data.get("team_id"), 16, required=True, label="mã team"))
        role = _clip(data.get("role"), 16, required=True, label="vai trò").upper()
        if role not in PROJECT_ROLES:
            raise ValueError("Vai trò không hợp lệ.")
        member_name = _clip(data.get("name"), 120, required=True, label="tên thành viên")
        team.setdefault("members", []).append({
            "name": member_name,
            "role": role,
            "subsystem_id": _clip(data.get("subsystem_id") or "", 128),
        })
    elif name == "add_risk":
        from app.company_operating import ensure_operating_fields
        ensure_operating_fields(ctx)
        _append_limited(ctx, "risks", 200, _record(
            _next_id(ctx["risks"], "RISK"),
            title=_clip(data.get("title"), 200, required=True, label="tiêu đề rủi ro"),
            probability=_level(data.get("probability") or "MEDIUM"),
            impact=_level(data.get("impact") or "MEDIUM"),
            owner=_clip(data.get("owner"), 120, required=True, label="chủ rủi ro"),
            review_date=_day(data.get("review_date"), required=True),
            mitigation=_clip(data.get("mitigation") or "", 2000),
            status="OPEN",
        ))
    elif name == "update_risk":
        item = _find(ctx.setdefault("risks", []), _clip(data.get("id"), 16, required=True, label="mã rủi ro"))
        if "title" in data:
            item["title"] = _clip(data["title"], 200, required=True, label="tiêu đề rủi ro")
        if "owner" in data:
            item["owner"] = _clip(data["owner"], 120, required=True, label="chủ rủi ro")
        if "mitigation" in data:
            item["mitigation"] = _clip(data["mitigation"], 2000)
        if "probability" in data:
            item["probability"] = _level(data["probability"])
        if "impact" in data:
            item["impact"] = _level(data["impact"])
        if "review_date" in data:
            item["review_date"] = _day(data["review_date"], required=True)
        if "status" in data:
            item["status"] = _status(data["status"], {"OPEN", "MITIGATING", "ACCEPTED", "CLOSED"})
    elif name == "add_release_train":
        _require(ctx, "greenfield", message="Lịch phát hành theo quý dùng cho dự án xây mới dài hạn.")
        from app.company_operating import ensure_operating_fields
        ensure_operating_fields(ctx)
        quarter = _clip(data.get("quarter"), 8, required=True, label="quý")
        if not re.fullmatch(r"\d{4}-Q[1-4]", quarter):
            raise ValueError("Quý phải có dạng 2026-Q1.")
        _append_limited(ctx, "release_trains", 40, _record(
            _next_id(ctx["release_trains"], "RT"),
            quarter=quarter,
            scope=_clip(data.get("scope"), 2000, required=True, label="phạm vi"),
            freeze_date=_day(data.get("freeze_date"), required=True),
            version=_clip(data.get("version"), 32, required=True, label="phiên bản"),
            status="PLANNED",
            hotfix_ids=[],
            milestone_ids=[],
        ))
    elif name == "bind_release_train":
        _require(ctx, "greenfield", message="Lịch phát hành theo quý dùng cho dự án xây mới dài hạn.")
        item = _find(ctx.setdefault("release_trains", []), _clip(data.get("id"), 16, required=True, label="mã lịch"))
        if item.get("status") != "PLANNED":
            raise ValueError("Chỉ gắn cột mốc khi lịch còn PLANNED, trước ngày đóng băng.")
        item["milestone_ids"] = _milestone_ids(data.get("milestone_ids") or "", ctx.get("milestones") or [])
    elif name == "update_release_scope":
        _require(ctx, "greenfield", message="Lịch phát hành theo quý dùng cho dự án xây mới dài hạn.")
        item = _find(ctx.setdefault("release_trains", []), _clip(data.get("id"), 16, required=True, label="mã lịch"))
        if item.get("status") != "PLANNED":
            raise ValueError("Chỉ sửa phạm vi khi lịch còn PLANNED, trước ngày đóng băng.")
        item["scope"] = _clip(data.get("scope"), 2000, required=True, label="phạm vi")
    elif name == "freeze_release_train":
        _require(ctx, "greenfield", message="Lịch phát hành theo quý dùng cho dự án xây mới dài hạn.")
        item = _find(ctx.setdefault("release_trains", []), _clip(data.get("id"), 16, required=True, label="mã lịch"))
        if item.get("status") != "PLANNED":
            raise ValueError("Chỉ đóng băng lịch đang PLANNED.")
        item["status"] = "FROZEN"
    elif name == "ship_release_train":
        _require(ctx, "greenfield", message="Lịch phát hành theo quý dùng cho dự án xây mới dài hạn.")
        from app.company_operating import ensure_operating_fields
        line = ensure_operating_fields(ctx)
        if line.get("channel") == "hotfix":
            raise ValueError("Đang có vá nóng. Đóng vá trước khi phát hành lịch quý.")
        from app.cms_product import release_blockers
        blocked = release_blockers(ctx)
        if blocked:
            raise ValueError("Chưa phát hành được. Cổng sản phẩm chưa xanh: " + ", ".join(blocked) + ".")
        item = _find(ctx["release_trains"], _clip(data.get("id"), 16, required=True, label="mã lịch"))
        if item.get("status") == "SHIPPED":
            raise ValueError("Lịch này đã phát hành.")
        item["status"] = "SHIPPED"
        line["version"] = str(item.get("version") or line["version"])
    elif name == "close_takeover":
        _require(ctx, "migration", message="Gói bàn giao chỉ đóng cho kịch bản tiếp quản.")
        assessment = ctx.setdefault("assessment", {})
        assessment["status"] = "CLOSED"
        ctx["handover_written"] = True
    elif name == "set_assessment":
        _require(ctx, "migration", message="Phiếu hiện trạng thuộc kịch bản tiếp quản dự án dở dang.")
        assessment = ctx.setdefault("assessment", {})
        for key, limit in (("summary", 8000), ("source_stack", 128), ("target_stack", 128), ("takeover_notes", 4000)):
            if key in data:
                assessment[key] = _clip(data[key], limit)
        if "status" in data:
            assessment["status"] = _status(data["status"], _ASSESSMENT)
    elif apply_wayfinder_action(ctx, name, data, who):
        project_decisions(ctx)
    else:
        raise ValueError("Thao tác bối cảnh không được hỗ trợ.")
    ctx["updated_at"] = _now()
    return ctx


def _require_gap_scenario(context: Dict[str, Any]) -> None:
    _require(
        context, "brownfield", "migration",
        message="Sổ khoảng trống và nợ kỹ thuật dùng cho mã có sẵn hoặc tiếp quản. Dự án xây mới ghi câu hỏi mở hoặc quyết định.",
    )


def _append_limited(context: Dict[str, Any], key: str, limit: int, item: Dict[str, Any]) -> None:
    bucket = context.setdefault(key, [])
    if len(bucket) >= limit:
        raise ValueError(f"Danh sách {key} đã đầy ({limit}).")
    bucket.append(item)


def _assign_text(item: Dict[str, Any], data: Dict[str, str], limits: Dict[str, int]) -> None:
    for key, limit in limits.items():
        if key in data:
            item[key] = _clip(data[key], limit, required=key == "title", label=key)


def _milestone_ids(value: str, milestones: List[Dict[str, Any]]) -> List[str]:
    text = _clip(value or "", 400)
    if not text:
        return []
    known = {str(item.get("id")) for item in milestones if isinstance(item, dict)}
    chosen: List[str] = []
    for part in text.split(","):
        code = part.strip()
        if not code:
            continue
        if not re.fullmatch(r"MS-\d{1,4}", code):
            raise ValueError("Mã cột mốc phải có dạng MS-01.")
        if code not in known:
            raise ValueError(f"Không thấy cột mốc {code}.")
        if code not in chosen:
            chosen.append(code)
        if len(chosen) > 20:
            raise ValueError("Một lịch chỉ gắn tối đa 20 cột mốc.")
    return chosen


def _day(value: str, *, required: bool) -> str:
    text = _clip(value, 10, required=required, label="ngày")
    if not text:
        return ""
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("Ngày phải có dạng YYYY-MM-DD.") from exc
    return text


def _level(value: str) -> str:
    level = _clip(value, 8, required=True, label="mức").upper()
    if level not in {"LOW", "MEDIUM", "HIGH"}:
        raise ValueError("Mức phải là LOW, MEDIUM hoặc HIGH.")
    return level


def _status(value: str, allowed: set) -> str:
    status = _clip(value, 32, required=True, label="trạng thái").upper()
    if status not in allowed:
        raise ValueError(f"Trạng thái không hợp lệ: {status}.")
    return status


def _stage_anchor(value: str) -> int:
    text = _clip(value, 2, required=True, label="giai đoạn neo")
    if text not in {str(number) for number in range(1, 10)}:
        raise ValueError("Giai đoạn neo phải từ 1 đến 9.")
    return int(text)


def _reflect_for_brief(project: Dict[str, Any], query: str) -> str:
    try:
        from app.memory_engine import cognitive_memory
        reflected = cognitive_memory.reflect(
            query=query, project_id=str(project.get("id") or ""), limit=2,
        )
    except Exception:
        return ""
    lines = []
    for memory in reflected.get("memories") or []:
        lines.append(f"- Gist nhớ [{memory.get('memory_type')}]: {_soft_clip(memory.get('title'), 140)}")
    return "\n".join(lines)


def _memory_slice(context: Dict[str, Any], stage: int, project: Optional[Dict[str, Any]] = None) -> List[str]:
    """Code facts and graph summary for the stages that act on the codebase."""
    lines: List[str] = []
    graph = context.get("code_graph") or {}
    if graph:
        if graph.get("available"):
            names = ", ".join(str(node.get("label")) for node in (graph.get("god_nodes") or [])[:5]) or "chưa có"
            lines.append(
                f"- Đồ thị mã ({graph.get('engine')}, {graph.get('mode')}): "
                f"{graph.get('node_count', 0)} nút, {graph.get('edge_count', 0)} cạnh. God nodes: {names}."
            )
        elif graph.get("degraded"):
            lines.append("- Đồ thị mã chưa chạy. Đang dùng kiểm kê tên file.")
    if stage < 3:
        return lines
    graph = context.get("code_graph") or {}
    origins = [str(node.get("source_file")) for node in (graph.get("god_nodes") or []) if node.get("source_file")]
    ranked = rank_facts(context.get("code_facts") or [], graph, origins)
    for fact in ranked[:4]:
        anchors = ", ".join(fact.get("anchors") or [])
        lines.append(f"- Fact {fact.get('id')} ({anchors}): {_soft_clip(fact.get('statement'), 160)}")
    stale = [fact for fact in (context.get("code_facts") or []) if fact.get("stale") or fact.get("active") is False]
    if stale:
        lines.append(f"- {len(stale)} fact đang stale vì điểm neo không còn trong đồ thị hoặc đã tắt.")
    return lines


def engagement_brief(project: Dict[str, Any], stage_id: int) -> str:
    scenario = str(project.get("delivery_scenario") or "").strip().lower()
    if scenario not in DELIVERY_SCENARIOS:
        return ""
    try:
        stage = int(stage_id)
    except (TypeError, ValueError):
        return ""
    profile = DELIVERY_SCENARIOS[scenario]
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    guidance = profile["stage_guidance"].get(stage, "")
    from app.memory_ledger import company_rules_block, compose_brief, graph_is_stale
    sections: List[Dict[str, Any]] = [
        {"priority": 0, "text": company_rules_block(context)},
        {"priority": 8, "text": (
            "=== BỐI CẢNH KỊCH BẢN BÀN GIAO (AISDO — giữ nguyên kịch bản này) ===\n"
            f"Kịch bản: {profile['name']} (`{scenario}`). {profile['tagline']}\n"
            f"Cách làm giai đoạn {stage}: {guidance}"
        )},
    ]
    lines = []
    wayfinder = context.get("wayfinder") or {}
    if wayfinder.get("destination"):
        lines.append(f"Đích bản đồ: {_soft_clip(wayfinder.get('destination'), 180)}")
    for row in map_index(context)[:4]:
        lines.append(f"- Đã chốt {row['title']}: {_soft_clip(row.get('gist'), 160)} ({row['path']})")
    for ticket in frontier_tickets(context)[:3]:
        lines.append(f"- Frontier {ticket['title']} [{ticket['type']}/{ticket['loop']}]: {_soft_clip(ticket.get('question'), 160)}")
    if stage == 3:
        for ticket in (wayfinder.get("tickets") or []):
            if ticket.get("adr_ref"):
                lines.append(f"- ADR {ticket['adr_ref']} nằm ở ticket {ticket.get('title')} ({ticket.get('id')}).")
    overdue = overdue_milestones(context)
    if overdue:
        lines.append("Cột mốc quá hạn: " + ", ".join(f"{item['id']} ({item['target']})" for item in overdue[:6]))
    for milestone in (context.get("milestones") or [])[:8]:
        done = milestone.get("status") == "DONE"
        sections.append({
            "priority": 70 if done else 28,
            "text": (
                f"- Cột mốc {milestone.get('id')} [{milestone.get('status')}]: {milestone.get('title')} "
                f"(neo giai đoạn {milestone.get('stage_anchor')})"
            ),
        })
    for question in (context.get("open_questions") or [])[:8]:
        answered = question.get("status") == "ANSWERED"
        sections.append({
            "priority": 80 if answered else 26,
            "text": (
                f"- Đã trả lời {question.get('id')}: {_soft_clip(question.get('answer'), 200)}"
                if answered else
                f"- Câu hỏi mở {question.get('id')}: {_soft_clip(question.get('question'), 200)}"
            ),
        })
    if scenario == "brownfield":
        for item in (context.get("onboarding") or [])[:6]:
            lines.append(f"- Onboard {item.get('id')} [{item.get('status')}]: {item.get('title')}")
        baseline = context.get("baseline") or {}
        summary = baseline.get("summary") or {}
        lines.append(
            f"- Baseline: {summary.get('file_count', 0)} file, marker {', '.join(summary.get('markers') or []) or 'chưa thấy'}."
        )
    if scenario == "migration":
        assessment = context.get("assessment") or {}
        lines.append(
            f"- Hiện trạng [{assessment.get('status', 'DRAFT')}]: nguồn `{assessment.get('source_stack', 'chưa xác định')}` "
            f"→ đích `{assessment.get('target_stack', '')}`. {_soft_clip(assessment.get('summary'), 300)}"
        )
        wave_line = ", ".join(
            f"{wave.get('id')} {wave.get('status')}" for wave in (context.get("cutover_waves") or [])[:6]
        )
        lines.append(f"- Wave: {wave_line}")
        current = open_wave(context)
        if current:
            lines.append(
                f"- Wave đang mở {current.get('id')}: {_soft_clip(current.get('exit_criteria'), 180)}"
            )
        for gap in (context.get("gaps") or [])[:3]:
            lines.append(f"- Khoảng trống {gap.get('id')} [{gap.get('severity')}/{gap.get('status')}]: {gap.get('title')}")
        for debt in (context.get("tech_debt") or [])[:3]:
            lines.append(f"- Nợ {debt.get('id')} [{debt.get('severity')}/{debt.get('status')}]: {debt.get('title')}")
    release = context.get("release_line") or {}
    if release.get("channel") == "hotfix":
        lines.append(f"- Vá nóng {release.get('open_hotfix_id')} đang mở trên {release.get('version')}.")
    unmatched = [
        item.get("id") for item in (context.get("parity_checks") or []) if item.get("verdict") != "MATCH"
    ]
    if unmatched:
        lines.append("- Kiểm tra tương đương chưa khớp: " + ", ".join(str(item) for item in unmatched[:6]))
    lines.extend(_memory_slice(context, stage, project))
    if lines:
        sections.append({"priority": 30, "text": "\n".join(lines)})
    reflection = _reflect_for_brief(project, profile["name"])
    if reflection:
        sections.append({"priority": 10, "text": reflection})
    graph = context.get("code_graph") or {}
    if graph_is_stale(graph, str(graph.get("head_commit") or "")):
        sections.append({
            "priority": 5,
            "text": (
                f"Đồ thị mã cũ hơn code: build `{graph.get('built_from_commit')}` "
                f"lúc {graph.get('built_at') or 'không rõ'}, HEAD hiện là `{graph.get('head_commit')}`."
            ),
        })
    return compose_brief(sections)


def _soft_clip(value: Any, limit: int) -> str:
    text = "" if value is None else str(value).replace("\n", " ").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def render_engagement_markdown(project: Dict[str, Any]) -> str:
    scenario = str(project.get("delivery_scenario") or "greenfield")
    profile = DELIVERY_SCENARIOS.get(scenario, DELIVERY_SCENARIOS["greenfield"])
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    guidance_lines = "\n".join(
        f"{stage}. {text}" for stage, text in profile["stage_guidance"].items()
    )
    parts = [
        f"# BỐI CẢNH KỊCH BẢN BÀN GIAO — {project.get('name') or project.get('id')}",
        "",
        f"- **Kịch bản:** {profile['name']} (`{profile['id']}`)",
        f"- **Loại SDLC:** `{project.get('project_type', 'enterprise')}`",
        f"- **Tech stack đã chọn:** `{project.get('tech_stack', '')}`",
        f"- **Cập nhật:** `{context.get('updated_at', '')}`",
        "",
        profile["use_when"],
        "",
        "## Cách đi 9 giai đoạn trong kịch bản này",
        "",
        guidance_lines,
        "",
        "## Quyết định còn lưu",
        "",
        _markdown_table(
            ["Mã", "Trạng thái", "Tiêu đề", "Quyết định"],
            [
                [item.get("id"), item.get("status"), item.get("title"), item.get("decision")]
                for item in context.get("decisions") or []
            ],
        ),
        "",
        "## Lộ trình và cột mốc",
        "",
        _markdown_table(
            ["Mã", "Trạng thái", "Cột mốc", "Neo giai đoạn", "Kết quả cần có"],
            [
                [item.get("id"), item.get("status"), item.get("title"), item.get("stage_anchor"), item.get("outcome")]
                for item in context.get("milestones") or []
            ],
        ),
        "",
        "## Câu hỏi mở",
        "",
        _markdown_table(
            ["Mã", "Trạng thái", "Câu hỏi", "Trả lời"],
            [
                [item.get("id"), item.get("status"), item.get("question"), item.get("answer")]
                for item in context.get("open_questions") or []
            ],
        ),
        "",
        "## Ghi chú đội dự án",
        "",
        "<!-- aisdo:notes -->",
        context.get("notes") or "_Chưa có ghi chú._",
        "<!-- /aisdo:notes -->",
        "",
        render_map_markdown(context),
        "",
    ]
    if scenario == "brownfield":
        parts.extend([
            "## Checklist onboard",
            "",
            _markdown_table(
                ["Mã", "Trạng thái", "Việc", "Ghi chú"],
                [
                    [item.get("id"), item.get("status"), item.get("title"), item.get("notes")]
                    for item in context.get("onboarding") or []
                ],
            ),
            "",
        ])
    if scenario == "migration":
        assessment = context.get("assessment") or {}
        parts.extend([
            "## Phiếu hiện trạng",
            "",
            f"- **Trạng thái phiếu:** `{assessment.get('status', 'DRAFT')}`",
            f"- **Stack nguồn:** `{assessment.get('source_stack', 'chưa xác định')}`",
            f"- **Stack đích:** `{assessment.get('target_stack', '')}`",
            "",
            assessment.get("takeover_notes") or "_Chưa có ghi chú bàn giao._",
            "",
            assessment.get("summary") or "",
            "",
            "## Wave cắt chuyển",
            "",
            _markdown_table(
                ["Mã", "Trạng thái", "Chiến lược", "Wave", "Tiêu chí thoát"],
                [
                    [item.get("id"), item.get("status"), item.get("strategy"), item.get("title"), item.get("exit_criteria")]
                    for item in context.get("cutover_waves") or []
                ],
            ),
            "",
        ])
    if scenario in {"brownfield", "migration"}:
        parts.extend([
            "## Khoảng trống",
            "",
            _markdown_table(
                ["Mã", "Mức", "Trạng thái", "Khoảng trống", "Chi tiết"],
                [
                    [item.get("id"), item.get("severity"), item.get("status"), item.get("title"), item.get("detail")]
                    for item in context.get("gaps") or []
                ],
            ),
            "",
            "## Nợ kỹ thuật",
            "",
            _markdown_table(
                ["Mã", "Mức", "Trạng thái", "Nợ", "Chi tiết"],
                [
                    [item.get("id"), item.get("severity"), item.get("status"), item.get("title"), item.get("detail")]
                    for item in context.get("tech_debt") or []
                ],
            ),
            "",
            "## Baseline đã chụp",
            "",
            _baseline_markdown(context.get("baseline") or {}),
            "",
        ])
    from app.company_operating import status_report
    parts.extend([
        status_report(project)["markdown"],
        "---",
        "",
        "AISDO sinh lại file này từ `project_context` mỗi lần lưu bối cảnh. Sửa trên dashboard để còn giữ trong cơ sở dữ liệu.",
        "",
    ])
    return "\n".join(parts)


def _markdown_table(headers: List[str], rows: List[List[Any]]) -> str:
    if not rows:
        return "_Chưa có bản ghi._"
    head = "| " + " | ".join(headers) + " |"
    split = "| " + " | ".join("---" for _ in headers) + " |"
    body = [
        "| " + " | ".join(_cell(value) for value in row) + " |"
        for row in rows
    ]
    return "\n".join([head, split, *body])


def _cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ").strip() or "—"


def _baseline_markdown(baseline: Dict[str, Any]) -> str:
    if not baseline or baseline.get("workspace") == "empty":
        return "_Workspace trống, chưa nhập repository._"
    summary = baseline.get("summary") or {}
    extensions = ", ".join(f"{item.get('ext')} ({item.get('count')})" for item in summary.get("extensions") or []) or "—"
    markers = ", ".join(f"`{name}`" for name in summary.get("markers") or []) or "—"
    imported = ", ".join(f"`{name}`" for name in baseline.get("imported_files") or []) or "—"
    return "\n".join([
        f"- **Repo nguồn:** `{baseline.get('source_repo_path', '')}`",
        f"- **In-place:** `{bool(baseline.get('in_place'))}`",
        f"- **File Python đã nhập:** {baseline.get('imported_count', 0)} ({imported})",
        f"- **Nhập Python bị cắt ở 20 file:** `{bool(baseline.get('python_import_truncated'))}`",
        f"- **Kiểm kê filename:** {summary.get('file_count', 0)} file, {summary.get('dir_count', 0)} thư mục, truncated=`{bool(summary.get('truncated'))}`",
        f"- **Đuôi file:** {extensions}",
        f"- **Marker:** {markers}",
        f"- **Tầng gốc:** {', '.join(summary.get('top_level') or []) or '—'}",
        f"- **Codemap:** `{baseline.get('codemap_path', '')}`",
    ])
