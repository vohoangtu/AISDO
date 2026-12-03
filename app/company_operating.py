"""Operating cadence for a long-lived company project.

The status report is a one-page view for a manager. The release line keeps a
hotfix on the same product instead of jumping the workflow to Gate 3. Parity
checks record whether a behavior still matches after a migration wave.
"""

from __future__ import annotations

import re
from datetime import date, datetime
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
    if not isinstance(context.get("risks"), list):
        context["risks"] = []
    if not isinstance(context.get("teams"), list):
        context["teams"] = []
    if not isinstance(context.get("release_trains"), list):
        context["release_trains"] = []
    if not isinstance(context.get("analysis_items"), list):
        context["analysis_items"] = []
    if not isinstance(context.get("analysis_overlays"), dict):
        context["analysis_overlays"] = {}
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
    overdue_risks = [
        item.get("id") for item in context.get("risks") or []
        if _risk_review_overdue(item)
    ]
    trains = [item for item in context.get("release_trains") or [] if isinstance(item, dict)]
    next_train = next((item for item in trains if item.get("status") != "SHIPPED"), None)
    overdue_freezes = [
        item.get("id") for item in trains
        if item.get("status") == "PLANNED" and _date_before_today(item.get("freeze_date"))
    ]
    current_wave = next(
        (wave for wave in context.get("cutover_waves") or [] if wave.get("status") == "IN_PROGRESS"),
        None,
    )
    from app.analysis_board import build_analysis_board
    from app.cms_product import product_summary
    board = build_analysis_board(project)
    analysis_blockers = [item["id"] for item in board["readiness"]["blockers"]]
    product = product_summary(context)
    if channel == "hotfix" and hotfix_id:
        headline = f"Đang vá nóng {hotfix_id} trên {version}."
    elif overdue_risks:
        headline = f"Có {len(overdue_risks)} rủi ro quá hạn rà."
    elif stage_id < 5 and analysis_blockers:
        headline = f"Chưa sẵn sàng vào code: {len(analysis_blockers)} việc đang chặn."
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
        "overdue_risks": overdue_risks,
        "next_train": {
            "id": (next_train or {}).get("id") or "",
            "quarter": (next_train or {}).get("quarter") or "",
            "status": (next_train or {}).get("status") or "",
            "freeze_date": (next_train or {}).get("freeze_date") or "",
            "version": (next_train or {}).get("version") or "",
            "milestone_ids": [str(item) for item in ((next_train or {}).get("milestone_ids") or [])],
        },
        "overdue_freezes": overdue_freezes,
        "analysis_ready": board["readiness"]["ready_for_code"],
        "analysis_blockers": analysis_blockers,
        "analysis_outstanding": board["outstanding"],
        "product_enabled": product["enabled"],
        "product_ready": bool(product["enabled"] and product["ready"]),
        "product_blockers": product["blockers"],
        "product_stacks": product["stacks"],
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
        f"- **Rủi ro quá hạn rà:** {', '.join(report.get('overdue_risks') or []) or 'không'}",
        f"- **Release train kế:** `{report.get('next_train', {}).get('id') or '—'}` "
        f"{report.get('next_train', {}).get('quarter') or ''} {report.get('next_train', {}).get('status') or ''}".rstrip(),
        f"- **Cột mốc của lịch kế:** {', '.join(report.get('next_train', {}).get('milestone_ids') or []) or '—'}",
        f"- **Sẵn sàng vào code:** {'có' if report.get('analysis_ready') else 'chưa'}",
        f"- **Việc chặn trước code:** {', '.join(report.get('analysis_blockers') or []) or 'không'}",
        "- **Cổng sản phẩm:** "
        + (
            "không áp dụng" if not report.get("product_enabled")
            else ("xanh" if report.get("product_ready") else "chưa xanh " + ", ".join(report.get("product_blockers") or []))
        ),
        "",
    ]
    return "\n".join(lines)


