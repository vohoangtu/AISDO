import unittest

from app.memory_engine import cognitive_memory
from app.memory_ledger import (
    COMPANY_RULES,
    apply_decay,
    company_rules_block,
    compose_brief,
    decay_project_context,
    graph_is_stale,
    hop_distance,
    memory_config,
    merge_ledgers,
    rank_facts,
)
from app.delivery_scenarios import engagement_brief
from app.orchestrator import orchestrator
from app.storage import project_storage


class MemoryLedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.bank = "ledger_unit_bank"
        self.created = []

    def tearDown(self) -> None:
        for memory in project_storage.list_memories(bank_id=self.bank, limit=100, only_active=False):
            project_storage.delete_memory(memory["id"])
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def test_decay_drops_below_floor_and_promotes_when_full(self) -> None:
        config = dict(memory_config())
        config.update({"decay_factor": 0.5, "floor": 0.2, "promote_at": 3, "absorption": 0.4, "hard_cap": 10})
        items = [
            {"id": "a", "intensity": 0.8, "tier": "episode", "active": True},
            {"id": "b", "intensity": 0.9, "tier": "episode", "active": True, "gist": "mạnh nhất"},
            {"id": "c", "intensity": 0.7, "tier": "episode", "active": True},
        ]
        config["decay_factor"] = 0.9
        decayed = apply_decay(items, config)
        by_id = {item["id"]: item for item in decayed}
        self.assertFalse(by_id["b"]["active"])
        self.assertTrue(any(item["tier"] == "gist" and item["active"] for item in decayed))
        self.assertLess(by_id["c"]["intensity"], 0.4)
        faded = apply_decay([{"id": "tiny", "intensity": 0.03, "tier": "gist", "active": True}], {"decay_factor": 0.5, "gist_decay": 0.5, "floor": 0.02, "promote_at": 64, "absorption": 0.4, "hard_cap": 10, "fact_stale_ticks": 4})
        self.assertFalse(faded[0]["active"])

    def test_merge_unions_then_trims_by_intensity(self) -> None:
        config = dict(memory_config())
        config["hard_cap"] = 2
        merged = merge_ledgers(
            [{"id": "a", "intensity": 0.2, "gist": "trái"}, {"id": "b", "intensity": 0.9, "gist": "chung"}],
            [{"id": "b", "intensity": 0.4, "gist": "phải"}, {"id": "c", "intensity": 0.8, "gist": "mới"}],
            config,
        )
        active = {item["id"]: item for item in merged if item["active"]}
        self.assertEqual(set(active), {"b", "c"})
        self.assertEqual(active["b"]["intensity"], 0.9)
        self.assertTrue(any(item["id"] == "a" and not item["active"] for item in merged))

    def test_brief_ranks_facts_by_graph_hops_and_drops_done_items_first(self) -> None:
        graph = {
            "nodes": [
                {"id": "a", "source_file": "billing.py"},
                {"id": "b", "source_file": "tax.py"},
                {"id": "t", "source_file": "tests/test_billing.py"},
            ],
            "links": [
                {"source": "t", "target": "a", "confidence": "EXTRACTED"},
                {"source": "b", "target": "a", "confidence": "EXTRACTED"},
            ],
        }
        self.assertEqual(hop_distance(graph, ["billing.py"], "tests/test_billing.py"), 1)
        self.assertEqual(hop_distance(graph, ["billing.py"], "tax.py"), 1)
        facts = [
            {"id": "FACT-far", "statement": "xa", "anchors": ["other.py"], "intensity": 0.9, "active": True},
            {"id": "FACT-near", "statement": "gần", "anchors": ["billing.py"], "intensity": 0.4, "active": True},
        ]
        self.assertEqual(rank_facts(facts, graph, ["billing.py"])[0]["id"], "FACT-near")
        text = compose_brief([
            {"priority": 70, "text": "DONE milestone that should go"},
            {"priority": 0, "text": "rules stay"},
            {"priority": 10, "text": "frontier stays"},
        ], max_chars=40)
        self.assertIn("rules stay", text)
        self.assertIn("frontier stays", text)
        self.assertNotIn("DONE milestone", text)
        self.assertTrue(graph_is_stale({"built_from_commit": "aaa"}, "bbb"))
        self.assertIn("tiếng Việt", company_rules_block({}))
        self.assertIn("lệch", company_rules_block({"rules_echo": "bản khác"}))
        brief = engagement_brief({
            "id": "p",
            "delivery_scenario": "brownfield",
            "idea": "billing",
            "project_context": {
                "code_graph": {"available": True, "engine": "graphify", "mode": "ast", "built_from_commit": "aaa", "head_commit": "bbb", "built_at": "2026-01-01", "god_nodes": [], "nodes": [], "links": []},
                "milestones": [{"id": "MS-01", "title": "Hiểu", "status": "PLANNED", "stage_anchor": 1}],
            },
        }, 4)
        self.assertIn("Đồ thị mã cũ hơn code", brief)
        self.assertIn(COMPANY_RULES.split(":")[0], brief)

    def test_repeated_warning_does_not_insert_and_correction_sets_cause(self) -> None:
        first = cognitive_memory.retain(
            bank_id=self.bank, memory_type="OBSERVATION", title="Cảnh báo JWT",
            content="JWT còn cứng.", significance="warning", project_id="ledger_proj",
        )
        second = cognitive_memory.retain(
            bank_id=self.bank, memory_type="OBSERVATION", title="Cảnh báo JWT",
            content="JWT vẫn còn cứng lần nữa.", significance="warning", project_id="ledger_proj",
        )
        self.assertEqual(first["id"], second["id"])
        self.assertLess(second["metadata"]["intensity"], first["metadata"]["intensity"])
        project = orchestrator.create_project(
            name="Ledger Correction Probe",
            idea="Quyết định sẽ bị đo đạc bác bỏ.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        )
        self.created.append(project["id"])
        corrected = orchestrator.mutate_engagement(project["id"], "record_correction", {
            "target": "DEC-001",
            "statement": "Đo kiểm cho thấy lát cắt đầu không cần hàng đợi.",
            "commit": "deadbeef",
            "test": "pytest failed on queue",
        })
        self.assertEqual(corrected["correction"]["caused_by"], ["DEC-001"])
        self.assertEqual(corrected["correction"]["supersedes_ref"], "DEC-001")
        ticket = next(item for item in corrected["context"]["wayfinder"]["tickets"] if item["id"] == "DEC-001")
        self.assertEqual(ticket["decision_status"], "SUPERSEDED")
        rejected = orchestrator.mutate_engagement(project["id"], "reject_ticket", {"id": "DEC-02"})
        rejected_ticket = next(item for item in rejected["context"]["wayfinder"]["tickets"] if item["id"] == "DEC-02")
        self.assertLess(rejected_ticket["intensity"], 0.45)
        context = {"code_facts": [{"id": "FACT-01", "statement": "cũ", "intensity": 0.2, "anchors": ["gone.py"], "ticks_since_validation": 0, "active": True}]}
        decay_project_context(context, {"decay_factor": 0.1, "gist_decay": 0.1, "floor": 0.05, "promote_at": 64, "absorption": 0.4, "hard_cap": 10, "fact_stale_ticks": 1})
        self.assertFalse(context["code_facts"][0]["active"])
        self.assertTrue(all("statement" not in row for row in context["memory_index"]))
