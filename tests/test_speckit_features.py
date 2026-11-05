"""
Unit & Integration Tests for Spec Kit Integration (SDD) in AISDO
==================================================================
Tests:
1. Project Constitution (default loading, update, audit logging)
2. Spec Clarifier & Ambiguity Detection Engine (/speckit-clarify parity)
3. Parallel Tasks [P] & Dependency extraction in Stage 04 WBS
4. Bi-directional .specify/ workspace synchronization
"""

import os
import shutil
import unittest
from app.storage import ProjectStorage, DEFAULT_PROJECT_CONSTITUTION
from app.spec_clarifier import analyze_spec_ambiguities
from app.agents import planner_agent
from app.real_runner import real_runner


class TestSpecKitIntegration(unittest.TestCase):
    def setUp(self):
        self.test_dir = os.path.join(os.path.dirname(__file__), "tmp_test_speckit", self._testMethodName)
        os.makedirs(self.test_dir, exist_ok=True)
        self.project_id = f"proj_speckit_{self._testMethodName}"
        self.db_path = os.path.join(self.test_dir, "test.db")
        self.json_path = os.path.join(self.test_dir, "test.json")
        self.storage = ProjectStorage(db_path=self.db_path, json_path=self.json_path)
        
        self.sample_project = {
            "id": self.project_id,
            "name": "SpecKit Enterprise Demo",
            "idea": "Xây dựng hệ thống quản lý giao dịch thanh toán tốc độ cao",
            "status": "ACTIVE",
            "created_at": "2026-11-05T00:00:00",
            "stages": {
                "1": {"status": "COMPLETED", "content": "# Concept Dossier"},
                "2": {
                    "status": "COMPLETED",
                    "content": """# PRD Đặc Tả Kỹ Thuật
## REQ-01: Cổng Xử Lý Giao Dịch
Hệ thống xử lý giao dịch cực nhanh và bảo mật cao. Giao diện thân thiện và có khả năng mở rộng tốt.

## US-01: Thanh Toán QR Code
Là người dùng, tôi muốn quét mã QR để thanh toán đơn hàng.
- AC-01: Quét mã QR hợp lệ trong 1 giây.
- AC-02: Tiền bị trừ ngay trong tài khoản.
"""
                },
                "3": {
                    "status": "COMPLETED",
                    "content": """# Kiến Trúc Giải Pháp
## 1. Cấu Trúc Thành Phần
Kiến trúc Microservices gồm Gateway, Payment Service và Ledger.
"""
                },
                "4": {
                    "status": "COMPLETED",
                    "content": "# WBS & Sprint Backlog"
                }
            },
            "wbs_tasks": [
                {
                    "task_id": "TSK-01",
                    "title": "Tạo DB Schema Migrations [P]",
                    "module_name": "migrations",
                    "assignee": "Alex (Dev)",
                    "priority": "P0",
                    "points": 5,
                    "is_parallel": True,
                    "depends_on": "",
                    "status": "COMPLETED",
                    "acceptance_criteria": "Tạo bảng transactions và accounts"
                },
                {
                    "task_id": "TSK-02",
                    "title": "Triển khai Payment Service",
                    "module_name": "payment_service",
                    "assignee": "Alex (Dev)",
                    "priority": "P0",
                    "points": 8,
                    "is_parallel": False,
                    "depends_on": "TSK-01",
                    "status": "PENDING",
                    "acceptance_criteria": "Xử lý logic trừ tiền và gọi gateway"
                }
            ]
        }
        self.storage.save_project(dict(self.sample_project), sync_json=False)
        self.storage.save_wbs_tasks(self.project_id, self.sample_project["wbs_tasks"])

    def tearDown(self):
        ws = real_runner.get_workspace_path(self.project_id)
        if os.path.exists(ws):
            shutil.rmtree(ws, ignore_errors=True)
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_project_constitution_lifecycle(self):
        """Verifies Constitution is populated, can be updated, and audits changes."""
        proj = self.storage.get_project(self.project_id)
        self.assertIsNotNone(proj)
        self.assertIn("HIẾN PHÁP DỰ ÁN", proj["constitution"])
        self.assertIn("Zero Hardcoded Secrets", proj["constitution"])

        # Update Constitution
        custom_const = "# CUSTOM CONSTITUTION\n- All endpoints require mTLS"
        self.storage.update_project_constitution(self.project_id, custom_const)
        
        updated_proj = self.storage.get_project(self.project_id)
        self.assertEqual(updated_proj["constitution"], custom_const)

        # Check Audit Log
        audit_events = updated_proj.get("audit_log", [])
        const_events = [e for e in audit_events if e.get("action") == "CONSTITUTION_UPDATE"]
        self.assertTrue(len(const_events) >= 1)

    def test_02_spec_clarifier_ambiguity_detection(self):
        """Verifies Spec Clarifier detects vague words and edge case gaps (/speckit-clarify)."""
        prd = self.sample_project["stages"]["2"]["content"]
        clrs = analyze_spec_ambiguities(prd, self.project_id)
        self.assertTrue(len(clrs) >= 2)

        # Check ambiguity item detected
        categories = [c["category"] for c in clrs]
        self.assertIn("AMBIGUITY", categories)
        
        # Check edge-case item detected (US-01 has no negative AC)
        self.assertIn("EDGE_CASE", categories)

        # Save and resolve a clarification item
        self.storage.save_project_clarifications(self.project_id, clrs)
        item_id = clrs[0]["id"]
        res_text = "Quy định SLA: p95 latency < 150ms và 1,000 RPS."
        self.storage.resolve_spec_clarification(self.project_id, item_id, res_text)

        reloaded = self.storage.get_project(self.project_id)
        resolved_item = next(c for c in reloaded["clarifications"] if c["id"] == item_id)
        self.assertEqual(resolved_item["status"], "RESOLVED")
        self.assertEqual(resolved_item["user_resolution"], res_text)

    def test_03_parallel_tasks_extraction(self):
        """Verifies PlannerAgent extracts [P] tags and is_parallel flag."""
        wbs_markdown = """
## 2. Phân Rã WBS
| Task ID | Tên Task | Module |
```json
[
  {
    "task_id": "TSK-01",
    "title": "Tạo DB Schema [P]",
    "module_name": "db_schema",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 5,
    "is_parallel": true,
    "depends_on": "",
    "description": "Init db schema",
    "acceptance_criteria": "Pass migration"
  },
  {
    "task_id": "TSK-02",
    "title": "Core Service Logic",
    "module_name": "core_service",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "is_parallel": false,
    "depends_on": "TSK-01",
    "description": "Implement service",
    "acceptance_criteria": "Unit tests pass"
  }
]
```
"""
        tasks = planner_agent.extract_structured_tasks(wbs_markdown, "SpecKit Demo", "Payment idea")
        self.assertEqual(len(tasks), 2)
        self.assertTrue(tasks[0]["is_parallel"])
        self.assertFalse(tasks[1]["is_parallel"])
        self.assertEqual(tasks[1]["depends_on"], "TSK-01")

    def test_04_speckit_workspace_sync(self):
        """Verifies auto-sync creates .specify/ structure and docs/00_CONSTITUTION.md."""
        ws_path = real_runner.get_workspace_path(self.project_id)
        real_runner.init_workspace(self.project_id, "SpecKit Enterprise Demo")

        proj = self.storage.get_project(self.project_id)
        res = real_runner.sync_speckit_to_workspace(proj)
        self.assertTrue(res.get("synced"))

        # Verify files exist in workspace
        const_path = os.path.join(ws_path, ".specify", "memory", "constitution.md")
        spec_path = os.path.join(ws_path, ".specify", "specs", "default", "spec.md")
        plan_path = os.path.join(ws_path, ".specify", "specs", "default", "plan.md")
        tasks_path = os.path.join(ws_path, ".specify", "specs", "default", "tasks.md")
        doc_const_path = os.path.join(ws_path, "docs", "00_CONSTITUTION.md")

        self.assertTrue(os.path.exists(const_path), f"Missing {const_path}")
        self.assertTrue(os.path.exists(spec_path), f"Missing {spec_path}")
        self.assertTrue(os.path.exists(plan_path), f"Missing {plan_path}")
        self.assertTrue(os.path.exists(tasks_path), f"Missing {tasks_path}")
        self.assertTrue(os.path.exists(doc_const_path), f"Missing {doc_const_path}")

        # Verify tasks.md content has checkboxes and [P] tags
        with open(tasks_path, "r", encoding="utf-8") as f:
            tasks_content = f.read()
            self.assertIn("- [x] **TSK-01**", tasks_content)
            self.assertIn("[P]", tasks_content)
            self.assertIn("- [ ] **TSK-02**:", tasks_content)
            self.assertIn("depends on: TSK-01", tasks_content)


if __name__ == "__main__":
    unittest.main()