def portfolio_report(projects: List[Dict[str, Any]]) -> Dict[str, Any]:
    """One page across every project the company currently holds."""
    rows = []
    for project in projects:
        if not isinstance(project, dict):
            continue
        report = status_report(project)
        row = {
            "project_id": report.get("project_id") or "",
            "name": report.get("name") or "",
            "scenario": report.get("scenario") or "",
            "headline": report.get("headline") or "",
            "version": (report.get("release") or {}).get("version") or "",
            "open_hotfix_id": (report.get("release") or {}).get("open_hotfix_id") or "",
            "overdue_risks": list(report.get("overdue_risks") or []),
            "overdue_milestones": list(report.get("overdue_milestones") or []),
            "overdue_freezes": list(report.get("overdue_freezes") or []),
            "next_train": report.get("next_train") or {},
            "wave_id": report.get("wave_id") or "",
            "analysis_ready": bool(report.get("analysis_ready")),
            "analysis_blockers": list(report.get("analysis_blockers") or []),
        }
        row["needs_attention"] = bool(
            row["open_hotfix_id"] or row["overdue_risks"] or row["overdue_milestones"]
            or row["overdue_freezes"] or row["analysis_blockers"]
        )
        rows.append(row)
    rows.sort(key=lambda item: (not item["needs_attention"], str(item.get("name") or ""), str(item.get("project_id") or "")))
    attention = sum(1 for item in rows if item["needs_attention"])
    lines = ["## Toàn công ty", "", f"- **Cần chú ý:** {attention}/{len(rows)}", ""]
    for row in rows:
        lines.append(
            f"- {'!' if row['needs_attention'] else '-'} `{row['project_id']}` {row['name']} "
            f"({row['scenario']}): {row['headline']}"
        )
    return {"projects": rows, "needs_attention": attention, "markdown": "\n".join(lines) + "\n"}


def _parse_day(value: Any):
    text = str(value or "").strip()
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def _date_before_today(value: Any, today: date | None = None) -> bool:
    parsed = _parse_day(value)
    if parsed is None:
        return False
    return parsed < (today or date.today())


def _risk_review_overdue(item: Dict[str, Any], today: date | None = None) -> bool:
    if str(item.get("status") or "") in {"CLOSED", "ACCEPTED"}:
        return False
    return _date_before_today(item.get("review_date"), today)


def render_handover(project: Dict[str, Any]) -> str:
    """Markdown pack for the team that receives a closed migration."""
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    assessment = context.get("assessment") or {}
    stages = project.get("stages") or {}
    architecture = _clip_doc((stages.get("3") or {}).get("content") or assessment.get("summary") or "")
    runbook = _clip_doc((stages.get("8") or {}).get("content") or "")
    decisions = [
        f"- {item.get('id')} {item.get('title')}: {_one_line(item.get('decision'))}"
        for item in context.get("decisions") or []
        if item.get("status") == "ACCEPTED"
    ] or ["- Chưa có quyết định ACCEPTED."]
    debts = [
        f"- {item.get('id')} [{item.get('severity')}/{item.get('status')}] {item.get('title')}"
        for item in context.get("tech_debt") or []
    ] or ["- Không ghi nợ."]
    risks = [
        f"- {item.get('id')} [{item.get('probability')}/{item.get('impact')}/{item.get('status')}] "
        f"{item.get('title')} — chủ {item.get('owner') or '—'}"
        for item in context.get("risks") or []
    ] or ["- Không ghi rủi ro."]
    contacts = []
    for team in context.get("teams") or []:
        for member in team.get("members") or []:
            contacts.append(
                f"- {member.get('name')} ({member.get('role')}) team {team.get('name')}"
                + (f", phân hệ {member.get('subsystem_id')}" if member.get("subsystem_id") else "")
            )
    questions = [
        f"- {item.get('id')}: {_one_line(item.get('question'))}"
        for item in context.get("open_questions") or []
        if item.get("status") != "ANSWERED"
    ] or ["- Không còn câu hỏi mở."]
    return "\n".join([
        f"# GÓI BÀN GIAO — {project.get('name') or project.get('id')}",
        "",
        f"- **Stack nguồn:** `{assessment.get('source_stack') or 'chưa xác định'}`",
        f"- **Stack đích:** `{assessment.get('target_stack') or project.get('tech_stack') or ''}`",
        f"- **Phiếu:** `{assessment.get('status') or 'DRAFT'}`",
        "",
        "## Kiến trúc",
        "",
        architecture or "_Chưa có tài liệu kiến trúc._",
        "",
        "## Quyết định",
        "",
        *decisions,
        "",
        "## Nợ kỹ thuật",
        "",
        *debts,
        "",
        "## Rủi ro",
        "",
        *risks,
        "",
        "## Runbook",
        "",
        runbook or "_Chưa có runbook giai đoạn 08._",
        "",
        "## Liên hệ",
        "",
        *(contacts or ["- Chưa khai báo team."]),
        "",
        "## Câu hỏi mở",
        "",
        *questions,
        "",
        assessment.get("takeover_notes") or "",
        "",
    ])


def _clip_doc(text: str, limit: int = 1800) -> str:
    clean = str(text or "").strip()
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1] + "…"


def _one_line(value: Any) -> str:
    return str(value or "").replace("\n", " ").strip()
