import json
import unittest
from unittest.mock import AsyncMock, Mock, patch

from app.worker_pool import DAGWorkerPool, TaskDependencyError


class DAGDependencySecurityTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_graph_is_rejected_before_any_worker_starts(self):
        graphs = (
            [{"task_id": "TSK-01", "depends_on": "TSK-01"}],
            [{"task_id": "TSK-01", "depends_on": "TSK-02"}, {"task_id": "TSK-02", "depends_on": "TSK-01"}],
            [{"task_id": "ROOT"}, {"task_id": "A", "depends_on": "B"}, {"task_id": "B", "depends_on": "A"}],
            [{"task_id": "TSK-01", "depends_on": "TSK-99"}],
            [{"task_id": "TSK-01"}, {"task_id": "tsk-01"}],
            [{"task_id": "TSK-01", "depends_on": "TSK-02 (missing)"}],
            [{"task_id": "TSK-01", "depends_on": ["TSK-02"]}],
            [{"task_id": "invalid/id"}],
        )
        for graph in graphs:
            with self.subTest(graph=graph):
                worker = AsyncMock()
                with self.assertRaises(TaskDependencyError):
                    await DAGWorkerPool.execute_tasks_in_waves(graph, worker)
                worker.assert_not_awaited()

    async def test_filtered_execution_requires_explicitly_completed_external_dependencies(self):
        task = {"task_id": "API-BUILD", "depends_on": "SCHEMA-MIGRATE"}
        with self.assertRaises(TaskDependencyError):
            DAGWorkerPool.partition_into_waves([task])
        self.assertEqual(DAGWorkerPool.partition_into_waves(
            [task], completed_task_ids={"schema-migrate"},
        ), [[task]])

    async def test_custom_ids_and_mixed_case_keep_stable_dependency_order(self):
        tasks = [{"task_id": "api", "depends_on": "database, AUTH"},
                 {"task_id": "database"}, {"task_id": "AUTH"}]
        waves = DAGWorkerPool.partition_into_waves(tasks)
        self.assertEqual([[t["task_id"] for t in wave] for wave in waves], [["database", "AUTH"], ["api"]])

    async def test_rerun_selected_dependency_is_not_treated_as_already_completed(self):
        tasks = [{"task_id": "TSK-02", "depends_on": "TSK-01"}, {"task_id": "TSK-01"}]
        waves = DAGWorkerPool.partition_into_waves(tasks, completed_task_ids={"TSK-01"})
        self.assertEqual([wave[0]["task_id"] for wave in waves], ["TSK-01", "TSK-02"])

    async def test_long_dependency_chain_keeps_every_prerequisite_in_previous_wave(self):
        tasks = [{"task_id": f"TASK-{index}", "depends_on": f"TASK-{index-1}" if index else ""}
                 for index in range(5000)]
        waves = DAGWorkerPool.partition_into_waves(tasks)
        self.assertEqual(len(waves), len(tasks))
        self.assertEqual([wave[0]["task_id"] for wave in waves], [task["task_id"] for task in tasks])

    async def test_failed_result_prevents_dependent_wave(self):
        tasks = [{"task_id": "TSK-01"}, {"task_id": "TSK-02", "depends_on": "TSK-01"}]
        worker = AsyncMock(return_value={"status": "FAILED", "test_passed": False})
        with self.assertRaises(TaskDependencyError):
            await DAGWorkerPool.execute_tasks_in_waves(
                tasks, worker, result_succeeded=lambda result: result["status"] == "VERIFIED",
            )
        worker.assert_awaited_once_with(tasks[0])

    async def test_zero_or_invalid_concurrency_fails_instead_of_waiting_forever(self):
        for count in (0, -1, True, 1.5, 33):
            with self.subTest(count=count), self.assertRaises(ValueError):
                await DAGWorkerPool.execute_tasks_in_waves([], AsyncMock(), max_concurrency=count)

    async def test_planner_preserves_dependencies_from_model_output(self):
        from app.agents import planner_agent
        tasks = [{"task_id": "TSK-01", "module_name": "one"},
                 {"task_id": "TSK-02", "module_name": "two", "depends_on": "tsk-01"}]
        parsed = planner_agent.extract_structured_tasks("```json\n" + json.dumps(tasks) + "\n```", "project")
        self.assertEqual(parsed[1]["depends_on"], "TSK-01")

    def orchestrator_context(self, statuses):
        from app.orchestrator import SDCOrchestrator
        tasks = [{"task_id": "TSK-01", "module_name": "one", "status": statuses[0], "sprint_version": "v1"},
                 {"task_id": "TSK-02", "module_name": "two", "depends_on": "TSK-01",
                  "status": statuses[1], "sprint_version": "v2"}]
        storage = Mock()
        storage.get_project.return_value = {"id": "live"}
        storage.get_wbs_tasks.return_value = tasks
        storage.get_single_wbs_task.side_effect = lambda project, tid: next(t for t in tasks if t["task_id"] == tid)
        orchestrator = SDCOrchestrator()
        self.enterContext(patch("app.orchestrator.project_storage", storage))
        self.enterContext(patch.object(orchestrator, "_ensure_workspace_binding"))
        return orchestrator, tasks

    async def test_single_task_cannot_bypass_unverified_dependency(self):
        orchestrator, _ = self.orchestrator_context(("PENDING", "PENDING"))
        with patch("app.orchestrator.real_runner.execute_single_wbs_task", new_callable=AsyncMock) as execute:
            with self.assertRaisesRegex(ValueError, "VERIFIED dependencies"):
                await orchestrator.run_single_wbs_task("live", "TSK-02")
            execute.assert_not_awaited()

    async def test_sprint_filter_cannot_hide_unverified_dependency(self):
        orchestrator, _ = self.orchestrator_context(("PENDING", "PENDING"))
        with patch.object(orchestrator, "run_single_wbs_task", new_callable=AsyncMock) as execute:
            with self.assertRaises(TaskDependencyError):
                await orchestrator.run_pending_wbs_tasks("live", sprint_version="v2")
            execute.assert_not_awaited()

    async def test_sprint_filter_allows_verified_external_dependency(self):
        orchestrator, tasks = self.orchestrator_context(("VERIFIED", "PENDING"))

        async def finish(project, tid):
            tasks[1]["status"] = "VERIFIED"
            return {"id": project}

        with patch.object(orchestrator, "run_single_wbs_task", side_effect=finish) as execute:
            await orchestrator.run_pending_wbs_tasks("live", sprint_version="v2")
            execute.assert_awaited_once_with("live", "TSK-02")

    async def test_batch_does_not_start_dependents_after_failed_single_task(self):
        orchestrator, tasks = self.orchestrator_context(("PENDING", "PENDING"))

        async def fail(project, tid):
            tasks[0]["status"] = "FAILED"
            return {"id": project}

        with patch.object(orchestrator, "run_single_wbs_task", side_effect=fail) as execute:
            with self.assertRaisesRegex(ValueError, "dependent tasks were not executed"):
                await orchestrator.run_pending_wbs_tasks("live")
            execute.assert_awaited_once_with("live", "TSK-01")


if __name__ == "__main__":
    unittest.main()
