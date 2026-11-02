import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.circuit_breaker import CircuitBreaker
from app.orchestrator import SDCOrchestrator
from app.storage import ProjectRevisionConflict, ProjectStorage


class ExecutionPolicyFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        backup = self.root / "projects.json"
        backup.write_text("{}", encoding="utf-8")
        self.storage = ProjectStorage(str(self.root / "projects.db"), str(backup))
        self.orchestrator = SDCOrchestrator()
        self.enterContext(patch("app.orchestrator.project_storage", self.storage))
        self.enterContext(patch.object(self.orchestrator, "_ensure_workspace_binding"))
        self.enterContext(patch("app.orchestrator.real_runner.sync_project_docs_to_workspace"))
        self.enterContext(patch("app.orchestrator.send_desktop_notification"))
        self.enterContext(patch("app.orchestrator.activity_tracker"))
        self.enterContext(patch("app.tmux_runner.tmux_harness.broadcast_stage_event"))
        self.enterContext(patch("app.orchestrator.circuit_breaker", CircuitBreaker(failure_threshold=100)))
        self.enterContext(patch("app.orchestrator.run_blocking_operation", side_effect=self.dispatch))
        self.enterContext(patch("app.orchestrator.auto_reviewer.review_artifact", new_callable=AsyncMock,
                                return_value={"overall_score": 10, "verdict": "APPROVED"}))
        project = {
            "id": "live", "name": "Execution policy fixture", "idea": "Current requirements",
            "status": "COMPLETED", "privacy_mode": False, "tech_stack": "python-fastapi", "scale_tier": "1k",
            "test_command": "python3 -m unittest discover -s tests -v", "strict_production_mode": False,
            "circuit_breaker": {"threshold": 100, "failure_count": 0, "is_tripped": False, "state": "CLOSED"},
            "workflow": {"current_stage": 8, "status": "COMPLETED", "gates": {}},
            "stages": {str(stage): {"content": "baseline", "status": "COMPLETED", "needs_execution": False}
                       for stage in range(1, 10)},
        }
        for index, stage in ((1, 2), (2, 3), (3, 7)):
            gate_key = f"gate_{index}"
            signature = self.storage.generate_gate_hmac("live", gate_key, "baseline", "CTO", "now", "APPROVED", "")
            project["workflow"]["gates"][gate_key] = {
                "name": f"Gate {index}", "status": "APPROVED", "stage_id": stage, "signature_ref": signature,
                "approver_id": "CTO", "decided_at": "now", "comment": "",
            }
            self.storage.append_audit_event(project, {"action": "GATE_APPROVED", "details": f"approval [{signature}]"})
        self.storage.save_project(project)
        for index in (1, 2):
            self.storage.upsert_single_wbs_task("live", {
                "task_id": f"TSK-0{index}", "title": f"Task {index}", "module_name": f"module_{index}",
                "status": "VERIFIED", "source_file": f"src/module_{index}.py", "test_file": f"tests/test_module_{index}.py",
                "loc": 20, "git_commit": "old-proof",
            })
        for gate_key in project["workflow"]["gates"]:
            self.assertTrue(self.storage.verify_gate_approval("live", self.storage.get_project("live"), gate_key))

    @staticmethod
    async def dispatch(operation, *args, **kwargs):
        return operation(*args, **kwargs)

    def assert_tasks_pending(self):
        for task in self.storage.get_wbs_tasks("live"):
            self.assertEqual(task["status"], "PENDING")
            self.assertEqual(task["git_commit"], "")
            self.assertEqual(task["source_file"], "")
            self.assertEqual(task["test_file"], "")
            self.assertEqual(task["loc"], 0)

    @staticmethod
    def qa_result(passed):
        return {
            "status": "PASSED" if passed else "FAILED", "exit_code": 0 if passed else 1,
            "runtime": "python", "git_commit": "qa-commit", "duration_seconds": 0.1, "tests_run": 2,
            "output_log": "Ran 2 tests\nOK" if passed else "Ran 2 tests\nFAILED", "coverage_percent": 0,
            "sast_scan": {"status": "PASSED", "passed": True, "files_scanned": 2, "findings_count": 0},
            "contract_conformance": {"passed": True, "contracts_checked": 0},
        }


