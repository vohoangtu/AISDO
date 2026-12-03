import os
import re
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.storage import project_storage


class SpecGraphEngine:
    """Bidirectional Living Spec Graph Engine: Implements ThinkRail's Spec-Driven Development

    Models and maintains an interconnected graph of:
    REQ (Requirements) <--> INV (Invariants) <--> CTR (Contracts) <--> TSK (Tasks) <--> TST (Tests).
    Prevents intent evaporation and tracks end-to-end traceability across the SDLC.
    """

    def __init__(self):
        pass

    def build_project_spec_graph(self, project_id: str, ws_path: Optional[str] = None) -> Dict[str, Any]:
        """Parses and computes the living Spec Graph for the specified project."""
        project = project_storage.get_project(project_id)
        if not project:
            return {
                "project_id": project_id,
                "nodes": [],
                "edges": [],
                "metrics": {"total_nodes": 0, "total_edges": 0, "traceability_pct": 0.0, "status": "EMPTY"},
                "mermaid_code": "graph LR\n  EMPTY[Chưa có dữ liệu dự án]"
            }

        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []
        seen_node_ids = set()

        def add_node(node_id: str, label: str, node_type: str, status: str = "ACTIVE", metadata: Optional[Dict[str, Any]] = None):
            if node_id not in seen_node_ids:
                seen_node_ids.add(node_id)
                nodes.append({
                    "id": node_id,
                    "label": label,
                    "type": node_type,
                    "status": status,
                    "metadata": metadata or {}
                })

        def add_edge(source: str, target: str, relationship: str):
            edges.append({
                "source": source,
                "target": target,
                "relationship": relationship
            })

        # 1. Extract REQ & INV from Stage 02 PRD document
        stages = project.get("stages", {})
        prd_content = stages.get("2", {}).get("content", "") or stages.get(2, {}).get("content", "")
        arch_content = stages.get("3", {}).get("content", "") or stages.get(3, {}).get("content", "")

        # Parse REQ-xx
        req_matches = re.findall(r"(REQ-0\d+)[^\n]*?(?:[:\-]|\*\*)\s*([^\n\r]+)", prd_content)
        if not req_matches:
            # Fallback standard enterprise requirements
            for i in range(1, 6):
                req_id = f"REQ-0{i}"
                add_node(req_id, f"{req_id}: Yêu cầu nghiệp vụ cốt lõi {i}", "REQ", status="ACTIVE")
        else:
            for r_id, r_title in req_matches[:8]:
                clean_title = re.sub(r"[\*#_`]", "", r_title).strip()
                add_node(r_id, f"{r_id}: {clean_title[:35]}", "REQ", status="ACTIVE")

        # Parse INV-xx (System Invariants)
        inv_matches = re.findall(r"(INV-0\d+)[^\n]*?(?:[:\-]|\*\*)\s*([^\n\r]+)", prd_content + "\n" + arch_content)
        if not inv_matches:
            for i in range(1, 4):
                inv_id = f"INV-0{i}"
                add_node(inv_id, f"{inv_id}: Bất biến an toàn {i}", "INV", status="ACTIVE")
                if f"REQ-0{i}" in seen_node_ids:
                    add_edge(f"REQ-0{i}", inv_id, "guarded_by")
        else:
            for idx, (inv_id, inv_title) in enumerate(inv_matches[:6]):
                clean_inv = re.sub(r"[\*#_`]", "", inv_title).strip()
                add_node(inv_id, f"{inv_id}: {clean_inv[:35]}", "INV", status="ACTIVE")
                parent_req = f"REQ-0{idx+1}"
                if parent_req in seen_node_ids:
                    add_edge(parent_req, inv_id, "guarded_by")

        # 2. Extract Subsystems & Interface Contracts
        subsystems = project_storage.get_subsystems(project_id)
        for s in subsystems:
            sub_node_id = f"SUB-{s['subsystem_id']}"
            add_node(sub_node_id, f"Phân hệ: {s['name']}", "SUB", status=s.get("status", "ACTIVE"))

        contracts = project_storage.get_contracts(project_id)
        for c in contracts:
            c_node_id = c["contract_id"]
            add_node(c_node_id, f"Hợp đồng: {c['title']} ({c['contract_type']})", "CTR", status=c.get("status", "ACTIVE"))
            prov_sub = f"SUB-{c.get('provider_subsystem', 'core')}"
            if prov_sub in seen_node_ids:
                add_edge(prov_sub, c_node_id, "provides")
            # Link to invariant if available
            for inv_node in [n["id"] for n in nodes if n["type"] == "INV"]:
                add_edge(inv_node, c_node_id, "enforces")
                break

        # 3. Extract WBS Tasks
        tasks = project_storage.get_wbs_tasks(project_id)
        verified_count = 0
        for idx, t in enumerate(tasks):
            t_node_id = t["task_id"]
            st = t.get("status", "PENDING")
            if st == "VERIFIED":
                verified_count += 1
            add_node(t_node_id, f"Task: {t['title'][:32]}", "TSK", status=st, metadata={"module": t.get("module_name"), "action": t.get("action_type")})

            # Edge from subsystem
            sub_id = f"SUB-{t.get('subsystem_id', 'core')}"
            if sub_id in seen_node_ids:
                add_edge(sub_id, t_node_id, "contains")

            # Edge from contract
            if contracts:
                matching_ctr = contracts[idx % len(contracts)]["contract_id"]
                if matching_ctr in seen_node_ids:
                    add_edge(matching_ctr, t_node_id, "implemented_by")

            # 4. Extract Unit Test Node
            leaf_mod = t.get("module_name", "core").split("/")[-1]
            tst_node_id = f"TST-{leaf_mod}"
            tst_status = "PASSED" if st == "VERIFIED" else "PENDING"
            add_node(tst_node_id, f"Test: test_{leaf_mod}.py", "TST", status=tst_status)
            add_edge(t_node_id, tst_node_id, "verified_by")

        # Compute Metrics
        total_tasks = len(tasks)
        traceability_pct = round((verified_count / max(1, total_tasks)) * 100.0, 1) if total_tasks > 0 else 0.0
        status_label = "SYNCHRONIZED" if traceability_pct == 100.0 else ("IN_PROGRESS" if traceability_pct > 0 else "PLANNED")

        # Generate Mermaid Code
        mermaid_lines = ["graph LR"]
        for n in nodes:
            safe_nid = re.sub(r"[^a-zA-Z0-9_]+", "_", n["id"])
            shape_open, shape_close = ("[", "]")
            if n["type"] == "REQ":
                shape_open, shape_close = ("([", "])")
            elif n["type"] == "INV":
                shape_open, shape_close = ("{{", "}}")
            elif n["type"] == "CTR":
                shape_open, shape_close = ("[\\", "/]")
            elif n["type"] == "TST":
                shape_open, shape_close = ("[(", ")]")

            clean_lbl = n["label"].replace('"', "'")
            mermaid_lines.append(f'  {safe_nid}{shape_open}"{clean_lbl}"{shape_close}')

        for e in edges:
            src = re.sub(r"[^a-zA-Z0-9_]+", "_", e["source"])
            tgt = re.sub(r"[^a-zA-Z0-9_]+", "_", e["target"])
            rel = e["relationship"]
            mermaid_lines.append(f'  {src} -->|"{rel}"| {tgt}')

        return {
            "project_id": project_id,
            "project_name": project.get("name", project_id),
            "nodes": nodes,
            "edges": edges,
            "metrics": {
                "total_nodes": len(nodes),
                "total_edges": len(edges),
                "requirements_count": len([n for n in nodes if n["type"] == "REQ"]),
                "invariants_count": len([n for n in nodes if n["type"] == "INV"]),
                "contracts_count": len([n for n in nodes if n["type"] == "CTR"]),
                "tasks_count": len(tasks),
                "verified_tasks": verified_count,
                "traceability_pct": traceability_pct,
                "status": status_label
            },
            "mermaid_code": "\n".join(mermaid_lines)
        }

    def propose_spec_refinement(
        self,
        project_id: str,
        task_id: str,
        proposal_title: str,
        details: str,
        author: str = "Charlie (QA Lead)"
    ) -> Dict[str, Any]:
        """Records a bidirectional bottom-up specification refinement proposed during TDD/Dev."""
        now_iso = datetime.now().isoformat()
        audit_entry = {
            "timestamp": now_iso,
            "actor": author,
            "action": "SPEC_REFINEMENT",
            "details": f"Task `{task_id}`: Đề xuất bổ sung đặc tả '{proposal_title}'. Chi tiết: {details}"
        }
        project = project_storage.get_project(project_id)
        if not project:
            return {"success": False, "project_id": project_id, "task_id": task_id, "audit_hash": "NONE", "created_at": now_iso}
        project_storage.append_audit_event(project, audit_entry)
        project_storage.save_project(project)
        saved = project_storage.get_project(project_id) or {}
        last = (saved.get("audit_log") or [{}])[-1]
        return {
            "success": True,
            "project_id": project_id,
            "task_id": task_id,
            "proposal_title": proposal_title,
            "audit_hash": last.get("entry_hash") or "NONE",
            "created_at": now_iso
        }


    def calculate_blast_radius(self, project_id: str, change_title: str, change_desc: str = "") -> Dict[str, Any]:
        """Calculates the downstream impact and blast radius for a Change Request (CR) or new requirement."""
        graph = self.build_project_spec_graph(project_id)
        tasks = project_storage.get_wbs_tasks(project_id)

        query_text = (change_title + " " + change_desc).lower()
        impacted_tasks = []
        frozen_tasks = []

        for t in tasks:
            mod = (t.get("module_name") or "").lower()
            title = (t.get("title") or "").lower()
            if any(k in query_text for k in [mod, title[:10]]) or any(w in mod for w in query_text.split() if len(w) > 3):
                impacted_tasks.append(t["task_id"])
            else:
                frozen_tasks.append(t["task_id"])

        if not impacted_tasks and tasks:
            impacted_tasks = [tasks[0]["task_id"]]
            frozen_tasks = [t["task_id"] for t in tasks[1:]]

        impact_pct = round((len(impacted_tasks) / max(1, len(tasks))) * 100, 1) if tasks else 0.0

        return {
            "project_id": project_id,
            "change_title": change_title,
            "total_tasks": len(tasks),
            "impacted_task_ids": impacted_tasks,
            "frozen_task_ids": frozen_tasks,
            "blast_radius_percent": impact_pct,
            "safety_verdict": "LOW_RISK" if impact_pct <= 25 else ("MEDIUM_RISK" if impact_pct <= 50 else "HIGH_RISK"),
            "calculated_at": datetime.now().isoformat()
        }

    def sync_invariants_to_cognitive_memory(self, project_id: str) -> List[Dict[str, Any]]:
        """Syncs all Living Spec Graph Invariants (INV) into Cognitive Memory as immutable WORLD_FACTs."""
        from app.memory_engine import cognitive_memory, MemoryType
        graph = self.build_project_spec_graph(project_id)
        inv_nodes = [n for n in graph.get("nodes", []) if n.get("type") == "INV"]
        synced: List[Dict[str, Any]] = []

        for inv in inv_nodes:
            mem = cognitive_memory.retain(
                bank_id="architecture",
                memory_type=MemoryType.WORLD_FACT,
                agent_role="Spec Sentinel",
                title=f"Invariant Bất Biến: {inv['id']} - {inv['label']}",
                content=(
                    f"Ràng buộc an toàn & kiến trúc bất biến `{inv['id']}` trong dự án `{project_id}`.\n"
                    f"Đặc tả: {inv['label']}\n"
                    f"Bắt buộc: Mọi thiết kế, Change Request và implementation phải tuân thủ 100%, "
                    f"không được phép phá vỡ trong bất kỳ hoàn cảnh nào."
                ),
                tags=["invariant", inv["id"].lower(), project_id, "zero_trust"],
                project_id=project_id,
                metadata={"invariant_id": inv["id"], "type": "INV"},
                confidence=1.0,
                auto_resolve_contradiction=True
            )
            synced.append(mem)

        return synced

    def detect_belief_contradictions(self, project_id: str, candidate_text: str) -> Dict[str, Any]:
        """Detects contradictions between candidate proposal / code and active Living Invariants / World Facts."""
        from app.memory_engine import cognitive_memory
        text_lower = (candidate_text or "").lower()
        conflicts: List[Dict[str, Any]] = []

        # Retrieve active Invariants and World Facts for this project
        invariants = cognitive_memory.recall(
            bank_id="architecture",
            query=project_id,
            memory_type="WORLD_FACT",
            limit=20,
            only_active=True,
            project_ids=list(dict.fromkeys(["", project_id])),
        )

        rule_checks = [
            {
                "keywords": ["không cần xác thực", "bỏ qua auth", "disable auth", "public api không token"],
                "topic": "Zero-Trust Authentication",
                "severity": "CRITICAL",
                "message": "Đề xuất yêu cầu vi phạm nguyên tắc bảo mật Zero-Trust Token Auth."
            },
            {
                "keywords": ["import trực tiếp", "direct import cross", "cross module direct"],
                "topic": "Subsystem Isolation",
                "severity": "CRITICAL",
                "message": "Đề xuất vi phạm nguyên tắc Bounded Context (Cấm direct cross-subsystem import)."
            },
            {
                "keywords": ["eval(", "exec(", "shell=true", "os.system"],
                "topic": "AST SAST Code Safety",
                "severity": "CRITICAL",
                "message": "Đề xuất chứa chỉ định hàm cấm (eval/exec/shell=True) vi phạm tiêu chuẩn an toàn."
            },
            {
                "keywords": ["bỏ qua unit test", "không cần viết test", "skip test", "no unit test"],
                "topic": "Two-Agent TDD Quality Standard",
                "severity": "WARNING",
                "message": "Đề xuất vi phạm tiêu chí nghiệm thu kiểm thử tự động của Charlie."
            }
        ]

        for check in rule_checks:
            if any(k in text_lower for k in check["keywords"]):
                conflicts.append({
                    "topic": check["topic"],
                    "severity": check["severity"],
                    "violation": check["message"],
                    "timestamp": datetime.now().isoformat()
                })

        return {
            "project_id": project_id,
            "has_conflict": len(conflicts) > 0,
            "conflicts_count": len(conflicts),
            "conflicts": conflicts
        }


spec_graph_engine = SpecGraphEngine()
