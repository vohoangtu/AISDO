"""Two-tier project memory: episodes decay, gists are promoted, nothing is pinned.

Episodes are experiences, code facts, and open-ticket notes. When the ledger
reaches the promotion threshold the strongest episode becomes a gist and the
others are absorbed. Gists fade too unless a later episode reinforces them.
Snapshots store ids and gists, not the full text.
"""

from __future__ import annotations

import hashlib
import os
from typing import Any, Dict, Iterable, List, Optional

COMPANY_RULES = (
    "Quy tắc công ty: viết và trao đổi bằng tiếng Việt; "
    "không gửi mã riêng tới dịch vụ hosted; "
    "không tạo AGENTS.md, CLAUDE.md hay .cursorrules trong repo khách; "
    "Gate 1, Gate 2 và Gate 3 chỉ người được phân quyền ký, agent không tự duyệt."
)

_DEFAULTS = {
    "decay_factor": 0.85,
    "gist_decay": 0.92,
    "floor": 0.02,
    "promote_at": 64,
    "absorption": 0.4,
    "hard_cap": 256,
    "default_intensity": 0.55,
    "reinforce_boost": 0.2,
    "fact_stale_ticks": 4,
    "brief_chars": 6000,
}

_SIGNIFICANCE = {
    "incident": 0.95,
    "overturned": 0.9,
    "decision": 0.7,
    "learning": 0.55,
    "normal": 0.55,
    "warning": 0.28,
    "repeated_warning": 0.12,
}


def memory_config() -> Dict[str, float]:
    """Defaults, overridden by AISDO_MEMORY_* environment variables."""
    config = dict(_DEFAULTS)
    env_map = {
        "AISDO_MEMORY_DECAY": "decay_factor",
        "AISDO_MEMORY_GIST_DECAY": "gist_decay",
        "AISDO_MEMORY_FLOOR": "floor",
        "AISDO_MEMORY_PROMOTE_AT": "promote_at",
        "AISDO_MEMORY_ABSORPTION": "absorption",
        "AISDO_MEMORY_CAP": "hard_cap",
        "AISDO_MEMORY_FACT_TICKS": "fact_stale_ticks",
        "AISDO_MEMORY_BRIEF_CHARS": "brief_chars",
    }
    for env_name, key in env_map.items():
        raw = os.getenv(env_name, "").strip()
        if not raw:
            continue
        try:
            config[key] = int(raw) if key in {"promote_at", "hard_cap", "fact_stale_ticks", "brief_chars"} else float(raw)
        except ValueError:
            continue
    return config


def significance_intensity(name: str, config: Optional[Dict[str, Any]] = None) -> float:
    base = _SIGNIFICANCE.get((name or "normal").strip().lower(), _SIGNIFICANCE["normal"])
    floor = float((config or memory_config())["floor"])
    return max(floor, min(1.0, base))


def content_fingerprint(title: str, content: str, memory_type: str) -> str:
    raw = f"{memory_type}\n{title.strip()}\n{content.strip()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def read_intensity(item: Dict[str, Any], config: Optional[Dict[str, Any]] = None) -> float:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    raw = item.get("intensity", meta.get("intensity"))
    if raw is None:
        raw = (config or memory_config())["default_intensity"]
    try:
        value = float(raw)
    except (TypeError, ValueError):
        value = float((config or memory_config())["default_intensity"])
    return max(0.0, min(1.0, value))


def item_tier(item: Dict[str, Any]) -> str:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    explicit = item.get("tier") or meta.get("tier")
    if explicit in {"episode", "gist"}:
        return explicit
    kind = str(item.get("memory_type") or item.get("kind") or "")
    if kind in {"MENTAL_MODEL", "gist"}:
        return "gist"
    return "episode"


