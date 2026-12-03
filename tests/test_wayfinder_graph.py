import json
import os
import unittest
from datetime import date

from app.code_graph import impact_from_graph, refresh_fact_staleness, set_code_graph
from app.delivery_scenarios import engagement_brief
from app.orchestrator import orchestrator
from app.storage import project_storage
from app.wayfinder import frontier_tickets, guard_open_wave, overdue_milestones
from app import wayfinder as wayfinder_module


class FakeGraph:
    def __init__(self) -> None:
        self.allow_llm = None

    def probe(self):
        return {"engine": "fake", "importable": True, "cli": "", "hosted": False}

    def build(self, source_root, output_dir, incremental=False, allow_llm=False):
        self.allow_llm = allow_llm
        os.makedirs(output_dir, exist_ok=True)
        graph = {
            "nodes": [
                {"id": "billing", "label": "billing.py", "source_file": "billing.py", "file_type": "code"},
                {"id": "charge", "label": "charge", "source_file": "billing.py", "file_type": "code"},
                {"id": "test_charge", "label": "test_charge", "source_file": "tests/test_billing.py", "file_type": "code"},
            ],
            "links": [
                {"source": "test_charge", "target": "charge", "relation": "calls", "confidence": "EXTRACTED"},
                {"source": "note", "target": "charge", "relation": "mentions", "confidence": "AMBIGUOUS", "origin": "llm"},
            ],
        }
        if not allow_llm:
            graph["links"] = [link for link in graph["links"] if link["confidence"] != "AMBIGUOUS"]
        with open(os.path.join(output_dir, "graph.json"), "w", encoding="utf-8") as handle:
            json.dump(graph, handle)
        return {
            "available": True,
            "engine": "fake",
            "degraded": False,
            "mode": "ast" if not allow_llm else "ast+opt-in",
            "allow_llm": allow_llm,
            "node_count": 3,
            "edge_count": len(graph["links"]),
            "god_nodes": [{"id": "charge", "label": "charge", "source_file": "billing.py"}],
            "output_dir": output_dir,
        }

    def impact(self, graph, focus):
        return impact_from_graph(graph, focus)

    def install_hook(self, workspace):
        return f"hook installed at {workspace}"


