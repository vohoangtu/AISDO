"""Wayfinder decision map.

The map is an index. Each decision lives in exactly one ticket. Greenfield and
migration engagements keep this map beside the older milestone and cutover-wave
lists. GitHub Issues is optional; without a repo and AISDO_GITHUB_TOKEN the
map stays in the project database and in docs/ENGAGEMENT/wayfinder/.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, datetime
from typing import Any, Callable, Dict, List, Optional, Tuple

TICKET_TYPES = ("research", "prototype", "grilling", "task")
LOOP_BY_TYPE = {"research": "AFK", "prototype": "HITL", "grilling": "HITL", "task": ""}
MAP_DIR = "docs/ENGAGEMENT/wayfinder"
TICKET_DIR = f"{MAP_DIR}/tickets"

_ID = re.compile(r"^(DEC|FOG|OOS)-\d{1,4}$")
_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def empty_map(destination: str, notes: str = "") -> Dict[str, Any]:
    return {
        "enabled": False,
        "label": "wayfinder:map",
        "destination": destination,
        "notes": notes,
        "fog": [],
        "out_of_scope": [],
        "tickets": [],
    }


def seed_wayfinder(context: Dict[str, Any], scenario: str, idea: str) -> None:
    """Attach a living map without removing milestones or cutover waves."""
    destination = _soft(idea, 240) or "Chưa đặt đích."
    if scenario == "greenfield":
        destination = "Một lát cắt vận hành được, với ADR và phạm vi đã khóa. " + destination
        notes = "Kịch bản xây mới dài hạn. Quyết định nằm trong ticket. Cột mốc MS-01 đến MS-04 là mốc cổng, không thay bản đồ."
    elif scenario == "migration":
        destination = "Cắt chuyển tăng dần tới stack đích, hệ thống cũ còn đường lùi. " + destination
        notes = "Kịch bản tiếp quản. Wave WAVE-0 đến WAVE-3 là lát thực thi. Câu hỏi nằm trong ticket."
    else:
        context["wayfinder"] = empty_map(destination, "Bản đồ quyết định dùng cho xây mới dài hạn và tiếp quản.")
        context.setdefault("issue_tracker", {"provider": "local", "github_repo": ""})
        context.setdefault("code_facts", [])
        return

    tickets = [_ticket_from_decision(item) for item in context.get("decisions") or []]
    if not any(ticket["state"] == "open" for ticket in tickets):
        tickets.append(_ticket(
            _next_ticket_id(tickets),
            title="Lát cắt nào đi trước?",
            ticket_type="research",
            question="Lát dọc nhỏ nhất nào đủ để khóa phạm vi sprint đầu?",
            stage_anchor=2,
        ))
    fog = [{
        "id": "FOG-01",
        "text": "Những quyết định chỉ hiện ra sau khi lát cắt đầu được chốt.",
    }]
    out_of_scope = [{
        "id": "OOS-01",
        "text": "Viết lại toàn bộ sản phẩm trong một lần cắt.",
        "ticket_id": "",
        "reason": "Đích của bản đồ là lát cắt và đường lùi, không phải một cuộc viết lại.",
    }]
    context["wayfinder"] = {
        "enabled": True,
        "label": "wayfinder:map",
        "destination": destination,
        "notes": notes,
        "fog": fog,
        "out_of_scope": out_of_scope,
        "tickets": tickets,
    }
    context["issue_tracker"] = {"provider": "local", "github_repo": ""}
    context.setdefault("code_facts", [])
    project_decisions(context)


def project_decisions(context: Dict[str, Any]) -> None:
    """Keep the legacy decisions array as a projection of tickets."""
    wayfinder = context.get("wayfinder") or {}
    if not wayfinder.get("enabled"):
        return
    scoped_out = {item.get("ticket_id") for item in wayfinder.get("out_of_scope") or [] if item.get("ticket_id")}
    rows = []
    for ticket in wayfinder.get("tickets") or []:
        if ticket.get("id") in scoped_out:
            continue
        closed = ticket.get("state") == "closed"
        rows.append({
            "id": ticket.get("id"),
            "title": ticket.get("title"),
            "status": ticket.get("decision_status") or ("ACCEPTED" if closed else "PROPOSED"),
            "context": ticket.get("question") or "",
            "decision": ticket.get("resolution") or ticket.get("draft_decision") or "",
            "consequences": ticket.get("gist") or "",
            "actor": ticket.get("claimed_by") or "AISDO",
            "created_at": ticket.get("updated_at") or "",
        })
    context["decisions"] = rows


def frontier_tickets(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    wayfinder = context.get("wayfinder") or {}
    tickets = wayfinder.get("tickets") or []
    closed = {ticket["id"] for ticket in tickets if ticket.get("state") == "closed"}
    frontier = []
    for ticket in tickets:
        if ticket.get("state") != "open":
            continue
        if str(ticket.get("claimed_by") or "").strip():
            continue
        blockers = ticket.get("blocked_by") or []
        if all(blocker in closed for blocker in blockers):
            frontier.append({
                "id": ticket["id"],
                "title": ticket.get("title"),
                "type": ticket.get("type"),
                "loop": ticket.get("loop"),
                "question": ticket.get("question"),
            })
    return frontier


def map_index(context: Dict[str, Any]) -> List[Dict[str, str]]:
    """Closed tickets only, gist plus link. The map does not restate the decision."""
    wayfinder = context.get("wayfinder") or {}
    scoped_out = {item.get("ticket_id") for item in wayfinder.get("out_of_scope") or [] if item.get("ticket_id")}
    rows = []
    for ticket in wayfinder.get("tickets") or []:
        if ticket.get("state") != "closed" or ticket.get("id") in scoped_out:
            continue
        rows.append({
            "id": ticket["id"],
            "title": ticket.get("title") or ticket["id"],
            "gist": ticket.get("gist") or "",
            "path": f"{TICKET_DIR}/{ticket['id']}.md",
        })
    return rows


def overdue_milestones(context: Dict[str, Any], today: Optional[date] = None) -> List[Dict[str, Any]]:
    current = today or date.today()
    overdue = []
    for item in context.get("milestones") or []:
        if str(item.get("status") or "") == "DONE":
            continue
        parsed = _parse_date(item.get("target"))
        if parsed and parsed < current:
            overdue.append({
                "id": item.get("id"),
                "title": item.get("title"),
                "target": item.get("target"),
                "status": item.get("status"),
            })
    return overdue


def open_wave(context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    for wave in context.get("cutover_waves") or []:
        if wave.get("status") != "DONE":
            return wave
    return None


def guard_open_wave(project: Dict[str, Any], tasks: List[Dict[str, Any]]) -> None:
    """Refuse Stage 05 work explicitly tagged for a cutover wave that is not open."""
    if str(project.get("delivery_scenario") or "") != "migration":
        return
    context = project.get("project_context") or {}
    current = open_wave(context)
    if not current:
        return
    open_id = current.get("id")
    outsiders = []
    for task in tasks:
        tagged = str(task.get("cutover_wave") or "").strip().upper()
        if tagged and tagged != str(open_id):
            outsiders.append(f"{task.get('task_id')} ({tagged})")
    if outsiders:
        raise ValueError(
            f"Wave đang mở là {open_id}. Các task nằm ngoài wave này: {', '.join(outsiders)}."
        )


def apply_wayfinder_action(context: Dict[str, Any], action: str, data: Dict[str, str], actor: str) -> bool:
    """Handle wayfinder actions. Return False when the action belongs to another module."""
    wayfinder = context.setdefault("wayfinder", empty_map(""))
    if action == "add_ticket":
        _require_enabled(wayfinder)
        ticket_type = _ticket_type(data.get("type") or data.get("ticket_type") or "grilling")
        loop = _loop(ticket_type, data.get("loop") or "")
        ticket = _ticket(
            _next_ticket_id(wayfinder["tickets"]),
            title=_need(data.get("title"), "tiêu đề ticket"),
            ticket_type=ticket_type,
            question=_need(data.get("question") or data.get("title"), "câu hỏi"),
            loop=loop,
            blocked_by=_id_list(data.get("blocked_by")),
            stage_anchor=_anchor(data.get("stage_anchor") or ""),
            wave_id=_clip(data.get("wave_id"), 16),
            claimed_by="",
        )
        _check_blockers(wayfinder, ticket["blocked_by"])
        wayfinder["tickets"].append(ticket)
        return True
    if action == "claim_ticket":
        ticket = _ticket_by_id(wayfinder, _need(data.get("id"), "mã ticket"))
        if ticket["state"] != "open":
            raise ValueError("Chỉ nhận ticket đang mở.")
        ticket["claimed_by"] = _clip(actor, 128) or "Fox (CTO)"
        return True
    if action == "resolve_ticket":
        _require_enabled(wayfinder)
        ticket = _ticket_by_id(wayfinder, _need(data.get("id"), "mã ticket"))
        if ticket["loop"] == "HITL" and not str(data.get("human_confirmed") or "").strip():
            raise ValueError("Ticket HITL chỉ đóng khi người chịu trách nhiệm xác nhận (human_confirmed).")
        ticket["resolution"] = _need(data.get("resolution"), "nội dung quyết định")
        ticket["gist"] = _clip(data.get("gist") or ticket["resolution"], 200)
        ticket["state"] = "closed"
        ticket["decision_status"] = "SUPERSEDED" if (data.get("status") or "").upper() == "SUPERSEDED" else "ACCEPTED"
        ticket["claimed_by"] = ticket.get("claimed_by") or (_clip(actor, 128) or "Fox (CTO)")
        if data.get("adr_ref"):
            ticket["adr_ref"] = _clip(data["adr_ref"], 32)
        return True
    if action == "link_adr":
        ticket = _ticket_by_id(wayfinder, _need(data.get("id"), "mã ticket"))
        ticket["adr_ref"] = _need(data.get("adr_ref"), "mã ADR")
        ticket["stage_anchor"] = 3
        return True
    if action == "add_fog":
        _require_enabled(wayfinder)
        wayfinder["fog"].append({
            "id": _next_prefixed(wayfinder["fog"], "FOG"),
            "text": _need(data.get("text") or data.get("question"), "mô tả sương mù"),
        })
        return True
    if action == "graduate_fog":
        _require_enabled(wayfinder)
        fog_id = _need(data.get("id"), "mã sương mù")
        fog = next((item for item in wayfinder["fog"] if item.get("id") == fog_id), None)
        if fog is None:
            raise ValueError(f"Không tìm thấy {fog_id}.")
        ticket_type = _ticket_type(data.get("type") or "grilling")
        ticket = _ticket(
            _next_ticket_id(wayfinder["tickets"]),
            title=_need(data.get("title") or fog.get("text"), "tiêu đề ticket"),
            ticket_type=ticket_type,
            question=_need(data.get("question") or fog.get("text"), "câu hỏi"),
            loop=_loop(ticket_type, data.get("loop") or ""),
            stage_anchor=_anchor(data.get("stage_anchor") or ""),
        )
        wayfinder["tickets"].append(ticket)
        wayfinder["fog"] = [item for item in wayfinder["fog"] if item.get("id") != fog_id]
        return True
    if action == "add_out_of_scope":
        _require_enabled(wayfinder)
        ticket_id = _clip(data.get("ticket_id"), 16)
        if ticket_id:
            ticket = _ticket_by_id(wayfinder, ticket_id)
            ticket["state"] = "closed"
            ticket["decision_status"] = "SUPERSEDED"
            ticket["gist"] = ""
            ticket["resolution"] = ""
        wayfinder["out_of_scope"].append({
            "id": _next_prefixed(wayfinder["out_of_scope"], "OOS"),
            "text": _need(data.get("text"), "nội dung ngoài phạm vi"),
            "ticket_id": ticket_id,
            "reason": _clip(data.get("reason"), 500),
        })
        return True
    if action == "reject_ticket":
        _require_enabled(wayfinder)
        ticket = _ticket_by_id(wayfinder, _need(data.get("id"), "mã ticket"))
        from app.memory_ledger import memory_config, read_intensity
        cfg = memory_config()
        ticket["intensity"] = round(read_intensity(ticket, cfg) * float(cfg["absorption"]), 4)
        ticket["rejected"] = True
        return True
    if action == "set_issue_tracker":
        provider = (data.get("provider") or "local").strip().lower()
        if provider not in {"local", "github"}:
            raise ValueError("Tracker chỉ nhận local hoặc github.")
        repo = (data.get("github_repo") or "").strip()
        if provider == "github" and not _REPO.fullmatch(repo):
            raise ValueError("github_repo phải có dạng owner/name.")
        context["issue_tracker"] = {"provider": provider, "github_repo": repo}
        return True
    if action == "add_code_fact":
        facts = context.setdefault("code_facts", [])
        if len(facts) >= 200:
            raise ValueError("Sổ fact mã đã đầy.")
        facts.append({
            "id": _next_prefixed(facts, "FACT"),
            "statement": _need(data.get("statement"), "fact"),
            "anchors": [part.strip() for part in (data.get("anchors") or "").split(",") if part.strip()][:8],
            "node_ids": [part.strip() for part in (data.get("node_ids") or "").split(",") if part.strip()][:8],
            "stale": False,
            "stale_reason": "",
        })
        return True
    return False


def remember_decision_ticket(context: Dict[str, Any], decision: Dict[str, Any]) -> None:
    """Mirror a legacy add_decision into the map when the map is enabled."""
    wayfinder = context.get("wayfinder") or {}
    if not wayfinder.get("enabled"):
        return
    existing = next((ticket for ticket in wayfinder["tickets"] if ticket.get("id") == decision.get("id")), None)
    closed = decision.get("status") in {"ACCEPTED", "SUPERSEDED"}
    ticket = _ticket_from_decision(decision)
    if existing:
        existing.update(ticket)
    else:
        wayfinder["tickets"].append(ticket)
    if not closed:
        ticket_ref = existing or wayfinder["tickets"][-1]
        ticket_ref["state"] = "open"
        ticket_ref["draft_decision"] = decision.get("decision") or ""
        ticket_ref["resolution"] = ""
        ticket_ref["decision_status"] = "PROPOSED"


def render_map_markdown(context: Dict[str, Any]) -> str:
    wayfinder = context.get("wayfinder") or empty_map("")
    lines = [
        "# Bản đồ quyết định",
        "",
        "## Destination",
        "",
        wayfinder.get("destination") or "_Chưa đặt đích._",
        "",
        "## Notes",
        "",
        wayfinder.get("notes") or "",
        "",
        "## Decisions so far",
        "",
        "<!-- aisdo:decisions-so-far -->",
    ]
    index = map_index(context)
    if not index:
        lines.append("_Chưa có quyết định đã đóng._")
    for row in index:
        lines.append(f"- [{row['title']}]({row['path']}): {row['gist']}")
    lines.extend(["<!-- /aisdo:decisions-so-far -->", "", "## Not yet specified", "", "<!-- aisdo:fog -->"])
    fog = wayfinder.get("fog") or []
    if not fog:
        lines.append("_Không còn sương mù đã ghi._")
    for item in fog:
        lines.append(f"- {item.get('id')} | {item.get('text')}")
    lines.extend(["<!-- /aisdo:fog -->", "", "## Out of scope", "", "<!-- aisdo:out-of-scope -->"])
    scoped = wayfinder.get("out_of_scope") or []
    if not scoped:
        lines.append("_Chưa loại việc nào._")
    for item in scoped:
        lines.append(f"- {item.get('id')} | {item.get('text')} | {item.get('ticket_id') or '-'} | {item.get('reason') or ''}")
    lines.extend(["<!-- /aisdo:out-of-scope -->", ""])
    frontier = frontier_tickets(context)
    if frontier:
        lines.extend(["## Frontier", ""])
        for ticket in frontier:
            lines.append(f"- {ticket['title']} (`{ticket['id']}`, {ticket['type']}, {ticket['loop']})")
        lines.append("")
    return "\n".join(lines)


def render_ticket_markdown(ticket: Dict[str, Any]) -> str:
    blockers = ", ".join(ticket.get("blocked_by") or [])
    return "\n".join([
        f"# {ticket.get('title')}",
        "",
        f"- type: {ticket.get('type')}",
        f"- loop: {ticket.get('loop')}",
        f"- state: {ticket.get('state')}",
        f"- blocked_by: {blockers}",
        f"- stage_anchor: {ticket.get('stage_anchor') or ''}",
        f"- adr_ref: {ticket.get('adr_ref') or ''}",
        f"- wave_id: {ticket.get('wave_id') or ''}",
        f"- gist: {ticket.get('gist') or ''}",
        "",
        "## Question",
        "",
        ticket.get("question") or "",
        "",
        "## Resolution",
        "",
        ticket.get("resolution") or "",
        "",
    ])


def import_map_markdown(text: str, context: Dict[str, Any]) -> None:
    wayfinder = context.get("wayfinder")
    if not isinstance(wayfinder, dict) or not text:
        return
    gists = _section(text, "aisdo:decisions-so-far")
    if gists is not None:
        for line in gists.splitlines():
            match = re.search(r"\((?:.*?/)?(DEC-\d+)\.md\):\s*(.*)$", line.strip())
            if not match:
                continue
            ticket = next((item for item in wayfinder.get("tickets") or [] if item.get("id") == match.group(1)), None)
            if ticket and ticket.get("state") == "closed":
                ticket["gist"] = match.group(2).strip()[:200]
    fog = _section(text, "aisdo:fog")
    if fog is not None:
        parsed = []
        for line in fog.splitlines():
            match = re.match(r"^-\s*(FOG-\d+)\s*\|\s*(.+)$", line.strip())
            if match:
                parsed.append({"id": match.group(1), "text": match.group(2).strip()[:500]})
        wayfinder["fog"] = parsed
    scoped = _section(text, "aisdo:out-of-scope")
    if scoped is not None:
        parsed = []
        for line in scoped.splitlines():
            match = re.match(r"^-\s*(OOS-\d+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*)$", line.strip())
            if match:
                parsed.append({
                    "id": match.group(1),
                    "text": match.group(2).strip()[:500],
                    "ticket_id": "" if match.group(3).strip() in {"", "-"} else match.group(3).strip(),
                    "reason": match.group(4).strip()[:500],
                })
        wayfinder["out_of_scope"] = parsed
    notes = _section(text, "aisdo:notes")
    if notes is not None:
        context["notes"] = notes.strip()[:8000]


def import_ticket_markdown(text: str, context: Dict[str, Any], ticket_id: str) -> None:
    wayfinder = context.get("wayfinder")
    if not isinstance(wayfinder, dict) or not wayfinder.get("enabled"):
        return
    question = _markdown_heading(text, "Question")
    resolution = _markdown_heading(text, "Resolution")
    ticket = next((item for item in wayfinder.get("tickets") or [] if item.get("id") == ticket_id), None)
    if ticket is None:
        ticket = _ticket(ticket_id, title=ticket_id, ticket_type="grilling", question=question or ticket_id)
        wayfinder.setdefault("tickets", []).append(ticket)
    if question:
        ticket["question"] = question[:4000]
    title_match = re.search(r"^#\s+(.+)$", text, re.M)
    if title_match:
        ticket["title"] = title_match.group(1).strip()[:200]
    header = text.split("\n## ", 1)[0]
    meta = dict(re.findall(r"(?m)^- ([a-z_]+):[ \t]*(.*)$", header))
    if meta.get("adr_ref"):
        ticket["adr_ref"] = meta["adr_ref"].strip()[:32]
    if meta.get("stage_anchor"):
        ticket["stage_anchor"] = _anchor(meta["stage_anchor"])
    if meta.get("gist") and ticket.get("state") == "closed":
        ticket["gist"] = meta["gist"].strip()[:200]
    if resolution and ticket.get("state") == "closed":
        ticket["resolution"] = resolution[:4000]
        if not ticket.get("gist"):
            ticket["gist"] = resolution[:200]
    project_decisions(context)


def _section(text: str, name: str) -> Optional[str]:
    match = re.search(rf"<!--\s*{re.escape(name)}\s*-->(.*)<!--\s*/{re.escape(name)}\s*-->", text, re.S)
    if not match:
        return None
    return match.group(1).strip("\n")


def _markdown_heading(text: str, heading: str) -> str:
    match = re.search(rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s+|\Z)", text, re.M)
    return match.group(1).strip() if match else ""


def _ticket_from_decision(decision: Dict[str, Any]) -> Dict[str, Any]:
    closed = decision.get("status") in {"ACCEPTED", "SUPERSEDED"}
    resolution = decision.get("decision") or ""
    return _ticket(
        str(decision.get("id") or _next_ticket_id([])),
        title=str(decision.get("title") or "Quyết định"),
        ticket_type="grilling",
        question=str(decision.get("context") or decision.get("title") or ""),
        state="closed" if closed else "open",
        resolution=resolution if closed else "",
        gist=(_soft(resolution, 80) if closed else ""),
        decision_status=str(decision.get("status") or ("ACCEPTED" if closed else "PROPOSED")),
        stage_anchor=3 if "ADR" in str(decision.get("title") or "").upper() else 0,
    )


def _ticket(
    ticket_id: str,
    *,
    title: str,
    ticket_type: str,
    question: str,
    loop: str = "",
    state: str = "open",
    resolution: str = "",
    gist: str = "",
    blocked_by: Optional[List[str]] = None,
    stage_anchor: int = 0,
    wave_id: str = "",
    claimed_by: str = "",
    decision_status: str = "",
) -> Dict[str, Any]:
    kind = _ticket_type(ticket_type)
    return {
        "id": ticket_id,
        "title": _clip(title, 200),
        "type": kind,
        "loop": loop or _loop(kind, ""),
        "state": state if state in {"open", "closed"} else "open",
        "question": _clip(question, 4000),
        "resolution": _clip(resolution, 4000),
        "gist": _clip(gist, 200),
        "blocked_by": list(blocked_by or []),
        "claimed_by": claimed_by,
        "stage_anchor": stage_anchor,
        "wave_id": wave_id,
        "adr_ref": "",
        "decision_status": decision_status,
        "tracker_number": None,
        "tracker_id": None,
        "tracker_url": "",
        "updated_at": datetime.now().isoformat(),
    }


def _require_enabled(wayfinder: Dict[str, Any]) -> None:
    if not wayfinder.get("enabled"):
        raise ValueError("Bản đồ quyết định đang bật cho xây mới dài hạn và tiếp quản.")


def _ticket_by_id(wayfinder: Dict[str, Any], ticket_id: str) -> Dict[str, Any]:
    if not _ID.fullmatch(ticket_id) or not ticket_id.startswith("DEC-"):
        raise ValueError("Mã ticket không hợp lệ.")
    for ticket in wayfinder.get("tickets") or []:
        if ticket.get("id") == ticket_id:
            return ticket
    raise ValueError(f"Không tìm thấy {ticket_id}.")


def _check_blockers(wayfinder: Dict[str, Any], blockers: List[str]) -> None:
    known = {ticket.get("id") for ticket in wayfinder.get("tickets") or []}
    missing = [item for item in blockers if item not in known]
    if missing:
        raise ValueError("Ticket chặn không tồn tại: " + ", ".join(missing))


def _ticket_type(value: str) -> str:
    kind = (value or "grilling").strip().lower()
    if kind not in TICKET_TYPES:
        raise ValueError("Loại ticket phải là research, prototype, grilling hoặc task.")
    return kind


def _loop(ticket_type: str, requested: str) -> str:
    fixed = LOOP_BY_TYPE[ticket_type]
    if fixed:
        if requested and requested.upper() != fixed:
            raise ValueError(f"Ticket {ticket_type} là {fixed}.")
        return fixed
    choice = (requested or "AFK").strip().upper()
    if choice not in {"HITL", "AFK"}:
        raise ValueError("Vòng lặp của task phải là HITL hoặc AFK.")
    return choice


def _id_list(value: Optional[str]) -> List[str]:
    if not value or not str(value).strip():
        return []
    items = []
    for part in str(value).split(","):
        part = part.strip().upper()
        if not part:
            continue
        if not re.fullmatch(r"DEC-\d{1,4}", part):
            raise ValueError("blocked_by chỉ nhận mã DEC.")
        items.append(part)
    return items[:20]


def _anchor(value: str) -> int:
    text = (value or "").strip()
    if not text:
        return 0
    if text not in {str(number) for number in range(1, 10)}:
        raise ValueError("stage_anchor phải từ 1 đến 9.")
    return int(text)


def _next_ticket_id(tickets: List[Dict[str, Any]]) -> str:
    return _next_prefixed(tickets, "DEC")


def _next_prefixed(items: List[Dict[str, Any]], prefix: str) -> str:
    numbers = []
    for item in items:
        match = re.fullmatch(rf"{prefix}-(\d+)", str(item.get("id") or ""))
        if match:
            numbers.append(int(match.group(1)))
    return f"{prefix}-{(max(numbers) if numbers else 0) + 1:02d}"


def _parse_date(value: Any) -> Optional[date]:
    match = _DATE.fullmatch(str(value or "").strip())
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _need(value: Optional[str], label: str) -> str:
    text = _clip(value, 4000)
    if not text:
        raise ValueError(f"Thiếu {label}.")
    return text


def _clip(value: Any, limit: int) -> str:
    text = _soft(value, 10**9)
    if len(text) > limit:
        raise ValueError(f"Nội dung vượt quá {limit} ký tự.")
    return text


def _soft(value: Any, limit: int) -> str:
    text = "" if value is None else str(value).replace("\x00", "").strip()
    return text[:limit]


Transport = Callable[[str, str, Dict[str, str], Optional[bytes]], Tuple[int, Dict[str, Any]]]


class UrllibGitHubTransport:
    def __call__(self, method: str, url: str, headers: Dict[str, str], body: Optional[bytes]) -> Tuple[int, Dict[str, Any]]:
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read(1_000_000)
                status = response.status
        except urllib.error.HTTPError as exc:
            raw = exc.read(200_000)
            status = exc.code
        if not raw:
            return status, {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            parsed = {"raw": raw.decode("utf-8", errors="replace")[:500]}
        return status, parsed if isinstance(parsed, dict) else {"items": parsed}


class GitHubIssueTracker:
    """Push the map and its child tickets to GitHub Issues, including native blocked-by links."""

    def __init__(self, repo: str, token: str, transport: Optional[Transport] = None) -> None:
        if not _REPO.fullmatch(repo or ""):
            raise ValueError("github_repo phải có dạng owner/name.")
        if not token:
            raise ValueError("Thiếu AISDO_GITHUB_TOKEN.")
        self.repo = repo
        self.token = token
        self.transport = transport or UrllibGitHubTransport()

    def push(self, context: Dict[str, Any]) -> Dict[str, Any]:
        wayfinder = context.get("wayfinder") or {}
        if not wayfinder.get("enabled"):
            return context
        map_issue = self._upsert_issue(
            number=wayfinder.get("tracker_number"),
            title="Bản đồ: " + _soft(wayfinder.get("destination"), 70),
            body=render_map_markdown(context),
            labels=["wayfinder:map"],
            state="open",
        )
        wayfinder["tracker_number"] = map_issue.get("number")
        wayfinder["tracker_url"] = map_issue.get("html_url") or ""
        for ticket in wayfinder.get("tickets") or []:
            issue = self._upsert_issue(
                number=ticket.get("tracker_number"),
                title=str(ticket.get("title") or ticket["id"]),
                body=f"## Question\n\n{ticket.get('question') or ''}\n",
                labels=[f"wayfinder:{ticket.get('type')}"],
                state="closed" if ticket.get("state") == "closed" else "open",
            )
            ticket["tracker_number"] = issue.get("number")
            ticket["tracker_id"] = issue.get("id")
            ticket["tracker_url"] = issue.get("html_url") or ""
            if ticket.get("state") == "closed" and ticket.get("resolution") and not ticket.get("resolution_posted"):
                self._comment(issue["number"], ticket["resolution"])
                ticket["resolution_posted"] = True
        numbers = {ticket["id"]: ticket.get("tracker_id") for ticket in wayfinder.get("tickets") or []}
        for ticket in wayfinder.get("tickets") or []:
            for blocker in ticket.get("blocked_by") or []:
                blocking_id = numbers.get(blocker)
                if ticket.get("tracker_number") and blocking_id:
                    self._block(ticket["tracker_number"], blocking_id)
        context["wayfinder"] = wayfinder
        return context

    def _upsert_issue(self, number: Any, title: str, body: str, labels: List[str], state: str) -> Dict[str, Any]:
        payload = {"title": title[:200], "body": body[:60000], "labels": labels, "state": state}
        if number:
            status, data = self._request("PATCH", f"/repos/{self.repo}/issues/{number}", payload)
        else:
            status, data = self._request("POST", f"/repos/{self.repo}/issues", payload)
        if status >= 300 or "number" not in data:
            raise ValueError(f"GitHub từ chối issue ({status}).")
        return data

    def pull_comments(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Pull later issue comments. Stops on HTTP 429. Skips ids already stored."""
        from app.company_followups import apply_remote_comments
        wayfinder = context.get("wayfinder") or {}
        imported = 0
        for ticket in wayfinder.get("tickets") or []:
            number = ticket.get("tracker_number")
            if not number:
                continue
            status, data = self._request("GET", f"/repos/{self.repo}/issues/{number}/comments?per_page=30", None)
            if status == 429 or status == 403:
                context["tracker_warning"] = "GitHub giới hạn tốc độ. Bản đồ cục bộ giữ nguyên, kéo comment sau."
                break
            if status >= 300:
                context["tracker_warning"] = f"Không kéo được comment ({status})."
                continue
            comments = data.get("items") if isinstance(data, dict) else []
            imported += apply_remote_comments(ticket, comments or [])
        context["comments_imported"] = imported
        return context

    def _comment(self, number: int, body: str) -> None:
        self._request("POST", f"/repos/{self.repo}/issues/{number}/comments", {"body": body[:60000]})

    def _block(self, number: int, blocking_issue_id: int) -> None:
        status, _data = self._request(
            "POST",
            f"/repos/{self.repo}/issues/{number}/dependencies/blocked_by",
            {"issue_id": blocking_issue_id},
        )
        if status >= 300 and status != 422:
            raise ValueError(f"GitHub từ chối quan hệ chặn ({status}).")

    def _request(self, method: str, path: str, payload: Optional[Dict[str, Any]]) -> Tuple[int, Dict[str, Any]]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AISDO",
            "Content-Type": "application/json",
        }
        return self.transport(method, "https://api.github.com" + path, headers, body)


def github_token() -> str:
    return os.getenv("AISDO_GITHUB_TOKEN", "").strip()


github_transport: Optional[Transport] = None
