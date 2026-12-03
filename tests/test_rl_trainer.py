import os
import shutil
import tempfile
import unittest
import asyncio
import uuid

from app.storage import project_storage
from app.trajectory_exporter import trajectory_exporter
from app.rl_trainer import rl_trainer_engine
from tests.aisdo_client import open_client


class TestRLTrainerEngine(unittest.TestCase):
    def setUp(self):
        self.client = open_client()
        self.test_dir = tempfile.mkdtemp(prefix="test_rl_trainer_")
        self.old_dir = rl_trainer_engine.base_dir
        self.old_exp_dir = trajectory_exporter.base_dir

        rl_trainer_engine.base_dir = self.test_dir
        trajectory_exporter.base_dir = self.test_dir
        rl_trainer_engine._jobs.clear()

        # Seed sample project and trajectories
        self.proj_id = "proj_rl_" + uuid.uuid4().hex[:12]
        project_storage.save_project({
            "id": self.proj_id,
            "name": "RL Finetune Test Project",
            "idea": "AI Agent self-evolution via DPO loop",
            "project_type": "enterprise"
        }, sync_json=False)

        # Record 1 optimal trajectory
        trajectory_exporter.record_trajectory(
            project_id=self.proj_id,
            task={"task_id": "TSK-OPT-01", "module_name": "vault/auth", "subsystem_id": "security"},
            prompt="Viết module xác thực bảo mật",
            generated_source="class VaultAuth:\n    def verify(self): return True\n",
            generated_test="import unittest\nclass TestVaultAuth(unittest.TestCase): pass\n",
            reward_breakdown={"total_reward": 0.96, "verdict": "OPTIMAL", "components": {"unit_test": 1.0}}
        )

        # Record 1 suboptimal trajectory
        trajectory_exporter.record_trajectory(
            project_id=self.proj_id,
            task={"task_id": "TSK-OPT-01", "module_name": "vault/auth", "subsystem_id": "security"},
            prompt="Viết module xác thực bảo mật",
            generated_source="class VaultAuth:\n    def verify(self): return False\n",
            generated_test="import unittest\nclass TestVaultAuth(unittest.TestCase): pass\n",
            reward_breakdown={"total_reward": 0.42, "verdict": "SUBOPTIMAL", "components": {"unit_test": 0.0}}
        )

    def tearDown(self):
        rl_trainer_engine.base_dir = self.old_dir
        trajectory_exporter.base_dir = self.old_exp_dir
        project_storage.delete_project(self.proj_id)
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_format_dpo_preference_dataset(self):
        """Verifies extracting and formatting DPO contrastive pairs (chosen vs. rejected)."""
        pairs = rl_trainer_engine.format_dpo_preference_dataset(self.proj_id)
        self.assertGreaterEqual(len(pairs), 1)
        first = pairs[0]
        self.assertIn("prompt", first)
        self.assertIn("chosen", first)
        self.assertIn("rejected", first)
        self.assertGreater(first["reward_chosen"], first["reward_rejected"])
        self.assertGreater(first["margin"], 0.0)

    def test_02_trigger_and_complete_training_loop(self):
        """Verifies running the simulated active RL training loop producing an adapter checkpoint."""
        import time
        res = asyncio.run(rl_trainer_engine.trigger_training_job(
            project_id=self.proj_id,
            total_epochs=2,
            learning_rate=5e-5,
            target_adapter_name="adapter_test_v1"
        ))
        self.assertTrue(res["success"])
        self.assertIn("job", res)

        # Wait until completed
        status = rl_trainer_engine.get_trainer_status(self.proj_id)
        for _ in range(60):
            if status["job"]["status"] == "COMPLETED":
                break
            time.sleep(0.05)
            status = rl_trainer_engine.get_trainer_status(self.proj_id)

        self.assertEqual(status["job"]["status"], "COMPLETED")
        self.assertEqual(status["job"]["progress_percent"], 100)
        self.assertLess(status["job"]["loss"], 0.5)

        # Verify created checkpoint
        ckpts = rl_trainer_engine.list_checkpoints(self.proj_id)
        self.assertEqual(len(ckpts), 1)
        self.assertEqual(ckpts[0]["adapter_id"], "adapter_test_v1")
        self.assertEqual(ckpts[0]["architecture"], "LoRA / DPO Alignment")

    def test_03_adapter_registration_and_activation(self):
        """Verifies managing and activating model adapters."""
        rl_trainer_engine.create_adapter_checkpoint(
            project_id=self.proj_id,
            adapter_name="adapter_sprint_v1.0",
            epoch=3,
            final_loss=0.065,
            reward_margin=0.82,
            dpo_samples=10
        )
        rl_trainer_engine.activate_adapter(self.proj_id, "adapter_sprint_v1.0")

        active = rl_trainer_engine.get_active_adapter(self.proj_id)
        self.assertEqual(active["adapter_id"], "adapter_sprint_v1.0")

        ckpts = rl_trainer_engine.list_checkpoints(self.proj_id)
        active_ckpt = next((c for c in ckpts if c["adapter_id"] == "adapter_sprint_v1.0"), None)
        self.assertIsNotNone(active_ckpt)
        self.assertTrue(active_ckpt["is_active"])

    def test_04_api_endpoints(self):
        """Verifies REST endpoints for status, trigger, and activation."""
        rl_trainer_engine._jobs.clear()
        # 1. Status
        res = self.client.get(f"/api/projects/{self.proj_id}/rl-trainer/status")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("buffer", data)
        self.assertIn("job", data)
        self.assertIn("checkpoints", data)

        # 2. Trigger
        res_trig = self.client.post(f"/api/projects/{self.proj_id}/rl-trainer/trigger", json={
            "epochs": 1,
            "learning_rate": 0.0001,
            "adapter_name": "adapter_api_v1"
        })
        self.assertEqual(res_trig.status_code, 200)
        self.assertTrue(res_trig.json()["success"])

        # 3. Activate
        res_act = self.client.post(f"/api/projects/{self.proj_id}/rl-trainer/activate-adapter", json={
            "adapter_id": "adapter_api_v1"
        })
        self.assertEqual(res_act.status_code, 200)
        self.assertEqual(res_act.json()["adapter_id"], "adapter_api_v1")


if __name__ == "__main__":
    unittest.main()
