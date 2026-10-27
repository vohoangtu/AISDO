import unittest
import asyncio
import time
from app.worker_pool import dag_worker_pool, DAGWorkerPool


class TestDAGWorkerPool(unittest.TestCase):
    def test_01_partition_into_waves(self):
        tasks = [
            {"task_id": "TSK-01", "depends_on": ""},
            {"task_id": "TSK-02", "depends_on": "TSK-01, TSK-04"},
            {"task_id": "TSK-03", "depends_on": "TSK-01"},
            {"task_id": "TSK-04", "depends_on": ""},
            {"task_id": "TSK-05", "depends_on": "TSK-02"},
            {"task_id": "TSK-06", "depends_on": "TSK-03"},
        ]

        waves = dag_worker_pool.partition_into_waves(tasks)
        # Wave 0 should be TSK-01 and TSK-04
        wave0_ids = {t["task_id"] for t in waves[0]}
        self.assertEqual(wave0_ids, {"TSK-01", "TSK-04"})

        # Wave 1 should be TSK-02 and TSK-03
        wave1_ids = {t["task_id"] for t in waves[1]}
        self.assertEqual(wave1_ids, {"TSK-02", "TSK-03"})

        # Wave 2 should be TSK-05 and TSK-06
        wave2_ids = {t["task_id"] for t in waves[2]}
        self.assertEqual(wave2_ids, {"TSK-05", "TSK-06"})

    def test_02_cycle_breaking(self):
        # A circular dependency: TSK-01 -> TSK-02 -> TSK-01
        cyclic_tasks = [
            {"task_id": "TSK-01", "depends_on": "TSK-02"},
            {"task_id": "TSK-02", "depends_on": "TSK-01"},
        ]
        waves = dag_worker_pool.partition_into_waves(cyclic_tasks)
        self.assertGreaterEqual(len(waves), 1)
        all_ids = [t["task_id"] for w in waves for t in w]
        self.assertIn("TSK-01", all_ids)
        self.assertIn("TSK-02", all_ids)

    def test_03_execute_tasks_in_waves_concurrency(self):
        # Two independent tasks that each sleep 0.05s
        # If run in parallel, total time should be ~0.05s, not 0.10s!
        tasks = [
            {"task_id": "TSK-01", "depends_on": ""},
            {"task_id": "TSK-02", "depends_on": ""},
        ]

        async def worker(task):
            await asyncio.sleep(0.05)
            return {"task_id": task["task_id"], "status": "DONE"}

        start = time.time()
        results = asyncio.run(dag_worker_pool.execute_tasks_in_waves(
            tasks=tasks,
            worker_fn=worker,
            max_concurrency=4
        ))
        elapsed = time.time() - start

        self.assertEqual(len(results), 2)
        # Both tasks executed concurrently, so elapsed should be well below 0.09s
        self.assertLess(elapsed, 0.09)


if __name__ == "__main__":
    unittest.main()
