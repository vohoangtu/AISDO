import os
import tempfile
import unittest
import uuid

from app.code_graph import _write_outputs, set_community_detector
from app.company_followups import apply_remote_comments, diffuse_gists, plan_cutover, related_hops, share_view
from app.memory_engine import cognitive_memory
from app.storage import project_storage
from app.templates import get_sections_for_stage
from app.wayfinder import GitHubIssueTracker
from app import wayfinder as wayfinder_module


class CompanyFollowupTests(unittest.TestCase):
    def tearDown(self) -> None:
        set_community_detector(None)
        wayfinder_module.github_transport = None
        for bank in ("company_gists",):
            for memory in project_storage.list_memories(bank_id=bank, limit=50, only_active=False):
                project_storage.delete_memory(memory["id"])

    def test_scenario_templates_add_sections_without_dropping_the_base(self) -> None:
        base = get_sections_for_stage(1)
        greenfield = get_sections_for_stage(1, "greenfield")
        migration = get_sections_for_stage(1, "migration")
        self.assertEqual(len(greenfield), len(base) + 1)
        self.assertIn("roadmap_horizon", {item["key"] for item in greenfield})
        self.assertIn("current_state", {item["key"] for item in migration})
        self.assertIn("strangler_wave", {item["key"] for item in get_sections_for_stage(3, "migration")})
        self.assertIn("protect_then_change", {item["key"] for item in get_sections_for_stage(4, "brownfield")})

    def test_gist_diffusion_is_opt_in_and_does_not_copy_episode_bodies(self) -> None:
        private = share_view({"id": "a", "privacy_mode": True, "tech_stack": "python-fastapi", "project_context": {
            "sharing": {"company_id": "acme", "allow_gist_diffusion": True, "accept_company_gists": True},
        }})
        self.assertEqual(related_hops(private, [private]), {})
        source = share_view({"id": "src", "privacy_mode": False, "tech_stack": "python-fastapi", "project_context": {
            "sharing": {"company_id": "acme", "allow_gist_diffusion": True, "accept_company_gists": True, "share_tags": "billing"},
        }})
        middle = share_view({"id": "mid", "privacy_mode": False, "tech_stack": "python-fastapi", "project_context": {
            "sharing": {"company_id": "acme", "allow_gist_diffusion": True, "accept_company_gists": True, "share_tags": "billing", "link_project_ids": "far"},
        }})
        far = share_view({"id": "far", "privacy_mode": False, "tech_stack": "other", "project_context": {
            "sharing": {"company_id": "acme", "accept_company_gists": True, "link_project_ids": "mid"},
        }})
        outsider = share_view({"id": "out", "privacy_mode": False, "tech_stack": "python-fastapi", "project_context": {
            "sharing": {"company_id": "other", "accept_company_gists": True},
        }})
        hops = related_hops(source, [source, middle, far, outsider])
        self.assertEqual(hops["mid"], 1)
        self.assertEqual(hops["far"], 2)
        self.assertNotIn("out", hops)
        delivered = diffuse_gists(
            [{"id": "g1", "gist": "Dùng WAL", "intensity": 0.8, "content": "SECRET_TOKEN=abc"}],
            hops,
        )
        self.assertTrue(all(item["gist"] == "Dùng WAL" for item in delivered))
        self.assertTrue(all("SECRET_TOKEN" not in item["gist"] for item in delivered))
        self.assertLess(
            next(item["intensity"] for item in delivered if item["target_project_id"] == "far"),
            next(item["intensity"] for item in delivered if item["target_project_id"] == "mid"),
        )

        suffix = uuid.uuid4().hex[:8]
        ids = (f"gist_src_{suffix}", f"gist_dst_{suffix}")
        for pid, name in ((ids[0], "Nguồn"), (ids[1], "Đích")):
            project_storage.save_project({
                "id": pid, "name": name, "idea": "x", "privacy_mode": False, "tech_stack": "python-fastapi",
                "project_context": {"sharing": {
                    "company_id": "acme", "allow_gist_diffusion": True, "accept_company_gists": True, "share_tags": "billing",
                }},
                "audit_log": [],
            })
        cognitive_memory.retain(
            bank_id="architecture", memory_type="MENTAL_MODEL", title="Dùng WAL",
            content="SECRET_TOKEN=abc không được phát tán", project_id=ids[0], significance="learning",
        )
        result = cognitive_memory.diffuse_company_gists(
            project_storage.get_project(ids[0]),
            [project_storage.get_project(ids[0]), project_storage.get_project(ids[1])],
        )
        self.assertEqual(result["diffused"], 1)
        copied = cognitive_memory.recall(bank_id="company_gists", project_id=ids[1], only_active=True)
        self.assertEqual(copied[0]["content"], "Dùng WAL")
        self.assertNotIn("SECRET_TOKEN", copied[0]["content"])
        for pid in ids:
            project_storage.delete_project(pid)

    def test_cutover_plan_binds_subsystems_to_waves(self) -> None:
        plan = plan_cutover(
            [{"id": "WAVE-0", "status": "PLANNED"}, {"id": "WAVE-1", "status": "PLANNED"}],
            [{"subsystem_id": "billing", "cutover_wave": "WAVE-1"}, {"subsystem_id": "inventory"}],
            [{"id": "DEC-03", "wave_id": "WAVE-1"}],
        )
        billing = next(item for item in plan if item["subsystem_id"] == "billing")
        self.assertEqual(billing["wave_id"], "WAVE-1")
        self.assertEqual(billing["ticket_ids"], ["DEC-03"])
        self.assertEqual(plan[1]["subsystem_id"], "inventory")

    def test_leiden_wiki_falls_back_to_files(self) -> None:
        graph = {"nodes": [{"id": "a", "label": "charge", "source_file": "billing.py"}], "links": []}
        folder = tempfile.mkdtemp()
        set_community_detector(lambda _graph: {0: ["a"]})
        _write_outputs(folder, graph, [])
        wiki = open(os.path.join(folder, "wiki", "index.md"), encoding="utf-8").read()
        self.assertIn("Leiden", wiki)
        self.assertIn("charge", wiki)
        set_community_detector(lambda _graph: (_ for _ in ()).throw(RuntimeError("no leiden")))
        _write_outputs(folder, graph, [])
        fallback = open(os.path.join(folder, "wiki", "index.md"), encoding="utf-8").read()
        self.assertIn("mỗi file", fallback)
        self.assertNotIn("Cộng đồng", fallback)

    def test_github_comment_pull_is_idempotent_and_stops_on_rate_limit(self) -> None:
        calls = {"n": 0}

        def transport(method, url, headers, body):
            calls["n"] += 1
            if calls["n"] == 1:
                return 200, {"items": [{"id": 7, "body": "RESOLUTION: Giữ PostgreSQL"}, {"id": 8, "body": "ghi chú thêm"}]}
            return 200, {"items": [{"id": 7, "body": "RESOLUTION: Giữ PostgreSQL"}]}

        tracker = GitHubIssueTracker("acme/billing", "token", transport=transport)
        context = {"wayfinder": {"tickets": [{"id": "DEC-01", "tracker_number": 4, "state": "open", "title": "Kho"}]}}
        tracker.pull_comments(context)
        ticket = context["wayfinder"]["tickets"][0]
        self.assertEqual(ticket["state"], "closed")
        self.assertIn("PostgreSQL", ticket["resolution"])
        self.assertEqual(len(ticket["remote_notes"]), 1)
        tracker.pull_comments(context)
        self.assertEqual(len(ticket["remote_notes"]), 1)
        self.assertEqual(context["comments_imported"], 0)

        def limited(method, url, headers, body):
            return 429, {}

        limited_tracker = GitHubIssueTracker("acme/billing", "token", transport=limited)
        warned = {"wayfinder": {"tickets": [{"id": "DEC-02", "tracker_number": 5, "state": "open"}]}}
        limited_tracker.pull_comments(warned)
        self.assertIn("giới hạn", warned["tracker_warning"])
