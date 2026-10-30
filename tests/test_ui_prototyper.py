import os
import shutil
import tempfile
import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.ui_prototyper import UIPrototyper


class TestUIPrototyper(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="aisdo_test_proto_")
        self.prototyper = UIPrototyper(workspaces_dir=self.test_dir)
        self.client = TestClient(app)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_extract_prd_structure(self):
        sample_prd = """# PRD Spec
## 2. User Stories
### US01: Quản Lý Khách Hàng VIP
- **Là một** Quản lý Chi nhánh,
- **Tôi muốn** xem danh sách khách hàng VIP,
- **Để** chăm sóc khách hàng tốt hơn.
#### Acceptance Criteria:
- **AC1.1**: Hiển thị bảng danh sách có phân trang.
- **AC1.2**: Cho phép lọc theo hạng kim cương.

### US02: Chuyển Tiền Tức Thời
- **Là một** Giao dịch viên,
- **Tôi muốn** chuyển tiền liên ngân hàng,
- **Để** hoàn tất thanh toán cho khách.

## 4. Invariants
- **INV-01**: Số dư tài khoản không được âm dưới bất kỳ hình thức nào.
- **INV-02**: Mọi giao dịch phải có chữ ký số điện tử.
"""
        spec = self.prototyper.extract_prd_structure(sample_prd, "Ngân Hàng Số", "Dự án ngân hàng số tương lai")
        self.assertEqual(len(spec["stories"]), 2)
        self.assertEqual(spec["stories"][0]["id"], "US01")
        self.assertIn("Quản Lý Khách Hàng VIP", spec["stories"][0]["title"])
        self.assertEqual(len(spec["invariants"]), 2)
        self.assertEqual(spec["invariants"][0]["id"], "INV-01")
        self.assertIn("Số dư tài khoản không được âm", spec["invariants"][0]["rule"])

    def test_02_generate_prototype_html(self):
        project = {
            "id": "test_proj_ui",
            "name": "Hệ Thống Bán Lẻ",
            "idea": "Bán hàng đa kênh",
            "stages": {
                "2": {
                    "content": """### US01: Đặt Hàng Trực Tuyến\n- **Là một** Khách mua hàng,\n- **Tôi muốn** chọn sản phẩm vào giỏ.\n- **INV-01**: Giá tiền sản phẩm lớn hơn 0.\n"""
                }
            }
        }
        html_code = self.prototyper.generate_prototype(project)
        self.assertIn("<!DOCTYPE html>", html_code)
        self.assertIn("Hệ Thống Bán Lẻ", html_code)
        self.assertIn("US01", html_code)
        self.assertIn("INV-01", html_code)
        self.assertIn("state-loading", html_code)
        self.assertIn("state-empty", html_code)
        self.assertIn("state-error", html_code)
        self.assertIn("state-success", html_code)

        # Verify physical file written to disk
        expected_path = os.path.join(self.test_dir, "test_proj_ui", "docs", "prototype", "index.html")
        self.assertTrue(os.path.exists(expected_path))

    def test_03_fallback_when_prd_empty(self):
        project = {
            "id": "empty_proj",
            "name": "Dự án mới",
            "idea": "Mô tả ngắn gọn",
            "stages": {}
        }
        html_code = self.prototyper.generate_prototype(project)
        self.assertIn("Dự án mới", html_code)
        self.assertIn("US01", html_code)
        self.assertIn("INV-01", html_code)

    def test_04_api_endpoints(self):
        # 1. Test GET /prototype on real project
        res_get = self.client.get("/api/projects/aisdo/prototype")
        self.assertEqual(res_get.status_code, 200)
        self.assertIn("text/html", res_get.headers.get("content-type", ""))
        self.assertIn("Interactive UI Prototype", res_get.text)

        # 2. Test POST /prototype/generate
        res_post = self.client.post("/api/projects/aisdo/prototype/generate")
        self.assertEqual(res_post.status_code, 200)
        json_data = res_post.json()
        self.assertEqual(json_data["status"], "SUCCESS")
        self.assertEqual(json_data["project_id"], "aisdo")
        self.assertGreater(json_data["file_size"], 1000)


if __name__ == "__main__":
    unittest.main()
