import os
import shutil
import tempfile
import unittest

from app.storage import project_storage
from app.spec_graph import spec_graph_engine
from fastapi.testclient import TestClient
from app.main import app


class TestSpecGraphEngine(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.test_proj = {
            "id": "proj_spec_graph_test",
            "name": "E-Commerce Core",
            "idea": "Sàn thương mại điện tử bảo mật cao",
            "project_type": "enterprise",
            "stages": {
                "2": {
                    "content": """# PRD SPECIFICATION
REQ-01: Đăng ký và quản lý tài khoản người dùng
REQ-02: Giỏ hàng và tính toán thuế tự động
INV-01: Mật khẩu người dùng phải băm bcrypt và không bao giờ rỗng
INV-02: Tổng tiền thanh toán không được âm"""
                },
                "3": {
                    "content": """# ARCHITECTURE
CTR-01: UserProfileContract
CTR-02: CartCalculationContract"""
                }
            }
        }
        project_storage.save_project(self.test_proj, sync_json=False)
        project_storage.save_subsystems("proj_spec_graph_test", [
            {"subsystem_id": "auth", "name": "Authentication", "prefix": "auth", "description": "Auth Subsystem", "lead_agent": "Bob"}
        ])
        project_storage.save_contracts("proj_spec_graph_test", [
            {"contract_id": "CTR-01", "provider_subsystem": "auth", "consumer_subsystem": "*", "contract_type": "REST_OPENAPI", "title": "Auth Contract", "schema": {}}
        ])
        project_storage.save_wbs_tasks("proj_spec_graph_test", [
            {
                "task_id": "TSK-01",
                "title": "Module Xác thực Người dùng",
                "module_name": "auth/user_auth",
                "subsystem_id": "auth",
                "status": "VERIFIED"
            },
            {
                "task_id": "TSK-02",
                "title": "Module Quản lý Giỏ hàng",
                "module_name": "cart/cart_service",
                "subsystem_id": "auth",
                "status": "PENDING"
            }
        ])

    def tearDown(self):
        project_storage.delete_project("proj_spec_graph_test")

    def test_01_build_spec_graph(self):
        """Verifies Spec Graph parses REQ, INV, CTR, SUB, TSK, TST into an interconnected graph."""
        res = spec_graph_engine.build_project_spec_graph("proj_spec_graph_test")
        self.assertEqual(res["project_id"], "proj_spec_graph_test")
        self.assertGreater(len(res["nodes"]), 5)
        self.assertGreater(len(res["edges"]), 4)

        node_types = {n["type"] for n in res["nodes"]}
        self.assertIn("REQ", node_types)
        self.assertIn("INV", node_types)
        self.assertIn("CTR", node_types)
        self.assertIn("SUB", node_types)
        self.assertIn("TSK", node_types)
        self.assertIn("TST", node_types)

        metrics = res["metrics"]
        self.assertEqual(metrics["tasks_count"], 2)
        self.assertEqual(metrics["verified_tasks"], 1)
        self.assertEqual(metrics["traceability_pct"], 50.0)
        self.assertEqual(metrics["status"], "IN_PROGRESS")
        self.assertIn("graph LR", res["mermaid_code"])

    def test_02_propose_spec_refinement(self):
        """Verifies bottom-up specification refinement proposed by Charlie during Dev/QA."""
        prop = spec_graph_engine.propose_spec_refinement(
            project_id="proj_spec_graph_test",
            task_id="TSK-01",
            proposal_title="Thêm quy tắc chống tấn công Brute Force sau 5 lần nhập sai",
            details="Bổ sung Invariant INV-03 khóa tài khoản 15 phút.",
            author="Charlie (QA Lead)"
        )
        self.assertTrue(prop["success"])
        self.assertNotEqual(prop["audit_hash"], "NONE")

        # Verify audit chain integrity
        audit_check = project_storage.verify_audit_chain("proj_spec_graph_test")
        self.assertTrue(audit_check["valid"])

    def test_03_spec_graph_api_endpoint(self):
        """Verifies GET /api/projects/{id}/spec-graph endpoint."""
        resp = self.client.get("/api/projects/proj_spec_graph_test/spec-graph")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("nodes", data)
        self.assertIn("edges", data)
        self.assertIn("metrics", data)
        self.assertIn("mermaid_code", data)


if __name__ == "__main__":
    unittest.main()
