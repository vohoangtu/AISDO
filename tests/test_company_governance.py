import os
import subprocess
import tempfile
import unittest
import uuid

from app.company_access import authorize_gate
from app.orchestrator import orchestrator
from app.storage import project_storage


class CompanyGovernanceTests(unittest.TestCase):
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

    def test_empty_team_keeps_the_three_gate_roles(self) -> None:
        project = {"project_context": {}}
        self.assertEqual(authorize_gate(project, "Fox", "CTO", {"CTO", "PM"}), "CTO")
        with self.assertRaises(PermissionError) as caught:
            authorize_gate(project, "Alex", "DEV", {"CTO"})
        self.assertIn("Từ chối phân quyền RBAC", str(caught.exception))

    def test_registered_seat_must_match_the_gate(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Team Gate " + uuid.uuid4().hex[:8],
            idea="Dự án dài hạn có nhiều ghế.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        orchestrator.mutate_engagement(project["id"], "add_team", {"name": "Core"}, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Fox", "role": "CTO",
        }, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Lan", "role": "PM",
        }, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Minh", "role": "DEV", "subsystem_id": "billing",
        }, actor="Fox (CTO)")
        loaded = project_storage.get_project(project["id"])
        self.assertEqual(authorize_gate(loaded, "Lan", "PM", {"CTO", "PM"}), "PM")
        with self.assertRaises(PermissionError):
            authorize_gate(loaded, "Lan", "CTO", {"CTO", "PM"})
        with self.assertRaises(PermissionError):
            authorize_gate(loaded, "Minh", "DEV", {"CTO"})
        with self.assertRaises(PermissionError):
            orchestrator.mutate_engagement(project["id"], "add_team", {"name": "Khác"}, actor="Lan (PM)")

    def test_overdue_risk_is_separate_from_debt_and_shown_on_the_report(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Risk Ledger " + uuid.uuid4().hex[:8],
            idea="Theo dõi rủi ro riêng.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        orchestrator.mutate_engagement(project["id"], "add_risk", {
            "title": "Mất chủ sở hữu dữ liệu",
            "probability": "HIGH",
            "impact": "HIGH",
            "owner": "Lan",
            "review_date": "2000-01-01",
            "mitigation": "Chốt chủ trước Gate 1.",
        })
        report = orchestrator.get_status_report(project["id"])
        self.assertEqual(report["overdue_risks"], ["RISK-01"])
        self.assertEqual(report["open_debt"], 0)
        self.assertIn("quá hạn rà", report["headline"])
        self.assertEqual(project_storage.get_project(project["id"])["project_context"].get("tech_debt"), [])

    def test_greenfield_train_freezes_scope_and_waits_for_the_hotfix(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Quarter Train " + uuid.uuid4().hex[:8],
            idea="Phát hành theo quý.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        orchestrator.mutate_engagement(project["id"], "add_release_train", {
            "quarter": "2026-Q2",
            "scope": "Lát thanh toán",
            "freeze_date": "2026-05-01",
            "version": "v1.2.0",
        })
        orchestrator.mutate_engagement(project["id"], "update_release_scope", {
            "id": "RT-01", "scope": "Lát thanh toán và đối soát",
        })
        orchestrator.mutate_engagement(project["id"], "freeze_release_train", {"id": "RT-01"})
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "update_release_scope", {
                "id": "RT-01", "scope": "Thêm tồn kho",
            })
        opened = orchestrator.mutate_engagement(project["id"], "open_hotfix", {
            "title": "Sửa số âm",
            "reason": "Sản xuất lệch.",
        })
        self.assertEqual(opened["context"]["release_trains"][0]["hotfix_ids"], ["HF-01"])
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "ship_release_train", {"id": "RT-01"})
        orchestrator.mutate_engagement(project["id"], "close_hotfix", {
            "id": "HF-01", "resolution": "Đã vá và có test.",
        })
        shipped = orchestrator.mutate_engagement(project["id"], "ship_release_train", {"id": "RT-01"})
        self.assertEqual(shipped["context"]["release_trains"][0]["status"], "SHIPPED")
        self.assertEqual(shipped["context"]["release_line"]["version"], "v1.2.0")

    def test_closing_migration_writes_the_handover_pack(self) -> None:
        project = self._track(orchestrator.create_project(
            name="Handover Pack " + uuid.uuid4().hex[:8],
            idea="Bàn giao lát đơn hàng cho đội mới.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=self._repo(),
            delivery_scenario="migration",
            source_stack="php-laravel",
            takeover_notes="Checkout đang chạy.",
        ))
        orchestrator.mutate_engagement(project["id"], "add_risk", {
            "title": "Mất phiên đăng nhập cũ",
            "owner": "Minh",
            "review_date": "2099-01-01",
            "mitigation": "Giữ cookie song song một wave.",
        })
        done = orchestrator.mutate_engagement(project["id"], "close_takeover", {})
        self.assertEqual(done["context"]["assessment"]["status"], "CLOSED")
        path = os.path.join(project["workspace_path"], "docs", "ENGAGEMENT", "HANDOVER.md")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("GÓI BÀN GIAO", text)
        self.assertIn("Quyết định", text)
        self.assertIn("Mất phiên đăng nhập cũ", text)
        self.assertIn("Checkout đang chạy.", text)
        self.assertIn("php-laravel", text)

    def test_api_blocks_a_member_who_cannot_edit_the_team(self) -> None:
        from tests.aisdo_client import open_client
        project = self._track(orchestrator.create_project(
            name="Team API " + uuid.uuid4().hex[:8],
            idea="Cổng API kiểm tra ghế.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))
        client = open_client()
        base = "/api/projects/" + project["id"]
        created = client.post(base + "/engagement", json={
            "action": "add_team", "payload": {"name": "Core"}, "actor": "Fox (CTO)",
        })
        self.assertEqual(created.status_code, 200, created.text)
        seated = client.post(base + "/engagement", json={
            "action": "add_team_member",
            "payload": {"team_id": "TEAM-01", "name": "Lan", "role": "PM"},
            "actor": "Fox (CTO)",
        })
        self.assertEqual(seated.status_code, 200, seated.text)
        denied = client.post(base + "/engagement", json={
            "action": "add_team", "payload": {"name": "Khác"}, "actor": "Lan (PM)",
        })
        self.assertEqual(denied.status_code, 403)
        self.assertIn("Từ chối phân quyền RBAC", denied.text)
        risk = client.post(base + "/engagement", json={
            "action": "add_risk",
            "payload": {
                "title": "Trễ hợp đồng",
                "owner": "Lan",
                "review_date": "2000-01-01",
                "mitigation": "Chốt lại phạm vi.",
            },
            "actor": "Lan (PM)",
        })
        self.assertEqual(risk.status_code, 200, risk.text)
        report = client.get(base + "/status-report")
        self.assertEqual(report.status_code, 200, report.text)
        self.assertEqual(report.json()["overdue_risks"], ["RISK-01"])
