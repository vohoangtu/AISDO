import unittest
from fastapi.testclient import TestClient

from app.main import app
from app.orchestrator import orchestrator
from app.storage import project_storage


class TestTopologyGraph(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.pid = "test_topology_graph_proj"
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        self.proj = orchestrator.create_project(
            name="Topology Graph Test",
            idea="Hệ thống quản lý khách sạn và thanh toán trực tuyến",
            privacy_mode=True
        )
        self.pid = self.proj["id"]

    def tearDown(self):
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)

    def test_get_subsystems_topology_structure(self):
        topo = orchestrator.get_subsystems_topology(self.pid)
        self.assertEqual(topo["project_id"], self.pid)
        self.assertIn("nodes", topo)
        self.assertIn("edges", topo)
        self.assertIn("metrics", topo)
        self.assertIn("mermaid_code", topo)

        # Check nodes
        nodes = topo["nodes"]
        self.assertGreaterEqual(len(nodes), 1)
        for n in nodes:
            self.assertIn("id", n)
            self.assertIn("prefix", n)
            self.assertIn("name", n)
            self.assertIn("lead_agent", n)
            self.assertIn("task_count", n)
            self.assertIn("loc", n)

        # Check edges
        edges = topo["edges"]
        for e in edges:
            self.assertIn("provider", e)
            self.assertIn("consumer", e)
            self.assertIn("contract_type", e)

        # Check mermaid graph code
        code = topo["mermaid_code"]
        self.assertTrue(code.startswith("graph LR"))
        for n in nodes:
            self.assertIn(n["id"], code)

        # Check metrics
        m = topo["metrics"]
        self.assertEqual(m["total_subsystems"], len(nodes))
        self.assertEqual(m["total_contracts"], len(project_storage.get_contracts(self.pid)))
        self.assertEqual(m["isolation_status"], "PASSED")

    def test_get_topology_via_rest_api(self):
        resp = self.client.get(f"/api/projects/{self.pid}/topology")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["project_id"], self.pid)
        self.assertGreaterEqual(len(data["nodes"]), 1)
        self.assertIn("graph LR", data["mermaid_code"])


if __name__ == "__main__":
    unittest.main()
