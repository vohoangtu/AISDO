import os
import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.memory_engine import cognitive_memory, MemoryType
from app.storage import project_storage


class TestCognitiveMemorySystem(unittest.TestCase):
    """Test suite for Hindsight-inspired Cognitive Memory Engine in AISDO Enterprise."""

    def setUp(self) -> None:
        from app.main import _admin_token
        os.environ["AISDO_COOKIE_SECURE"] = "0"
        self.client = TestClient(app, base_url="http://127.0.0.1", headers={"Origin": "http://127.0.0.1"})
        login = self.client.post("/api/auth/login", json={"token": _admin_token})
        self.assertEqual(login.status_code, 200)
        self.test_bank = "test_eval_bank"

    def tearDown(self) -> None:
        # Clean up any memories created in test bank
        memories = project_storage.list_memories(bank_id=self.test_bank, limit=100, only_active=False)
        for m in memories:
            project_storage.delete_memory(m["id"])

    def test_01_retain_and_four_tier_representation(self) -> None:
        """Verifies retain() supports WORLD_FACT, EXPERIENCE, OBSERVATION, and MENTAL_MODEL."""
        # 1. World Fact
        m1 = cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.WORLD_FACT,
            agent_role="Bob (Architect)",
            title="Quy chuẩn Microservices REST API",
            content="Mọi API endpoint phải trả về JSON chuẩn RFC 7807 problem details khi gặp lỗi.",
            tags=["rest", "rfc7807", "api"]
        )
        self.assertEqual(m1["memory_type"], "WORLD_FACT")
        self.assertTrue(m1["is_active"])

        # 2. Experience
        m2 = cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.EXPERIENCE,
            agent_role="Alex (Senior Dev)",
            title="Sửa lỗi race condition trong Async Worker Pool",
            content="Sử dụng asyncio.Lock bao quanh critical section trước khi commit vào SQLite WAL.",
            tags=["asyncio", "sqlite", "race_condition"]
        )
        self.assertEqual(m2["memory_type"], "EXPERIENCE")

        # 3. Observation
        m3 = cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.OBSERVATION,
            agent_role="Charlie (QA Lead)",
            title="Phát hiện mẫu rò rỉ JWT Secret trong môi trường Test",
            content="Module Auth trong Sprint 1 dùng hardcoded string thay vì đọc biến môi trường.",
            tags=["jwt", "secret", "sast"]
        )
        self.assertEqual(m3["memory_type"], "OBSERVATION")

        # 4. Mental Model
        m4 = cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.MENTAL_MODEL,
            agent_role="Alice (PM)",
            title="Gu phát triển sản phẩm của Enterprise Stakeholders",
            content="Ưu tiên giao diện dashboard hiển thị chỉ số SLA trực quan hơn là tài liệu dài.",
            tags=["ux", "sla", "dashboard"]
        )
        self.assertEqual(m4["memory_type"], "MENTAL_MODEL")

    def test_02_fts5_lexical_and_hybrid_recall(self) -> None:
        """Verifies FTS5 full-text lexical search and filtering."""
        cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.EXPERIENCE,
            agent_role="Alex (Senior Dev)",
            title="Vá lỗi Pytest Discovery trong Thư mục tests/unit",
            content="Cần thêm tệp __init__.py trong thư mục tests/unit để Python import đúng namespace.",
            tags=["pytest", "unittest", "python314"]
        )
        cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.WORLD_FACT,
            agent_role="Bob (Architect)",
            title="Cấu hình Kết nối PostgreSQL PgBouncer",
            content="Tất cả kết nối tới PostgreSQL 17 đều phải đi qua PgBouncer tại cổng 6432.",
            tags=["postgres", "pgbouncer", "db"]
        )

        # Recall with keyword matching
        res_pytest = cognitive_memory.recall(bank_id=self.test_bank, query="pytest discovery")
        self.assertGreaterEqual(len(res_pytest), 1)
        self.assertIn("Pytest", res_pytest[0]["title"])

        res_pg = cognitive_memory.recall(bank_id=self.test_bank, query="PgBouncer")
        self.assertGreaterEqual(len(res_pg), 1)
        self.assertIn("PgBouncer", res_pg[0]["title"])

    def test_03_reflect_generates_prompt_guidance(self) -> None:
        """Verifies reflect() synthesizes memories into prompt augmentation."""
        cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.MENTAL_MODEL,
            agent_role="Bob (Architect)",
            title="Quy tắc Bất Biến: Không dùng eval trong Python",
            content="Tuyệt đối không dùng eval() hay exec() vì vi phạm tiêu chuẩn SAST Zero-Trust.",
            tags=["security", "eval", "sast"]
        )

        reflected = cognitive_memory.reflect(
            bank_id=self.test_bank,
            query="an toàn mã nguồn và eval",
            agent_role="Alex (Senior Dev)"
        )
        self.assertGreater(reflected["count"], 0)
        self.assertIn("COGNITIVE MEMORY", reflected["text"])
        self.assertIn("Quy tắc Bất Biến", reflected["text"])

    def test_04_belief_revision_and_contradiction_resolution(self) -> None:
        """Verifies belief updating when a memory contradicts or supersedes an older memory."""
        # Initial belief: Project uses SQLite
        old_mem = cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.WORLD_FACT,
            agent_role="Bob (Architect)",
            title="Hệ thống lưu trữ cơ sở dữ liệu chính",
            content="Hệ thống sử dụng SQLite cục bộ cho tất cả các bảng dữ liệu.",
            tags=["database"]
        )
        self.assertTrue(old_mem["is_active"])

        # New belief: Upgraded to PostgreSQL, superseding the old belief
        new_mem = cognitive_memory.retain(
            bank_id=self.test_bank,
            memory_type=MemoryType.WORLD_FACT,
            agent_role="Bob (Architect)",
            title="Hệ thống lưu trữ cơ sở dữ liệu chính (PostgreSQL 17)",
            content="Hệ thống đã chuyển sang sử dụng PostgreSQL 17 kết hợp pgvector.",
            tags=["database"],
            supersedes_id=old_mem["id"]
        )

        # Check that old memory is now inactive
        checked_old = project_storage.get_memory(old_mem["id"])
        self.assertFalse(checked_old["is_active"])
        self.assertIn("Superseded", checked_old.get("invalidation_reason", ""))

        # Recall should only return active memory by default
        recalled = cognitive_memory.recall(bank_id=self.test_bank, query="cơ sở dữ liệu", only_active=True)
        self.assertEqual(len(recalled), 1)
        self.assertEqual(recalled[0]["id"], new_mem["id"])

    def test_05_stage9_cognitive_extractor(self) -> None:
        """Verifies extract_learnings_from_stage9 extracts Self-Healing, Architecture and QA memories."""
        mock_tasks = [
            {
                "task_id": "TSK-01",
                "title": "Module Xác thực OAuth2",
                "module_name": "auth_service",
                "tech_stack": "python-fastapi",
                "self_healed": True,
                "evidence": "Alex & Charlie Self-Healed: Sửa lỗi thiếu typing và assertion."
            },
            {
                "task_id": "TSK-02",
                "title": "Module Thanh toán Stripe",
                "module_name": "payment_gateway",
                "tech_stack": "python-fastapi",
                "self_healed": False,
                "evidence": "Two-Agent TDD passed directly."
            }
        ]
        mock_qa = {
            "sast_scan": {"total_issues": 0, "findings": []}
        }

        learnings = cognitive_memory.extract_learnings_from_stage9(
            project_id="test_proj_stage9",
            project_name="Fintech Platform Alpha",
            idea="Cổng thanh toán bảo mật cao",
            tasks=mock_tasks,
            qa_report=mock_qa,
            audit_count=42
        )
        self.assertGreaterEqual(len(learnings), 2)
        types = [item["memory_type"] for item in learnings]
        self.assertIn("EXPERIENCE", types)
        self.assertIn("OBSERVATION", types)
        self.assertNotIn("MENTAL_MODEL", types)
        experience = next(item for item in learnings if item["memory_type"] == "EXPERIENCE")
        self.assertIn("Bằng chứng", experience["content"])
        self.assertIn("TSK-01", experience["metadata"].get("caused_by") or [])

        evidenced = cognitive_memory.extract_learnings_from_stage9(
            project_id="test_proj_stage9_arch",
            project_name="Fintech Platform Alpha",
            idea="Cổng thanh toán bảo mật cao",
            tasks=mock_tasks,
            qa_report={
                "sast_scan": {"total_issues": 0},
                "architecture_evidence": {"commit": "abc123", "test": "pytest ok", "trace": "ADR-02"},
            },
            audit_count=42,
        )
        self.assertIn("MENTAL_MODEL", [item["memory_type"] for item in evidenced])
        learnings.extend(evidenced)

        # Clean up created memories from test project
        for l in learnings:
            project_storage.delete_memory(l["id"])

    def test_06_fastapi_rest_endpoints(self) -> None:
        """Verifies REST API endpoints for cognitive memory."""
        # 1. Retain via REST
        res = self.client.post("/api/memory/retain", json={
            "bank_id": self.test_bank,
            "memory_type": "WORLD_FACT",
            "agent_role": "Tester",
            "title": "API Verification Guideline",
            "content": "Always check response status code 200 and schema validity.",
            "tags": ["api", "testing"]
        })
        self.assertEqual(res.status_code, 200)
        data = res.json()
        mem_id = data["id"]

        # 2. Search via REST
        search_res = self.client.get(f"/api/memory/search?bank_id={self.test_bank}&query=Verification")
        self.assertEqual(search_res.status_code, 200)
        items = search_res.json()
        self.assertGreaterEqual(len(items), 1)

        # 3. Reflect via REST
        reflect_res = self.client.post("/api/memory/reflect", json={
            "bank_id": self.test_bank,
            "query": "Verification guideline",
            "limit": 2
        })
        self.assertEqual(reflect_res.status_code, 200)
        self.assertIn("COGNITIVE MEMORY", reflect_res.json().get("text", ""))

        # 4. Invalidate via REST
        inv_res = self.client.post(f"/api/memory/{mem_id}/invalidate", json={"reason": "Testing invalidation"})
        self.assertEqual(inv_res.status_code, 200)
        self.assertTrue(inv_res.json().get("invalidated"))

        # 5. Delete via REST
        del_res = self.client.delete(f"/api/memory/{mem_id}")
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.json().get("deleted"))


if __name__ == "__main__":
    unittest.main()
