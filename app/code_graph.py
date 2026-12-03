"""Local code knowledge graph.

The default engine is the open-source Graphify package (`graphifyy`, CLI
`graphify`). AISDO only runs its tree-sitter AST and call-graph extraction.
Document and image extraction stays off unless a project opts in, and even
then AISDO does not call a hosted model. When Graphify is not installed the
adapter reports itself unavailable and the caller keeps the filename inventory.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import stat
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".tsx", ".go", ".rs", ".java", ".c", ".h", ".cpp",
    ".cc", ".cxx", ".hpp", ".rb", ".cs", ".kt", ".kts", ".scala", ".php",
}
_SKIP_DIRS = {
    ".git", ".svn", ".hg", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", "target", "graphify-out", ".aisdo",
}


class CodeGraphEngine(Protocol):
    def probe(self) -> Dict[str, Any]: ...

    def build(
        self,
        source_root: str,
        output_dir: str,
        *,
        incremental: bool = False,
        allow_llm: bool = False,
    ) -> Dict[str, Any]: ...

    def impact(self, graph: Dict[str, Any], focus: str) -> Dict[str, Any]: ...

    def install_hook(self, workspace: str) -> str: ...


class GraphifyCodeGraph:
    """Adapter over local Graphify. Swap this class to use another engine."""

    name = "graphify"

    def probe(self) -> Dict[str, Any]:
        spec = importlib.util.find_spec("graphify")
        return {
            "engine": self.name,
            "package": "graphifyy",
            "importable": spec is not None,
            "cli": shutil.which("graphify") or "",
            "hosted": False,
        }

    def build(
        self,
        source_root: str,
        output_dir: str,
        *,
        incremental: bool = False,
        allow_llm: bool = False,
    ) -> Dict[str, Any]:
        probe = self.probe()
        if not probe["importable"]:
            return {
                "available": False,
                "engine": self.name,
                "degraded": True,
                "mode": "filename_inventory",
                "reason": "Chưa cài graphifyy. Cài cục bộ bằng pip install graphifyy. AISDO không gọi graphify.com.",
                "allow_llm": bool(allow_llm),
                "file_count": 0,
            }
        files = list_code_files(source_root)
        previous = _read_json(os.path.join(output_dir, "graph.json")) if incremental else None
        manifest = _read_json(os.path.join(output_dir, "manifest.json")) or {}
        selected = files
        if incremental and previous and manifest.get("files"):
            selected = [path for path in files if _sha(path) != (manifest["files"] or {}).get(path)]
            if not selected:
                summary = _summarize(previous, allow_llm=allow_llm)
                summary["incremental"] = True
                summary["unchanged"] = True
                return summary
        extracted = _graphify_extract(selected)
        graph = _merge(previous if incremental else None, extracted, allow_llm=allow_llm)
        _write_outputs(output_dir, graph, files)
        summary = _summarize(graph, allow_llm=allow_llm)
        summary.pop("nodes", None)
        summary.pop("links", None)
        summary["incremental"] = bool(incremental)
        summary["extracted_files"] = len(selected)
        summary["output_dir"] = output_dir
        return summary

    def impact(self, graph: Dict[str, Any], focus: str) -> Dict[str, Any]:
        return impact_from_graph(graph, focus)

    def install_hook(self, workspace: str) -> str:
        cli = shutil.which("graphify")
        if not cli:
            raise ValueError("Chưa có lệnh graphify. Cài gói cục bộ pip install graphifyy. Không dùng dịch vụ graphify.com.")
        import subprocess
        completed = subprocess.run(
            [cli, "hook", "install"],
            cwd=workspace,
            check=False,
            capture_output=True,
            text=True,
            timeout=20,
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "").strip()[:300]
            raise ValueError(f"graphify hook install thất bại. {detail}")
        return (completed.stdout or "graphify hook installed").strip()[:300]


_engine: Optional[CodeGraphEngine] = None


def get_code_graph() -> CodeGraphEngine:
    global _engine
    if _engine is None:
        _engine = GraphifyCodeGraph()
    return _engine


def set_code_graph(engine: Optional[CodeGraphEngine]) -> None:
    global _engine
    _engine = engine


def list_code_files(root: str, limit: int = 400) -> List[str]:
    """Code files under a Git root. Symlinks and directories outside the root are skipped."""
    base = os.path.realpath(os.path.expanduser(root or ""))
    if not base or not os.path.isdir(base):
        return []
    found: List[str] = []
    stack = [base]
    seen = 0
    while stack and len(found) < limit:
        current = stack.pop()
        try:
            iterator = os.scandir(current)
        except OSError:
            continue
        with iterator:
            for entry in iterator:
                seen += 1
                if seen > 8000:
                    return found
                try:
                    info = entry.stat(follow_symlinks=False)
                except OSError:
                    continue
                if stat.S_ISLNK(info.st_mode):
                    continue
                candidate = os.path.realpath(os.path.join(current, entry.name))
                if candidate != base and not candidate.startswith(base + os.sep):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if entry.name.casefold() not in _SKIP_DIRS and not entry.name.startswith("."):
                        stack.append(candidate)
                    continue
                if not stat.S_ISREG(info.st_mode):
                    continue
                if os.path.splitext(entry.name)[1].lower() in CODE_EXTENSIONS:
                    found.append(candidate)
    return sorted(found)


def load_saved_graph(output_dir: str) -> Dict[str, Any]:
    data = _read_json(os.path.join(output_dir, "graph.json")) or {}
    data.setdefault("nodes", [])
    data.setdefault("links", data.get("edges") or [])
    data["available"] = bool(data.get("nodes"))
    return data


def impact_from_graph(graph: Dict[str, Any], focus: str) -> Dict[str, Any]:
    needle = (focus or "").strip().lower()
    nodes = [node for node in graph.get("nodes") or [] if isinstance(node, dict)]
    links = [link for link in (graph.get("links") or graph.get("edges") or []) if isinstance(link, dict)]
    if not needle:
        return {"focus": focus, "matched": [], "tests": [], "files": [], "edges": []}
    matched = [
        node for node in nodes
        if needle in str(node.get("source_file") or "").lower()
        or needle in str(node.get("label") or "").lower()
        or needle == str(node.get("id") or "").lower()
    ]
    matched_ids = {node.get("id") for node in matched}
    edges = [
        link for link in links
        if link.get("source") in matched_ids or link.get("target") in matched_ids
    ]
    neighbor_ids = set(matched_ids)
    for link in edges:
        neighbor_ids.add(link.get("source"))
        neighbor_ids.add(link.get("target"))
    neighbors = [node for node in nodes if node.get("id") in neighbor_ids]
    tests = [node for node in neighbors if _is_test_node(node)]
    files = sorted({str(node.get("source_file")) for node in neighbors if node.get("source_file")})
    return {
        "focus": focus,
        "matched": [_public_node(node) for node in matched[:20]],
        "tests": [_public_node(node) for node in tests[:20]],
        "files": files[:30],
        "edges": [_public_edge(link) for link in edges[:40]],
    }


def refresh_fact_staleness(facts: List[Dict[str, Any]], graph: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not graph or not graph.get("available", True) or not graph.get("nodes"):
        return facts
    files = [str(node.get("source_file") or "") for node in graph.get("nodes") or []]
    node_ids = {str(node.get("id")) for node in graph.get("nodes") or []}
    for fact in facts:
        anchors = fact.get("anchors") or []
        wanted_nodes = fact.get("node_ids") or []
        file_ok = True
        if anchors:
            file_ok = any(
                any(anchor in path or path.endswith(anchor) for path in files)
                for anchor in anchors
            )
        node_ok = True
        if wanted_nodes:
            node_ok = any(node_id in node_ids for node_id in wanted_nodes)
        if file_ok and node_ok:
            fact["stale"] = False
            fact["stale_reason"] = ""
        else:
            fact["stale"] = True
            fact["stale_reason"] = "Điểm neo không còn trong đồ thị mã."
    return facts


def _graphify_extract(paths: List[str]) -> Dict[str, Any]:
    from graphify.extract import extract
    return extract([Path(path) for path in paths])


def _merge(previous: Optional[Dict[str, Any]], extracted: Dict[str, Any], *, allow_llm: bool) -> Dict[str, Any]:
    nodes = {node.get("id"): node for node in (previous or {}).get("nodes") or [] if node.get("id")}
    links = list((previous or {}).get("links") or [])
    for node in extracted.get("nodes") or []:
        if node.get("id"):
            nodes[node["id"]] = node
    links.extend(extracted.get("edges") or extracted.get("links") or [])
    graph = {"nodes": list(nodes.values()), "links": links, "engine": "graphify", "mode": "ast"}
    return _filter_llm(graph, allow_llm=allow_llm)


def _filter_llm(graph: Dict[str, Any], *, allow_llm: bool) -> Dict[str, Any]:
    """AST mode keeps EXTRACTED and deterministic INFERRED edges. AMBIGUOUS needs opt-in."""
    allowed = {"EXTRACTED", "INFERRED"} if not allow_llm else {"EXTRACTED", "INFERRED", "AMBIGUOUS"}
    links = []
    for link in graph.get("links") or []:
        confidence = str(link.get("confidence") or "EXTRACTED").upper()
        if confidence not in allowed:
            continue
        if not allow_llm and str(link.get("origin") or "") == "llm":
            continue
        links.append(link)
    nodes = graph.get("nodes") or []
    if not allow_llm:
        nodes = [node for node in nodes if str(node.get("file_type") or "code") == "code"]
    graph["nodes"] = nodes
    graph["links"] = links
    graph["allow_llm"] = bool(allow_llm)
    graph["semantic_extraction"] = "opt-in-kept" if allow_llm else "off"
    return graph


def _summarize(graph: Dict[str, Any], *, allow_llm: bool) -> Dict[str, Any]:
    graph = _filter_llm(dict(graph), allow_llm=allow_llm)
    degree: Dict[str, int] = {}
    for link in graph.get("links") or []:
        degree[str(link.get("source"))] = degree.get(str(link.get("source")), 0) + 1
        degree[str(link.get("target"))] = degree.get(str(link.get("target")), 0) + 1
    ranked = sorted(graph.get("nodes") or [], key=lambda node: degree.get(str(node.get("id")), 0), reverse=True)
    confidences: Dict[str, int] = {}
    for link in graph.get("links") or []:
        key = str(link.get("confidence") or "EXTRACTED")
        confidences[key] = confidences.get(key, 0) + 1
    return {
        "available": True,
        "engine": "graphify",
        "degraded": False,
        "mode": "ast" if not allow_llm else "ast+opt-in",
        "allow_llm": bool(allow_llm),
        "node_count": len(graph.get("nodes") or []),
        "edge_count": len(graph.get("links") or []),
        "confidence": confidences,
        "god_nodes": [_public_node(node) for node in ranked[:8]],
        "nodes": graph.get("nodes") or [],
        "links": graph.get("links") or [],
    }


_community_detector = None


def set_community_detector(detector) -> None:
    """Test hook. Production uses graphify.cluster when the package imports."""
    global _community_detector
    _community_detector = detector


_GENERIC_ROOTS = {"src", "app", "lib", "internal", "pkg", "tests"}


def leiden_batch_threshold() -> int:
    raw = os.getenv("AISDO_LEIDEN_BATCH_NODES", "48").strip()
    try:
        value = int(raw)
    except ValueError:
        value = 48
    return max(2, min(value, 5000))


def package_key(source_file: str) -> str:
    parts = [part for part in str(source_file or "").replace("\\", "/").split("/") if part]
    if parts and "." in parts[-1]:
        parts = parts[:-1]
    if parts and parts[0] in _GENERIC_ROOTS and len(parts) > 1:
        return parts[1]
    return parts[0] if parts else "_unscoped"


def partition_graph_batches(graph: Dict[str, Any], threshold: int) -> List[Dict[str, Any]]:
    """Split a graph by package, then connected component, then fixed chunks. Order is sorted."""
    nodes = [node for node in (graph.get("nodes") or []) if isinstance(node, dict) and node.get("id")]
    links = [link for link in (graph.get("links") or graph.get("edges") or []) if isinstance(link, dict)]
    if len(nodes) <= threshold:
        return [_induced(nodes, links)]
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for node in nodes:
        grouped.setdefault(package_key(str(node.get("source_file") or "")), []).append(node)
    batches: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        group = sorted(grouped[key], key=lambda node: str(node.get("id")))
        if len(group) <= threshold:
            batches.append(_induced(group, links))
            continue
        for component in _components(group, links):
            ordered = sorted(component, key=lambda node: str(node.get("id")))
            if len(ordered) <= threshold:
                batches.append(_induced(ordered, links))
                continue
            for start in range(0, len(ordered), threshold):
                batches.append(_induced(ordered[start:start + threshold], links))
    return batches


def leiden_communities(graph: Dict[str, Any], threshold: Optional[int] = None):
    limit = leiden_batch_threshold() if threshold is None else max(2, int(threshold))
    batches = partition_graph_batches(graph, limit)
    stitched: Dict[str, List[str]] = {}
    for index, batch in enumerate(batches):
        local = _cluster_batch(batch)
        if not isinstance(local, dict) or not local:
            return None
        for cid, members in sorted(local.items(), key=lambda item: str(item[0])):
            stitched[f"{index}:{cid}"] = [str(member) for member in members]
    return stitched or None


def _cluster_batch(graph: Dict[str, Any]):
    if _community_detector is not None:
        try:
            return _community_detector(graph)
        except Exception:
            return None
    try:
        from graphify.cluster import build_graph, cluster
        built = build_graph(graph.get("nodes") or [], graph.get("links") or graph.get("edges") or [])
        return cluster(built)
    except Exception:
        return None


def _induced(nodes: List[Dict[str, Any]], links: List[Dict[str, Any]]) -> Dict[str, Any]:
    ordered = sorted(nodes, key=lambda node: str(node.get("id")))
    ids = {node.get("id") for node in ordered}
    kept = [
        link for link in links
        if link.get("source") in ids and link.get("target") in ids
    ]
    return {"nodes": ordered, "links": kept}


def _components(nodes: List[Dict[str, Any]], links: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    ids = [str(node.get("id")) for node in nodes]
    by_id = {str(node.get("id")): node for node in nodes}
    idset = set(ids)
    adjacency = {node_id: set() for node_id in ids}
    for link in links:
        src, dst = str(link.get("source") or ""), str(link.get("target") or "")
        if src in idset and dst in idset and src != dst:
            adjacency[src].add(dst)
            adjacency[dst].add(src)
    seen = set()
    groups = []
    for start in sorted(ids):
        if start in seen:
            continue
        stack = [start]
        seen.add(start)
        members = []
        while stack:
            current = stack.pop()
            members.append(current)
            for nxt in sorted(adjacency[current]):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        groups.append([by_id[member] for member in members])
    groups.sort(key=lambda group: min(str(node.get("id")) for node in group))
    return groups


def _write_outputs(output_dir: str, graph: Dict[str, Any], files: List[str]) -> None:
    os.makedirs(output_dir, exist_ok=True)
    wiki = os.path.join(output_dir, "wiki")
    os.makedirs(wiki, exist_ok=True)
    payload = {"directed": True, "nodes": graph.get("nodes") or [], "links": graph.get("links") or [], "engine": "graphify"}
    with open(os.path.join(output_dir, "graph.json"), "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    manifest = {"files": {path: _sha(path) for path in files}}
    with open(os.path.join(output_dir, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle)
    report = _report(graph)
    with open(os.path.join(output_dir, "GRAPH_REPORT.md"), "w", encoding="utf-8") as handle:
        handle.write(report)
    communities = leiden_communities(graph)
    with open(os.path.join(wiki, "index.md"), "w", encoding="utf-8") as handle:
        handle.write(_wiki(graph, communities))


def _report(graph: Dict[str, Any]) -> str:
    summary = _summarize(graph, allow_llm=bool(graph.get("allow_llm")))
    lines = [
        "# GRAPH_REPORT",
        "",
        "Báo cáo AST cục bộ do AISDO ghi từ Graphify. Không có cạnh trích từ LLM trừ khi dự án bật opt-in.",
        "",
        f"- Nodes: {summary['node_count']}",
        f"- Edges: {summary['edge_count']}",
        f"- Confidence: {summary['confidence']}",
        "",
        "## God nodes",
        "",
    ]
    for node in summary["god_nodes"]:
        lines.append(f"- {node.get('label')} (`{node.get('source_file')}`)")
    lines.append("")
    return "\n".join(lines)


def _wiki(graph: Dict[str, Any], communities=None) -> str:
    if isinstance(communities, dict) and communities:
        lines = ["# Wiki mã nguồn", "", "Cộng đồng Leiden do Graphify cục bộ tính. Không gọi dịch vụ hosted.", ""]
        labels = {str(node.get("id")): str(node.get("label") or node.get("id")) for node in graph.get("nodes") or []}
        for cid, members in sorted(communities.items(), key=lambda item: str(item[0])):
            lines.append(f"## Cộng đồng {cid}")
            lines.append("")
            for member in members[:40]:
                lines.append(f"- {labels.get(str(member), member)}")
            lines.append("")
        return "\n".join(lines)
    by_file: Dict[str, List[str]] = {}
    for node in graph.get("nodes") or []:
        by_file.setdefault(str(node.get("source_file") or "unknown"), []).append(str(node.get("label")))
    lines = ["# Wiki mã nguồn", "", "Một trang cho mỗi file. Không dùng Leiden hay mô hình ngôn ngữ.", ""]
    for path, labels in sorted(by_file.items()):
        lines.append(f"## {path}")
        lines.append("")
        for label in labels[:30]:
            lines.append(f"- {label}")
        lines.append("")
    return "\n".join(lines)


def _public_node(node: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": node.get("id"),
        "label": node.get("label"),
        "source_file": node.get("source_file"),
        "source_location": node.get("source_location"),
    }


def _public_edge(link: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source": link.get("source"),
        "target": link.get("target"),
        "relation": link.get("relation"),
        "confidence": link.get("confidence") or "EXTRACTED",
    }


def _is_test_node(node: Dict[str, Any]) -> bool:
    path = str(node.get("source_file") or "").replace("\\", "/").lower()
    name = path.rsplit("/", 1)[-1]
    return "/tests/" in f"/{path}" or name.startswith("test_") or name.endswith("_test.py")


def _sha(path: str) -> str:
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            digest.update(handle.read(200_000))
    except OSError:
        return ""
    return digest.hexdigest()


def _read_json(path: str) -> Optional[Dict[str, Any]]:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None
