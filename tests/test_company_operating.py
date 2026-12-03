import os
import subprocess
import tempfile
import unittest
import uuid

from app.company_operating import bump_patch, status_report
from app.orchestrator import orchestrator
from app.storage import project_storage


class CompanyOperatingTests(unittest.TestCase):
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
            handle.write("# orders\n")
        return root

    def test_patch_bump_is_deterministic(self) -> None:
        self.assertEqual(bump_patch("v1.0.0"), "v1.0.1")
        self.assertEqual(bump_patch("v1.2"), "v1.2.1")
        with self.assertRaises(ValueError):
            bump_patch("1.0.0")

    def test_status_report_names_the_open_hotfix(self) -> None:
        report = status_report({
            "id": "billing",
            "name": "Billing",
            "delivery_scenario": "greenfield",
            "workflow": {"current_stage": 5, "gates": {"gate_1": {"name": "Gate 1", "status": "APPROVED"}}},
            "project_context": {
                "release_line": {"version": "v1.4.0", "channel": "hotfix", "open_hotfix_id": "HF-02"},
                "milestones": [{"id": "MS-01", "status": "PLANNED", "target": "2000-01-01"}],
                "tech_debt": [{"id": "DEBT-01", "status": "OPEN"}],
            },
        })
        self.assertEqual(report["headline"], "Đang vá nóng HF-02 trên v1.4.0.")
        self.assertEqual(report["overdue_milestones"], ["MS-01"])
        self.assertEqual(report["open_debt"], 1)
        self.assertIn("HF-02", report["markdown"])

    def test_hotfix_stays_on_the_release_line(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Hotfix Line " + uuid.uuid4().hex[:8],
            idea="Sản phẩm chạy dài và thỉnh thoảng cần vá sản xuất.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        opened = orchestrator.mutate_engagement(project["id"], "open_hotfix", {
            "title": "Sửa lệch số dư",
            "reason": "Khách thấy số dư âm sau đối soát.",
        })
        self.assertEqual(opened["context"]["release_line"]["channel"], "hotfix")
        self.assertEqual(opened["context"]["hotfixes"][0]["id"], "HF-01")
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "open_hotfix", {
                "title": "Vá thứ hai",
                "reason": "Chưa đóng vá trước.",
            })
        closed = orchestrator.mutate_engagement(project["id"], "close_hotfix", {
            "id": "HF-01",
            "resolution": "Đã chặn số dư âm và có test bảo vệ.",
        })
        self.assertEqual(closed["context"]["release_line"]["version"], "v1.0.1")
        self.assertEqual(closed["context"]["release_line"]["channel"], "main")
        self.assertEqual(project_storage.get_project(project["id"])["release_version"], "v1.0.1")
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "add_parity_check", {
                "behavior": "Không thuộc xây mới",
                "witness": "không dùng",
            })

    def test_migration_wave_waits_for_a_matching_behavior(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Parity Wave " + uuid.uuid4().hex[:8],
            idea="Đổi lát thanh toán mà giữ kết quả đơn hàng.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=self._repo(),
            delivery_scenario="migration",
        ))
        orchestrator.mutate_engagement(project["id"], "add_parity_check", {
            "behavior": "Đơn đã thanh toán trả tổng 10",
            "witness": "GET /orders/1 total",
            "wave_id": "WAVE-1",
        })
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "update_wave", {"id": "WAVE-1", "status": "DONE"})
        differed = orchestrator.mutate_engagement(project["id"], "record_parity", {
            "id": "PAR-01",
            "before": "10",
            "after": "9",
        })
        self.assertEqual(differed["context"]["parity_checks"][0]["verdict"], "DIFF")
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "update_wave", {"id": "WAVE-1", "status": "DONE"})
        matched = orchestrator.mutate_engagement(project["id"], "record_parity", {
            "id": "PAR-01",
            "before": "10",
            "after": "10",
        })
        self.assertEqual(matched["context"]["parity_checks"][0]["verdict"], "MATCH")
        done = orchestrator.mutate_engagement(project["id"], "update_wave", {"id": "WAVE-1", "status": "DONE"})
        wave = next(item for item in done["context"]["cutover_waves"] if item["id"] == "WAVE-1")
        self.assertEqual(wave["status"], "DONE")
        report = orchestrator.get_status_report(project["id"])
        self.assertEqual(report["open_parity"], 0)
        self.assertIn("Báo cáo tiến độ", done["markdown"])
