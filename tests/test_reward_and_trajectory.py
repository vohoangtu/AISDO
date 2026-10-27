import os
import shutil
import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.orchestrator import orchestrator
from app.reward_engine import reward_engine
from app.storage import project_storage
from app.trajectory_exporter import trajectory_exporter


class TestRewardAndTrajectory(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.pid = "rl_test_project"
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        self.proj = orchestrator.create_project(
            name="RL Test Project",
            idea="Hệ thống chấm điểm tín dụng tài chính và đánh giá rủi ro",
            privacy_mode=True
        )
        self.pid = self.proj["id"]

    def tearDown(self):
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        traj_dir = os.path.join(trajectory_exporter.base_dir, self.pid, "trajectories")
        shutil.rmtree(traj_dir, ignore_errors=True)

    def test_reward_engine_perfect_score_yields_optimal(self):
        qa = {"status": "PASSED", "passed": True, "tests_run": 10, "failures": [], "errors": []}
        sast = {"passed": True, "findings": []}
        isolation = {"passed": True, "findings": []}
        contract = {"passed": True, "has_breaking_changes": False, "findings": []}
        eff = {"duration_seconds": 25.0, "total_tokens": 2000, "loc": 60}

        breakdown = reward_engine.calculate_reward(qa, sast, isolation, contract, eff)
        self.assertEqual(breakdown.verdict, "OPTIMAL")
        self.assertGreaterEqual(breakdown.total_reward, 0.9)
        self.assertEqual(len(breakdown.penalties), 0)
        self.assertEqual(breakdown.unit_test_score, 1.0)
        self.assertEqual(breakdown.sast_security_score, 1.0)
        self.assertEqual(breakdown.subsystem_isolation_score, 1.0)
        self.assertEqual(breakdown.contract_conformance_score, 1.0)

    def test_reward_engine_penalizes_sast_and_isolation(self):
        qa = {"status": "PASSED", "passed": True, "tests_run": 5, "failures": [], "errors": []}
        # SAST có lỗ hổng eval/cwe
        sast = {"passed": False, "findings": ["CWE-95: Dangerous eval used"]}
        # Isolation bị vi phạm direct import
        isolation = {"passed": False, "findings": ["TSK-01 import direct src.other"]}
        contract = {"passed": True, "has_breaking_changes": False, "findings": []}

        breakdown = reward_engine.calculate_reward(qa, sast, isolation, contract)
        self.assertEqual(breakdown.sast_security_score, -1.0)
        self.assertEqual(breakdown.subsystem_isolation_score, -1.0)
        self.assertIn(breakdown.verdict, ("REJECTED", "SUBOPTIMAL"))
        self.assertGreaterEqual(len(breakdown.penalties), 2)

    def test_trajectory_record_and_export_agent_lightning_format(self):
        task = {
            "task_id": "TSK-01",
            "title": "CreditScoringRepository",
            "description": "Kho lưu trữ điểm tín dụng",
            "subsystem_id": "sub_credit",
            "action_type": "CREATE"
        }
        reward_dict = {
            "total_reward": 0.95,
            "verdict": "OPTIMAL",
            "components": {"unit_test": 1.0, "sast": 1.0},
            "penalties": []
        }
        prompt = "Bạn là Alex, viết module credit_scoring_repository.py"
        src = "class CreditRepo: pass"
        tst = "import unittest\nclass TestRepo(unittest.TestCase): pass"

        traj = trajectory_exporter.record_trajectory(
            project_id=self.pid,
            task=task,
            prompt=prompt,
            generated_source=src,
            generated_test=tst,
            reward_breakdown=reward_dict
        )
        self.assertEqual(traj.reward_score, 0.95)
        self.assertEqual(traj.verdict, "OPTIMAL")

        # Load samples
        samples = trajectory_exporter.load_trajectories(self.pid)
        self.assertEqual(len(samples), 1)
        s = samples[0]
        self.assertEqual(s["task_id"], "TSK-01")
        self.assertEqual(len(s["conversations"]), 2)
        self.assertEqual(s["conversations"][0]["role"], "user")
        self.assertEqual(s["conversations"][1]["role"], "assistant")
        self.assertEqual(s["reward"], 0.95)

        # Export dataset
        exp = trajectory_exporter.export_dataset_for_trainer(self.pid)
        self.assertTrue(os.path.exists(exp["export_file"]))
        self.assertEqual(exp["total_samples"], 1)
        self.assertEqual(exp["optimal_samples"], 1)
        self.assertEqual(exp["status"], "READY_FOR_TRAINER")

    def test_rl_endpoints_via_rest_api(self):
        # 1. Evaluate Project Rewards
        r_eval = self.client.post(f"/api/projects/{self.pid}/rl/evaluate")
        self.assertEqual(r_eval.status_code, 200)
        eval_data = r_eval.json()
        self.assertEqual(eval_data["project_id"], self.pid)
        self.assertIn("average_reward", eval_data)
        self.assertIn("evaluations", eval_data)

        # 2. Get Trajectories
        r_traj = self.client.get(f"/api/projects/{self.pid}/rl/trajectories")
        self.assertEqual(r_traj.status_code, 200)
        self.assertIsInstance(r_traj.json(), list)

        # 3. Export Dataset
        r_exp = self.client.post(f"/api/projects/{self.pid}/rl/export")
        self.assertEqual(r_exp.status_code, 200)
        exp_data = r_exp.json()
        self.assertEqual(exp_data["project_id"], self.pid)
        self.assertIn("export_file", exp_data)


if __name__ == "__main__":
    unittest.main()
