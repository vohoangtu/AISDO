"""
API Integration Tests for Spec Kit Endpoints
============================================
Tests the FastAPI endpoints for:
- Constitution (GET & PUT)
- Spec Clarifications (GET & POST resolve)
- Spec-Kit Workspace Sync (POST)
"""

import os
import shutil
import unittest
import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.storage import project_storage
from app.real_runner import real_runner


class TestSpecKitAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["AISDO_COOKIE_SECURE"] = "0"
        cls.client = TestClient(app, base_url="http://localhost:8900")
        cls.client.headers.update({"origin": "http://localhost:8900"})
        res = cls.client.post("/api/auth/login", json={"token": "fox@123"})
        cookie = res.cookies.get("aisdo_session", "")
        cls.client.cookies.set("aisdo_session", cookie)

        cls.project_id = f"proj_speckit_api_{uuid.uuid4().hex[:8]}"
        
        # Seed test project in global storage
        cls.sample_project = {
            "id": cls.project_id,
            "name": "SpecKit API Test Project",
            "idea": "Testing Spec Kit Endpoints",
            "status": "ACTIVE",
            "created_at": "2026-11-05T00:00:00",
            "stages": {
                "2": {
                    "status": "COMPLETED",
                    "content": "# PRD\nHệ thống xử lý siêu nhanh và bảo mật tuyệt đối.\n\n## US-01: Quét mã QR\nQuét mã nhanh chóng."
                },
                "3": {"status": "COMPLETED", "content": "# Architecture"},
                "4": {"status": "COMPLETED", "content": "# WBS Plan"}
            },
            "clarifications": [
                {
                    "id": "CLR-01",
                    "category": "AMBIGUITY",
                    "label": "Định tính tốc độ",
                    "question": "Thuật ngữ siêu nhanh chưa có SLA?",
                    "recommendation": "SLA p95 < 200ms",
                    "status": "PENDING",
                    "user_resolution": ""
                }
            ]
        }
        project_storage.save_project(cls.sample_project, sync_json=False)
        real_runner.init_workspace(cls.project_id, cls.sample_project["name"])

    @classmethod
    def tearDownClass(cls):
        ws = real_runner.get_workspace_path(cls.project_id)
        if os.path.exists(ws):
            shutil.rmtree(ws, ignore_errors=True)

    def test_01_constitution_endpoints(self):
        # 1. GET Constitution
        res = self.client.get(f"/api/projects/{self.project_id}/constitution")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("HIẾN PHÁP DỰ ÁN", data["constitution"])

        # 2. PUT Constitution
        new_const = "# UPDATED CONSTITUTION\n- Security Zero Trust"
        res2 = self.client.put(f"/api/projects/{self.project_id}/constitution", json={"constitution": new_const})
        self.assertEqual(res2.status_code, 200)

        # 3. Verify GET returns updated
        res3 = self.client.get(f"/api/projects/{self.project_id}/constitution")
        self.assertEqual(res3.json()["constitution"], new_const)

    def test_02_clarification_endpoints(self):
        # 1. GET clarifications
        res = self.client.get(f"/api/projects/{self.project_id}/clarifications")
        self.assertEqual(res.status_code, 200)
        items = res.json()["clarifications"]
        self.assertTrue(len(items) >= 1)
        self.assertEqual(items[0]["id"], "CLR-01")

        # 2. POST resolve clarification
        res2 = self.client.post(
            f"/api/projects/{self.project_id}/clarifications/CLR-01/resolve",
            json={"resolution": "Xác nhận SLA p95 < 150ms từ PO."}
        )
        self.assertEqual(res2.status_code, 200)

        # 3. Verify resolved in GET
        res3 = self.client.get(f"/api/projects/{self.project_id}/clarifications")
        item = res3.json()["clarifications"][0]
        self.assertEqual(item["status"], "RESOLVED")
        self.assertIn("150ms", item["user_resolution"])

    def test_03_speckit_sync_endpoint(self):
        res = self.client.post(f"/api/projects/{self.project_id}/speckit/sync")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "SUCCESS")
        self.assertTrue(data["result"]["synced"])


if __name__ == "__main__":
    unittest.main()
