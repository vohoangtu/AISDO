import os
import subprocess
import tempfile
import unittest
import uuid

from app.company_operating import portfolio_report
from app.orchestrator import orchestrator
from app.storage import project_storage


class AnalysisBoardTests(unittest.TestCase):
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
            idea="Lát thanh toán cho đội nội bộ.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            delivery_scenario="greenfield",
        ))

    def _repo(self) -> str:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = folder.name
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        with open(os.path.join(root, "README.md"), "w", encoding="utf-8") as handle:
            handle.write("# orders\n")
        return root

    def test_greenfield_board_blocks_on_the_unregistered_risk_and_open_decision(self) -> None:
        project = self._greenfield("Bảng xanh")
        board = orchestrator_board(project["id"])
        self.assertFalse(board["readiness"]["ready_for_code"])
        ids = {item["id"] for item in board["readiness"]["blockers"]}
        self.assertIn("LEDGER-RISK", ids)
        self.assertTrue(any(item["kind"] == "decision" for item in board["readiness"]["blockers"]))
        stages = {row["stage"] for row in board["matrix"]}
        self.assertEqual(stages, {"1", "2", "3", "4", "discovery"})
        self.assertIn("requirement", board["matrix"][1]["cells"])
        report = orchestrator.get_status_report(project["id"])
        self.assertFalse(report["analysis_ready"])
        self.assertIn("LEDGER-RISK", report["analysis_blockers"])
        self.assertIn("Chưa sẵn sàng vào code", report["headline"])
        self.assertIn("Việc chặn trước code", report["markdown"])

    def test_registering_a_risk_and_accepting_the_decision_clears_those_blockers(self) -> None:
        project = self._greenfield("Gỡ chặn")
        before = orchestrator_board(project["id"])
        decision_id = next(item["id"] for item in before["readiness"]["blockers"] if item["kind"] == "decision")
        orchestrator.mutate_engagement(project["id"], "add_risk", {
            "title": "Trượt phạm vi",
            "owner": "Lan",
            "review_date": "2099-01-01",
            "mitigation": "Khóa REQ ở Gate 1.",
            "probability": "MEDIUM",
            "impact": "MEDIUM",
        })
        orchestrator.mutate_engagement(project["id"], "resolve_analysis_item", {
            "id": decision_id,
            "resolution": "Lát đầu là đăng ký và tra cứu một thực thể.",
        })
        after = orchestrator_board(project["id"])
        ids = {item["id"] for item in after["readiness"]["blockers"]}
        self.assertNotIn("LEDGER-RISK", ids)
        self.assertNotIn(decision_id, ids)
        self.assertTrue(after["readiness"]["ready_for_code"])

    def test_roles_limit_who_can_add_and_answer(self) -> None:
        folder = self._repo()
        project = self._track(orchestrator.create_project(
            name="Hỏi đáp " + uuid.uuid4().hex[:8],
            idea="Thêm một báo cáo trên mã đang chạy.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=folder,
            delivery_scenario="brownfield",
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
        with self.assertRaises(PermissionError) as denied:
            orchestrator.mutate_engagement(project["id"], "add_analysis_item", {
                "stage": "2", "kind": "question", "title": "Ai giữ số liệu?", "severity": "P1", "blocking": "true",
            }, actor="Minh (DEV)")
        self.assertIn("Từ chối phân quyền RBAC", str(denied.exception))
        added = orchestrator.mutate_engagement(project["id"], "add_analysis_item", {
            "stage": "2", "kind": "question", "title": "Ai giữ số liệu?", "severity": "P1", "blocking": "true",
        }, actor="Lan (PM)")
        self.assertEqual(added["context"]["analysis_items"][0]["id"], "AN-01")
        orchestrator.mutate_engagement(project["id"], "assign_analysis_item", {
            "id": "Q-01", "owner_role": "PM",
        }, actor="Lan (PM)")
        answered = orchestrator.mutate_engagement(project["id"], "resolve_analysis_item", {
            "id": "Q-01", "resolution": "Giữ nguyên hành vi tính phí hiện tại.",
        }, actor="Lan (PM)")
        question = next(item for item in answered["context"]["open_questions"] if item["id"] == "Q-01")
        self.assertEqual(question["status"], "ANSWERED")
        self.assertIn("tính phí", question["answer"])
        with self.assertRaises(PermissionError):
            orchestrator.mutate_engagement(project["id"], "resolve_analysis_item", {
                "id": "Q-02", "resolution": "pytest",
            }, actor="Minh (DEV)")

    def test_missing_acceptance_and_a_dangling_dependency_block_planning(self) -> None:
        project = self._greenfield("Kế hoạch")
        tasks = project_storage.get_wbs_tasks(project["id"])
        target = next(task for task in tasks if task["task_id"] == "TSK-05")
        target["acceptance_criteria"] = ""
        target["depends_on"] = "TSK-99"
        project_storage.save_wbs_tasks(project["id"], [target])
        # The upsert keeps a non-empty dependency, so write the dangling id directly.
        with project_storage._get_conn() as conn:
            conn.execute(
                "UPDATE wbs_tasks SET acceptance_criteria = '', depends_on = 'TSK-99' WHERE project_id = ? AND task_id = ?",
                (project["id"], "TSK-05"),
            )
        board = orchestrator_board(project["id"])
        ids = {item["id"] for item in board["items"] if item["status"] in {"OPEN", "ASSIGNED"}}
        self.assertIn("TSK-05", ids)
        self.assertIn("DEP-TSK-05", ids)
        orchestrator.mutate_engagement(project["id"], "resolve_analysis_item", {
            "id": "TSK-05", "resolution": "API trả 400 khi thiếu trường bắt buộc.",
        })
        orchestrator.mutate_engagement(project["id"], "resolve_analysis_item", {
            "id": "DEP-TSK-05", "resolution": "Bỏ phụ thuộc không tồn tại.",
        })
        saved = next(task for task in project_storage.get_wbs_tasks(project["id"]) if task["task_id"] == "TSK-05")
        self.assertIn("400", saved["acceptance_criteria"])
        self.assertEqual(saved["depends_on"], "")
        after = {item["id"] for item in orchestrator_board(project["id"])["readiness"]["blockers"]}
        self.assertNotIn("TSK-05", after)
        self.assertNotIn("DEP-TSK-05", after)

    def test_requirement_without_a_plan_trace_and_migration_assessment_block(self) -> None:
        project = self._greenfield("Thiếu REQ")
        loaded = project_storage.get_project(project["id"])
        loaded["stages"]["2"]["content"] += "\n| **REQ-09** | WHEN xuất file THEN có chữ ký. |\n"
        project_storage.save_project(loaded)
        board = orchestrator_board(project["id"])
        self.assertTrue(any(item["id"] == "REQ-09" and item["blocking"] for item in board["items"]))
        orchestrator.mutate_engagement(project["id"], "resolve_analysis_item", {
            "id": "REQ-09", "resolution": "Nghiệm thu nằm ở UAT-09.",
        })
        self.assertNotIn("REQ-09", {item["id"] for item in orchestrator_board(project["id"])["readiness"]["blockers"]})

        folder = self._repo()
        migration = self._track(orchestrator.create_project(
            name="Tiếp quản " + uuid.uuid4().hex[:8],
            idea="Cắt đơn hàng sang stack mới.",
            privacy_mode=True,
            tech_stack="python-fastapi",
            existing_repo_path=folder,
            delivery_scenario="migration",
            source_stack="php-laravel",
        ))
        blocked = orchestrator_board(migration["id"])
        self.assertIn("ASSESS", {item["id"] for item in blocked["readiness"]["blockers"]})
        orchestrator.mutate_engagement(migration["id"], "resolve_analysis_item", {
            "id": "ASSESS", "resolution": "Phần thanh toán đang chạy. Phần báo cáo còn dở.",
        })
        accepted = project_storage.get_project(migration["id"])["project_context"]["assessment"]["status"]
        self.assertEqual(accepted, "ACCEPTED")
        page = portfolio_report([project_storage.get_project(project["id"])])
        self.assertIn(project["id"], {row["project_id"] for row in page["projects"]})
        self.assertIn("analysis_blockers", page["projects"][0])

    def test_api_returns_the_matrix(self) -> None:
        from tests.aisdo_client import open_client
        project = self._greenfield("API bảng")
        client = open_client()
        response = client.get("/api/projects/" + project["id"] + "/analysis-board")
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertIn("matrix", body)
        self.assertIn("readiness", body)
        self.assertFalse(body["readiness"]["ready_for_code"])


def orchestrator_board(project_id: str):
    from app.analysis_board import build_analysis_board
    project = project_storage.get_project(project_id)
    return build_analysis_board(project)
