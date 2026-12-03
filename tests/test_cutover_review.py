import os
import subprocess
import tempfile
import unittest
import uuid

from fastapi.testclient import TestClient

from app.company_followups import plan_cutover
from app.main import app
from app.orchestrator import orchestrator
from app.real_runner import real_runner
from app.storage import project_storage


class CutoverReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        from app.main import _admin_token
        os.environ["AISDO_COOKIE_SECURE"] = "0"
        self.client = TestClient(app, base_url="http://127.0.0.1", headers={"Origin": "http://127.0.0.1"})
        login = self.client.post("/api/auth/login", json={"token": _admin_token})
        self.assertEqual(login.status_code, 200)
        self.created = []

    def tearDown(self) -> None:
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def _project(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = folder.name
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as handle:
            handle.write("# orders\n")
        project = orchestrator.create_project(
            name="Cutover Review " + uuid.uuid4().hex[:8],
            idea="Tách billing trước, inventory sau.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=root,
            delivery_scenario="migration",
        )
        self.created.append(project["id"])
        project_storage.save_subsystems(project["id"], [
            {"subsystem_id": "billing", "name": "Billing", "prefix": "BILL"},
            {"subsystem_id": "inventory", "name": "Inventory", "prefix": "INV"},
        ])
        return project

    def test_plan_accepts_selected_ids_and_wave_assignments(self) -> None:
        plan = plan_cutover(
            [{"id": "WAVE-0", "status": "PLANNED"}, {"id": "WAVE-1", "status": "PLANNED"}],
            [{"subsystem_id": "billing"}, {"subsystem_id": "inventory"}],
            [{"id": "DEC-02", "wave_id": "WAVE-0"}],
            selected_ids=["inventory"],
            wave_assignments={"inventory": "WAVE-0"},
        )
        self.assertEqual([item["subsystem_id"] for item in plan], ["inventory"])
        self.assertEqual(plan[0]["wave_id"], "WAVE-0")
        self.assertEqual(plan[0]["ticket_ids"], ["DEC-02"])
        self.assertEqual(plan_cutover(
            [{"id": "WAVE-0", "status": "PLANNED"}],
            [{"subsystem_id": "billing"}],
            [],
            selected_ids=[],
        ), [])

    def test_materialize_requires_confirm_and_only_splits_the_selection(self) -> None:
        project = self._project()
        with self.assertRaises(ValueError):
            orchestrator.review_cutover(project["id"], subsystem_ids=["billing"], materialize=True, confirm=False)
        with self.assertRaises(ValueError):
            orchestrator.review_cutover(project["id"], subsystem_ids=[], materialize=True, confirm=True)
        with self.assertRaises(ValueError):
            orchestrator.review_cutover(project["id"], subsystem_ids=["missing"], materialize=True, confirm=True)
        preview = orchestrator.review_cutover(
            project["id"],
            subsystem_ids=["billing"],
            wave_assignments={"billing": "WAVE-2"},
            materialize=False,
        )
        self.assertFalse(preview["materialized"])
        self.assertEqual(preview["plan"][0]["wave_id"], "WAVE-2")
        self.assertIn("README.md", preview["preview"][0]["paths"])
        root = real_runner.get_multirepo_root(project["id"])
        self.assertFalse(os.path.isdir(os.path.join(root, "billing")))
        done = orchestrator.review_cutover(
            project["id"],
            subsystem_ids=["billing"],
            wave_assignments={"billing": "WAVE-2"},
            materialize=True,
            confirm=True,
        )
        self.assertTrue(done["materialized"])
        self.assertTrue(os.path.isdir(os.path.join(root, "billing")))
        self.assertFalse(os.path.isdir(os.path.join(root, "inventory")))
        again = orchestrator.review_cutover(
            project["id"],
            subsystem_ids=["billing"],
            wave_assignments={"billing": "WAVE-2"},
        )
        self.assertEqual(done["plan"], again["plan"])

    def test_api_accepts_the_selected_subsystem_list(self) -> None:
        project = self._project()
        denied = self.client.post(
            f"/api/projects/{project['id']}/cutover",
            json={"subsystem_ids": ["billing", "inventory"], "materialize": True, "confirm": False},
        )
        self.assertEqual(denied.status_code, 400)
        accepted = self.client.post(
            f"/api/projects/{project['id']}/cutover",
            json={
                "subsystem_ids": ["inventory"],
                "wave_assignments": {"inventory": "WAVE-1"},
                "materialize": True,
                "confirm": True,
            },
        )
        self.assertEqual(accepted.status_code, 200)
        body = accepted.json()
        self.assertTrue(body["materialized"])
        self.assertEqual(body["plan"][0]["subsystem_id"], "inventory")
        root = real_runner.get_multirepo_root(project["id"])
        self.assertTrue(os.path.isdir(os.path.join(root, "inventory")))
        self.assertFalse(os.path.isdir(os.path.join(root, "billing")))