class ProjectSettingsEvidenceTests(ExecutionPolicyFixture):
    def test_test_command_change_revokes_old_qa_and_release_approval(self):
        project = self.orchestrator.update_project_settings("live", {"test_command": "python3 -m pytest"})
        self.assert_tasks_pending()
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assertFalse(self.storage.verify_gate_approval("live", project, "gate_3"))
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_1"))
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_2"))
        self.assertEqual(project["status"], "ACTIVE")
        self.assertEqual(project["test_command"], "python3 -m pytest")
        self.assertTrue(self.storage.verify_audit_chain("live")["valid"])

    def test_enabling_strict_mode_requires_new_execution_proof(self):
        project = self.orchestrator.update_project_settings("live", {"strict_production_mode": True})
        self.assert_tasks_pending()
        self.assertTrue(project["strict_production_mode"])
        self.assertTrue(project["stages"]["5"]["needs_execution"])
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")

    def test_disabling_strict_mode_cannot_reuse_earlier_approval(self):
        project = self.storage.get_project("live")
        project["strict_production_mode"] = True
        self.storage.save_project(project)
        project = self.orchestrator.update_project_settings("live", {"strict_production_mode": False})
        self.assertFalse(project["strict_production_mode"])
        self.assert_tasks_pending()
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")

    def test_stack_change_also_requires_architecture_rerun_and_signature(self):
        project = self.orchestrator.update_project_settings("live", {"tech_stack": "php-laravel13"})
        self.assert_tasks_pending()
        self.assertTrue(project["stages"]["3"]["needs_execution"])
        self.assertEqual(project["workflow"]["current_stage"], 3)
        self.assertEqual(project["workflow"]["status"], "RUNNING")
        self.assertEqual(project["workflow"]["gates"]["gate_2"]["status"], "PENDING")
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_1"))

    def test_scale_change_reaches_architect_when_required_stage_is_rerun(self):
        self.orchestrator.update_project_settings("live", {"scale_tier": "100k"})
        with patch("app.orchestrator.architect_agent.generate_section", new_callable=AsyncMock,
                   return_value="architecture for selected capacity") as generate:
            project = asyncio.run(self.orchestrator.run_stage("live", 3))
        prompt = generate.await_args.args[0]["prompt"]
        self.assertIn('scale_tier="100k"', prompt)
        self.assertIn('tech_stack="python-fastapi"', prompt)
        self.assertEqual(project["workflow"]["gates"]["gate_2"]["status"], "PENDING")

    def test_unchanged_or_null_settings_keep_current_execution_proof(self):
        for settings in ({}, {"test_command": None}, {"test_command": "  python3 -m unittest discover -s tests -v  "},
                         {"tech_stack": "python-fastapi", "scale_tier": "1k", "strict_production_mode": False}):
            with self.subTest(settings=settings):
                project = self.orchestrator.update_project_settings("live", settings)
                self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_3"))
                self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "VERIFIED")

    def test_privacy_change_stays_immediate_while_project_execution_lock_is_held(self):
        async def scenario():
            async with self.orchestrator._get_lock("live"):
                return self.orchestrator.update_project_settings("live", {"privacy_mode": True})
        project = asyncio.run(scenario())
        self.assertTrue(self.storage.get_project_privacy_mode("live"))
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_3"))

    def test_settings_task_and_gate_updates_roll_back_together_on_db_failure(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.orchestrator.update_project_settings("live", {"strict_production_mode": True, "privacy_mode": True})
        project = self.storage.get_project("live")
        self.assertFalse(project["strict_production_mode"])
        self.assertFalse(project["privacy_mode"])
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_3"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "VERIFIED")

    def test_old_task_and_project_snapshots_cannot_restore_proof_after_policy_change(self):
        stale_project = self.storage.get_project("live")
        stale_task = self.storage.get_single_wbs_task("live", "TSK-01")
        self.orchestrator.update_project_settings("live", {"test_command": "python3 -m pytest"})
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.save_project(stale_project)
        with self.assertRaises(ProjectRevisionConflict):
            self.storage.upsert_single_wbs_task("live", {**stale_task, "_expected_updated_at": stale_task["updated_at"]})
        self.assert_tasks_pending()


class RuntimeEvidenceEnforcementTests(ExecutionPolicyFixture):
    def test_successful_development_restores_verified_tasks_and_document_table(self):
        async def implement(**kwargs):
            task = kwargs["task"]
            return {
                "task_id": task["task_id"], "status": "VERIFIED", "test_passed": True,
                "source_file": f"src/{task['module_name']}.py", "test_file": f"tests/test_{task['module_name']}.py",
                "lines_of_code": 25, "git_commit": "new-implementation", "evidence": "fresh test evidence",
            }

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=implement):
            project = asyncio.run(self.orchestrator.run_stage("live", 5))
        self.assertEqual(project["stages"]["5"]["status"], "COMPLETED")
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assertIn('"status": "VERIFIED"', project["stages"]["4"]["content"])
        for task in self.storage.get_wbs_tasks("live"):
            self.assertEqual(task["status"], "VERIFIED")
            self.assertEqual(task["git_commit"], "new-implementation")

    def test_failed_qa_cannot_be_completed_by_perfect_reviewer_score(self):
        with patch("app.orchestrator.real_runner.qa_run_tests", return_value=self.qa_result(False)) as qa, \
             patch("app.orchestrator.real_runner.dev_implement_wbs_tasks", new_callable=AsyncMock):
            project = asyncio.run(self.orchestrator.run_stage("live", 6))
        self.assertEqual(qa.call_count, 3)
        self.assertEqual(project["stages"]["6"]["review"]["overall_score"], 10)
        self.assertEqual(project["stages"]["6"]["status"], "FAILED")
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assertFalse(project["stages"]["6"]["execution_passed"])
        self.assert_tasks_pending()
        with self.assertRaises(ValueError), patch("app.orchestrator.real_runner.build_release_package") as build:
            asyncio.run(self.orchestrator.run_stage("live", 7))
        build.assert_not_called()
        with self.assertRaises(ValueError):
            asyncio.run(self.orchestrator.advance_stage("live"))

    def test_successful_qa_still_completes_and_can_verify_tasks(self):
        with patch("app.orchestrator.real_runner.qa_run_tests", return_value=self.qa_result(True)):
            project = asyncio.run(self.orchestrator.run_stage("live", 6))
        self.assertEqual(project["stages"]["6"]["status"], "COMPLETED")
        self.assertTrue(project["stages"]["6"]["execution_passed"])
        self.assertFalse(project["stages"]["6"]["needs_execution"])
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")
        self.assertIn('"status": "VERIFIED"', project["stages"]["4"]["content"])
        self.assertNotIn('"status": "PENDING"', project["stages"]["4"]["content"])
        for task in self.storage.get_wbs_tasks("live"):
            self.assertEqual(task["status"], "VERIFIED")
            self.assertEqual(task["git_commit"], "qa-commit")
            self.assertTrue(task["source_file"].startswith("src/"))
            self.assertTrue(task["test_file"].startswith("tests/"))
            self.assertEqual(task["loc"], 20)

    def test_late_success_from_old_qa_policy_cannot_restore_verification(self):
        def changed_policy_during_qa(*args, **kwargs):
            self.orchestrator.update_project_settings("live", {"test_command": "python3 -m pytest"})
            return self.qa_result(True)

        with patch("app.orchestrator.real_runner.qa_run_tests", side_effect=changed_policy_during_qa), \
             self.assertRaises(ProjectRevisionConflict):
            asyncio.run(self.orchestrator.run_stage("live", 6))
        project = self.storage.get_project("live")
        self.assertEqual(project["test_command"], "python3 -m pytest")
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        self.assertEqual(project["workflow"]["gates"]["gate_3"]["status"], "PENDING")
        self.assert_tasks_pending()

    def test_failed_preexecution_save_prevents_runner_from_starting(self):
        with self.storage._get_conn() as conn:
            conn.execute("""CREATE TRIGGER fail_project_update BEFORE UPDATE ON projects
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END""")
        with patch("app.orchestrator.real_runner.qa_run_tests") as qa, self.assertRaises(sqlite3.IntegrityError):
            asyncio.run(self.orchestrator.run_stage("live", 6))
        qa.assert_not_called()
        project = self.storage.get_project("live")
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_3"))
        self.assertEqual(self.storage.get_single_wbs_task("live", "TSK-01")["status"], "VERIFIED")

    def test_successful_qa_with_failed_review_cannot_advance_to_release(self):
        with patch("app.orchestrator.real_runner.qa_run_tests", return_value=self.qa_result(True)), \
             patch("app.orchestrator.auto_reviewer.review_artifact", new_callable=AsyncMock,
                   return_value={"overall_score": 4, "verdict": "NEEDS_REVISION"}):
            project = asyncio.run(self.orchestrator.run_stage("live", 6))
        self.assertTrue(project["stages"]["6"]["execution_passed"])
        self.assertEqual(project["stages"]["6"]["status"], "REVISED")
        self.assertTrue(project["stages"]["6"]["needs_execution"])
        with self.assertRaises(ValueError):
            asyncio.run(self.orchestrator.run_stage("live", 7))

    def test_successful_qa_after_healing_records_current_file_metadata(self):
        healed = [{"task_id": f"TSK-0{index}", "source_file": f"src/module_{index}.py",
                   "test_file": f"tests/test_module_{index}.py", "lines_of_code": 99} for index in (1, 2)]
        with patch("app.orchestrator.real_runner.qa_run_tests", side_effect=[self.qa_result(False), self.qa_result(True)]), \
             patch("app.orchestrator.real_runner.dev_implement_wbs_tasks", new_callable=AsyncMock, return_value=healed):
            project = asyncio.run(self.orchestrator.run_stage("live", 6))
        self.assertEqual(project["stages"]["6"]["status"], "COMPLETED")
        for task in self.storage.get_wbs_tasks("live"):
            self.assertEqual(task["loc"], 99)
            self.assertEqual(task["git_commit"], "qa-commit")

    def test_healthy_smoke_can_complete_and_preserves_immutable_release_approval(self):
        result = {"status": "HEALTHY", "smoke_test_passed": True, "modules_verified": ["module_1"],
                  "output": "import passed", "latency_ms": 1, "checked_at": "now"}
        with patch("app.orchestrator.real_runner.deploy_smoke_test", return_value=result):
            project = asyncio.run(self.orchestrator.run_stage("live", 8))
        self.assertEqual(project["stages"]["8"]["status"], "COMPLETED")
        self.assertFalse(project["stages"]["8"]["needs_execution"])
        self.assertTrue(self.storage.verify_gate_approval("live", project, "gate_3"))

    def test_runner_exception_cannot_leave_previous_qa_proof_or_release_gate_live(self):
        def fail(*args, **kwargs):
            project = self.storage.get_project("live")
            self.assertTrue(project["stages"]["6"]["needs_execution"])
            self.assertFalse(self.storage.verify_gate_approval("live", project, "gate_3"))
            self.assert_tasks_pending()
            raise RuntimeError("QA runner failed after a partial operation")

        with patch("app.orchestrator.real_runner.qa_run_tests", side_effect=fail), self.assertRaises(RuntimeError):
            asyncio.run(self.orchestrator.run_stage("live", 6))
        self.assert_tasks_pending()
        self.assertTrue(self.storage.get_project("live")["stages"]["6"]["needs_execution"])

    def test_development_worker_failure_revokes_task_and_release_proof_before_writing(self):
        async def fail(**kwargs):
            self.assert_tasks_pending()
            project = self.storage.get_project("live")
            self.assertFalse(self.storage.verify_gate_approval("live", project, "gate_3"))
            raise RuntimeError("development stopped after partial writes")

        with patch("app.orchestrator.real_runner.execute_single_wbs_task", side_effect=fail), self.assertRaises(RuntimeError):
            asyncio.run(self.orchestrator.run_stage("live", 5))
        self.assert_tasks_pending()
        self.assertTrue(self.storage.get_project("live")["stages"]["5"]["needs_execution"])

    def test_release_build_failure_cannot_leave_old_gate_three_approved(self):
        with patch("app.orchestrator.real_runner.build_release_package", side_effect=RuntimeError("archive failed")), \
             self.assertRaises(RuntimeError):
            asyncio.run(self.orchestrator.run_stage("live", 7))
        project = self.storage.get_project("live")
        self.assertTrue(project["stages"]["7"]["needs_execution"])
        self.assertFalse(self.storage.verify_gate_approval("live", project, "gate_3"))

    def test_unhealthy_smoke_cannot_be_completed_by_perfect_reviewer_score(self):
        result = {"status": "UNHEALTHY", "smoke_test_passed": False, "modules_verified": ["module_1"],
                  "output": "import failed", "latency_ms": 1, "checked_at": "now"}
        with patch("app.orchestrator.real_runner.deploy_smoke_test", return_value=result):
            project = asyncio.run(self.orchestrator.run_stage("live", 8))
        self.assertEqual(project["stages"]["8"]["status"], "FAILED")
        self.assertTrue(project["stages"]["8"]["needs_execution"])
        self.assertEqual(project["status"], "ACTIVE")
        with self.assertRaises(ValueError):
            asyncio.run(self.orchestrator.run_stage("live", 9))

    def test_manual_execution_document_edits_never_grant_runtime_completion(self):
        for stage in (5, 6, 7, 8, 9):
            with self.subTest(stage=stage):
                project = asyncio.run(self.orchestrator.update_stage_content_directly("live", stage, "pretend all passed"))
                self.assertEqual(project["stages"][str(stage)]["status"], "NEEDS_RERUN")
                self.assertTrue(project["stages"][str(stage)]["needs_execution"])
                self.assertFalse(project["stages"][str(stage)]["execution_passed"])
                self.assertEqual(project["status"], "ACTIVE")

    def test_editing_release_dossier_cannot_make_it_signable_without_build(self):
        project = self.storage.get_project("live")
        project["workflow"]["current_stage"] = 7
        self.storage.save_project(project)
        asyncio.run(self.orchestrator.update_stage_content_directly("live", 7, "manually fabricated package"))
        with self.assertRaisesRegex(ValueError, "chưa được thực thi"):
            asyncio.run(self.orchestrator.approve_gate("live", "gate_3"))

    def test_stage_bounds_reject_negative_invalidation_before_work(self):
        for stage in (-10**12, 0, 10, True):
            with self.subTest(stage=stage):
                with self.assertRaises(ValueError):
                    asyncio.run(self.orchestrator.run_stage("live", stage))
                with self.assertRaises(ValueError):
                    asyncio.run(self.orchestrator.update_stage_content_directly("live", stage, "invalid"))
                with self.assertRaises(ValueError):
                    self.orchestrator._invalidate_downstream_stages(self.storage.get_project("live"), stage)


if __name__ == "__main__":
    unittest.main()
