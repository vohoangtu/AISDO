"""Project team seats.

When a project has no members, gate approval stays on the three legacy roles
CTO, PM and Architect. After a member is registered, the signer must be that
person, the supplied role must match the seat, and a subsystem seat cannot
sign a project-wide gate.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROLES = {"CTO", "PM", "ARCHITECT", "DEV", "QA", "OPS"}

# Operating actions checked once a project has members. Empty teams stay open
# so the three legacy gate roles and the older dossier actions keep working.
ACTION_ROLES = {
    "add_decision": frozenset({"CTO", "ARCHITECT"}),
    "update_decision": frozenset({"CTO", "ARCHITECT"}),
    "add_gap": frozenset({"CTO", "ARCHITECT"}),
    "update_gap": frozenset({"CTO", "ARCHITECT"}),
    "add_debt": frozenset({"CTO", "ARCHITECT"}),
    "update_debt": frozenset({"CTO", "ARCHITECT"}),
    "set_assessment": frozenset({"CTO", "ARCHITECT"}),
    "add_milestone": frozenset({"CTO", "PM"}),
    "update_milestone": frozenset({"CTO", "PM"}),
    "update_wave": frozenset({"CTO", "PM"}),
    "add_release_train": frozenset({"CTO", "PM"}),
    "update_release_scope": frozenset({"CTO", "PM"}),
    "bind_release_train": frozenset({"CTO", "PM"}),
    "freeze_release_train": frozenset({"CTO", "PM"}),
    "ship_release_train": frozenset({"CTO", "PM"}),
    "add_risk": frozenset({"CTO", "PM", "ARCHITECT"}),
    "update_risk": frozenset({"CTO", "PM", "ARCHITECT"}),
    "add_parity_check": frozenset({"CTO", "PM", "QA"}),
    "record_parity": frozenset({"CTO", "QA"}),
    "open_hotfix": frozenset({"CTO", "OPS"}),
    "close_hotfix": frozenset({"CTO", "OPS"}),
    "close_takeover": frozenset({"CTO"}),
    "add_analysis_item": frozenset({"CTO", "PM", "ARCHITECT"}),
    "assign_analysis_item": frozenset({"CTO", "PM"}),
    "resolve_analysis_item": frozenset({"CTO", "PM", "ARCHITECT"}),
    "apply_cms_blueprint": frozenset({"CTO", "ARCHITECT"}),
    "set_product_stacks": frozenset({"CTO", "PM"}),
    "set_locale_string": frozenset({"CTO", "PM", "ARCHITECT"}),
    "run_product_gates": frozenset({"CTO", "QA"}),
}


def members_of(context: Dict[str, Any]) -> List[Dict[str, Any]]:
    people = []
    for team in context.get("teams") or []:
        if not isinstance(team, dict):
            continue
        for member in team.get("members") or []:
            if isinstance(member, dict) and str(member.get("name") or "").strip():
                people.append(member)
    return people


def authorize_gate(project: Dict[str, Any], actor_name: str, actor_role: str, allowed_roles: set) -> str:
    """Return the role allowed to sign this gate, or raise PermissionError."""
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    role = (actor_role or "CTO").strip().upper()
    name = (actor_name or "").strip()
    gate_label = ", ".join(sorted(allowed_roles))
    people = members_of(context)
    if not people:
        if role not in allowed_roles:
            raise PermissionError(
                f"Từ chối phân quyền RBAC: Vai trò '{role}' ({name or 'không rõ'}) không có thẩm quyền ký duyệt. "
                f"Yêu cầu vai trò: {gate_label}."
            )
        return role
    seat = _seat(people, name)
    if seat is None:
        raise PermissionError(
            f"Từ chối phân quyền RBAC: '{name or 'không rõ'}' không thuộc team của dự án."
        )
    if str(seat.get("subsystem_id") or "").strip():
        raise PermissionError(
            f"Từ chối phân quyền RBAC: '{name}' chỉ được gắn phân hệ {seat.get('subsystem_id')}, không ký cổng toàn dự án."
        )
    seated = str(seat.get("role") or "").strip().upper()
    if role != seated:
        raise PermissionError(
            f"Từ chối phân quyền RBAC: '{name}' có vai trò {seated}, không phải {role}."
        )
    if seated not in allowed_roles:
        raise PermissionError(
            f"Từ chối phân quyền RBAC: Vai trò '{seated}' ({name}) không có thẩm quyền ký duyệt. "
            f"Yêu cầu vai trò: {gate_label}."
        )
    return seated


def authorize_action(context: Dict[str, Any], actor: str, allowed_roles: set) -> None:
    """Project-wide dossier actions stay open until the first member is seated."""
    people = members_of(context)
    if not people:
        return
    name, role = parse_actor(actor)
    gate_label = ", ".join(sorted(allowed_roles))
    seat = _seat(people, name)
    if seat is None:
        raise PermissionError(
            f"Từ chối phân quyền RBAC: '{name or 'không rõ'}' không thuộc team của dự án."
        )
    if str(seat.get("subsystem_id") or "").strip():
        raise PermissionError(
            f"Từ chối phân quyền RBAC: '{name}' chỉ được gắn phân hệ {seat.get('subsystem_id')}, "
            "không thực hiện thao tác toàn dự án."
        )
    seated = str(seat.get("role") or "").strip().upper()
    if role and role != seated:
        raise PermissionError(
            f"Từ chối phân quyền RBAC: '{name}' có vai trò {seated}, không phải {role}."
        )
    if seated not in allowed_roles:
        raise PermissionError(
            f"Từ chối phân quyền RBAC: Vai trò '{seated}' ({name}) không được thực hiện thao tác này. "
            f"Yêu cầu vai trò: {gate_label}."
        )


def authorize_project_change(context: Dict[str, Any], actor: str) -> None:
    """Team edits require a project-level CTO once any member exists."""
    people = members_of(context)
    if not people:
        return
    name, role = parse_actor(actor)
    seat = _seat(people, name)
    if seat is None or str(seat.get("subsystem_id") or "").strip() or str(seat.get("role") or "").upper() != "CTO":
        raise PermissionError("Từ chối phân quyền RBAC: chỉ CTO cấp dự án được sửa team.")
    if role and role != "CTO":
        raise PermissionError("Từ chối phân quyền RBAC: chỉ CTO cấp dự án được sửa team.")


def parse_actor(actor: str) -> Tuple[str, str]:
    text = (actor or "").strip()
    if text.endswith(")") and "(" in text:
        name, role = text[:-1].rsplit("(", 1)
        return name.strip(), role.strip().upper()
    return text, ""


def _seat(people: List[Dict[str, Any]], name: str) -> Optional[Dict[str, Any]]:
    for member in people:
        if str(member.get("name") or "").strip() == name:
            return member
    return None
