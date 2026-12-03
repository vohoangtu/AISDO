import unittest
import asyncio
import uuid
from tests.aisdo_client import open_client
from app.storage import project_storage
from app.live_stream import live_stream


class TestLiveStreamAndCompliance(unittest.TestCase):
    def setUp(self):
        self.client = open_client()
        self.pid = "stream_" + uuid.uuid4().hex[:12]
        # Seed test project
        p = {
            "id": self.pid,
            "name": "Stream Project",
            "idea": "Testing SSE Stream & Compliance Pack",
            "project_type": "enterprise",
            "status": "ACTIVE",
            "workflow": {"current_stage": 1},
            "stages": {
                "01": {"name": "Concept", "content": "# Concept Dossier\nTest content."}
            },
            "gates": {
                "gate_1": {
                    "status": "APPROVED",
                    "actor": "Fox (CTO)",
                    "signature_ref": "hmac-sha256-test-sig",
                    "decided_at": "2026-10-28T17:00:00",
                    "comment": "Approved for testing"
                }
            }
        }
        project_storage.save_project(p)

    def test_live_stream_pubsub(self):
        q = live_stream.subscribe(self.pid)
        self.assertIsNotNone(q)
        
        # Broadcast event
        live_stream.broadcast(self.pid, "test_event", {"hello": "world"})
        
        # Queue should have received event
        self.assertFalse(q.empty())
        item = q.get_nowait()
        self.assertEqual(item["event"], "test_event")
        self.assertEqual(item["data"]["hello"], "world")
        
        live_stream.unsubscribe(self.pid, q)

    def test_compliance_pack_endpoint_json(self):
        r = self.client.get(f"/api/projects/{self.pid}/compliance-pack")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["project_id"], self.pid)
        self.assertIn("audit_integrity", data)
        self.assertIn("markdown", data)
        self.assertIn("HỒ SƠ KIỂM TOÁN & BÀN GIAO DOANH NGHIỆP", data["markdown"])
        self.assertIn("Gate 1 (PRD Approval)", data["markdown"])

    def test_compliance_pack_endpoint_markdown(self):
        r = self.client.get(f"/api/projects/{self.pid}/compliance-pack?format=markdown")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/markdown", r.headers.get("content-type", ""))
        self.assertIn("# HỒ SƠ KIỂM TOÁN & BÀN GIAO DOANH NGHIỆP", r.text)


if __name__ == "__main__":
    unittest.main()
