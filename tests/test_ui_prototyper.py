import os
import shutil
import tempfile
import unittest
import uuid
from tests.aisdo_client import open_client
from app.ui_prototyper import UIPrototyper


class TestUIPrototyper(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        os.environ["AISDO_SKIP_AI_PROTOTYPE"] = "1"
        self.test_dir = tempfile.mkdtemp(prefix="aisdo_test_proto_")
        self.prototyper = UIPrototyper(workspaces_dir=self.test_dir)
        self.client = open_client()

    async def asyncTearDown(self):
        os.environ.pop("AISDO_SKIP_AI_PROTOTYPE", None)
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

    async def test_02_generate_prototype_html(self):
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
        html_code = await self.prototyper.generate_prototype(project)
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

    async def test_03_fallback_when_prd_empty(self):
        project = {
            "id": "empty_proj",
            "name": "Dự án mới",
            "idea": "Mô tả ngắn gọn",
            "stages": {}
        }
        html_code = await self.prototyper.generate_prototype(project)
        self.assertIn("Dự án mới", html_code)
        self.assertIn("US01", html_code)
        self.assertIn("INV-01", html_code)

    def test_04_api_endpoints(self):
        from app.orchestrator import orchestrator
        project = orchestrator.create_project(
            name="Prototype API " + uuid.uuid4().hex[:8],
            idea="Hệ thống bán lẻ",
            privacy_mode=False,
        )
        project_id = project["id"]
        self.addCleanup(lambda: orchestrator.delete_project(project_id) if orchestrator else None)
        # 1. Generate, then read the prototype document
        res_post = self.client.post(f"/api/projects/{project_id}/prototype/generate")
        self.assertEqual(res_post.status_code, 200)
        json_data = res_post.json()
        self.assertEqual(json_data["status"], "SUCCESS")
        self.assertEqual(json_data["project_id"], project_id)
        self.assertGreater(json_data["file_size"], 1000)

        res_get = self.client.get(f"/api/projects/{project_id}/prototype")
        self.assertEqual(res_get.status_code, 200)
        self.assertIn("text/html", res_get.headers.get("content-type", ""))
        self.assertIn("Standalone Web Application", res_get.text)

        # 2. Test POST /prototype/scaffold-react
        res_scaffold = self.client.post(f"/api/projects/{project_id}/prototype/scaffold-react")
        self.assertEqual(res_scaffold.status_code, 200)
        scaffold_data = res_scaffold.json()
        self.assertEqual(scaffold_data["status"], "SUCCESS")
        self.assertIn("frontend", scaffold_data["frontend_dir"])

    def test_05_domain_detection(self):
        d_bank = self.prototyper.detect_domain("Core Banking", "Cổng thanh toán liên ngân hàng", "")
        self.assertEqual(d_bank, "banking_fintech")

        d_ecom = self.prototyper.detect_domain("Cửa hàng Tuzy", "Bán lẻ điện thoại di động", "")
        self.assertEqual(d_ecom, "ecommerce")

        d_health = self.prototyper.detect_domain("Bệnh Viện E", "Hệ thống quản lý khám bệnh", "")
        self.assertEqual(d_health, "healthcare")

    def test_06_scaffold_react_project(self):
        project = {
            "id": "sample_react_proj",
            "name": "Fintech Platform",
            "idea": "Ví thanh toán trực tuyến",
            "stages": {
                "2": {"content": "### US01: Chuyển tiền\n- **INV-01**: Số dư >= 0\n"}
            }
        }
        res = self.prototyper.scaffold_react_project(project)
        self.assertEqual(res["status"], "SUCCESS")
        fe_dir = res["frontend_dir"]
        self.assertTrue(os.path.exists(os.path.join(fe_dir, "package.json")))
        self.assertTrue(os.path.exists(os.path.join(fe_dir, "src", "App.tsx")))
        self.assertTrue(os.path.exists(os.path.join(fe_dir, "src", "mock", "data.ts")))
        self.assertTrue(os.path.exists(os.path.join(fe_dir, "README.md")))

    async def test_07_open_design_features(self):
        # 1. Test DESIGN.md auto-generation
        tokens = self.prototyper.get_or_create_design_system("od_proj", "OD Ecom", "Ban hang", "ecommerce")
        self.assertIn("primary", tokens)
        design_file = os.path.join(self.test_dir, "od_proj", "docs", "DESIGN.md")
        self.assertTrue(os.path.exists(design_file))

        # 2. Test Bridge script presence in prototype
        project = {
            "id": "od_proj",
            "name": "OD Ecom",
            "idea": "Ban hang",
            "stages": {
                "2": {"content": "### US01: Xem hàng\n- **INV-01**: Gia > 0\n"}
            }
        }
        html_code = await self.prototyper.generate_prototype(project)
        self.assertIn("__AISDO_BRIDGE__", html_code)
        self.assertIn("aisdo-inspect-hover", html_code)

        # 3. Test API POST /prototype/generate with custom visual feedback
        res_feedback = self.client.post(
            "/api/projects/aisdo/prototype/generate",
            json={"custom_feedback": "Đổi nút sang màu xanh ngọc"}
        )
        self.assertEqual(res_feedback.status_code, 200)
        self.assertEqual(res_feedback.json().get("custom_feedback"), "Đổi nút sang màu xanh ngọc")


if __name__ == "__main__":
    unittest.main()
