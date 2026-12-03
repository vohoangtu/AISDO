"""Operating cadence for a long-lived company project.

The status report is a one-page view for a manager. The release line keeps a
hotfix on the same product instead of jumping the workflow to Gate 3. Parity
checks record whether a behavior still matches after a migration wave.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.templates import LIFECYCLE_STAGES
from app.wayfinder import frontier_tickets, overdue_milestones

_VERSION = re.compile(r"^v(\d+)(?:\.(\d+))?(?:\.(\d+))?$")


def ensure_operating_fields(context: Dict[str, Any]) -> Dict[str, Any]:
    line = context.get("release_line")
    if not isinstance(line, dict):
        line = {}
        context["release_line"] = line
    version = str(line.get("version") or "v1.0.0").strip() or "v1.0.0"
    line["version"] = version
    line["channel"] = "hotfix" if line.get("channel") == "hotfix" else "main"
    line["open_hotfix_id"] = str(line.get("open_hotfix_id") or "")
    if not isinstance(context.get("hotfixes"), list):
        context["hotfixes"] = []
    if not isinstance(context.get("parity_checks"), list):
        context["parity_checks"] = []
    return line


def bump_patch(version: str) -> str:
    match = _VERSION.fullmatch(str(version or "").strip())
    if not match:
        raise ValueError("Phiên bản phải có dạng vX, vX.Y hoặc vX.Y.Z.")
    major = int(match.group(1))
    minor = int(match.group(2) or 0)
    patch = int(match.group(3) or 0) + 1
    return f"v{major}.{minor}.{patch}"


def blocking_parity(context: Dict[str, Any], wave_id: str) -> List[str]:
    blocked = []
    for item in context.get("parity_checks") or []:
        if item.get("required") is False:
            continue
        bound = str(item.get("wave_id") or "")
        if bound and bound != wave_id:
            continue
        if item.get("verdict") != "MATCH":
            blocked.append(str(item.get("id") or ""))
    return blocked


def status_report(project: Dict[str, Any]) -> Dict[str, Any]:
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    line = ensure_operating_fields(dict(context))
    # ensure_operating_fields mutates the copy only for defaults used below.
    stored_line = context.get("release_line") if isinstance(context.get("release_line"), dict) else line
    version = str(stored_line.get("version") or line["version"])
    channel = stored_line.get("channel") if stored_line.get("channel") in {"main", "hotfix"} else "main"
    hotfix_id = str(stored_line.get("open_hotfix_id") or "")
    stage_id = int(project.get("workflow", {}).get("current_stage") or 1)
    stage = next((item for item in LIFECYCLE_STAGES if item["id"] == stage_id), None)
    stage_name = stage["name"] if stage else f"Giai đoạn {stage_id}"
    gates = []
    for key, gate in (project.get("workflow", {}).get("gates") or {}).items():
        gates.append({"key": key, "name": gate.get("name") or key, "status": gate.get("status") or "PENDING"})
    overdue = overdue_milestones(context)
    open_questions = [item for item in context.get("open_questions") or [] if item.get("status") != "ANSWERED"]
    open_debt = [item for item in context.get("tech_debt") or [] if item.get("status") == "OPEN"]
    open_gaps = [item for item in context.get("gaps") or [] if item.get("status") == "OPEN"]
    open_parity = [item for item in context.get("parity_checks") or [] if item.get("verdict") != "MATCH"]
    frontier = frontier_tickets(context)
    current_wave = next(
        (wave for wave in context.get("cutover_waves") or [] if wave.get("status") == "IN_PROGRESS"),
        None,
    )
    if channel == "hotfix" and hotfix_id:
        headline = f"Đang vá nóng {hotfix_id} trên {version}."
    elif overdue:
        headline = f"Có {len(overdue)} cột mốc quá hạn."
    elif current_wave:
        headline = f"Wave {current_wave.get('id')} đang mở."
    else:
        headline = f"Đang ở {stage_name}, phát hành {version}."
    report = {
        "project_id": project.get("id"),
        "name": project.get("name"),
        "scenario": project.get("delivery_scenario") or context.get("scenario") or "",
        "stage_id": stage_id,
        "stage_name": stage_name,
        "release": {"version": version, "channel": channel, "open_hotfix_id": hotfix_id},
        "gates": gates,
        "overdue_milestones": [item.get("id") for item in overdue],
        "open_questions": len(open_questions),
        "open_debt": len(open_debt),
        "open_gaps": len(open_gaps),
        "open_parity": len(open_parity),
        "frontier": len(frontier),
        "wave_id": (current_wave or {}).get("id") or "",
        "headline": headline,
    }
    report["markdown"] = _markdown(report)
    return report


def _markdown(report: Dict[str, Any]) -> str:
    gates = ", ".join(f"{gate['key']} {gate['status']}" for gate in report["gates"]) or "—"
    overdue = ", ".join(report["overdue_milestones"]) or "không"
    release = report["release"]
    lines = [
        "## Báo cáo tiến độ",
        "",
        f"- **Tóm tắt:** {report['headline']}",
        f"- **Kịch bản:** `{report['scenario']}`",
        f"- **Giai đoạn:** {report['stage_name']}",
        f"- **Phát hành:** `{release['version']}` kênh `{release['channel']}`",
        f"- **Vá nóng đang mở:** `{release['open_hotfix_id'] or '—'}`",
        f"- **Cổng:** {gates}",
        f"- **Cột mốc quá hạn:** {overdue}",
        f"- **Câu hỏi mở:** {report['open_questions']}",
        f"- **Nợ đang mở:** {report['open_debt']}",
        f"- **Khoảng trống đang mở:** {report['open_gaps']}",
        f"- **Kiểm tra tương đương chưa khớp:** {report['open_parity']}",
        f"- **Frontier:** {report['frontier']}",
        f"- **Wave đang mở:** `{report['wave_id'] or '—'}`",
        "",
    ]
    return "\n".join(lines)
