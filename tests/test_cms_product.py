import unittest
import uuid

from app.cms_product import contract_problems, i18n_problems
from app.orchestrator import orchestrator
from app.storage import project_storage


class CmsProductTests(unittest.TestCase):
    def setUp(self) -> None:
        self.created = []

    def tearDown(self) -> None:
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def _project(self):
        project = orchestrator.create_project(
            name="CMS " + uuid.uuid4().hex[:8],
            idea="Một CMS nhiều ngôn ngữ cho nội dung công ty.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        )
        self.created.append(project["id"])
        return project

    def test_blueprint_seeds_subsystems_contracts_locales_and_deferred_work(self) -> None:
        project = self._project()
        done = orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {
            "stacks": "php,typescript,python",
        })
        product = done["context"]["cms_product"]
        self.assertEqual(product["locales"], ["vi", "en"])
        self.assertEqual(product["stacks"], ["php", "typescript", "python"])
        self.assertEqual(product["commands"]["php"]["tests"], "vendor/bin/phpunit")
        self.assertEqual(product["commands"]["typescript"]["typecheck"], "npx tsc --noEmit")
        self.assertEqual(product["commands"]["python"]["lint"], "python -m compileall -q .")
        ids = {item["subsystem_id"] for item in project_storage.get_subsystems(project["id"])}
        self.assertIn("cms_content", ids)
        self.assertIn("cms_plugins", ids)
        self.assertIn("cms_i18n", ids)
        self.assertGreaterEqual(len(ids), 11)
        contracts = {item["contract_id"]: item for item in project_storage.get_contracts(project["id"])}
        self.assertEqual(contracts["CTR-CMS-HOOK"]["contract_type"], "HOOK")
        self.assertEqual(contracts["CTR-CMS-HOOK"]["consumer_subsystem"], "cms_plugins")
        self.assertEqual(contracts["CTR-CMS-REST"]["provider_subsystem"], "cms_rest")
        titles = [item["title"] for item in done["context"]["decisions"]]
        self.assertTrue(any("hook" in title for title in titles))
        deferred = [item["title"] for item in done["context"]["analysis_items"]]
        self.assertTrue(any("phpunit" in title for title in deferred))
        self.assertTrue(all(item["blocking"] is False for item in done["context"]["analysis_items"]))
        self.assertEqual(len(product["requirements"]), 9)
        self.assertTrue(product["requirements"][0]["acceptance"])
        with open(project["workspace_path"] + "/docs/CMS.md", encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("Phân hệ", text)
        self.assertIn("vi", text)
        report = orchestrator.get_status_report(project["id"])
        self.assertTrue(report["product_enabled"])
        self.assertFalse(report["product_ready"])
        self.assertIn("php:i18n", report["product_blockers"])

    def test_gates_pass_then_a_blank_translation_blocks_release(self) -> None:
        project = self._project()
        orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {"stacks": "php,python"})
        orchestrator.mutate_engagement(project["id"], "add_release_train", {
            "quarter": "2026-Q3", "scope": "CMS lõi", "freeze_date": "2026-08-01", "version": "v1.0.0",
        })
        with self.assertRaises(ValueError) as blocked:
            orchestrator.mutate_engagement(project["id"], "ship_release_train", {"id": "RT-01"})
        self.assertIn("Cổng sản phẩm", str(blocked.exception))
        ready = orchestrator.mutate_engagement(project["id"], "run_product_gates", {})
        gates = ready["context"]["cms_product"]["gates"]
        self.assertEqual(gates["python"]["i18n"], "PASS")
        self.assertEqual(gates["python"]["contracts"], "PASS")
        self.assertEqual(gates["python"]["tests"], "SKIPPED")
        self.assertIn("Không có file test", ready["context"]["cms_product"]["gate_details"]["python"]["tests"])
        self.assertNotIn("FAIL", gates["python"].values())
        shipped = orchestrator.mutate_engagement(project["id"], "ship_release_train", {"id": "RT-01"})
        self.assertEqual(shipped["context"]["release_trains"][0]["status"], "SHIPPED")
        orchestrator.mutate_engagement(project["id"], "set_locale_string", {
            "locale": "en", "key": "cms.publish", "value": "",
        })
        failed = orchestrator.mutate_engagement(project["id"], "run_product_gates", {})
        self.assertEqual(failed["context"]["cms_product"]["gates"]["php"]["i18n"], "FAIL")
        self.assertEqual(failed["context"]["cms_product"]["gates"]["python"]["contracts"], "PASS")
        report = orchestrator.get_status_report(project["id"])
        self.assertIn("php:i18n", report["product_blockers"])
        self.assertIn("en:cms.publish", " ".join(i18n_problems(failed["context"]["cms_product"])))

    def test_unknown_stack_and_a_broken_contract_are_rejected(self) -> None:
        project = self._project()
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {"stacks": "ruby"})
        orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {"stacks": "typescript"})
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "set_product_stacks", {"stacks": "php,golang"})
        product = project_storage.get_project(project["id"])["project_context"]["cms_product"]
        broken = [dict(item) for item in product["contracts"]]
        broken[0] = {**broken[0], "schema": {**broken[0]["schema"], "fixture": {"post_id": "p1"}}}
        problems = contract_problems(broken, product["locales"])
        self.assertTrue(any("locale" in item or "status" in item for item in problems))

    def test_a_developer_seat_cannot_apply_the_blueprint(self) -> None:
        project = self._project()
        orchestrator.mutate_engagement(project["id"], "add_team", {"name": "Core"}, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Fox", "role": "CTO",
        }, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Minh", "role": "DEV",
        }, actor="Fox (CTO)")
        with self.assertRaises(PermissionError) as denied:
            orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {
                "stacks": "php",
            }, actor="Minh (DEV)")
        self.assertIn("Từ chối phân quyền RBAC", str(denied.exception))
        orchestrator.mutate_engagement(project["id"], "apply_cms_blueprint", {"stacks": "php"}, actor="Fox (CTO)")
        self.assertEqual(
            project_storage.get_project(project["id"])["project_context"]["cms_product"]["stacks"],
            ["php"],
        )
