import os
import shutil
import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.orchestrator import orchestrator
from app.real_runner import real_runner
from app.storage import project_storage


class TestMonorepoTooling(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.pid = "test_monorepo_tooling_proj"
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        self.proj = orchestrator.create_project(
            name="Omni Monorepo Project",
            idea="Hệ thống logistics toàn quốc với quản lý đơn hàng và đội xe",
            privacy_mode=True
        )
        self.pid = self.proj["id"]

    def tearDown(self):
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        mono_path = os.path.join(real_runner.workspaces_dir, f"{self.pid}__monorepo")
        shutil.rmtree(mono_path, ignore_errors=True)

    def test_generate_monorepo_tooling_creates_all_manifests(self):
        subsystems = project_storage.get_subsystems(self.pid)
        self.assertGreaterEqual(len(subsystems), 1)

        res = orchestrator.setup_monorepo_tooling(self.pid)
        mono_root = res["monorepo_root"]
        self.assertTrue(os.path.isdir(mono_root))

        # 1. Verify .gitmodules
        gitmodules_path = os.path.join(mono_root, ".gitmodules")
        self.assertTrue(os.path.exists(gitmodules_path))
        with open(gitmodules_path, "r", encoding="utf-8") as f:
            content = f.read()
            for s in subsystems:
                sid = s["subsystem_id"]
                self.assertIn(f'[submodule "services/{sid}"]', content)
                self.assertIn(f"path = services/{sid}", content)

        # 2. Verify pyproject.toml
        pyproject_path = os.path.join(mono_root, "pyproject.toml")
        self.assertTrue(os.path.exists(pyproject_path))
        with open(pyproject_path, "r", encoding="utf-8") as f:
            content = f.read()
            self.assertIn("[tool.uv.workspace]", content)
            self.assertIn('members = ["services/*"]', content)

        # 3. Verify pnpm-workspace.yaml
        pnpm_path = os.path.join(mono_root, "pnpm-workspace.yaml")
        self.assertTrue(os.path.exists(pnpm_path))
        with open(pnpm_path, "r", encoding="utf-8") as f:
            content = f.read()
            self.assertIn("services/*", content)

        # 4. Verify Makefile
        makefile_path = os.path.join(mono_root, "Makefile")
        self.assertTrue(os.path.exists(makefile_path))
        with open(makefile_path, "r", encoding="utf-8") as f:
            content = f.read()
            self.assertIn("setup-submodules:", content)
            self.assertIn("git submodule update --init --recursive", content)

        # 5. Verify scripts/monorepo_sync.py
        sync_script = os.path.join(mono_root, "scripts", "monorepo_sync.py")
        self.assertTrue(os.path.exists(sync_script))

        # 6. Verify README.md
        readme_path = os.path.join(mono_root, "README.md")
        self.assertTrue(os.path.exists(readme_path))

    def test_monorepo_tooling_via_rest_api(self):
        resp = self.client.post(f"/api/projects/{self.pid}/repos/monorepo-tooling")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("monorepo_root", data)
        self.assertGreaterEqual(data["subsystems_linked"], 1)
        self.assertIn(".gitmodules", data["files"])
        self.assertIn("pyproject.toml", data["files"])


if __name__ == "__main__":
    unittest.main()
