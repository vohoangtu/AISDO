import unittest
import os
import shutil
from app.agents import synthesize_subsystems, synthesize_contracts, planner_agent
from app.storage import project_storage
from app.ast_indexer import ast_symbol_indexer
from app.orchestrator import orchestrator


class TestHierarchicalSubsystemsAndContracts(unittest.TestCase):
    def setUp(self):
        self.proj_id = "test_enterprise_hierarchical_proj"
        self.proj_name = "Core Banking & Instant Settlement Gateway"
        self.idea = "Hệ thống sổ cái ngân hàng số, đối soát giao dịch thời gian thực và lá chắn chống gian lận"
        if project_storage.get_project(self.proj_id):
            orchestrator.delete_project(self.proj_id)

    def tearDown(self):
        if project_storage.get_project(self.proj_id):
            orchestrator.delete_project(self.proj_id)
        ws_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "workspaces", self.proj_id)
        if os.path.exists(ws_dir):
            shutil.rmtree(ws_dir, ignore_errors=True)

    def test_01_synthesize_subsystems_and_contracts(self):
        subs = synthesize_subsystems(self.proj_name, self.idea)
        self.assertGreaterEqual(len(subs), 3)
        sub_ids = [s["subsystem_id"] for s in subs]
        self.assertTrue(any("core" in sid for sid in sub_ids))
        self.assertTrue(any("sec" in sid for sid in sub_ids))
        self.assertTrue(any("tel" in sid for sid in sub_ids))

        contracts = synthesize_contracts(self.proj_name, self.idea)
        self.assertGreaterEqual(len(contracts), 2)
        c_types = [c["contract_type"] for c in contracts]
        self.assertIn("REST_OPENAPI", c_types)
        self.assertIn("EVENT_SCHEMA", c_types)

    def test_02_project_creation_persists_subsystems_and_contracts(self):
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea=self.idea,
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]
        self.assertEqual(proj["architecture_mode"], "hierarchical")

        # Reload from SQLite
        loaded = project_storage.get_project(pid)
        self.assertIsNotNone(loaded)
        self.assertIn("subsystems", loaded)
        self.assertIn("contracts", loaded)
        self.assertGreaterEqual(len(loaded["subsystems"]), 3)
        self.assertGreaterEqual(len(loaded["contracts"]), 2)

        # Verify tasks have subsystem_id and epic_id
        tasks = loaded.get("wbs_tasks", [])
        self.assertGreaterEqual(len(tasks), 7)
        for t in tasks:
            self.assertTrue(t.get("subsystem_id"), f"Task {t['task_id']} must have subsystem_id")
            self.assertTrue(t.get("epic_id"), f"Task {t['task_id']} must have epic_id")

        # Clean up
        orchestrator.delete_project(pid)

    def test_05_contract_export_and_qa_conformance_verification(self):
        from app.real_runner import real_runner
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea=self.idea,
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]
        ws_path = proj["workspace_path"]

        # Check physical files in workspace
        openapi_file = os.path.join(ws_path, "contracts", "openapi.json")
        subsystems_md = os.path.join(ws_path, "docs", "CODEMAPS", "SUBSYSTEMS.md")
        self.assertTrue(os.path.exists(openapi_file), "contracts/openapi.json must exist in workspace")
        self.assertTrue(os.path.exists(subsystems_md), "docs/CODEMAPS/SUBSYSTEMS.md must exist in workspace")

        # Verify contracts conformance
        qa_contract_res = real_runner.verify_contracts_conformance(pid)
        self.assertTrue(qa_contract_res["passed"])
        self.assertGreaterEqual(qa_contract_res["contracts_checked"], 2)

        # Clean up
        orchestrator.delete_project(pid)

    def test_03_ast_symbol_indexer_scope_context(self):
        ws_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "workspaces", self.proj_id)
        os.makedirs(os.path.join(ws_path, "src"), exist_ok=True)

        # Create a sample repository module
        sample_code = '''"""Sample Transaction Repository."""
from typing import Optional, Dict, Any

class TransactionRepository:
    """Manages ACID transaction store."""
    def save(self, tx_id: str, amount: float) -> bool:
        """Saves a transaction record."""
        return True

    def get_by_id(self, tx_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves transaction."""
        return None
'''
        with open(os.path.join(ws_path, "src", "transaction_repository.py"), "w", encoding="utf-8") as f:
            f.write(sample_code)

        index = ast_symbol_indexer.index_workspace(ws_path)
        self.assertIn("transaction_repository", index.get("modules", {}))

        # Build scope context
        ctx = ast_symbol_indexer.build_scope_context(ws_path, current_module="transaction_service")
        self.assertIn("class TransactionRepository:", ctx)
        self.assertIn("def save(self, tx_id: str, amount: float) -> bool: ...", ctx)
        self.assertIn("def get_by_id(self, tx_id: str) -> Optional[Dict[str, Any]]: ...", ctx)
        self.assertLess(len(ctx), 1000)

    def test_04_run_pending_tasks_filtered_by_subsystem(self):
        import asyncio
        from unittest.mock import patch, AsyncMock
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea=self.idea,
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]
        subsystems = proj["subsystems"]
        target_sub = subsystems[0]["subsystem_id"]

        async def mark_verified(project_id, task_id):
            tasks = project_storage.get_wbs_tasks(project_id)
            for task in tasks:
                if task["task_id"] == task_id:
                    task["status"] = "VERIFIED"
            project_storage.save_wbs_tasks(project_id, tasks)
            return {}

        pending = project_storage.get_wbs_tasks(pid)
        expected_called_tids = [t["task_id"] for t in pending if t.get("subsystem_id") == target_sub and t.get("status") != "VERIFIED"]
        with patch.object(orchestrator, "run_single_wbs_task", new_callable=AsyncMock) as mock_run:
            mock_run.side_effect = mark_verified
            asyncio.run(orchestrator.run_pending_wbs_tasks(pid, subsystem_id=target_sub))
            actual_called_tids = [call.args[1] for call in mock_run.call_args_list]
            self.assertEqual(sorted(actual_called_tids), sorted(expected_called_tids))

        # Clean up
        orchestrator.delete_project(pid)

    def test_05_contract_export_and_qa_conformance_verification(self):
        from app.real_runner import real_runner
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea=self.idea,
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]
        ws_path = proj["workspace_path"]

        # Check physical files in workspace
        openapi_file = os.path.join(ws_path, "contracts", "openapi.json")
        subsystems_md = os.path.join(ws_path, "docs", "CODEMAPS", "SUBSYSTEMS.md")
        self.assertTrue(os.path.exists(openapi_file), "contracts/openapi.json must exist in workspace")
        self.assertTrue(os.path.exists(subsystems_md), "docs/CODEMAPS/SUBSYSTEMS.md must exist in workspace")

        # Verify contracts conformance
        qa_contract_res = real_runner.verify_contracts_conformance(pid)
        self.assertTrue(qa_contract_res["passed"])
        self.assertGreaterEqual(qa_contract_res["contracts_checked"], 2)

        # Clean up
        orchestrator.delete_project(pid)


if __name__ == "__main__":
    unittest.main()
