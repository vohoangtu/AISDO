import unittest
from app.agents import planner_agent, architect_agent, pm_agent
from app.reviewer import auto_reviewer


class TestStep4EnterpriseScale(unittest.TestCase):
    def test_step4_generates_full_enterprise_wbs(self):
        project_name = "Pet Care Pro"
        idea = "Hệ thống đặt lịch khám thú cưng và tiêm chủng tự động"

        tasks = planner_agent.extract_structured_tasks("", project_name, idea)
        # Verify at least 7 comprehensive enterprise tasks
        self.assertGreaterEqual(len(tasks), 7)

        task_ids = [t["task_id"] for t in tasks]
        self.assertIn("TSK-01", task_ids)
        self.assertIn("TSK-02", task_ids)
        self.assertIn("TSK-03", task_ids)
        self.assertIn("TSK-04", task_ids)
        self.assertIn("TSK-05", task_ids)
        self.assertIn("TSK-06", task_ids)
        self.assertIn("TSK-07", task_ids)

        # Verify all architecture tiers have distinct Python modules
        modules = [t["module_name"] for t in tasks]
        self.assertEqual(len(modules), len(set(modules)), "Modules should be distinct")

    def test_step4_rtm_and_uat_traceability_100_percent(self):
        project_name = "Smart Banking Gateway"
        idea = "Hệ thống thanh toán và đối soát giao dịch tài chính zero-trust"

        prd_md = pm_agent._fallback_prd(project_name, idea, "enterprise")
        arch_md = architect_agent._fallback_arch(project_name, idea)
        wbs_md = planner_agent._fallback_tasks(project_name, idea)

        # Verify all 8 REQs and 5 INVs are in WBS markdown
        for req_idx in range(1, 9):
            req_code = f"REQ-0{req_idx}"
            self.assertIn(req_code, wbs_md, f"Missing {req_code} in Step 4 WBS/RTM")

        for inv_idx in range(1, 6):
            inv_code = f"INV-0{inv_idx}"
            self.assertIn(inv_code, wbs_md, f"Missing {inv_code} in Step 4 WBS/RTM")

        for uat_idx in range(1, 8):
            uat_code = f"UAT-0{uat_idx}"
            self.assertIn(uat_code, wbs_md, f"Missing {uat_code} in Step 4 UAT Table")

        # Verify Cross-stage Traceability achieves 100% WBS coverage
        trace = auto_reviewer.verify_cross_stage_traceability(prd_md, arch_md, wbs_md)
        self.assertEqual(trace["wbs_coverage_percent"], 100.0)
        self.assertEqual(len(trace["wbs_missing"]), 0)


if __name__ == "__main__":
    unittest.main()
