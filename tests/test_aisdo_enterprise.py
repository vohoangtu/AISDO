import os
import unittest
import asyncio
import uuid
from unittest.mock import patch
from app.storage import project_storage
from app.orchestrator import orchestrator
from app.reviewer import auto_reviewer
from app.real_runner import real_runner


class TestAISDOEnterprisePlatform(unittest.TestCase):
    """Comprehensive Regression Test Suite for AISDO Enterprise Platform v2.2."""

    def setUp(self) -> None:
        self.test_proj_name = "AISDO Automated Verification Suite " + uuid.uuid4().hex[:8]
        from app.orchestrator import _project_id_base
        self.test_proj_id = _project_id_base(self.test_proj_name)
        self._pin = patch.dict(os.environ, {"AISDO_GATE_PIN": "2026"})
        self._pin.start()
        self.addCleanup(self._pin.stop)

    def tearDown(self) -> None:
        if project_storage.get_project(self.test_proj_id):
            orchestrator.delete_project(self.test_proj_id)

    def test_01_create_project_populates_all_baseline_stages_and_docs_register(self) -> None:
        proj = orchestrator.create_project(
            name=self.test_proj_name,
            idea="Hệ thống thanh toán ngân hàng số lõi chuẩn Zero-Trust",
            project_type="enterprise",
            privacy_mode=True
        )
        self.assertEqual(proj["id"], self.test_proj_id)
        # Verify Stages 1-4 are immediately populated with structured sections (no empty placeholders)
        for s_id in ("1", "2", "3", "4"):
            st = proj["stages"][s_id]
            self.assertTrue(len(st.get("content", "")) > 300)
            self.assertTrue(len(st.get("sections", {})) >= 2)
            self.assertTrue(len(st.get("versions", [])) >= 1)

        # Verify REQ-01..04 and INV-01..04 traceability
        tr = orchestrator.get_project_traceability(self.test_proj_id)
        self.assertGreaterEqual(tr["total_prd_reqs"], 4)
        self.assertIn("INV-01", tr["prd_invariants"])

        # Verify Docs-as-Code register on disk
        ws_path = real_runner.get_workspace_path(self.test_proj_id)
        self.assertTrue(os.path.exists(os.path.join(ws_path, "docs", "00_DOCUMENT_REGISTER.md")))
        self.assertTrue(os.path.exists(os.path.join(ws_path, "docs", "02_PRD_SPECIFICATION.md")))

    def test_02_change_request_continuity_and_version_diff(self) -> None:
        proj = orchestrator.create_project(
            name=self.test_proj_name,
            idea="Nền tảng quản trị tài sản số",
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]

        # Mark TSK-01 as VERIFIED in Sprint 1 (v1.0)
        tasks_v1 = proj["wbs_tasks"]
        tasks_v1[0]["status"] = "VERIFIED"
        project_storage.save_wbs_tasks(pid, tasks_v1, sprint_version="v1.0")

        # Apply Change Request (CR-01 -> v1.1 Sprint 2)
        updated = asyncio.run(orchestrator.submit_change_request(
            project_id=pid,
            cr_title="Bổ sung ký số HSM & Cảnh báo thời gian thực",
            cr_description="Tích hợp module HSM ký số giao dịch và gửi cảnh báo bất thường",
            target_version="v1.1"
        ))
        self.assertEqual(updated["release_version"], "v1.1")
        self.assertEqual(updated["sprint_number"], 2)
        self.assertGreaterEqual(len(updated["wbs_tasks"]), 4)

        # Verify TSK-01 from v1.0 is still VERIFIED
        tsk01 = next(t for t in updated["wbs_tasks"] if t["task_id"] == "TSK-01")
        self.assertEqual(tsk01["status"], "VERIFIED")
        self.assertEqual(tsk01["sprint_version"], "v1.0")

        # Verify Version Diff computation on Stage 02
        diff_res = orchestrator.get_stage_version_diff(pid, 2)
        self.assertGreater(diff_res["added_lines"], 0)
        self.assertIn("REQ-05", diff_res["diff_text"])

    def test_03_direct_edit_and_audit_chain_integrity(self) -> None:
        proj = orchestrator.create_project(
            name=self.test_proj_name,
            idea="Hệ thống đối soát liên ngân hàng",
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]
        edited = asyncio.run(orchestrator.update_stage_content_directly(
            project_id=pid,
            stage_id=1,
            new_content=proj["stages"]["1"]["content"] + "\n\n### Chỉ đạo trực tiếp của CTO Fox",
            commit_note="Bổ sung chỉ đạo CTO"
        ))
        audit_check = project_storage.verify_audit_chain(pid)
        self.assertTrue(audit_check["valid"])
        self.assertGreaterEqual(audit_check["entries_checked"], 2)

    def test_04_interactive_task_crud_and_incremental_execution(self) -> None:
        proj = orchestrator.create_project(
            name=self.test_proj_name,
            idea="Hệ thống quản lý rủi ro & định danh giao dịch liên tục",
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]
        initial_count = len(proj["wbs_tasks"])

        # 1. Add a new CREATE task interactively
        after_add = orchestrator.add_or_update_wbs_task(pid, {
            "title": "Bộ lọc chống gian lận thời gian thực",
            "module_name": "fraud_shield",
            "action_type": "CREATE",
            "sprint_version": "v1.1",
            "priority": "P0",
            "points": 8,
            "description": "Kiểm tra điểm rủi ro giao dịch và khóa tài khoản nghi vấn."
        })
        self.assertEqual(len(after_add["wbs_tasks"]), initial_count + 1)
        added_task = next(t for t in after_add["wbs_tasks"] if t["module_name"] == "fraud_shield")
        self.assertEqual(added_task["action_type"], "CREATE")
        self.assertIn("fraud_shield.py", after_add["stages"]["4"]["content"])

        # 2. Run single task (Code & Test) for fraud_shield
        after_run = asyncio.run(orchestrator.run_single_wbs_task(pid, added_task["task_id"]))
        ran_task = next(t for t in after_run["wbs_tasks"] if t["task_id"] == added_task["task_id"])
        self.assertEqual(ran_task["status"], "VERIFIED", after_run["stages"]["5"].get("content", "")[-1200:])
        self.assertGreater(ran_task["loc"], 20)
        self.assertTrue(os.path.exists(ran_task["source_file"]))

        # 3. Add a MODIFY task targeting the existing fraud_shield module in v1.2 with depends_on
        after_mod_add = orchestrator.add_or_update_wbs_task(pid, {
            "title": "Nâng cấp fraud_shield bổ sung xác thực sinh trắc học",
            "module_name": "fraud_shield",
            "action_type": "MODIFY",
            "depends_on": added_task["task_id"],
            "sprint_version": "v1.2",
            "priority": "P0",
            "points": 5,
            "description": "Mở rộng module fraud_shield mà không làm gãy class và unit test cũ."
        })
        mod_task = [t for t in after_mod_add["wbs_tasks"] if t["module_name"] == "fraud_shield" and t["action_type"] == "MODIFY"][0]
        self.assertEqual(mod_task["depends_on"], added_task["task_id"])

        # Execute pending tasks in v1.2 via topological batch runner
        after_mod_run = asyncio.run(orchestrator.run_pending_wbs_tasks(pid, sprint_version="v1.2"))
        mod_ran = next(t for t in after_mod_run["wbs_tasks"] if t["task_id"] == mod_task["task_id"])
        self.assertEqual(mod_ran["status"], "VERIFIED")
        self.assertGreaterEqual(mod_ran["loc"], ran_task["loc"])

        # 4. Live Task IDE: Read & directly update task code + verify Unittest & SAST
        code_bundle = orchestrator.get_task_code(pid, mod_task["task_id"])
        self.assertTrue(code_bundle["exists"])
        custom_src = code_bundle["source_code"] + "\n# Fox IDE Direct Verification Comment\n"
        ide_res = orchestrator.update_task_code(
            project_id=pid,
            task_id=mod_task["task_id"],
            source_code=custom_src,
            test_code=code_bundle["test_code"],
            commit_note="feat(fraud_shield): Fox IDE direct verify"
        )
        self.assertTrue(ide_res["verification"]["test_passed"])
        self.assertTrue(ide_res["verification"]["sast_passed"])

        # 5. Remove the MODIFY task from Backlog
        after_del = orchestrator.remove_wbs_task(pid, mod_task["task_id"], trash_files=False)
        remaining_ids = [t["task_id"] for t in after_del["wbs_tasks"]]
        self.assertNotIn(mod_task["task_id"], remaining_ids)

    def test_05_company_production_rbac_git_branches_and_nested_paths(self):
        """Verifies AISDO v3.0 Company Production features: RBAC Gate enforcement, Gate PIN, Git branching, and nested module paths."""
        proj = orchestrator.create_project(
            name=self.test_proj_name,
            idea="Hệ thống lõi ngân hàng số đa nhánh Git và phân quyền RBAC",
            project_type="enterprise",
            privacy_mode=True,
            tech_stack="python-fastapi"
        )
        pid = proj["id"]

        # 1. RBAC Enforcement: DEV role must be blocked from approving Gate 2
        with self.assertRaises((PermissionError, ValueError)) as ctx_role:
            asyncio.run(orchestrator.approve_gate(
                project_id=pid,
                gate_key="gate_2",
                decision="APPROVED",
                comment="Dev mencoba approve",
                actor_name="Alex",
                actor_role="DEV",
                gate_pin="2026"
            ))
        self.assertIn("Từ chối phân quyền RBAC", str(ctx_role.exception))

        # 2. Gate PIN Enforcement: Invalid PIN must be rejected even for CTO
        with self.assertRaises((PermissionError, ValueError)) as ctx_pin:
            asyncio.run(orchestrator.approve_gate(
                project_id=pid,
                gate_key="gate_2",
                decision="APPROVED",
                comment="CTO wrong pin",
                actor_name="Fox",
                actor_role="CTO",
                gate_pin="0000"
            ))
        self.assertIn("Gate PIN", str(ctx_pin.exception))

        # 3. Git Branch Management: Create & switch to a new feature branch
        branch_res = orchestrator.switch_or_create_git_branch(
            project_id=pid,
            branch_name="feat/company-v3",
            create_new=True,
            actor="Fox (CTO)"
        )
        self.assertEqual(branch_res["git"]["current_branch"], "feat/company-v3")
        git_info = orchestrator.get_project_git_info(pid)
        self.assertEqual(git_info["current_branch"], "feat/company-v3")
        self.assertIn("feat/company-v3", git_info["branches"])

        # 4. Nested Subpackage Module Path (e.g. services/risk_engine -> src/services/risk_engine.py)
        after_nested = orchestrator.add_or_update_wbs_task(pid, {
            "title": "Engine chấm điểm rủi ro theo cấu trúc thư mục lồng nhau",
            "module_name": "services/risk_engine",
            "action_type": "CREATE",
            "sprint_version": "v1.3",
            "priority": "P0",
            "points": 5
        })
        nested_task = next(t for t in after_nested["wbs_tasks"] if t["module_name"] == "services/risk_engine")
        ran_nested = asyncio.run(orchestrator.run_single_wbs_task(pid, nested_task["task_id"]))
        verified_nested = next(t for t in ran_nested["wbs_tasks"] if t["task_id"] == nested_task["task_id"])
        self.assertEqual(verified_nested["status"], "VERIFIED", ran_nested["stages"]["5"].get("content", "")[-1200:])
        self.assertTrue(verified_nested["source_file"].replace("\\", "/").endswith("src/services/risk_engine.py"))
        self.assertTrue(os.path.exists(verified_nested["source_file"]))

        # 5. Update Production Settings (tech_stack & custom test_command)
        updated_proj = orchestrator.update_project_settings(pid, {
            "tech_stack": "python-fastapi",
            "test_command": "python3 -m unittest discover -s tests -v",
            "strict_production_mode": False
        })
        self.assertEqual(updated_proj["test_command"], "python3 -m unittest discover -s tests -v")

        # 6. Verify SHA-256 Audit Chain remains 100% valid after all RBAC, Git & Nested Task operations
        chain_check = project_storage.verify_audit_chain(pid)
        self.assertTrue(chain_check["valid"])


if __name__ == "__main__":
    unittest.main()
