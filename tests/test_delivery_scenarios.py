import inspect
import os
import subprocess
import tempfile
import unittest
import uuid

from app.delivery_scenarios import (
    engagement_brief,
    list_delivery_scenarios,
    resolve_delivery_scenario,
    summarize_source_repo,
)
from app.orchestrator import SDCOrchestrator, orchestrator
from app.storage import project_storage


class DeliveryScenarioTests(unittest.TestCase):
    def setUp(self) -> None:
        self.created = []

    def tearDown(self) -> None:
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def _track(self, project):
        self.created.append(project["id"])
        return project

    def _repo(self) -> str:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = folder.name
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as handle:
            handle.write("# billing\n")
        with open(os.path.join(root, "pyproject.toml"), "w", encoding="utf-8") as handle:
            handle.write("[project]\nname = 'billing'\n")
        with open(os.path.join(root, "billing.py"), "w", encoding="utf-8") as handle:
            handle.write("def charge():\n    return 1\n")
        return root

    def test_catalog_has_three_company_scenarios(self) -> None:
        catalog = list_delivery_scenarios()
        self.assertEqual([item["id"] for item in catalog], ["greenfield", "brownfield", "migration"])
        for item in catalog:
            self.assertEqual(len(item["stage_guidance"]), 9)
            self.assertTrue(item["use_when"])

    def test_resolve_infers_scenario_and_rejects_mismatched_repo(self) -> None:
        self.assertEqual(resolve_delivery_scenario("", has_repo=False), "greenfield")
        self.assertEqual(resolve_delivery_scenario("", has_repo=True), "brownfield")
        self.assertEqual(resolve_delivery_scenario("takeover", has_repo=True), "migration")
        with self.assertRaises(ValueError):
            resolve_delivery_scenario("waterfall", has_repo=False)
        with self.assertRaises(ValueError):
            resolve_delivery_scenario("greenfield", has_repo=True)
        with self.assertRaises(ValueError):
            resolve_delivery_scenario("migration", has_repo=False)

    def test_repo_summary_skips_symlinks_and_does_not_read_outside(self) -> None:
        root = self._repo()
        outside = tempfile.NamedTemporaryFile(delete=False)
        self.addCleanup(lambda: os.path.exists(outside.name) and os.remove(outside.name))
        outside.write(b"secret-token")
        outside.close()
        os.symlink(outside.name, os.path.join(root, "leak"))
        summary = summarize_source_repo(root)
        self.assertGreaterEqual(summary["file_count"], 3)
        self.assertIn("README.md", summary["markers"])
        self.assertIn("pyproject.toml", summary["markers"])
        self.assertNotIn("leak", summary["top_level"])
        self.assertNotIn("secret-token", str(summary))
        self.assertNotIn(outside.name, str(summary))

    def test_greenfield_seeds_roadmap_and_dossier(self) -> None:
        project = self._track(orchestrator.create_project(
            name="AISDO Greenfield Roadmap Probe",
            idea="Xây nền tảng đối soát mới trong 6 tháng, chưa có mã nguồn.",
            project_type="enterprise",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        self.assertEqual(project["delivery_scenario"], "greenfield")
        milestones = [item["id"] for item in project["project_context"]["milestones"]]
        self.assertEqual(milestones, ["MS-01", "MS-02", "MS-03", "MS-04"])
        self.assertEqual(project["project_context"]["decisions"][0]["status"], "ACCEPTED")
        dossier = os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "CONTEXT.md")
        register = os.path.join(project["workspace_path"], "docs", "00_DOCUMENT_REGISTER.md")
        self.assertTrue(os.path.isfile(dossier))
        with open(dossier, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("MS-04", text)
        self.assertIn("Xây mới dài hạn", text)
        with open(register, encoding="utf-8") as handle:
            self.assertIn("DOC-ENG", handle.read())
        brief = orchestrator.stage_engagement_brief(project, 1)
        self.assertIn("MS-01", brief)
        self.assertIn("Cách làm giai đoạn 1", brief)
        self.assertIn("stage_engagement_brief", inspect.getsource(SDCOrchestrator.run_stage))
        self.assertIn("stage_engagement_brief", inspect.getsource(SDCOrchestrator.revise_stage_with_feedback))

    def test_brownfield_records_baseline_and_onboarding(self) -> None:
        project = self._track(orchestrator.create_project(
            name="AISDO Brownfield Onboarding Probe",
            idea="Thêm đối soát phí trên hệ thống billing đang chạy.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=self._repo(),
            delivery_scenario="brownfield",
        ))
        context = project["project_context"]
        self.assertEqual(project["delivery_scenario"], "brownfield")
        self.assertIn("billing.py", context["baseline"]["imported_files"])
        self.assertEqual(context["onboarding"][0]["id"], "OB-01")
        self.assertEqual(context["onboarding"][0]["status"], "DONE")
        self.assertIn("README.md", context["baseline"]["summary"]["markers"])
        self.assertIn("OB-01", orchestrator.stage_engagement_brief(project, 4))
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "update_wave", {"id": "WAVE-0", "status": "DONE"})

    def test_omitted_scenario_with_repo_stays_brownfield(self) -> None:
        project = self._track(orchestrator.create_project(
            name="AISDO Implicit Brownfield Probe",
            idea="Tiếp tục phát triển repo hiện có.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=self._repo(),
        ))
        self.assertEqual(project["delivery_scenario"], "brownfield")

    def test_migration_seeds_waves_gaps_and_context_updates(self) -> None:
        project = self._track(orchestrator.create_project(
            name="AISDO Migration Cutover Probe",
            idea="Nhận hệ thống đơn hàng làm dở và chuyển sang Python từng lát.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=self._repo(),
            delivery_scenario="migration",
            source_stack="php-laravel",
            takeover_notes="Checkout đã chạy. Tồn kho còn dở.",
        ))
        context = project["project_context"]
        self.assertEqual([wave["id"] for wave in context["cutover_waves"]], ["WAVE-0", "WAVE-1", "WAVE-2", "WAVE-3"])
        self.assertEqual(context["assessment"]["source_stack"], "php-laravel")
        self.assertEqual(context["assessment"]["target_stack"], "python-fastapi")
        self.assertEqual(context["assessment"]["status"], "DRAFT")
        self.assertIn("WAVE-1", orchestrator.stage_engagement_brief(project, 3))

        updated = orchestrator.mutate_engagement(project["id"], "add_gap", {
            "title": "Chưa có kiểm thử checkout",
            "detail": "Đội trước không để lại test cho luồng thanh toán.",
            "severity": "P0",
        })
        self.assertEqual(updated["context"]["gaps"][0]["id"], "GAP-01")
        updated = orchestrator.mutate_engagement(project["id"], "add_debt", {
            "title": "Session PHP dính trong order",
            "detail": "Cắt chuyển phải giữ phiên đăng nhập cũ.",
            "severity": "P0",
        })
        updated = orchestrator.mutate_engagement(project["id"], "update_wave", {
            "id": "WAVE-0",
            "status": "IN_PROGRESS",
        })
        updated = orchestrator.mutate_engagement(project["id"], "set_assessment", {
            "summary": "Checkout đang chạy. Tồn kho chưa có chủ.",
            "status": "IN_REVIEW",
        })
        self.assertEqual(updated["context"]["cutover_waves"][0]["status"], "IN_PROGRESS")
        self.assertEqual(updated["context"]["assessment"]["status"], "IN_REVIEW")
        self.assertEqual(updated["context"]["tech_debt"][0]["id"], "DEBT-01")
        dossier = os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "CONTEXT.md")
        with open(dossier, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("GAP-01", text)
        self.assertIn("IN_PROGRESS", text)
        audit = project_storage.verify_audit_chain(project["id"])
        self.assertTrue(audit["valid"])

        greenfield = self._track(orchestrator.create_project(
            name="AISDO Greenfield Gap Reject Probe",
            idea="Sản phẩm mới.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(greenfield["id"], "add_gap", {"title": "Không thuộc kịch bản", "detail": "x"})

    def test_legacy_project_is_inferred_until_a_scenario_is_stored(self) -> None:
        project_id = "legacy_engagement_" + uuid.uuid4().hex[:12]
        self.created.append(project_id)
        project_storage.save_project({
            "id": project_id,
            "name": "Legacy",
            "idea": "Dự án cũ",
            "project_type": "enterprise",
            "status": "ACTIVE",
            "created_at": "2026-01-01T00:00:00",
            "updated_at": "2026-01-01T00:00:00",
            "stages": {},
            "audit_log": [],
        })
        view = orchestrator.get_engagement(project_id)
        self.assertTrue(view["inferred"])
        self.assertEqual(view["scenario"], "greenfield")
        stored = project_storage.get_project(project_id)
        self.assertEqual(engagement_brief(stored, 1), "")
        self.assertNotIn("delivery_scenario", stored)
