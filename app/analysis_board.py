"""Pre-code analysis board.

The board is a stage-by-kind matrix of work that must be settled before
implementation: intake, requirements, architecture, planning, and discovery
for an existing codebase or a mid-flight migration. Rows are derived from
the living dossier, then adjusted by explicit items and overlays.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List

from app.company_access import ACTION_ROLES, PROJECT_ROLES, authorize_action

STAGES = (
    {"id": "1", "name": "Tiếp nhận"},
    {"id": "2", "name": "Yêu cầu"},
    {"id": "3", "name": "Kiến trúc"},
    {"id": "4", "name": "Kế hoạch"},
    {"id": "discovery", "name": "Khám phá"},
)
KINDS = ("question", "decision", "debt", "risk", "requirement", "dependency", "finding")
KIND_LABELS = {
    "question": "Câu hỏi",
    "decision": "Quyết định",
    "debt": "Nợ",
    "risk": "Rủi ro",
    "requirement": "Yêu cầu",
    "dependency": "Phụ thuộc",
    "finding": "Phát hiện",
}
SUGGESTED_ROLE = {
    "question": "PM",
    "decision": "ARCHITECT",
    "debt": "ARCHITECT",
    "risk": "PM",
    "requirement": "PM",
    "dependency": "PM",
    "finding": "ARCHITECT",
}
OPEN_STATES = {"OPEN", "ASSIGNED"}
SETTLED = {"RESOLVED", "WAIVED", "ANSWERED", "ACCEPTED", "CLOSED", "DONE", "SUPERSEDED"}
ANALYSIS_ACTIONS = {"add_analysis_item", "assign_analysis_item", "resolve_analysis_item"}
_REQ = re.compile(r"\bREQ-\d{2,4}\b")
_STAGES = {row["id"] for row in STAGES}


def build_analysis_board(project: Dict[str, Any]) -> Dict[str, Any]:
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    overlays = context.get("analysis_overlays") if isinstance(context.get("analysis_overlays"), dict) else {}
    items = _derive(project, context)
    items.extend(_explicit(context))
    merged: List[Dict[str, Any]] = []
    seen = set()
    for item in items:
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        extra = overlays.get(item["id"]) if isinstance(overlays.get(item["id"]), dict) else {}
        if extra:
            for key in ("status", "owner_role", "severity", "resolution"):
                if extra.get(key):
                    item[key] = extra[key]
            if "blocking" in extra:
                item["blocking"] = bool(extra["blocking"])
        if item.get("owner_role") and item.get("status") == "OPEN":
            item["status"] = "ASSIGNED"
        merged.append(item)
    outstanding = [item for item in merged if item.get("status") in OPEN_STATES]
    blockers = [item for item in outstanding if item.get("blocking")]
    ready = not blockers
    summary = "Sẵn sàng vào giai đoạn code." if ready else f"Chưa sẵn sàng vào code: {len(blockers)} việc đang chặn."
    return {
        "project_id": project.get("id") or "",
        "scenario": project.get("delivery_scenario") or context.get("scenario") or "",
        "stages": list(STAGES),
        "kinds": [{"id": kind, "name": KIND_LABELS[kind]} for kind in KINDS],
        "items": merged,
        "matrix": _matrix(outstanding),
        "outstanding": len(outstanding),
        "readiness": {
            "ready_for_code": ready,
            "summary": summary,
            "blockers": [_brief(item) for item in blockers],
        },
    }


def apply_analysis_action(project: Dict[str, Any], action: str, payload: Dict[str, Any], actor: str) -> Dict[str, Any]:
    context = project.get("project_context")
    if not isinstance(context, dict):
        raise ValueError("Bối cảnh kịch bản không hợp lệ.")
    from app.delivery_scenarios import _clip, _plain_payload
    data = _plain_payload(payload or {})
    who = _clip(actor, 128) or "Fox (CTO)"
    name = (action or "").strip()
    if name not in ACTION_ROLES:
        raise ValueError("Thao tác bối cảnh không được hỗ trợ.")
    authorize_action(context, who, ACTION_ROLES[name])
    context.setdefault("analysis_items", [])
    if not isinstance(context.get("analysis_overlays"), dict):
        context["analysis_overlays"] = {}
    if name == "add_analysis_item":
        _add_item(context, data)
    elif name == "assign_analysis_item":
        _assign_item(project, context, data)
    elif name == "resolve_analysis_item":
        _resolve_item(project, context, data, who)
    else:
        raise ValueError("Thao tác bối cảnh không được hỗ trợ.")
    context["updated_at"] = datetime.now().isoformat()
    return context


def _derive(project: Dict[str, Any], context: Dict[str, Any]) -> List[Dict[str, Any]]:
    scenario = project.get("delivery_scenario") or context.get("scenario") or ""
    rows: List[Dict[str, Any]] = []
    discovery = "discovery" if scenario in {"brownfield", "migration"} else "1"
    for item in context.get("open_questions") or []:
        if not isinstance(item, dict) or item.get("status") == "ANSWERED":
            continue
        rows.append(_row(str(item.get("id") or ""), discovery, "question", str(item.get("question") or "Câu hỏi mở"), "P1", True))
    for item in context.get("decisions") or []:
        if not isinstance(item, dict) or item.get("status") in {"ACCEPTED", "SUPERSEDED"}:
            continue
        rows.append(_row(str(item.get("id") or ""), "3", "decision", str(item.get("title") or "Quyết định chưa chốt"), "P0", True))
    for item in context.get("tech_debt") or []:
        if not isinstance(item, dict) or item.get("status") in {"CLOSED", "ACCEPTED"}:
            continue
        severity = str(item.get("severity") or "P1")
        rows.append(_row(
            str(item.get("id") or ""), "discovery", "debt", str(item.get("title") or "Nợ kỹ thuật"),
            severity if severity in {"P0", "P1", "P2"} else "P1", severity == "P0",
        ))
    for item in context.get("gaps") or []:
        if not isinstance(item, dict) or item.get("status") not in {"OPEN"}:
            continue
        severity = str(item.get("severity") or "P1")
        rows.append(_row(
            str(item.get("id") or ""), "discovery", "finding", str(item.get("title") or "Khoảng trống"),
            severity if severity in {"P0", "P1", "P2"} else "P1", severity == "P0",
        ))
    risks = [item for item in context.get("risks") or [] if isinstance(item, dict)]
    intake = _stage_text(project, "1")
    if not risks and re.search(r"RISK-\d+", intake):
        rows.append(_row(
            "LEDGER-RISK", "1", "risk",
            "Ma trận rủi ro ở hồ sơ tiếp nhận chưa vào sổ rủi ro.",
            "P1", True,
        ))
    for item in risks:
        if str(item.get("status") or "") in {"CLOSED", "ACCEPTED"}:
            continue
        overdue = _review_overdue(item)
        owned = bool(str(item.get("owner") or "").strip())
        mitigated = bool(str(item.get("mitigation") or "").strip())
        high = str(item.get("impact") or "") == "HIGH"
        rows.append(_row(
            str(item.get("id") or ""), "1", "risk", str(item.get("title") or "Rủi ro"),
            "P0" if overdue or high else "P1",
            overdue or not owned or (high and not mitigated),
        ))
    for item in context.get("onboarding") or []:
        if not isinstance(item, dict) or item.get("status") == "DONE":
            continue
        code = str(item.get("id") or "")
        if code == "OB-04":
            continue
        rows.append(_row(code, "discovery", "finding", str(item.get("title") or "Onboard chưa xong"), "P0", True))
    assessment = context.get("assessment") or {}
    if scenario == "migration" and assessment.get("status") != "ACCEPTED":
        rows.append(_row("ASSESS", "discovery", "finding", "Phiếu hiện trạng chưa được chấp nhận.", "P0", True))
    stage2 = _stage_text(project, "2")
    stage4 = _stage_text(project, "4")
    if not stage2.strip():
        rows.append(_row("DOC-2", "2", "requirement", "Chưa có tài liệu yêu cầu.", "P0", True))
    else:
        for code in sorted(set(_REQ.findall(stage2))):
            if code not in stage4:
                rows.append(_row(code, "2", "requirement", f"{code} chưa có nghiệm thu trong kế hoạch.", "P0", True))
    if not _stage_text(project, "3").strip():
        rows.append(_row("DOC-3", "3", "decision", "Chưa có tài liệu kiến trúc.", "P0", True))
    if not stage4.strip():
        rows.append(_row("DOC-4", "4", "requirement", "Chưa có kế hoạch và nghiệm thu.", "P0", True))
    rows.extend(_task_rows(project))
    for fact in context.get("code_facts") or []:
        if not isinstance(fact, dict) or fact.get("stale") or fact.get("active") is False or fact.get("reviewed"):
            continue
        if str(fact.get("owner") or "").strip():
            continue
        rows.append(_row(
            str(fact.get("id") or ""), "discovery", "finding",
            str(fact.get("statement") or "Fact mã chưa có chủ"), "P1", True,
        ))
    wayfinder = context.get("wayfinder") or {}
    for fog in wayfinder.get("fog") or []:
        if isinstance(fog, dict) and fog.get("id"):
            rows.append(_row(str(fog["id"]), "2", "question", str(fog.get("text") or "Sương mù"), "P2", False))
    return [item for item in rows if item["id"]]


def _task_rows(project: Dict[str, Any]) -> List[Dict[str, Any]]:
    project_id = str(project.get("id") or "")
    if not project_id:
        return []
    from app.storage import project_storage
    tasks = project_storage.get_wbs_tasks(project_id)
    known = {str(task.get("task_id") or "") for task in tasks}
    rows = []
    for task in tasks:
        task_id = str(task.get("task_id") or "")
        if not task_id:
            continue
        if not str(task.get("acceptance_criteria") or "").strip():
            rows.append(_row(task_id, "4", "requirement", f"{task_id} chưa có tiêu chí nghiệm thu.", "P0", True))
        missing = [
            part.strip() for part in str(task.get("depends_on") or "").split(",")
            if part.strip() and part.strip() not in known
        ]
        if missing:
            rows.append(_row(
                f"DEP-{task_id}", "4", "dependency",
                f"{task_id} phụ thuộc mã không có: {', '.join(missing)}.", "P0", True,
            ))
    return rows


def _explicit(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = []
    for item in context.get("analysis_items") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        rows.append({
            "id": str(item.get("id")),
            "stage": item.get("stage") if item.get("stage") in _STAGES else "1",
            "kind": item.get("kind") if item.get("kind") in KINDS else "finding",
            "title": str(item.get("title") or ""),
            "status": str(item.get("status") or "OPEN"),
            "owner_role": str(item.get("owner_role") or ""),
            "suggested_role": SUGGESTED_ROLE.get(item.get("kind"), "PM"),
            "severity": item.get("severity") if item.get("severity") in {"P0", "P1", "P2"} else "P1",
            "blocking": bool(item.get("blocking")),
            "source": "board",
            "resolution": str(item.get("resolution") or ""),
        })
    return rows


def _matrix(outstanding: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for stage in STAGES:
        cells = {}
        for kind in KINDS:
            cell = [item for item in outstanding if item["stage"] == stage["id"] and item["kind"] == kind]
            cells[kind] = {
                "count": len(cell),
                "blocking": sum(1 for item in cell if item.get("blocking")),
                "ids": [item["id"] for item in cell],
            }
        rows.append({"stage": stage["id"], "name": stage["name"], "cells": cells})
    return rows


def _add_item(context: Dict[str, Any], data: Dict[str, str]) -> None:
    from app.delivery_scenarios import _clip, _next_id
    stage = _clip(data.get("stage") or "1", 16, required=True, label="giai đoạn")
    if stage not in _STAGES:
        raise ValueError("Giai đoạn phân tích phải là 1, 2, 3, 4 hoặc discovery.")
    kind = _clip(data.get("kind") or "question", 16, required=True, label="loại việc").lower()
    if kind not in KINDS:
        raise ValueError("Loại việc không hợp lệ.")
    severity = _clip(data.get("severity") or "P1", 2, required=True, label="mức").upper()
    if severity not in {"P0", "P1", "P2"}:
        raise ValueError("Mức phải là P0, P1 hoặc P2.")
    blocking = _clip(data.get("blocking") or ("true" if severity == "P0" else "false"), 8).lower() != "false"
    owner = _clip(data.get("owner_role") or "", 16).upper()
    if owner and owner not in PROJECT_ROLES:
        raise ValueError("Vai trò chủ không hợp lệ.")
    items = context.setdefault("analysis_items", [])
    if len(items) >= 200:
        raise ValueError("Bảng phân tích đã đầy (200).")
    items.append({
        "id": _next_id(items, "AN"),
        "stage": stage,
        "kind": kind,
        "title": _clip(data.get("title"), 200, required=True, label="tiêu đề"),
        "status": "ASSIGNED" if owner else "OPEN",
        "owner_role": owner,
        "severity": severity,
        "blocking": blocking,
        "resolution": "",
    })


def _assign_item(project: Dict[str, Any], context: Dict[str, Any], data: Dict[str, str]) -> None:
    from app.delivery_scenarios import _clip
    item_id = _require_board_id(project, data.get("id"))
    owner = _clip(data.get("owner_role"), 16, required=True, label="vai trò chủ").upper()
    if owner not in PROJECT_ROLES:
        raise ValueError("Vai trò chủ không hợp lệ.")
    stored = _stored(context, item_id)
    if stored is not None:
        stored["owner_role"] = owner
        if stored.get("status") == "OPEN":
            stored["status"] = "ASSIGNED"
    for fact in context.get("code_facts") or []:
        if isinstance(fact, dict) and fact.get("id") == item_id:
            fact["owner"] = owner
    context["analysis_overlays"][item_id] = {
        **(context["analysis_overlays"].get(item_id) or {}),
        "owner_role": owner,
    }


def _resolve_item(project: Dict[str, Any], context: Dict[str, Any], data: Dict[str, str], actor: str) -> None:
    from app.delivery_scenarios import _clip
    item_id = _require_board_id(project, data.get("id"))
    resolution = _clip(data.get("resolution"), 4000, required=True, label="cách giải quyết")
    stored = _stored(context, item_id)
    if stored is not None:
        stored["status"] = "RESOLVED"
        stored["resolution"] = resolution
        stored["blocking"] = False
    _settle_source(project, context, item_id, resolution, actor)
    context["analysis_overlays"][item_id] = {
        **(context["analysis_overlays"].get(item_id) or {}),
        "status": "RESOLVED",
        "resolution": resolution,
        "blocking": False,
    }


def _settle_source(project: Dict[str, Any], context: Dict[str, Any], item_id: str, resolution: str, actor: str) -> None:
    for item in context.get("open_questions") or []:
        if item.get("id") == item_id:
            item["status"] = "ANSWERED"
            item["answer"] = resolution
            return
    wayfinder = context.get("wayfinder") or {}
    for ticket in wayfinder.get("tickets") or []:
        if ticket.get("id") == item_id:
            ticket["state"] = "closed"
            ticket["decision_status"] = "ACCEPTED"
            ticket["resolution"] = resolution
            ticket["claimed_by"] = actor
            from app.wayfinder import project_decisions
            project_decisions(context)
            return
    for item in context.get("decisions") or []:
        if item.get("id") == item_id:
            item["status"] = "ACCEPTED"
            item["decision"] = resolution
            return
    for bucket, closed in (("tech_debt", "CLOSED"), ("gaps", "CLOSED"), ("risks", "CLOSED")):
        for item in context.get(bucket) or []:
            if item.get("id") == item_id:
                item["status"] = closed
                return
    for item in context.get("onboarding") or []:
        if item.get("id") == item_id:
            item["status"] = "DONE"
            item["notes"] = resolution
            return
    if item_id == "ASSESS":
        assessment = context.setdefault("assessment", {})
        assessment["status"] = "ACCEPTED"
        assessment["summary"] = resolution
        return
    for fact in context.get("code_facts") or []:
        if isinstance(fact, dict) and fact.get("id") == item_id:
            fact["reviewed"] = True
            fact["owner"] = fact.get("owner") or actor
            return
    fog = (context.get("wayfinder") or {}).get("fog")
    if isinstance(fog, list):
        context["wayfinder"]["fog"] = [item for item in fog if item.get("id") != item_id]
    if item_id.startswith("DEP-"):
        _drop_missing_dependency(str(project.get("id") or ""), item_id[4:])
    elif re.fullmatch(r"TSK-\d{2,4}", item_id):
        _set_acceptance(str(project.get("id") or ""), item_id, resolution)


def _drop_missing_dependency(project_id: str, task_id: str) -> None:
    if not project_id or not task_id:
        return
    from app.storage import project_storage
    tasks = project_storage.get_wbs_tasks(project_id)
    known = {str(task.get("task_id") or "") for task in tasks}
    current = next((task for task in tasks if task.get("task_id") == task_id), None)
    if current is None:
        return
    kept = [
        part.strip() for part in str(current.get("depends_on") or "").split(",")
        if part.strip() and part.strip() in known
    ]
    with project_storage._get_conn() as conn:
        conn.execute(
            "UPDATE wbs_tasks SET depends_on = ?, updated_at = ? WHERE project_id = ? AND task_id = ?",
            (",".join(kept), datetime.now().isoformat(), project_id, task_id),
        )


def _set_acceptance(project_id: str, task_id: str, acceptance: str) -> None:
    if not project_id:
        return
    from app.storage import project_storage
    tasks = project_storage.get_wbs_tasks(project_id)
    current = next((task for task in tasks if task.get("task_id") == task_id), None)
    if current is None:
        return
    current["acceptance_criteria"] = acceptance
    project_storage.save_wbs_tasks(project_id, [current])


def _require_board_id(project: Dict[str, Any], raw: str | None) -> str:
    from app.delivery_scenarios import _clip
    item_id = _clip(raw, 32, required=True, label="mã việc")
    if not re.fullmatch(r"[A-Z][A-Z0-9-]{1,31}", item_id):
        raise ValueError("Mã việc không hợp lệ.")
    known = {item["id"] for item in build_analysis_board(project)["items"]}
    if item_id not in known:
        raise ValueError(f"Không thấy {item_id} trên bảng phân tích.")
    return item_id


def _stored(context: Dict[str, Any], item_id: str) -> Dict[str, Any] | None:
    for item in context.get("analysis_items") or []:
        if isinstance(item, dict) and item.get("id") == item_id:
            return item
    return None


def _row(item_id: str, stage: str, kind: str, title: str, severity: str, blocking: bool) -> Dict[str, Any]:
    return {
        "id": item_id,
        "stage": stage,
        "kind": kind,
        "title": title,
        "status": "OPEN",
        "owner_role": "",
        "suggested_role": SUGGESTED_ROLE[kind],
        "severity": severity,
        "blocking": blocking,
        "source": "derived",
        "resolution": "",
    }


def _brief(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item["id"],
        "title": item["title"],
        "stage": item["stage"],
        "kind": item["kind"],
        "owner_role": item.get("owner_role") or "",
        "suggested_role": item.get("suggested_role") or "",
        "severity": item.get("severity") or "P1",
    }


def _stage_text(project: Dict[str, Any], stage_id: str) -> str:
    stage = (project.get("stages") or {}).get(stage_id) or {}
    if isinstance(stage, dict):
        return str(stage.get("content") or "")
    return ""


def _review_overdue(item: Dict[str, Any]) -> bool:
    from app.company_operating import _risk_review_overdue
    return _risk_review_overdue(item)
