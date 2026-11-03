import sqlite3
import asyncio
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app.storage import ProjectRevisionConflict, ProjectStorage


class ProjectRevisionSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        backup = root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(root / "projects.db"), str(backup))
        self.storage.save_project({"id": "live", "name": "original"})

    def approved_snapshot(self, with_audit=True):
        project = self.storage.get_project("live")
        signature = self.storage.generate_gate_hmac("live", "gate_1", "approved", "CTO", "now", "APPROVED", "")
        project.update({
            "workflow": {"current_stage": 3, "gates": {"gate_1": {
                "stage_id": 2, "status": "APPROVED", "signature_ref": signature,
                "approver_id": "CTO", "decided_at": "now", "comment": "",
            }}},
            "stages": {"2": {"content": "approved", "status": "COMPLETED", "needs_execution": False}},
        })
        if with_audit:
            self.storage.append_audit_event(project, {
                "action": "GATE_APPROVED", "details": f"approval [{signature}]",
            })
        self.storage.save_project(project)
        return self.storage.get_project("live")

    def test_stale_approval_cannot_restore_revoked_gate_or_older_content(self):
        stale = self.approved_snapshot()
        self.assertTrue(self.storage.verify_gate_approval("live", stale, "gate_1"))
        current = self.storage.get_project("live")
        current["workflow"]["gates"]["gate_1"]["status"] = "PENDING"
        current["stages"]["2"]["content"] = "revised"
        self.storage.save_project(current)
        self.assertFalse(self.storage.verify_gate_approval("live", stale, "gate_1"))
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(stale)
        saved = self.storage.get_project("live")
        self.assertEqual(saved["stages"]["2"]["content"], "revised")
        self.assertFalse(self.storage.verify_gate_approval("live", saved, "gate_1"))
        # Replacing a revision token cannot make an old approval current.
        stale["_storage_revision"] = saved["_storage_revision"]
        self.assertFalse(self.storage.verify_gate_approval("live", stale, "gate_1"))

    def test_cached_valid_audit_result_cannot_hide_audit_tampering(self):
        snapshot = self.approved_snapshot()
        self.assertTrue(snapshot["audit_verification"]["valid"])
        with self.storage._get_conn() as conn:
            conn.execute("UPDATE audit_logs SET actor = 'tampered' WHERE project_id = 'live'")
        self.assertFalse(self.storage.verify_gate_approval("live", snapshot, "gate_1"))

    def test_cached_valid_audit_result_cannot_hide_invalid_head(self):
        snapshot = self.approved_snapshot()
        with self.storage._get_conn() as conn:
            conn.execute("UPDATE audit_chain_heads SET head_mac = 'invalid' WHERE project_id = 'live'")
        self.assertFalse(self.storage.verify_gate_approval("live", snapshot, "gate_1"))

    def test_signature_without_authenticated_approval_event_is_rejected(self):
        snapshot = self.approved_snapshot(with_audit=False)
        self.assertTrue(snapshot["audit_verification"]["valid"])
        self.assertFalse(self.storage.verify_gate_approval("live", snapshot, "gate_1"))

    def test_incomplete_or_invalidated_stage_cannot_use_still_signed_approval(self):
        snapshot = self.approved_snapshot()
        for status, needs_execution in (("NEEDS_RERUN", True), ("READY", False), ("COMPLETED", True)):
            with self.subTest(status=status, needs_execution=needs_execution):
                snapshot["stages"]["2"]["status"] = status
                snapshot["stages"]["2"]["needs_execution"] = needs_execution
                self.storage.save_project(snapshot)
                self.assertFalse(self.storage.verify_gate_approval("live", snapshot, "gate_1"))

    def test_gate_must_match_its_defined_stage_and_current_durable_metadata(self):
        snapshot = self.approved_snapshot()
        snapshot["workflow"]["gates"]["gate_1"]["stage_id"] = 3
        self.assertFalse(self.storage.verify_gate_approval("live", snapshot, "gate_1"))
        snapshot["stages"]["3"] = dict(snapshot["stages"]["2"])
        self.storage.save_project(snapshot)
        self.assertFalse(self.storage.verify_gate_approval("live", snapshot, "gate_1"))

    def test_normal_pin_approval_produces_verifiable_current_gate(self):
        from app.orchestrator import SDCOrchestrator

        project = self.storage.get_project("live")
        project.update({
            "workflow": {"current_stage": 2, "gates": {"gate_1": {
                "name": "Gate 1", "stage_id": 2, "status": "PENDING",
            }}},
            "stages": {"2": {"content": "approved", "status": "COMPLETED", "needs_execution": False}},
        })
        self.storage.save_project(project)
        orchestrator = SDCOrchestrator()
        with patch.dict(os.environ, {"AISDO_GATE_PIN": "test-pin"}), \
             patch("app.orchestrator.project_storage", self.storage), \
             patch.object(orchestrator, "_ensure_workspace_binding"), \
             patch("app.orchestrator.send_desktop_notification"), \
             patch("app.orchestrator.real_runner.sync_project_docs_to_workspace"):
            approved = asyncio.run(orchestrator.approve_gate("live", "gate_1", gate_pin="test-pin"))
        self.assertEqual(approved["workflow"]["current_stage"], 3)
        self.assertTrue(self.storage.verify_gate_approval("live", approved, "gate_1"))

    def test_reapproval_of_invalid_past_gate_requires_pin_and_preserves_workflow(self):
        from app.orchestrator import SDCOrchestrator

        project = self.approved_snapshot()
        project["workflow"]["current_stage"] = 4
        project["workflow"]["gates"]["gate_1"]["name"] = "Gate 1"
        project["stages"]["2"]["content"] = "changed since approval"
        self.storage.save_project(project)
        orchestrator = SDCOrchestrator()
        with patch.dict(os.environ, {"AISDO_GATE_PIN": "test-pin"}), \
             patch("app.orchestrator.project_storage", self.storage), \
             patch.object(orchestrator, "_ensure_workspace_binding"), \
             patch("app.orchestrator.send_desktop_notification"), \
             patch("app.orchestrator.real_runner.sync_project_docs_to_workspace"):
            with self.assertRaises(PermissionError):
                asyncio.run(orchestrator.approve_gate("live", "gate_1", gate_pin="wrong"))
            approved = asyncio.run(orchestrator.approve_gate("live", "gate_1", gate_pin="test-pin"))
        self.assertEqual(approved["workflow"]["current_stage"], 4)
        self.assertTrue(self.storage.verify_gate_approval("live", approved, "gate_1"))

    def test_reapproval_of_valid_past_gate_preserves_workflow(self):
        from app.orchestrator import SDCOrchestrator

        project = self.approved_snapshot()
        project["workflow"]["current_stage"] = 4
        project["workflow"]["gates"]["gate_1"]["name"] = "Gate 1"
        self.storage.save_project(project)
        self.assertTrue(self.storage.verify_gate_approval("live", self.storage.get_project("live"), "gate_1"))
        orchestrator = SDCOrchestrator()
        with patch.dict(os.environ, {"AISDO_GATE_PIN": "test-pin"}), \
             patch("app.orchestrator.project_storage", self.storage), \
             patch.object(orchestrator, "_ensure_workspace_binding"), \
             patch("app.orchestrator.send_desktop_notification"), \
             patch("app.orchestrator.real_runner.sync_project_docs_to_workspace"):
            approved = asyncio.run(orchestrator.approve_gate("live", "gate_1", gate_pin="test-pin"))
        self.assertEqual(approved["workflow"]["current_stage"], 4)
        self.assertTrue(self.storage.verify_gate_approval("live", approved, "gate_1"))

    def test_save_cannot_commit_audit_events_from_another_snapshot(self):
        first, second = [self.storage.get_project("live") for _ in range(2)]
        self.storage.append_audit_event(first, {"action": "FIRST", "details": "aborted change"})
        self.storage.append_audit_event(second, {"action": "SECOND", "details": "committed change"})
        self.storage.save_project(second)
        self.assertEqual([e["action"] for e in second["audit_log"]], ["SECOND"])
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(first)
        fresh = self.storage.get_project("live")
        self.storage.save_project(fresh)
        self.assertEqual([e["action"] for e in fresh["audit_log"]], ["SECOND"])
        self.assertNotIn("live", self.storage._audit_pending)

    def test_stale_save_rejected_before_child_table_writes(self):
        original = self.storage.get_project("live")
        original["subsystems"] = [{"subsystem_id": "core", "name": "original"}]
        original["contracts"] = [{"contract_id": "CTR-01", "title": "original"}]
        self.storage.save_project(original)
        stale = self.storage.get_project("live")
        latest = self.storage.get_project("live")
        latest["subsystems"][0]["name"] = "latest"
        latest["contracts"][0]["title"] = "latest"
        self.storage.save_project(latest)
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(stale)
        self.assertEqual(self.storage.get_subsystems("live")[0]["name"], "latest")
        self.assertEqual(self.storage.get_contracts("live")[0]["title"], "latest")

    def test_project_write_failure_rolls_back_children_and_audit(self):
        project = self.storage.get_project("live")
        revision = project["_storage_revision"]
        project["subsystems"] = [{"subsystem_id": "new", "name": "must roll back"}]
        project["contracts"] = [{"contract_id": "CTR-01", "title": "must roll back"}]
        self.storage.append_audit_event(project, {"action": "ABORTED", "details": "failed write"})
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER reject_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.storage.save_project(project)
        self.assertEqual(project["_storage_revision"], revision)
        self.assertEqual(self.storage.get_subsystems("live"), [])
        self.assertEqual(self.storage.get_contracts("live"), [])
        self.assertEqual(self.storage.get_project("live")["audit_log"], [])

    def test_two_concurrent_writers_cannot_both_commit_same_revision(self):
        snapshots = [self.storage.get_project("live") for _ in range(2)]
        barrier = threading.Barrier(2)

        def write(index):
            project = snapshots[index]
            project["name"] = f"writer_{index}"
            barrier.wait(timeout=5)
            try:
                self.storage.save_project(project, sync_json=False)
                return project["name"]
            except ProjectRevisionConflict:
                return None

        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs = [workers.submit(write, index) for index in range(2)]
            committed = [job.result(timeout=10) for job in jobs]
        winners = [result for result in committed if result is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(self.storage.get_project("live")["name"], winners[0])

    def test_success_updates_token_for_following_saves_and_snapshots(self):
        project = self.storage.get_project("live")
        first = project["_storage_revision"]
        project["name"] = "changed"
        self.storage.save_project(project)
        self.assertNotEqual(project["_storage_revision"], first)
        project["name"] = "changed again"
        self.storage.save_project(project)
        snapshot = self.storage.load_all()["live"]
        snapshot["name"] = "from snapshot"
        self.storage.save_project(snapshot)
        self.assertEqual(self.storage.get_project("live")["name"], "from snapshot")

    def test_existing_project_cannot_be_overwritten_without_revision(self):
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project({"id": "live", "name": "overwrite"})
        self.assertEqual(self.storage.get_project("live")["name"], "original")


if __name__ == "__main__":
    unittest.main()
