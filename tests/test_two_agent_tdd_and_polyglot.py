import os
import shutil
import tempfile
import unittest
import asyncio
from unittest.mock import patch

from app.agents import qa_agent, dev_agent
from app.real_runner import real_runner


class TestTwoAgentTDDAndPolyglot(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="aisdo_tdd_polyglot_")
        self.old_ws = real_runner.workspaces_dir
        real_runner.workspaces_dir = self.test_dir

    def tearDown(self):
        real_runner.workspaces_dir = self.old_ws
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_qa_agent_red_phase_generation_llm(self):
        """Verifies Charlie (QA Lead) parses LLM response into Red-Phase test suite."""
        task = {
            "task_id": "TASK-TDD-01",
            "title": "Module Xác thực Sinh trắc học BiometricAuth",
            "module_name": "auth/biometric",
            "description": "Cung cấp xác thực vân tay và khuôn mặt cho khách hàng VIP.",
            "acceptance_criteria": "Hàm verify_biometric(user_id, token) trả về bool, từ chối token rỗng bằng ValueError.",
            "subsystem_id": "security"
        }
        mock_llm_json = '''{
  "test_code": "import unittest\\nfrom src.auth.biometric import BiometricAuth\\n\\nclass TestBiometricAuth(unittest.TestCase):\\n    def test_verify_biometric_valid(self):\\n        pass\\n"
}'''
        with patch.object(qa_agent, "execute_task", return_value=mock_llm_json):
            test_code, is_llm = asyncio.run(qa_agent.generate_red_phase_tests(
                project_name="Fintech Bank",
                project_idea="Hệ thống ngân hàng bảo mật cao",
                task=task
            ))
            self.assertTrue(is_llm)
            self.assertIn("import unittest", test_code)
            self.assertIn("src.auth.biometric", test_code)
            self.assertIn("test_verify_biometric_valid", test_code)

    def test_02_qa_agent_red_phase_fallback(self):
        """Verifies Charlie falls back to deterministic test suite when LLM is unavailable."""
        task = {
            "task_id": "TASK-TDD-02",
            "title": "Module Quản lý Hạn mức LimitGuard",
            "module_name": "transfer/limit_guard",
            "description": "Kiểm tra hạn mức giao dịch tối đa trong ngày.",
            "acceptance_criteria": "Hàm check_limit(amount) bắn ValueError nếu amount <= 0.",
            "subsystem_id": "transfer"
        }
        with patch.object(qa_agent, "execute_task", return_value=""):
            test_code, is_llm = asyncio.run(qa_agent.generate_red_phase_tests(
                project_name="Fintech Bank",
                project_idea="Hệ thống ngân hàng bảo mật cao",
                task=task
            ))
            self.assertFalse(is_llm)
            self.assertIn("import unittest", test_code)
            self.assertIn("src.transfer.limit_guard", test_code)
            self.assertIn("ValueError", test_code)
            self.assertIn("test_ecc_edge_cases", test_code)

    def test_03_dev_agent_green_phase_implementation(self):
        """Verifies Alex (Senior Dev) writes source code specifically to satisfy Charlie's Red-Phase tests."""
        task = {
            "task_id": "TASK-TDD-03",
            "title": "Quản lý Hạn mức Giao dịch LimitGuard",
            "module_name": "transfer/limit_guard",
            "description": "Kiểm tra hạn mức giao dịch tối đa trong ngày.",
            "acceptance_criteria": "Hàm check_limit(amount) bắn ValueError nếu amount <= 0.",
            "subsystem_id": "transfer"
        }
        mock_src_json = '''{
  "source_code": "class LimitGuard:\\n    def __init__(self):\\n        pass\\n    def summary(self):\\n        return {'healthy': True}\\n"
}'''
        with patch.object(dev_agent, "execute_task", return_value=mock_src_json):
            src_code, is_llm = asyncio.run(dev_agent.implement_code_for_test(
                project_name="Fintech Bank",
                project_idea="Hệ thống ngân hàng bảo mật cao",
                task=task,
                test_code="# test code"
            ))
            self.assertTrue(is_llm)
            self.assertIn("class LimitGuard", src_code)
            self.assertNotIn("eval(", src_code)

    def test_04_two_agent_tdd_e2e_execution(self):
        """Verifies execute_single_wbs_task executes the Charlie -> Alex -> Self-Verification -> Git Commit pipeline."""
        proj_id = "proj_tdd_e2e"
        task = {
            "task_id": "TASK-CORE-99",
            "title": "Sổ cái Kế toán VaultLedger",
            "module_name": "core/vault_ledger",
            "description": "Lưu trữ nhật ký kế toán bất biến với mã băm SHA256.",
            "acceptance_criteria": "Kiểm tra tính toàn vẹn (integrity) và phát hiện can thiệp dữ liệu trái phép.",
            "subsystem_id": "ledger",
            "tdd_workflow": "two_agent"
        }

        # Mocking LLM calls so it runs instantaneously using the deterministic test & source generator
        with patch.object(qa_agent, "execute_task", return_value=""), \
             patch.object(dev_agent, "execute_task", return_value=""):
            res = asyncio.run(real_runner.execute_single_wbs_task(
                project_id=proj_id,
                project_name="Fintech Core",
                project_idea="Lõi kế toán ngân hàng phân tán",
                task=task,
                update_codemap=True
            ))

        self.assertEqual(res["status"], "VERIFIED", res.get("evidence", "") + "\n" + str(res.get("test_output", ""))[-800:])
        self.assertTrue(res["test_passed"])
        self.assertEqual(res["developer"], "Alex (Senior Dev)")
        self.assertEqual(res["qa_lead"], "Charlie (QA Lead)")
        self.assertEqual(res["tdd_workflow"], "two_agent")
        self.assertTrue(os.path.exists(res["source_file"]))
        self.assertTrue(os.path.exists(res["test_file"]))
        self.assertNotEqual(res["git_commit"], "NONE")

        # Run QA tests on the workspace using Polyglot runner
        qa_res = real_runner.qa_run_tests(proj_id, task_id=task["task_id"])
        self.assertEqual(qa_res["status"], "PASSED")
        self.assertEqual(qa_res["runtime"], "python")

    def test_05_polyglot_runtime_detection(self):
        """Verifies Polyglot Test Runner correctly detects Node.js, Go, Rust, and Python projects."""
        ws_python = os.path.join(self.test_dir, "ws_python")
        os.makedirs(ws_python, exist_ok=True)
        py_cfg = real_runner.detect_runtime_and_test_runner(ws_python, "test_sample.py")
        self.assertEqual(py_cfg["runtime"], "python")
        self.assertIn("unittest", py_cfg["cmd"])

        ws_node_vitest = os.path.join(self.test_dir, "ws_node_vitest")
        os.makedirs(ws_node_vitest, exist_ok=True)
        with open(os.path.join(ws_node_vitest, "package.json"), "w") as f:
            f.write('{"name": "web-app", "devDependencies": {"vitest": "^1.0.0"}}')
        node_cfg = real_runner.detect_runtime_and_test_runner(ws_node_vitest)
        self.assertEqual(node_cfg["runtime"], "node-vitest")
        self.assertEqual(node_cfg["cmd"][:3], ["npx", "vitest", "run"])

        ws_go = os.path.join(self.test_dir, "ws_go")
        os.makedirs(ws_go, exist_ok=True)
        with open(os.path.join(ws_go, "go.mod"), "w") as f:
            f.write("module example.com/backend\ngo 1.22\n")
        go_cfg = real_runner.detect_runtime_and_test_runner(ws_go)
        self.assertEqual(go_cfg["runtime"], "go")
        self.assertEqual(go_cfg["cmd"], ["go", "test", "-v", "./..."])

        ws_rust = os.path.join(self.test_dir, "ws_rust")
        os.makedirs(ws_rust, exist_ok=True)
        with open(os.path.join(ws_rust, "Cargo.toml"), "w") as f:
            f.write('[package]\nname = "engine"\nversion = "0.1.0"\n')
        rust_cfg = real_runner.detect_runtime_and_test_runner(ws_rust)
        self.assertEqual(rust_cfg["runtime"], "rust")
        self.assertEqual(rust_cfg["cmd"], ["cargo", "test"])

    def test_06_qa_run_tests_empty_workspace_self_healing(self):
        """Verifies Charlie gracefully handles and self-heals empty workspace without raising FileNotFoundError."""
        proj_id = "proj_empty_test"
        ws_empty = os.path.join(self.test_dir, proj_id)
        os.makedirs(ws_empty, exist_ok=True)
        # Call qa_run_tests on completely empty folder
        qa_res = real_runner.qa_run_tests(proj_id)
        self.assertIn(qa_res["status"], ("PASSED", "FAILED"))
        self.assertTrue(os.path.exists(os.path.join(ws_empty, "src")))
        self.assertTrue(os.path.exists(os.path.join(ws_empty, "tests")))
        self.assertIsInstance(qa_res["coverage_percent"], (int, float))

    def test_07_qa_run_tests_missing_workspace_dir_self_healing(self):
        """Verifies Charlie auto-initializes workspace if directory does not exist at all."""
        proj_id = "proj_nonexistent_test"
        qa_res = real_runner.qa_run_tests(proj_id)
        ws_created = os.path.join(self.test_dir, proj_id)
        self.assertTrue(os.path.exists(ws_created))
        self.assertIn(qa_res["status"], ("PASSED", "FAILED"))


if __name__ == "__main__":
    unittest.main()
