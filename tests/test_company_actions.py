import unittest
import uuid

from app.company_operating import portfolio_report
from app.orchestrator import orchestrator
from app.storage import project_storage


class CompanyActionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.created = []

    def tearDown(self) -> None:
        for project_id in self.created:
            if project_storage.get_project(project_id):
                orchestrator.delete_project(project_id)

    def _track(self, project):
        self.created.append(project["id"])
        return project

    def _greenfield(self, label: str):
        return self._track(orchestrator.create_project(
            name=label + " " + uuid.uuid4().hex[:8],
            idea="Dự án dài hạn cho vòng vận hành.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))

    def _seat(self, project_id: str, name: str, role: str, subsystem_id: str = "") -> None:
        orchestrator.mutate_engagement(project_id, "add_team", {"name": "Core"}, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project_id, "add_team_member", {
            "team_id": "TEAM-01", "name": "Fox", "role": "CTO",
        }, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project_id, "add_team_member", {
            "team_id": "TEAM-01", "name": name, "role": role, "subsystem_id": subsystem_id,
        }, actor="Fox (CTO)")

    def test_actions_stay_open_until_someone_is_seated(self) -> None:
        project = self._greenfield("Open Actions")
        opened = orchestrator.mutate_engagement(project["id"], "open_hotfix", {
            "title": "Sửa số âm", "reason": "Sản xuất lệch.",
        }, actor="Alex (DEV)")
        self.assertEqual(opened["context"]["release_line"]["channel"], "hotfix")

    def test_seated_roles_split_hotfix_decisions_and_scope(self) -> None:
        project = self._greenfield("Seated Actions")
        self._seat(project["id"], "Ops", "OPS")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Lan", "role": "PM",
        }, actor="Fox (CTO)")
        orchestrator.mutate_engagement(project["id"], "add_team_member", {
            "team_id": "TEAM-01", "name": "Bob", "role": "ARCHITECT",
        }, actor="Fox (CTO)")
        opened = orchestrator.mutate_engagement(project["id"], "open_hotfix", {
            "title": "Sửa số âm", "reason": "Sản xuất lệch.",
        }, actor="Ops (OPS)")
        self.assertEqual(opened["context"]["hotfixes"][0]["status"], "OPEN")
        with self.assertRaises(PermissionError) as denied:
            orchestrator.mutate_engagement(project["id"], "close_hotfix", {
                "id": "HF-01", "resolution": "Đã vá.",
            }, actor="Lan (PM)")
        self.assertIn("Từ chối phân quyền RBAC", str(denied.exception))
        decision = orchestrator.mutate_engagement(project["id"], "add_decision", {
            "title": "Giữ PostgreSQL",
            "decision": "Dữ liệu giao dịch ở lại đến hết quý.",
            "status": "ACCEPTED",
        }, actor="Bob (ARCHITECT)")
        self.assertTrue(any(item["title"] == "Giữ PostgreSQL" for item in decision["context"]["decisions"]))
        with self.assertRaises(PermissionError):
            orchestrator.mutate_engagement(project["id"], "add_decision", {
                "title": "Đổi database",
                "decision": "Chuyển sang kho khác.",
            }, actor="Ops (OPS)")
        orchestrator.mutate_engagement(project["id"], "add_release_train", {
            "quarter": "2026-Q3", "scope": "Lát đối soát", "freeze_date": "2026-08-01", "version": "v1.3.0",
        }, actor="Lan (PM)")
        with self.assertRaises(PermissionError):
            orchestrator.mutate_engagement(project["id"], "update_release_scope", {
                "id": "RT-01", "scope": "Thêm tồn kho",
            }, actor="Ops (OPS)")

    def test_subsystem_seat_cannot_ship_the_train(self) -> None:
        project = self._greenfield("Subsystem Ship")
        self._seat(project["id"], "Minh", "PM", subsystem_id="billing")
        orchestrator.mutate_engagement(project["id"], "add_release_train", {
            "quarter": "2026-Q4", "scope": "Lát thanh toán", "freeze_date": "2026-11-01", "version": "v1.4.0",
        }, actor="Fox (CTO)")
        with self.assertRaises(PermissionError) as denied:
            orchestrator.mutate_engagement(project["id"], "ship_release_train", {"id": "RT-01"}, actor="Minh (PM)")
        self.assertIn("phân hệ billing", str(denied.exception))

    def test_train_binds_milestones_until_freeze(self) -> None:
        project = self._greenfield("Bound Train")
        orchestrator.mutate_engagement(project["id"], "add_release_train", {
            "quarter": "2026-Q2", "scope": "Lát đầu", "freeze_date": "2000-01-01", "version": "v1.2.0",
        })
        bound = orchestrator.mutate_engagement(project["id"], "bind_release_train", {
            "id": "RT-01", "milestone_ids": "MS-01, MS-02, MS-01",
        })
        self.assertEqual(bound["context"]["release_trains"][0]["milestone_ids"], ["MS-01", "MS-02"])
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "bind_release_train", {
                "id": "RT-01", "milestone_ids": "MS-99",
            })
        before = orchestrator.get_status_report(project["id"])
        self.assertEqual(before["overdue_freezes"], ["RT-01"])
        orchestrator.mutate_engagement(project["id"], "freeze_release_train", {"id": "RT-01"})
        with self.assertRaises(ValueError):
            orchestrator.mutate_engagement(project["id"], "bind_release_train", {
                "id": "RT-01", "milestone_ids": "MS-03",
            })
        report = orchestrator.get_status_report(project["id"])
        self.assertEqual(report["next_train"]["status"], "FROZEN")
        self.assertEqual(report["next_train"]["milestone_ids"], ["MS-01", "MS-02"])
        self.assertEqual(report["overdue_freezes"], [])
        self.assertIn("MS-01", report["markdown"])

    def test_portfolio_names_overdue_risks_and_freezes(self) -> None:
        risky = self._greenfield("Rủi ro sổ")
        train = self._greenfield("Lịch trễ")
        orchestrator.mutate_engagement(risky["id"], "add_risk", {
            "title": "Mất chủ dữ liệu",
            "owner": "Lan",
            "review_date": "2000-01-01",
            "mitigation": "Chốt chủ.",
        })
        orchestrator.mutate_engagement(train["id"], "add_release_train", {
            "quarter": "2026-Q1", "scope": "Lát đầu", "freeze_date": "2000-01-01", "version": "v1.1.0",
        })
        page = portfolio_report([
            project_storage.get_project(risky["id"]),
            project_storage.get_project(train["id"]),
        ])
        self.assertEqual(page["needs_attention"], 2)
        by_id = {row["project_id"]: row for row in page["projects"]}
        self.assertEqual(by_id[risky["id"]]["overdue_risks"], ["RISK-01"])
        self.assertEqual(by_id[train["id"]]["overdue_freezes"], ["RT-01"])
        self.assertIn("Toàn công ty", page["markdown"])
        from tests.aisdo_client import open_client
        client = open_client()
        response = client.get("/api/portfolio")
        self.assertEqual(response.status_code, 200, response.text)
        listed = {row["project_id"]: row for row in response.json()["projects"]}
        self.assertIn(risky["id"], listed)
        self.assertEqual(listed[risky["id"]]["overdue_risks"], ["RISK-01"])
        self.assertTrue(listed[train["id"]]["needs_attention"])
