import os
import unittest
import uuid
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.intake_service import (
    extract_clarifications_from_markdown,
    apply_po_clarifications_to_markdown,
    get_project_clarifications,
    save_project_clarifications,
    reexecute_intake
)
from app.storage import project_storage


class TestIntakeClarifications(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        os.environ["AISDO_COOKIE_SECURE"] = "0"
        self.client = TestClient(app, base_url="http://localhost:8900")
        self.client.headers.update({"origin": "http://localhost:8900"})
        res = self.client.post("/api/auth/login", json={"token": "fox@123"})
        self.cookie = res.cookies.get("aisdo_session", "")
        self.client.cookies.set("aisdo_session", self.cookie)

        self.test_proj_id = f"test_intake_{uuid.uuid4().hex[:8]}"
        self.sample_content = """# Executive Intake Dossier
## 1. Phân Tích Bài Toán
- INPUT-001: Bán máy chủ và hosting
- INPUT-002: Danh mục 3 cấp

## 2. Giả Định & Ràng Buộc
### 2.3. Danh Mục Câu Hỏi Làm Rõ Nghiệp Vụ & Khuyến Nghị Từ BA
| STT | Câu Hỏi Làm Rõ Nghiệp Vụ Cốt Lõi | Khuyến Nghị Mặc Định Từ BA (Recommended Default) | Tác Động Rủi Ro Nếu Không Làm Rõ |
| :---: | :--- | :--- | :--- |
| **Q1** | Cơ chế chuyển đổi tại trang sản phẩm máy chủ là gì? | Khuyến nghị Phase 1: Sử dụng nút "Nhận Tư Vấn" | Rủi ro thay đổi kiến trúc |
| **Q2** | Quy tắc phân tầng cụ thể của danh mục 3 cấp? | Cấu trúc cây 3 tầng chuẩn theo hãng | Sai lệch cấu trúc taxonomy |
| **Q3** | Dữ liệu form liên hệ gửi đi đâu? | Lưu trữ CSDL CMS nội bộ và gửi Email tức thời | Thất thoát khách hàng tiềm năng |
| **Q4** | Hình thức nhận CV tuyển dụng? | Form upload trực tiếp trên web <= 5MB | Nguy cơ mã độc upload |
| **Q5** | Phương án tích hợp bản đồ? | Iframe Google Maps công khai | Phát sinh chi phí API |

## 3. Ma Trận Rủi Ro
- RISK-01: Scope Creep
"""
        project_storage.save_project({
            "id": self.test_proj_id,
            "name": "Dự Án Test Intake",
            "idea": "Bán máy chủ và hosting\nDanh mục 3 cấp\nForm liên hệ\nTuyển dụng\nBản đồ",
            "project_type": "enterprise",
            "workflow": {"current_stage": 1, "status": "RUNNING", "gates": {}},
            "stages": {
                "1": {
                    "status": "REVISED",
                    "content": self.sample_content,
                    "review": {"overall_score": 7.0, "verdict": "NEEDS_REVISION"}
                }
            }
        })

    async def asyncTearDown(self):
        try:
            self.client.delete(f"/api/projects/{self.test_proj_id}")
        except Exception:
            pass

    def test_01_extract_clarifications_from_markdown(self):
        qs = extract_clarifications_from_markdown(self.sample_content)
        self.assertEqual(len(qs), 5)
        self.assertEqual(qs[0]["id"], "Q-01")
        self.assertIn("chuyển đổi", qs[0]["question"].lower())
        self.assertGreaterEqual(len(qs[0]["suggestions"]), 2)
        self.assertIn("Nhận Tư Vấn", qs[0]["suggestions"][0])

    def test_02_apply_po_clarifications_to_markdown(self):
        qs = extract_clarifications_from_markdown(self.sample_content)
        qs[0]["answer"] = 'Nút "Nhận Tư Vấn / Báo Giá Ngay" B2B'
        qs[1]["answer"] = "Danh mục 3 cấp theo Nhóm -> Hãng -> Model"
        updated = apply_po_clarifications_to_markdown(self.sample_content, qs)
        self.assertIn("Bảng Chốt Phản Hồi Từ Product Owner (Scope Baseline Confirmed)", updated)
        self.assertIn("ĐÃ XÁC NHẬN (LOCKED)", updated)
        self.assertIn("Nhận Tư Vấn / Báo Giá Ngay", updated)
        self.assertIn("CHỜ XÁC NHẬN", updated)
        self.assertNotIn("SCOPE BASELINE ĐÃ ĐƯỢC PRODUCT OWNER PHÊ DUYỆT", updated)

    def test_03_api_get_clarifications(self):
        res = self.client.get(f"/api/projects/{self.test_proj_id}/intake/clarifications")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["total_count"], 5)
        self.assertEqual(len(data["clarifications"]), 5)
        self.assertEqual(data["clarifications"][0]["id"], "Q-01")

    def test_04_api_save_clarifications_draft(self):
        answers = {
            "Q-01": "Chốt nút Nhận tư vấn",
            "Q-02": "Chốt taxonomy 3 cấp",
            "Q-03": "Chốt lưu CMS và gửi mail",
            "Q-04": "Chốt upload CV trực tiếp",
            "Q-05": "Chốt nhúng Google Maps iframe"
        }
        res = self.client.post(
            f"/api/projects/{self.test_proj_id}/intake/clarifications",
            json={"answers": answers, "auto_rerun": False}
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["answered_count"], 5)
        self.assertTrue(data["all_answered"])

    async def test_05_api_submit_and_rerun_intake(self):
        answers = {
            "Q-01": "Chốt nút Nhận tư vấn B2B",
            "Q-02": "Chốt cấu trúc danh mục 3 tầng",
            "Q-03": "Chốt lưu CMS nội bộ và gửi email admin",
            "Q-04": "Chốt upload CV trực tiếp PDF/DOCX <= 5MB",
            "Q-05": "Chốt iframe Google Maps miễn phí"
        }
        with patch("app.reviewer.auto_reviewer.review_artifact", AsyncMock(return_value={
            "overall_score": 9.0, "verdict": "APPROVED", "critique_points": [],
        })):
            res = self.client.post(
                f"/api/projects/{self.test_proj_id}/intake/clarifications",
                json={"answers": answers, "auto_rerun": True}
            )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "SUCCESS")
        self.assertEqual(data["stage_status"], "COMPLETED")
        self.assertGreaterEqual(data["score"], 8.0)

        # Verify project state in database
        p = project_storage.get_project(self.test_proj_id)
        st1 = p["stages"]["1"]
        self.assertEqual(st1["status"], "COMPLETED")
        self.assertIn("Scope Baseline Đã Xác Nhận", [v["label"] for v in st1.get("versions", [])])
        self.assertIn("Bảng Chốt Phản Hồi Từ Product Owner", st1["content"])


if __name__ == "__main__":
    unittest.main()
