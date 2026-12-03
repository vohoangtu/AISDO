import os
import unittest
import asyncio
from unittest.mock import patch
from app.storage import project_storage
from app.orchestrator import orchestrator


class TestStageExecutionOrderAndInvalidation(unittest.TestCase):
    """Test suite verifying:
    1. Steps that need execution cannot advance to the next step.
    2. If a document is regenerated at a previous step, subsequent steps must be re-executed.
    """

    def setUp(self) -> None:
        self.proj_name = "Workflow Gate Execution Order Test"
        self.proj_id = "workflow_gate_execution_order_test"
        self._pin = patch.dict(os.environ, {"AISDO_GATE_PIN": "2026"})
        self._pin.start()
        self.addCleanup(self._pin.stop)
        if project_storage.get_project(self.proj_id):
            orchestrator.delete_project(self.proj_id)

    def tearDown(self) -> None:
        if project_storage.get_project(self.proj_id):
            orchestrator.delete_project(self.proj_id)

    def test_01_cannot_advance_or_approve_gate_when_stage_needs_execution(self) -> None:
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea="Hệ thống xác thực giao dịch thời gian thực",
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]

        # Stage 2 is initialized in READY status with needs_execution=True
        self.assertTrue(proj["stages"]["2"]["needs_execution"])
        self.assertEqual(proj["stages"]["2"]["status"], "READY")

        # 1. Advance stage from unexecuted Stage 2 must fail
        with self.assertRaises(ValueError) as ctx_adv:
            asyncio.run(orchestrator.advance_stage(pid))
        self.assertIn("chưa được thực thi", str(ctx_adv.exception))

        # 2. Approving Gate 1 before Stage 2 is executed must fail
        with self.assertRaises(ValueError) as ctx_gate:
            asyncio.run(orchestrator.approve_gate(
                project_id=pid,
                gate_key="gate_1",
                decision="APPROVED",
                comment="CTO approves",
                actor_name="Fox",
                actor_role="CTO",
                gate_pin="2026"
            ))
        self.assertIn("chưa được thực thi", str(ctx_gate.exception))

    def test_02_document_regeneration_invalidates_downstream_stages(self) -> None:
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea="Hệ thống xác thực giao dịch thời gian thực",
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]

        # Simulate Stage 2 and Stage 3 completed
        proj["stages"]["2"]["status"] = "COMPLETED"
        proj["stages"]["2"]["needs_execution"] = False
        proj["workflow"]["gates"]["gate_1"]["status"] = "APPROVED"
        proj["workflow"]["current_stage"] = 3

        proj["stages"]["3"]["status"] = "COMPLETED"
        proj["stages"]["3"]["needs_execution"] = False
        proj["workflow"]["gates"]["gate_2"]["status"] = "APPROVED"
        proj["workflow"]["current_stage"] = 4

        proj["stages"]["4"]["status"] = "COMPLETED"
        proj["stages"]["4"]["needs_execution"] = False
        project_storage.save_project(proj)

        # Verify Stage 4 is currently completed
        loaded = project_storage.get_project(pid)
        self.assertEqual(loaded["stages"]["3"]["status"], "COMPLETED")
        self.assertEqual(loaded["stages"]["4"]["status"], "COMPLETED")
        self.assertEqual(loaded["workflow"]["gates"]["gate_1"]["status"], "APPROVED")
        self.assertEqual(loaded["workflow"]["gates"]["gate_2"]["status"], "APPROVED")

        # Now: Regenerate/edit document at Stage 2 (PRD)
        edited = asyncio.run(orchestrator.update_stage_content_directly(
            project_id=pid,
            stage_id=2,
            new_content=loaded["stages"]["2"]["content"] + "\n\n### Điều chỉnh yêu cầu PRD mới",
            commit_note="Update PRD"
        ))

        # Downstream stages (3..9) MUST be marked as NEEDS_RERUN and needs_execution=True
        self.assertEqual(edited["stages"]["3"]["status"], "NEEDS_RERUN")
        self.assertTrue(edited["stages"]["3"]["needs_execution"])
        self.assertEqual(edited["stages"]["4"]["status"], "NEEDS_RERUN")
        self.assertTrue(edited["stages"]["4"]["needs_execution"])
        self.assertEqual(edited["stages"]["5"]["status"], "NEEDS_RERUN")
        self.assertTrue(edited["stages"]["5"]["needs_execution"])

        # Gates for Stage 2, 3, 7 MUST be reset to PENDING
        self.assertEqual(edited["workflow"]["gates"]["gate_1"]["status"], "PENDING")
        self.assertEqual(edited["workflow"]["gates"]["gate_2"]["status"], "PENDING")
        self.assertEqual(edited["workflow"]["gates"]["gate_3"]["status"], "PENDING")

        # Current stage must be reset to 2
        self.assertEqual(edited["workflow"]["current_stage"], 2)

        # Advancing from Stage 2 is blocked because Gate 1 is PENDING
        with self.assertRaises(ValueError) as ctx_gate1:
            asyncio.run(orchestrator.advance_stage(pid))
        self.assertIn("Gate 1", str(ctx_gate1.exception))

        # Approve Gate 1
        after_g1 = asyncio.run(orchestrator.approve_gate(
            project_id=pid,
            gate_key="gate_1",
            decision="APPROVED",
            comment="CTO approves updated PRD",
            actor_name="Fox",
            actor_role="CTO",
            gate_pin="2026"
        ))
        self.assertEqual(after_g1["workflow"]["current_stage"], 3)

        # At Stage 3: cannot advance because Stage 3 is in NEEDS_RERUN
        with self.assertRaises(ValueError) as ctx_adv3:
            asyncio.run(orchestrator.advance_stage(pid))
        self.assertIn("bắt buộc phải thực thi lại", str(ctx_adv3.exception))

        # At Stage 3: cannot approve Gate 2 because Stage 3 is in NEEDS_RERUN
        with self.assertRaises(ValueError) as ctx_gate2:
            asyncio.run(orchestrator.approve_gate(
                project_id=pid,
                gate_key="gate_2",
                decision="APPROVED",
                comment="CTO approves Arch",
                actor_name="Fox",
                actor_role="CTO",
                gate_pin="2026"
            ))
        self.assertIn("chưa được thực thi hoàn tất hoặc đang cần thực thi lại", str(ctx_gate2.exception))

        # Running Stage 4 directly before Stage 3 is re-executed must be blocked
        with self.assertRaises(ValueError) as ctx_run4:
            asyncio.run(orchestrator.run_stage(pid, 4))
        self.assertIn("chưa được thực thi hoàn tất hoặc cần được thực thi lại trước", str(ctx_run4.exception))

    def test_03_stage_4_cannot_advance_without_execution(self) -> None:
        proj = orchestrator.create_project(
            name=self.proj_name,
            idea="Hệ thống xác thực giao dịch thời gian thực",
            project_type="enterprise",
            privacy_mode=True
        )
        pid = proj["id"]

        # Fast forward: Stage 1, 2, 3 completed, workflow at Stage 4
        proj["stages"]["1"]["status"] = "COMPLETED"
        proj["stages"]["1"]["needs_execution"] = False
        proj["stages"]["2"]["status"] = "COMPLETED"
        proj["stages"]["2"]["needs_execution"] = False
        proj["workflow"]["gates"]["gate_1"]["status"] = "APPROVED"

        proj["stages"]["3"]["status"] = "COMPLETED"
        proj["stages"]["3"]["needs_execution"] = False
        proj["workflow"]["gates"]["gate_2"]["status"] = "APPROVED"

        # Stage 4 is READY and needs execution
        proj["workflow"]["current_stage"] = 4
        proj["stages"]["4"]["status"] = "READY"
        proj["stages"]["4"]["needs_execution"] = True
        project_storage.save_project(proj)

        # Cannot advance Stage 4 to Stage 5 without executing Stage 4
        with self.assertRaises(ValueError) as ctx:
            asyncio.run(orchestrator.advance_stage(pid))
        self.assertIn("chưa được thực thi hoàn tất", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