class WayfinderGraphTests(unittest.TestCase):
    def setUp(self) -> None:
        self.created = []
        self.graph = FakeGraph()
        set_code_graph(self.graph)
        self._token = os.environ.get("AISDO_GITHUB_TOKEN")
        wayfinder_module.github_transport = None

    def tearDown(self) -> None:
        set_code_graph(None)
        wayfinder_module.github_transport = None
        if self._token is None:
            os.environ.pop("AISDO_GITHUB_TOKEN", None)
        else:
            os.environ["AISDO_GITHUB_TOKEN"] = self._token
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def _track(self, project):
        self.created.append(project["id"])
        return project

    def test_greenfield_map_has_frontier_and_does_not_restate_closed_decisions(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Wayfinder Greenfield Map",
            idea="Nền tảng mới chạy nhiều tháng.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        context = project["project_context"]
        self.assertTrue(context["wayfinder"]["enabled"])
        self.assertEqual(context["decisions"][0]["status"], "ACCEPTED")
        frontier = frontier_tickets(context)
        self.assertTrue(frontier)
        self.assertTrue(all(item["id"] != "DEC-001" for item in frontier))
        map_text = open(os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "wayfinder", "MAP.md"), encoding="utf-8").read()
        self.assertIn("## Not yet specified", map_text)
        self.assertIn("## Out of scope", map_text)
        self.assertIn("DEC-001.md", map_text)
        decisions_section = map_text[map_text.index("## Decisions so far"):map_text.index("## Not yet specified")]
        self.assertNotIn(context["decisions"][0]["decision"], decisions_section)
        self.assertNotIn("## Resolution", decisions_section)
        ticket = open(os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "wayfinder", "tickets", "DEC-001.md"), encoding="utf-8").read()
        self.assertIn(context["decisions"][0]["decision"], ticket)

        blocked = orchestrator.mutate_engagement(project["id"], "add_ticket", {
            "title": "Chọn kho dữ liệu",
            "question": "Dữ liệu giao dịch nằm ở đâu trong lát cắt đầu?",
            "type": "grilling",
            "blocked_by": frontier[0]["id"],
        })
        frontier_ids = [item["id"] for item in blocked["frontier"]]
        self.assertNotIn(blocked["context"]["decisions"][-1]["id"], frontier_ids)
        claimed = orchestrator.mutate_engagement(project["id"], "claim_ticket", {"id": frontier[0]["id"]})
        self.assertNotIn(frontier[0]["id"], [item["id"] for item in claimed["frontier"]])
        grilling_id = blocked["context"]["decisions"][-1]["id"]
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "resolve_ticket", {
                "id": grilling_id,
                "resolution": "Agent tự trả lời grilling.",
            })

    def test_stage_prompt_is_a_slice_and_links_adr(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Wayfinder ADR Slice",
            idea="Giữ kiến trúc nhiều tháng.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        linked = orchestrator.mutate_engagement(project["id"], "link_adr", {
            "id": "DEC-001",
            "adr_ref": "ADR-02",
        })
        brief = engagement_brief(project_storage.get_project(linked["context"] and project["id"]), 3)
        self.assertIn("ADR-02", brief)
        self.assertIn("Cách làm giai đoạn 3", brief)
        self.assertNotIn(project["project_context"]["wayfinder"]["tickets"][0]["resolution"], brief)
        overdue = orchestrator.mutate_engagement(project["id"], "update_milestone", {
            "id": "MS-01",
            "target": "2020-01-01",
            "status": "PLANNED",
        })
        self.assertEqual(overdue["overdue_milestones"][0]["id"], "MS-01")
        self.assertIn("MS-01", engagement_brief(project_storage.get_project(project["id"]), 1))

    def test_context_markdown_round_trip(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Wayfinder Round Trip",
            idea="Sửa hồ sơ bằng tay.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        path = os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "CONTEXT.md")
        original = open(path, encoding="utf-8").read()
        updated = original.replace(
            "Ghi quyết định kiến trúc vào DEC",
            "Ghi chú tay từ đội vào DEC",
            1,
        )
        ticket_path = os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "wayfinder", "tickets", "DEC-001.md")
        ticket = open(ticket_path, encoding="utf-8").read()
        open(ticket_path, "w", encoding="utf-8").write(ticket.replace("## Resolution\n\n", "## Resolution\n\nĐã chốt bằng tay. ", 1))
        open(path, "w", encoding="utf-8").write(updated)
        synced = orchestrator.mutate_engagement(project["id"], "sync_from_workspace", {})
        self.assertIn("Ghi chú tay từ đội", synced["context"]["notes"])
        self.assertIn("Đã chốt bằng tay.", synced["context"]["decisions"][0]["decision"])
        rewritten = open(path, encoding="utf-8").read()
        self.assertIn("Ghi chú tay từ đội", rewritten)

    def test_graph_fallback_impact_and_stale_facts(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Graphify Brownfield Probe",
            idea="Hiểu hệ thống billing đang chạy.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="brownfield",
            existing_repo_path=self._repo(),
        ))
        self.assertTrue(project["project_context"]["code_graph"]["available"])
        self.assertFalse(project["project_context"]["code_graph"]["allow_llm"])
        self.assertEqual(self.graph.allow_llm, False)
        impacted = orchestrator.mutate_engagement(project["id"], "impact", {"focus": "charge"})
        self.assertTrue(any("test_billing.py" in item["source_file"] for item in impacted["impact"]["tests"]))
        with_fact = orchestrator.mutate_engagement(project["id"], "add_code_fact", {
            "statement": "Hàm charge nằm trong billing.py",
            "anchors": "billing.py",
            "node_ids": "missing-node",
        })
        refreshed = orchestrator.mutate_engagement(with_fact["context"]["id"] if False else project["id"], "refresh_code_graph", {})
        fact = refreshed["context"]["code_facts"][0]
        self.assertTrue(fact["stale"])
        brief = engagement_brief(project_storage.get_project(project["id"]), 4)
        self.assertIn("stale", brief)
        llm = orchestrator.mutate_engagement(project["id"], "refresh_code_graph", {"allow_llm": "true"})
        self.assertTrue(llm["context"]["code_graph"]["allow_llm"])
        self.assertTrue(self.graph.allow_llm)

    def test_missing_graphify_degrades(self) -> None:
        set_code_graph(None)
        summary = wayfinder_module  # keep linters calm about unused import in this method
        del summary
        from app.code_graph import GraphifyCodeGraph
        engine = GraphifyCodeGraph()
        if engine.probe()["importable"]:
            self.skipTest("graphify is installed in this environment")
        built = engine.build("/tmp", "/tmp/aisdo-no-graphify", allow_llm=False)
        self.assertFalse(built["available"])
        self.assertTrue(built["degraded"])
        self.assertNotIn("https://", json.dumps(built))

    def test_migration_wave_guard_and_github_blocking(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Migration Frontier Tracker",
            idea="Cắt hệ thống dở sang Python.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="migration",
            source_stack="php-laravel",
            existing_repo_path=self._repo(),
        ))
        guard_open_wave(project, [{"task_id": "TSK-01", "cutover_wave": ""}])
        with self.assertRaises(ValueError):
            guard_open_wave(project, [{"task_id": "TSK-02", "cutover_wave": "WAVE-2"}])
        self.assertEqual(overdue_milestones({"milestones": [
            {"id": "MS-01", "title": "Cũ", "target": "2020-01-01", "status": "PLANNED"},
            {"id": "MS-02", "title": "Xong", "target": "2020-01-01", "status": "DONE"},
        ]}, today=date(2026, 1, 1))[0]["id"], "MS-01")

        calls = []

        def transport(method, url, headers, body):
            payload = json.loads(body.decode("utf-8"))
            calls.append((method, url, payload, headers.get("Authorization", "")))
            if method == "POST" and url.endswith("/issues"):
                number = 1 + sum(1 for item in calls if item[0] == "POST" and item[1].endswith("/issues"))
                return 201, {"number": number, "id": 5000 + number, "html_url": f"https://github.com/acme/billing/issues/{number}"}
            if method == "POST" and url.endswith("/dependencies/blocked_by"):
                return 201, {"ok": True}
            if method == "POST" and "/comments" in url:
                return 201, {"id": 9}
            return 200, {"number": 1, "id": 5001, "html_url": "https://github.com/acme/billing/issues/1"}

        wayfinder_module.github_transport = transport
        os.environ["AISDO_GITHUB_TOKEN"] = "test-token"
        frontier = frontier_tickets(project["project_context"])
        orchestrator.mutate_engagement(project["id"], "add_ticket", {
            "title": "Façade đọc trước",
            "question": "Luồng đọc nào đi qua façade trước?",
            "type": "research",
            "blocked_by": frontier[0]["id"],
        })
        pushed = orchestrator.mutate_engagement(project["id"], "set_issue_tracker", {
            "provider": "github",
            "github_repo": "acme/billing",
        })
        self.assertFalse(pushed["context"].get("tracker_warning"))
        self.assertTrue(any(url.endswith("/dependencies/blocked_by") for _method, url, _payload, _auth in calls))
        self.assertTrue(all(auth == "Bearer test-token" for *_rest, auth in calls))
        stored = project_storage.get_project(project["id"])
        self.assertNotIn("test-token", json.dumps(stored))

    def _repo(self) -> str:
        import subprocess
        import tempfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = folder.name
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        with open(os.path.join(root, "billing.py"), "w", encoding="utf-8") as handle:
            handle.write("def charge():\n    return 1\n")
        return root
