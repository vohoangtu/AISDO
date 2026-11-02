"""Enterprise DAG Wave Worker Pool for AISDO.
Partitions tasks into independent topological waves, executing each wave concurrently
with an asyncio.Semaphore, achieving optimal parallel speedup while guaranteeing strict
dependency order.
"""
import re
import asyncio
from typing import Dict, Any, List, Set, Callable, Optional


class TaskDependencyError(ValueError):
    """The task graph cannot be executed without violating prerequisites."""


class DAGWorkerPool:
    """Enterprise DAG Wave Worker Pool for multi-agent parallel execution."""

    @staticmethod
    def dependency_ids(value: str) -> Set[str]:
        if value is None:
            return set()
        if not isinstance(value, str):
            raise TaskDependencyError("depends_on must be a string of task IDs")
        tokens = [part for part in re.split(r"[\s,;|]+", value.strip().upper()) if part]
        if any(not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,127}", token) for token in tokens):
            raise TaskDependencyError("depends_on contains an invalid task ID")
        return set(tokens)

    @classmethod
    def partition_into_waves(
        cls, tasks: List[Dict[str, Any]], completed_task_ids: Optional[Set[str]] = None,
    ) -> List[List[Dict[str, Any]]]:
        """Partitions a list of tasks into topological execution waves.
        Tasks in Wave 0 have no dependencies or depend only on explicitly completed tasks.
        Tasks in Wave N depend only on tasks in Waves < N.
        """
        if not tasks:
            return []

        by_id = {}
        for task in tasks:
            tid = task.get("task_id")
            if not isinstance(tid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", tid):
                raise TaskDependencyError("Task ID is invalid")
            tid = tid.upper()
            if tid in by_id:
                raise TaskDependencyError(f"Duplicate task ID: {tid}")
            by_id[tid] = task
        selected = set(by_id)
        completed = {tid.upper() for tid in (completed_task_ids or set())} - selected
        deps_graph: Dict[str, Set[str]] = {}
        for tid, task in by_id.items():
            referenced = cls.dependency_ids(task.get("depends_on"))
            if tid in referenced:
                raise TaskDependencyError(f"Task depends on itself: {tid}")
            missing = referenced - selected - completed
            if missing:
                raise TaskDependencyError(f"{tid} has unverified or missing dependencies: {', '.join(sorted(missing))}")
            deps_graph[tid] = referenced

        waves: List[List[Dict[str, Any]]] = []
        counts = {tid: len(dependencies - completed) for tid, dependencies in deps_graph.items()}
        dependents: Dict[str, List[str]] = {tid: [] for tid in by_id}
        order = {tid: index for index, tid in enumerate(by_id)}
        for tid, dependencies in deps_graph.items():
            for dependency in dependencies & selected:
                dependents[dependency].append(tid)
        ready = [tid for tid in by_id if counts[tid] == 0]
        processed = 0
        while ready:
            waves.append([by_id[tid] for tid in ready])
            processed += len(ready)
            following = []
            for tid in ready:
                for dependent in dependents[tid]:
                    counts[dependent] -= 1
                    if counts[dependent] == 0:
                        following.append(dependent)
            ready = sorted(following, key=order.__getitem__)
        if processed != len(by_id):
            remaining = [tid for tid in by_id if counts[tid] > 0]
            raise TaskDependencyError(f"Dependency cycle: {', '.join(remaining)}")

        return waves

    @classmethod
    async def execute_tasks_in_waves(
        cls,
        tasks: List[Dict[str, Any]],
        worker_fn: Callable[[Dict[str, Any]], Any],
        max_concurrency: int = 4,
        on_task_start: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_task_complete: Optional[Callable[[Dict[str, Any], Any], None]] = None,
        completed_task_ids: Optional[Set[str]] = None,
        result_succeeded: Optional[Callable[[Any], bool]] = None,
    ) -> List[Any]:
        """Executes tasks wave-by-wave, running tasks in each wave in parallel."""
        if isinstance(max_concurrency, bool) or not isinstance(max_concurrency, int) or not 1 <= max_concurrency <= 32:
            raise ValueError("max_concurrency must be an integer between 1 and 32")
        waves = cls.partition_into_waves(tasks, completed_task_ids=completed_task_ids)
        sem = asyncio.Semaphore(max_concurrency)
        all_results: List[Any] = []

        async def run_with_sem(task: Dict[str, Any]) -> Any:
            async with sem:
                if on_task_start:
                    try:
                        on_task_start(task)
                    except Exception:
                        pass
                res = await worker_fn(task)
                if result_succeeded is not None and not result_succeeded(res):
                    raise TaskDependencyError(f"Task {task['task_id']} did not complete successfully")
                if on_task_complete:
                    try:
                        on_task_complete(task, res)
                    except Exception:
                        pass
                return res

        for wave in waves:
            wave_tasks = [
                asyncio.create_task(run_with_sem(task))
                for task in wave
            ]
            try:
                wave_results = await asyncio.gather(*wave_tasks)
            except BaseException:
                # gather propagates the first exception without cancelling its
                # sibling awaitables. Letting those workers run after this
                # method returns can overlap a retry and mutate the same
                # workspace after the caller has released its project lock.
                for task in wave_tasks:
                    if not task.done():
                        task.cancel()
                await asyncio.gather(*wave_tasks, return_exceptions=True)
                raise
            all_results.extend(wave_results)

        return all_results


dag_worker_pool = DAGWorkerPool()
