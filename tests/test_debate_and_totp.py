import unittest
import os
import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.storage import project_storage
from app.totp import generate_totp_secret, get_totp_token, verify_totp


class TestDebateAndTOTP(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app, base_url="http://localhost:8900")
        self.client.headers.update({"origin": "http://localhost:8900"})
        res = self.client.post("/api/auth/login", json={"token": "fox@123"})
        self.cookie = res.cookies.get("aisdo_session", "")
        self.client.cookies.set("aisdo_session", self.cookie)

        self.pid = f"test_deb_{uuid.uuid4().hex[:8]}"
        p = {
            "id": self.pid,
            "name": "Debate & 2FA Test Project",
            "idea": "Testing Multi-Agent Debate Protocol and RFC 6238 TOTP",
            "project_type": "enterprise",
            "status": "ACTIVE",
            "workflow": {
                "current_stage": 2,
                "gates": {
                    "gate_1": {
                        "name": "Gate 1 (PRD Approval)",
                        "stage_id": 2,
                        "status": "PENDING"
                    }
                }
            },
            "stages": {
                "02": {
                    "name": "PRD",
                    "status": "COMPLETED",
                    "needs_execution": False,
                    "content": "# PRD\n\nREQ-01: User Login\nINV-01: Passwords hashed."
                }
            },
            "audit_log": []
        }
        project_storage.save_project(p)

    def tearDown(self):
        try:
            self.client.delete(f"/api/projects/{self.pid}")
        except Exception:
            pass

    def test_totp_generation_and_verification(self):
        secret = generate_totp_secret()
        self.assertGreaterEqual(len(secret), 16)
        
        token = get_totp_token(secret)
        self.assertEqual(len(token), 6)
        self.assertTrue(token.isdigit())
        
        # Verify valid token
        self.assertTrue(verify_totp(secret, token))
        
        # Verify invalid token
        self.assertFalse(verify_totp(secret, "000000" if token != "000000" else "111111"))

    def test_totp_setup_endpoint(self):
        r = self.client.get("/api/auth/totp/setup")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["issuer"], "AISDO Enterprise")
        self.assertIn("secret", data)
        self.assertEqual(len(data["current_code"]), 6)

    def test_multi_agent_debate_endpoint(self):
        r = self.client.post(f"/api/projects/{self.pid}/stages/2/debate")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        st_data = data["stages"].get("2") or data["stages"].get("02")
        self.assertIsNotNone(st_data)
        content = st_data["content"]
        self.assertIn("BIÊN BẢN TRANH BIỆN & ĐỒNG THUẬN ĐA TÁC NHÂN", content)
        self.assertIn("Architect Bob", content)
        self.assertIn("QA & Security Charlie", content)
        self.assertIn("Senior Dev Alex", content)
        self.assertIn("ARB CONSENSUS PROTOCOL", content)

    def test_gate_approval_with_totp_2fa(self):
        # 1. Test failure with invalid PIN and invalid TOTP
        r_fail = self.client.post(
            f"/api/projects/{self.pid}/gates/gate_1/decision",
            json={
                "decision": "APPROVED",
                "actor_name": "Fox",
                "actor_role": "CTO",
                "gate_pin": "wrong_pin",
                "totp_code": "999999"
            }
        )
        self.assertEqual(r_fail.status_code, 400)
        self.assertIn("Mã xác thực", r_fail.text)

        # 2. Test success with live TOTP code
        totp_secret = os.getenv("AISDO_TOTP_SECRET", "JBSWY3DPEHPK3PXP")
        live_code = get_totp_token(totp_secret)
        r_ok = self.client.post(
            f"/api/projects/{self.pid}/gates/gate_1/decision",
            json={
                "decision": "APPROVED",
                "actor_name": "Fox",
                "actor_role": "CTO",
                "gate_pin": "",
                "totp_code": live_code
            }
        )
        self.assertEqual(r_ok.status_code, 200)
        proj = r_ok.json()
        self.assertEqual(proj["workflow"]["gates"]["gate_1"]["status"], "APPROVED")


if __name__ == "__main__":
    unittest.main()