def apply_decay(items: List[Dict[str, Any]], config: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Return a new ledger. Unchanged intensities are not marked changed."""
    cfg = config or memory_config()
    floor = float(cfg["floor"])
    working = [_copy_item(item, cfg) for item in items if item.get("active", True)]
    changed_ids = set()
    for item in working:
        factor = float(cfg["gist_decay"] if item["tier"] == "gist" else cfg["decay_factor"])
        if item.get("kind") == "fact":
            item["ticks_since_validation"] = int(item.get("ticks_since_validation") or 0) + 1
            if item["ticks_since_validation"] >= int(cfg["fact_stale_ticks"]):
                factor *= float(cfg["decay_factor"])
        nxt = round(item["intensity"] * factor, 4)
        if nxt != item["intensity"] or item.get("kind") == "fact":
            changed_ids.add(item["id"])
        item["intensity"] = nxt
        if nxt < floor:
            item["active"] = False
            item["changed"] = True
            changed_ids.add(item["id"])
    episodes = [item for item in working if item["active"] and item["tier"] == "episode"]
    if len(episodes) >= int(cfg["promote_at"]):
        strongest = max(episodes, key=lambda item: (item["intensity"], item["id"]))
        gist = _copy_item(strongest, cfg)
        gist["id"] = f"gist_{strongest['id']}"
        gist["tier"] = "gist"
        gist["kind"] = "gist"
        gist["memory_type"] = "MENTAL_MODEL"
        gist["active"] = True
        gist["changed"] = True
        gist["caused_by"] = list(dict.fromkeys([*(strongest.get("caused_by") or []), strongest["id"]]))
        gist["gist"] = strongest.get("gist") or strongest.get("title") or strongest["id"]
        working.append(gist)
        strongest["active"] = False
        strongest["consolidated_into"] = gist["id"]
        strongest["changed"] = True
        for other in episodes:
            if other["id"] == strongest["id"] or not other["active"]:
                continue
            other["intensity"] = round(other["intensity"] * float(cfg["absorption"]), 4)
            other["changed"] = True
            if other["intensity"] < floor:
                other["active"] = False
    active = [item for item in working if item["active"]]
    overflow = len(active) - int(cfg["hard_cap"])
    if overflow > 0:
        victims = sorted(active, key=lambda item: (item["intensity"], item["tier"] == "gist", item["id"]))[:overflow]
        for victim in victims:
            victim["active"] = False
            victim["changed"] = True
    for item in working:
        item["changed"] = item["id"] in changed_ids or item.get("changed", False)
    return working


def reinforce(gists: List[Dict[str, Any]], episode: Dict[str, Any], config: Optional[Dict[str, Any]] = None) -> List[str]:
    """Raise gist intensity when a new episode shares a cause or tag. Returns changed ids."""
    cfg = config or memory_config()
    boost = float(cfg["reinforce_boost"])
    tags = set(episode.get("tags") or [])
    causes = set(episode.get("caused_by") or [])
    changed = []
    for gist in gists:
        if item_tier(gist) != "gist" or not gist.get("active", True):
            continue
        gist_tags = set(gist.get("tags") or [])
        gist_causes = set(gist.get("caused_by") or [])
        if not (tags & gist_tags or causes & gist_causes):
            continue
        before = read_intensity(gist, cfg)
        after = min(1.0, round(before + boost, 4))
        if after != before:
            _write_intensity(gist, after)
            changed.append(gist.get("id"))
    return changed


def merge_ledgers(left: List[Dict[str, Any]], right: List[Dict[str, Any]], config: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Union by id, keep the stronger intensity, then trim. Neither side is dropped first."""
    cfg = config or memory_config()
    merged: Dict[str, Dict[str, Any]] = {}
    for source in (left, right):
        for item in source:
            key = str(item.get("id") or "")
            if not key:
                continue
            current = merged.get(key)
            if current is None:
                merged[key] = _copy_item(item, cfg)
                continue
            if read_intensity(item, cfg) > current["intensity"]:
                current["intensity"] = read_intensity(item, cfg)
                current["gist"] = item.get("gist") or current["gist"]
            current["caused_by"] = list(dict.fromkeys([*(current.get("caused_by") or []), *(item.get("caused_by") or [])]))
            current["active"] = bool(current["active"] or item.get("active", True))
    ranked = sorted(merged.values(), key=lambda item: item["intensity"], reverse=True)
    cap = int(cfg["hard_cap"])
    kept = ranked[:cap]
    for item in ranked[cap:]:
        item["active"] = False
        kept.append(item)
    return kept


def memory_index(items: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Ids and gists only. Snapshots must not embed the ledger body."""
    index = []
    for item in items:
        if not item.get("active", True):
            continue
        index.append({
            "id": item.get("id"),
            "gist": (item.get("gist") or item.get("title") or "")[:180],
            "intensity": read_intensity(item),
            "tier": item_tier(item),
            "caused_by": list(item.get("caused_by") or item.get("metadata", {}).get("caused_by") or []),
        })
    return index


def hop_distance(graph: Dict[str, Any], origins: List[str], target: str) -> int:
    """Undirected hop count between files. Missing target is a large distance."""
    if not target:
        return 99
    origin_set = {item for item in origins if item}
    if not origin_set:
        return 50
    if any(_file_hit(target, {origin}) for origin in origin_set):
        return 0
    nodes = {str(node.get("id")): str(node.get("source_file") or "") for node in graph.get("nodes") or []}
    adjacency: Dict[str, set] = {node_id: set() for node_id in nodes}
    for link in graph.get("links") or graph.get("edges") or []:
        src, dst = str(link.get("source") or ""), str(link.get("target") or "")
        if src in adjacency and dst in adjacency:
            adjacency[src].add(dst)
            adjacency[dst].add(src)
    starts = [node_id for node_id, path in nodes.items() if _file_hit(path, origin_set)]
    if not starts:
        return 50
    seen = set(starts)
    queue = [(node_id, 0) for node_id in starts]
    while queue:
        node_id, dist = queue.pop(0)
        path = nodes.get(node_id, "")
        if _file_hit(path, {target}):
            return dist
        for nxt in adjacency.get(node_id, ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append((nxt, dist + 1))
    return 50


def rank_facts(facts: List[Dict[str, Any]], graph: Dict[str, Any], origins: List[str]) -> List[Dict[str, Any]]:
    usable = []
    for fact in facts:
        if fact.get("stale") or fact.get("active") is False:
            continue
        if read_intensity(fact) < float(memory_config()["floor"]):
            continue
        anchor = ""
        anchors = fact.get("anchors") or []
        if anchors:
            anchor = str(anchors[0])
        usable.append((hop_distance(graph, origins, anchor), -read_intensity(fact), fact))
    usable.sort(key=lambda row: (row[0], row[1]))
    return [fact for _hop, _score, fact in usable]


def graph_is_stale(summary: Dict[str, Any], head_commit: str) -> bool:
    built = str(summary.get("built_from_commit") or "")
    head = str(head_commit or "")
    return bool(built and head and built != head)


def compose_brief(sections: List[Dict[str, Any]], max_chars: Optional[int] = None) -> str:
    """Keep higher priority sections. Drop DONE milestones and answered questions first."""
    limit = int(max_chars if max_chars is not None else memory_config()["brief_chars"])
    ranked = sorted(sections, key=lambda section: int(section.get("priority", 50)))
    kept: List[str] = []
    used = 0
    for section in ranked:
        text = str(section.get("text") or "").strip()
        if not text:
            continue
        addition = text if not kept else "\n" + text
        if used + len(addition) > limit and int(section.get("priority", 50)) >= 40:
            continue
        if used + len(addition) > limit:
            room = limit - used - (0 if not kept else 1)
            if room <= 0:
                continue
            addition = ("" if not kept else "\n") + text[:room]
        kept.append(addition if not kept else addition[1:])
        used += len(addition)
    return "\n".join(kept)


def decay_project_context(context: Dict[str, Any], config: Optional[Dict[str, Any]] = None) -> bool:
    """Decay facts and decision-ticket intensities stored on the project. Returns whether anything changed."""
    cfg = config or memory_config()
    facts = context.get("code_facts") or []
    tickets = (context.get("wayfinder") or {}).get("tickets") or []
    items = []
    for fact in facts:
        items.append({
            "id": fact.get("id"),
            "tier": "episode",
            "kind": "fact",
            "intensity": fact.get("intensity"),
            "ticks_since_validation": fact.get("ticks_since_validation") or 0,
            "gist": (fact.get("statement") or "")[:180],
            "active": fact.get("active", True) and not fact.get("stale"),
            "caused_by": fact.get("caused_by") or [],
        })
    for ticket in tickets:
        closed = ticket.get("state") == "closed" and ticket.get("decision_status") != "SUPERSEDED"
        items.append({
            "id": ticket.get("id"),
            "tier": "gist" if closed else "episode",
            "kind": "ticket",
            "intensity": ticket.get("intensity", 0.7 if closed else 0.45),
            "gist": ticket.get("gist") or ticket.get("title") or "",
            "active": ticket.get("decision_status") != "SUPERSEDED",
            "caused_by": ticket.get("caused_by") or [],
        })
    if not items:
        return False
    decayed = apply_decay(items, cfg)
    by_id = {item["id"]: item for item in decayed}
    changed = False
    for fact in facts:
        item = by_id.get(fact.get("id"))
        if not item or not item.get("changed"):
            continue
        changed = True
        fact["intensity"] = item["intensity"]
        fact["ticks_since_validation"] = item["ticks_since_validation"]
        if not item["active"]:
            fact["active"] = False
    for ticket in tickets:
        item = by_id.get(ticket.get("id"))
        if not item or not item.get("changed"):
            continue
        changed = True
        ticket["intensity"] = item["intensity"]
        if not item["active"]:
            ticket["faded"] = True
    gists = [item for item in decayed if str(item["id"]).startswith("gist_")]
    if gists:
        context.setdefault("gists", [])
        context["gists"].extend({"id": item["id"], "gist": item["gist"], "intensity": item["intensity"], "caused_by": item["caused_by"]} for item in gists)
        changed = True
    context["memory_index"] = memory_index([item for item in decayed if item.get("active")])
    return changed


def company_rules_block(context: Dict[str, Any]) -> str:
    lines = [COMPANY_RULES]
    echo = str(context.get("rules_echo") or "").strip()
    if echo and echo != COMPANY_RULES:
        lines.append("Bản sao quy tắc trong dự án lệch bản công ty. Dùng bản công ty ở trên.")
    return "\n".join(lines)


def _copy_item(item: Dict[str, Any], config: Dict[str, Any]) -> Dict[str, Any]:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    caused = list(item.get("caused_by") or meta.get("caused_by") or [])
    return {
        "id": str(item.get("id") or ""),
        "title": item.get("title") or "",
        "gist": (item.get("gist") or item.get("title") or "")[:180],
        "tier": item_tier(item),
        "kind": item.get("kind") or item.get("memory_type") or "episode",
        "memory_type": item.get("memory_type") or "",
        "intensity": read_intensity(item, config),
        "active": bool(item.get("active", item.get("is_active", True))),
        "tags": list(item.get("tags") or []),
        "caused_by": caused,
        "ticks_since_validation": int(item.get("ticks_since_validation") or meta.get("ticks_since_validation") or 0),
        "changed": False,
        "consolidated_into": item.get("consolidated_into") or "",
    }


def _write_intensity(item: Dict[str, Any], value: float) -> None:
    item["intensity"] = value
    meta = item.setdefault("metadata", {})
    if isinstance(meta, dict):
        meta["intensity"] = value


def _file_hit(path: str, names: set) -> bool:
    if not path:
        return False
    normalized = path.replace("\\", "/")
    base = normalized.rsplit("/", 1)[-1]
    for name in names:
        if not name:
            continue
        wanted = name.replace("\\", "/")
        wanted_base = wanted.rsplit("/", 1)[-1]
        if normalized == wanted or normalized.endswith("/" + wanted):
            return True
        if "/" not in wanted and base == wanted_base:
            return True
    return False
