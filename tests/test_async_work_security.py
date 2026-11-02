import asyncio
import threading
import tempfile
import unittest
from contextvars import ContextVar
from unittest.mock import patch
from types import SimpleNamespace

from app.async_work import run_blocking_operation
from app.worker_pool import DAGWorkerPool


class AsyncWorkSecurityTests(unittest.IsolatedAsyncioTestCase):
    async def test_worker_runs_off_event_loop_and_copies_request_context(self):
        marker = ContextVar("request_marker", default="empty")
        token = marker.set("private request")
        owner_thread = threading.get_ident()

        def worker(value, *, suffix):
            result = (threading.get_ident(), marker.get(), value + suffix)
            marker.set("worker change")
            return result

        try:
            thread, context, result = await run_blocking_operation(worker, "a", suffix="b")
            self.assertNotEqual(thread, owner_thread)
            self.assertEqual(context, "private request")
            self.assertEqual(result, "ab")
            self.assertEqual(marker.get(), "private request")
        finally:
            marker.reset(token)

    async def test_event_loop_stays_responsive_while_worker_is_blocked(self):
        started = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()

        def worker():
            loop.call_soon_threadsafe(started.set)
            if not release.wait(timeout=5):
                raise RuntimeError("test release missing")
            return "finished"

        task = asyncio.create_task(run_blocking_operation(worker))
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            self.assertFalse(task.done())
            await asyncio.sleep(0)
            self.assertFalse(task.done())
        finally:
            release.set()
        self.assertEqual(await asyncio.wait_for(task, timeout=2), "finished")

    async def check_cancellation(self, worker_fails=False):
        started = asyncio.Event()
        release, finished = threading.Event(), threading.Event()
        loop = asyncio.get_running_loop()
        lock = asyncio.Lock()

        def worker():
            loop.call_soon_threadsafe(started.set)
            try:
                if not release.wait(timeout=5):
                    raise RuntimeError("test release missing")
                if worker_fails:
                    raise ValueError("worker failed after cancellation")
            finally:
                finished.set()

        async def owner():
            async with lock:
                await run_blocking_operation(worker)

        task = asyncio.create_task(owner())
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            for _ in range(2):
                task.cancel()
                await asyncio.sleep(0)
                self.assertFalse(task.done())
                self.assertTrue(lock.locked())
                self.assertFalse(finished.is_set())
        finally:
            release.set()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(task, timeout=2)
        self.assertTrue(finished.is_set())
        self.assertFalse(lock.locked())

    async def test_repeated_cancellation_keeps_lock_until_worker_stops(self):
        await self.check_cancellation()

    async def test_worker_failure_after_cancellation_still_drains_before_unlock(self):
        loop = asyncio.get_running_loop()
        previous = loop.get_exception_handler()
        errors = []
        loop.set_exception_handler(lambda loop, context: errors.append(context))
        try:
            await self.check_cancellation(worker_fails=True)
            await asyncio.sleep(0)
            self.assertEqual(errors, [])
        finally:
            loop.set_exception_handler(previous)

    async def test_uncancelled_worker_exception_is_propagated(self):
        def worker():
            raise ValueError("bounded operation failed")

        with self.assertRaisesRegex(ValueError, "bounded operation failed"):
            await run_blocking_operation(worker)

    async def test_dag_failure_waits_for_sibling_thread_before_returning(self):
        started = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()

        def blocking():
            loop.call_soon_threadsafe(started.set)
            if not release.wait(timeout=5):
                raise RuntimeError("test release missing")

        async def worker(task):
            if task["task_id"] == "TSK-01":
                await started.wait()
                raise ValueError("sibling failed")
            await run_blocking_operation(blocking)

        tasks = [{"task_id": "TSK-01"}, {"task_id": "TSK-02"}]
        execution = asyncio.create_task(DAGWorkerPool.execute_tasks_in_waves(tasks, worker))
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            for _ in range(4):
                await asyncio.sleep(0)
            self.assertFalse(execution.done())
        finally:
            release.set()
        with self.assertRaisesRegex(ValueError, "sibling failed"):
            await asyncio.wait_for(execution, timeout=2)

    async def test_workspace_test_and_scan_endpoints_use_worker_threads(self):
        from app import main

        owner_thread = threading.get_ident()

        def operation(*args, **kwargs):
            self.assertNotEqual(threading.get_ident(), owner_thread)
            return {"complete": True}

        endpoints = (
            ("list_workspace_files", main.get_workspace_overview, ("live",)),
            ("run_sast_and_secret_scan", main.run_project_sast, ("live",)),
            ("run_single_test_file", main.run_workspace_test,
             ("live", main.WorkspaceRunTestPayload(test_path="tests/test_module.py"))),
        )
        for method, endpoint, args in endpoints:
            with self.subTest(method=method), patch.object(main.real_runner, method, side_effect=operation), \
                 patch.object(main.orchestrator, "invalidate_workspace_evidence"):
                self.assertEqual(await endpoint(*args), {"complete": True})

    async def test_agent_test_verification_uses_worker_thread(self):
        from app.engines.base import WorkspaceAgentMission
        from app.engines.mock_engine import MockComputeEngine

        owner_thread = threading.get_ident()

        def sandbox_test(*args, **kwargs):
            self.assertNotEqual(threading.get_ident(), owner_thread)
            return SimpleNamespace(returncode=0, stdout="tests passed", stderr="")

        with tempfile.TemporaryDirectory() as workspace, \
             patch("app.sandbox.run_workspace_command", side_effect=sandbox_test) as verification:
            mission = WorkspaceAgentMission(
                workspace_path=workspace, task_id="TSK-01", task_title="Worker test",
                module_name="module", test_runner_command="python -m unittest",
            )
            result = await MockComputeEngine().execute_workspace_agent(mission)
            self.assertTrue(result.success)
            self.assertTrue(result.test_passed)
            verification.assert_called_once()

    async def test_task_code_endpoint_runs_off_event_loop_under_project_lock(self):
        from app import main

        owner_thread = threading.get_ident()

        def update(**kwargs):
            self.assertNotEqual(threading.get_ident(), owner_thread)
            self.assertTrue(main.orchestrator._get_lock("thread-test").locked())
            return {"complete": True}

        with patch.object(main.orchestrator, "update_task_code", side_effect=update):
            result = await main.update_single_task_code("thread-test", "TSK-01", main.TaskCodeUpdatePayload(
                source_code="source", test_code="tests",
            ))
        self.assertEqual(result, {"complete": True})

    async def test_cancelled_task_editor_keeps_project_lock_until_worker_finishes(self):
        from app import main

        started = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()

        def update(**kwargs):
            loop.call_soon_threadsafe(started.set)
            if not release.wait(timeout=5):
                raise RuntimeError("test release missing")
            return {"complete": True}

        with patch.object(main.orchestrator, "update_task_code", side_effect=update):
            task = asyncio.create_task(main.update_single_task_code("cancelled-editor", "TSK-01", main.TaskCodeUpdatePayload(
                source_code="source", test_code="tests",
            )))
            try:
                await asyncio.wait_for(started.wait(), timeout=2)
                task.cancel()
                await asyncio.sleep(0)
                self.assertTrue(main.orchestrator._get_lock("cancelled-editor").locked())
                self.assertFalse(task.done())
            finally:
                release.set()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(task, timeout=2)
            self.assertFalse(main.orchestrator._get_lock("cancelled-editor").locked())


if __name__ == "__main__":
    unittest.main()
