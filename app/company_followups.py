"""Follow-up company workflows: gist diffusion, migration repo cutover, tracker comments.

Diffusion is opt-in. A private project never emits or receives gists. Only the
gist line moves, attenuated by hop, never the episode body.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Set

ATTENUATION = 0.5


def _tags(value: Any) -> Set[str]:
    if isinstance(value, list):
        parts = value
    else:
        parts = str(value or "").split(",")
    return {str(part).strip().lower() for part in parts if str(part).strip()}


def share_view(project: Dict[str, Any]) -> Dict[str, Any]:
    context = project.get("project_context") if isinstance(project.get("project_context"), dict) else {}
    sharing = context.get("sharing") if isinstance(context.get("sharing"), dict) else {}
    repo = str(project.get("source_repo_path") or "").rstrip("/").split("/")[-1]
    return {
        "id": str(project.get("id") or ""),
        "name": str(project.get("name") or ""),
        "private": bool(project.get("privacy_mode")),
        "company_id": str(sharing.get("company_id") or "").strip(),
        "allow": bool(sharing.get("allow_gist_diffusion")),
        "accept": bool(sharing.get("accept_company_gists")),
        "tags": _tags(sharing.get("share_tags")),
        "stack": str(project.get("tech_stack") or ""),
        "links": _tags(sharing.get("link_project_ids")),
        "repo": repo.lower(),
    }


def _related(left: Dict[str, Any], right: Dict[str, Any]) -> bool:
    if not left["company_id"] or left["company_id"] != right["company_id"]:
        return False
    if left["id"] == right["id"]:
        return False
    if right["id"] in left["links"] or left["id"] in right["links"]:
        return True
    if left["tags"] and left["tags"] & right["tags"]:
        return True
    if left["stack"] and left["stack"] == right["stack"]:
        return True
    if left["repo"] and left["repo"] == right["repo"]:
        return True
    return False


def related_hops(source: Dict[str, Any], catalog: List[Dict[str, Any]]) -> Dict[str, int]:
    """Hop distance through opted-in, non-private projects in the same company."""
    if source["private"] or not source["allow"] or not source["company_id"]:
        return {}
    nodes = {
        item["id"]: item for item in catalog
        if item["id"] and not item["private"] and item["company_id"] == source["company_id"]
    }
    if source["id"] not in nodes:
        nodes[source["id"]] = source
    hops: Dict[str, int] = {}
    queue = [(source["id"], 0)]
    seen = {source["id"]}
    while queue:
        current, dist = queue.pop(0)
        for other in nodes.values():
            if other["id"] in seen or not _related(nodes[current], other):
                continue
            seen.add(other["id"])
            hops[other["id"]] = dist + 1
            queue.append((other["id"], dist + 1))
    return {pid: hop for pid, hop in hops.items() if nodes[pid]["accept"]}


def diffuse_gists(
    gists: List[Dict[str, Any]],
    hops: Dict[str, int],
    *,
    floor: float = 0.02,
    attenuation: float = ATTENUATION,
) -> List[Dict[str, Any]]:
    """Copy gist lines only. Episode bodies are ignored even if present."""
    delivered = []
    for gist in gists:
        text = str(gist.get("gist") or gist.get("title") or "").strip()
        if not text:
            continue
        try:
            intensity = float(gist.get("intensity") or 0.55)
        except (TypeError, ValueError):
            intensity = 0.55
        for project_id, hop in sorted(hops.items()):
            faded = round(intensity * (attenuation ** hop), 4)
            if faded < floor:
                continue
            delivered.append({
                "target_project_id": project_id,
                "gist": text[:180],
                "intensity": faded,
                "hop": hop,
                "origin_id": gist.get("id") or "",
                "caused_by": [str(gist.get("id") or ""), f"hop-{hop}"],
            })
    return delivered


def plan_cutover(
    waves: List[Dict[str, Any]],
    subsystems: List[Dict[str, Any]],
    tickets: List[Dict[str, Any]],
    selected_ids: Optional[List[str]] = None,
    wave_assignments: Optional[Dict[str, str]] = None,
) -> List[Dict[str, Any]]:
    """Bind each subsystem repo to one migration wave and the tickets that name that wave."""
    ordered = [wave for wave in waves if wave.get("id")]
    if not ordered:
        ordered = [{"id": "WAVE-0", "title": "Kiểm kê", "status": "PLANNED"}]
    chosen_ids = None if selected_ids is None else {str(item) for item in selected_ids}
    assignments = wave_assignments or {}
    plan = []
    filtered = []
    for sub in subsystems:
        sid = str(sub.get("subsystem_id") or "")
        if not sid:
            continue
        if chosen_ids is not None and sid not in chosen_ids:
            continue
        filtered.append(sub)
    for index, sub in enumerate(filtered):
        sid = str(sub.get("subsystem_id") or "")
        chosen = str(assignments.get(sid) or sub.get("cutover_wave") or "")
        if chosen not in {wave.get("id") for wave in ordered}:
            chosen = ordered[index % len(ordered)]["id"]
        wave = next(item for item in ordered if item.get("id") == chosen)
        linked = [ticket.get("id") for ticket in tickets if ticket.get("wave_id") == chosen]
        plan.append({
            "wave_id": chosen,
            "wave_status": wave.get("status") or "PLANNED",
            "subsystem_id": sid,
            "repo_name": sid,
            "ticket_ids": linked,
        })
    if chosen_ids is not None and not filtered:
        return []
    if not plan:
        for wave in ordered:
            plan.append({
                "wave_id": wave.get("id"),
                "wave_status": wave.get("status") or "PLANNED",
                "subsystem_id": "",
                "repo_name": "",
                "ticket_ids": [ticket.get("id") for ticket in tickets if ticket.get("wave_id") == wave.get("id")],
            })
    return plan


def apply_remote_comments(ticket: Dict[str, Any], comments: Iterable[Dict[str, Any]]) -> int:
    """Idempotent import. Known comment ids are skipped. Resolutions stay on the ticket."""
    seen = {str(item) for item in (ticket.get("seen_comment_ids") or [])}
    imported = 0
    notes = list(ticket.get("remote_notes") or [])
    for comment in comments:
        cid = str(comment.get("id") or "")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        body = str(comment.get("body") or "").strip()
        if not body:
            continue
        if body.startswith("RESOLUTION:") and ticket.get("state") != "closed":
            ticket["resolution"] = body[len("RESOLUTION:"):].strip()[:4000]
            ticket["state"] = "closed"
            ticket["decision_status"] = "ACCEPTED"
            ticket["gist"] = ticket["resolution"][:80]
        else:
            notes.append({"id": cid, "body": body[:2000]})
        imported += 1
    ticket["seen_comment_ids"] = sorted(seen)[-100:]
    ticket["remote_notes"] = notes[-50:]
    return imported
