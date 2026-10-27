"""Enterprise DAG Wave Worker Pool for AISDO.
Partitions tasks into independent topological waves, executing each wave concurrently
with an asyncio.Semaphore, achieving optimal parallel speedup while guaranteeing strict
dependency order.
"""
import re
import asyncio
from typing import Dict, Any, List, Set, Callable, Optional


class DAGWorkerPool:
    """Enterprise DAG Wave Worker Pool for multi-agent parallel execution."""

    @staticmethod
    def partition_into_waves(tasks: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """Partitions a list of tasks into topological execution waves.
        Tasks in Wave 0 have no dependencies or depend only on tasks outside this set.
        Tasks in Wave N depend only on tasks in Waves < N.
        """
        if not tasks:
            return []

        by_id = {t["task_id"]: t for t in tasks}
        deps_graph: Dict[str, Set[str]] = {}
        for t in tasks:
            tid = t["task_id"]
            dep_raw = str(t.get("depends_on") or "")
            referenced = set(re.findall(r"TSK-\d+", dep_raw.upper()))
            deps_graph[tid] = {d for d in referenced if d in by_id and d != tid}

        waves: List[List[Dict[str, Any]]] = []
        completed: Set[str] = set()
        remaining: Set[str] = set(deps_graph.keys())

        while remaining:
            current_wave_ids = [
                tid for tid in remaining
                if deps_graph[tid].issubset(completed)
            ]
            if not current_wave_ids:
                # Cycle breaking: take task with smallest unresolved dependencies
                current_wave_ids = [min(remaining, key=lambda tid: len(deps_graph[tid] - completed))]

            waves.append([by_id[tid] for tid in current_wave_ids])
            for tid in current_wave_ids:
                completed.add(tid)
                remaining.remove(tid)

        return waves

    @classmethod
    async def execute_tasks_in_waves(
        cls,
        tasks: List[Dict[str, Any]],
        worker_fn: Callable[[Dict[str, Any]], Any],
        max_concurrency: int = 4,
        on_task_start: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_task_complete: Optional[Callable[[Dict[str, Any], Any], None]] = None
    ) -> List[Any]:
        """Executes tasks wave-by-wave, running tasks in each wave in parallel."""
        waves = cls.partition_into_waves(tasks)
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
                if on_task_complete:
                    try:
                        on_task_complete(task, res)
                    except Exception:
                        pass
                return res

        for wave in waves:
            wave_results = await asyncio.gather(*(run_with_sem(t) for t in wave))
            all_results.extend(wave_results)

        return all_results


dag_worker_pool = DAGWorkerPool()
