import asyncio
import json
import os
import shutil
import unittest
import uuid
from unittest.mock import patch

from app.cms_product import evaluate_gates
from app.engines.base import EngineInput, EngineKind
from app.engines.router import engine_router
from app.orchestrator import orchestrator
from app.storage import project_storage


class EngineAndGateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.created = []
        engine = engine_router.engines[EngineKind.OPENAI_COMPAT]
        self._openai = (engine.base_url, engine.api_key, engine.default_model, engine.configuration_error)

    def tearDown(self) -> None:
        engine = engine_router.engines[EngineKind.OPENAI_COMPAT]
        engine.base_url, engine.api_key, engine.default_model, engine.configuration_error = self._openai
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def test_fake_engine_answers_without_touching_the_network(self) -> None:
        def explode(*_args, **_kwargs):
            raise AssertionError("engine giả không được mở mạng")

        with patch.dict(os.environ, {"AISDO_AI_ENGINE": "fake"}, clear=False):
            with patch("httpx.AsyncClient", side_effect=explode):
                status = engine_router.get_status()
                output = asyncio.run(engine_router.dispatch(EngineInput(
                    prompt_or_command="Viết hồ sơ giai đoạn 1 cho CMS.",
                    system_context="",
                )))
        self.assertEqual(status["active_engine"], "fake")
        self.assertTrue(status["ready"])
        self.assertEqual(status["missing"], [])
        self.assertIn("không gọi mạng", status["message"])
        self.assertEqual(output.exit_code, 0)
        self.assertIn("## 1.", output.stdout_content)
        self.assertNotIn("sk-", json.dumps(status))

    def test_openai_status_names_missing_settings_and_hides_the_key(self) -> None:
        with patch.dict(os.environ, {
            "AISDO_AI_ENGINE": "openai_compat",
            "AISDO_OPENAI_BASE_URL": "https://example.test/v1",
            "AISDO_OPENAI_MODEL": "demo-model",
            "AISDO_OPENAI_API_KEY": "sk-test-secret",
        }, clear=False):
            status = engine_router.get_status()
        blob = json.dumps(status)
        self.assertEqual(status["active_engine"], "openai_compat")
        self.assertTrue(status["ready"])
        self.assertNotIn("sk-test-secret", blob)
        self.assertTrue(status["config"]["openai_compat"]["api_key_configured"])
        self.assertEqual(status["config"]["openai_compat"]["api_key"], "")
        with patch.dict(os.environ, {
            "AISDO_AI_ENGINE": "openai_compat",
            "AISDO_OPENAI_BASE_URL": "",
            "AISDO_OPENAI_MODEL": "",
            "AISDO_OPENAI_API_KEY": "",
            "OPENAI_BASE_URL": "",
            "OPENAI_MODEL": "",
            "OPENAI_API_KEY": "",
        }, clear=False):
            # An empty override must not erase a previously saved local URL.
            bare = engine_router.describe()
        self.assertIn(bare["kind"], {EngineKind.OPENAI_COMPAT, EngineKind.ANTIGRAVITY})

    def test_stage_one_runs_on_the_fake_engine(self) -> None:
        with patch.dict(os.environ, {"AISDO_AI_ENGINE": "fake"}, clear=False):
            project = orchestrator.create_project(
                name="Engine CMS " + uuid.uuid4().hex[:8],
                idea="Xây dựng một CMS kiểu WordPress, đa ngôn ngữ vi/en.",
                privacy_mode=False,
                tech_stack="python-fastapi",
                delivery_scenario="greenfield",
            )
            self.created.append(project["id"])
            asyncio.run(orchestrator.run_stage(project["id"], 1))
        saved = project_storage.get_project(project["id"])
        stage = saved["stages"]["1"]
        self.assertEqual(stage["status"], "COMPLETED")
        self.assertIn("INPUT-001", stage["content"])
        self.assertFalse(stage.get("needs_execution"))

    def test_python_gate_runs_the_cms_demo_and_skips_missing_phpunit(self) -> None:
        project = orchestrator.create_project(
            name="Gate CMS " + uuid.uuid4().hex[:8],
            idea="CMS có test Python.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        )
        self.created.append(project["id"])
        orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {"stacks": "php,typescript,python"})
        workspace = project["workspace_path"]
        demo = os.path.join(os.path.dirname(os.path.dirname(__file__)), "examples", "cms-demo", "code")
        shutil.copytree(os.path.join(demo, "cms"), os.path.join(workspace, "cms"), dirs_exist_ok=True)
        shutil.copytree(os.path.join(demo, "tests"), os.path.join(workspace, "tests"), dirs_exist_ok=True)
        product = project_storage.get_project(project["id"])["project_context"]["cms_product"]
        gates, details = evaluate_gates(product, workspace)
        self.assertEqual(gates["python"]["tests"], "PASS")
        self.assertTrue("pytest" in details["python"]["tests"] or "unittest" in details["python"]["tests"])
        self.assertEqual(gates["php"]["tests"], "SKIPPED")
        self.assertTrue(details["php"]["tests"])
        self.assertEqual(gates["typescript"]["typecheck"], "SKIPPED")
        self.assertTrue(details["typescript"]["typecheck"])
        self.assertEqual(gates["typescript"]["lint"], "SKIPPED")
        self.assertTrue(details["typescript"]["lint"])
