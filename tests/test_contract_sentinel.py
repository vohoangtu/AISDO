import unittest
from fastapi.testclient import TestClient

from app.contract_sentinel import contract_sentinel
from app.main import app
from app.orchestrator import orchestrator
from app.storage import project_storage


class TestContractSentinel(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.pid = "sentinel_test_proj"
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)
        self.proj = orchestrator.create_project(
            name="Sentinel Test Project",
            idea="Hệ thống thanh toán ví điện tử tích hợp đối soát ngân hàng",
            privacy_mode=True
        )
        self.pid = self.proj["id"]

    def tearDown(self):
        if project_storage.get_project(self.pid):
            orchestrator.delete_project(self.pid)

    def test_openapi_detects_removed_endpoint_as_critical(self):
        old_c = {
            "contract_id": "CTR-PAY-01",
            "contract_type": "REST_OPENAPI",
            "provider_subsystem": "sub_pay",
            "consumer_subsystem": "sub_core",
            "schema": {
                "openapi": "3.1.0",
                "paths": {
                    "/api/v1/payments": {
                        "post": {
                            "summary": "Create Payment",
                            "responses": {"201": {"description": "Created"}}
                        }
                    },
                    "/api/v1/payments/{id}": {
                        "get": {
                            "summary": "Get Payment",
                            "responses": {"200": {"description": "OK"}}
                        }
                    }
                }
            }
        }
        # New spec removes `/api/v1/payments/{id}`
        new_c = {
            "contract_id": "CTR-PAY-01",
            "contract_type": "REST_OPENAPI",
            "provider_subsystem": "sub_pay",
            "consumer_subsystem": "sub_core",
            "schema": {
                "openapi": "3.1.0",
                "paths": {
                    "/api/v1/payments": {
                        "post": {
                            "summary": "Create Payment",
                            "responses": {"201": {"description": "Created"}}
                        }
                    }
                }
            }
        }
        res = contract_sentinel.compare_contracts(old_c, new_c, consumer_list=["sub_core"])
        self.assertTrue(res["is_breaking"])
        self.assertGreaterEqual(res["critical_count"], 1)
        self.assertIn("MAJOR", res["semver_recommendation"])
        self.assertIn("sub_core", res["impacted_subsystems"])
        types = [f["change_type"] for f in res["findings"]]
        self.assertIn("REMOVED_ENDPOINT", types)

    def test_openapi_detects_new_required_parameter(self):
        old_c = {
            "contract_id": "CTR-01",
            "contract_type": "REST_OPENAPI",
            "schema": {
                "paths": {
                    "/api/v1/search": {
                        "get": {
                            "parameters": [{"name": "q", "in": "query", "required": False}],
                            "responses": {"200": {}}
                        }
                    }
                }
            }
        }
        # Add a new mandatory header without default
        new_c = {
            "contract_id": "CTR-01",
            "contract_type": "REST_OPENAPI",
            "schema": {
                "paths": {
                    "/api/v1/search": {
                        "get": {
                            "parameters": [
                                {"name": "q", "in": "query", "required": False},
                                {"name": "X-Client-Signature", "in": "header", "required": True}
                            ],
                            "responses": {"200": {}}
                        }
                    }
                }
            }
        }
        res = contract_sentinel.compare_contracts(old_c, new_c)
        self.assertTrue(res["is_breaking"])
        types = [f["change_type"] for f in res["findings"]]
        self.assertIn("NEW_REQUIRED_PARAM", types)

    def test_event_schema_detects_field_type_mutation_and_deletion(self):
        old_event = {
            "contract_id": "CTR-EVT-01",
            "contract_type": "EVENT_SCHEMA",
            "provider_subsystem": "sub_security",
            "consumer_subsystem": "*",
            "schema": {
                "type": "object",
                "required": ["event_id", "timestamp"],
                "properties": {
                    "event_id": {"type": "string"},
                    "timestamp": {"type": "string"},
                    "amount": {"type": "number"},
                    "metadata": {"type": "object"}
                }
            }
        }
        # New event removes 'amount' and mutates 'metadata' from object to string
        new_event = {
            "contract_id": "CTR-EVT-01",
            "contract_type": "EVENT_SCHEMA",
            "provider_subsystem": "sub_security",
            "consumer_subsystem": "*",
            "schema": {
                "type": "object",
                "required": ["event_id", "timestamp"],
                "properties": {
                    "event_id": {"type": "string"},
                    "timestamp": {"type": "string"},
                    "metadata": {"type": "string"}
                }
            }
        }
        res = contract_sentinel.compare_contracts(old_event, new_event, consumer_list=["sub_core", "sub_ledger"])
        self.assertTrue(res["is_breaking"])
        types = [f["change_type"] for f in res["findings"]]
        self.assertIn("REMOVED_PAYLOAD_FIELD", types)
        self.assertIn("FIELD_TYPE_MUTATION", types)
        self.assertIn("MAJOR", res["semver_recommendation"])

    def test_non_breaking_addition_yields_minor_semver(self):
        old_spec = {
            "contract_id": "CTR-02",
            "contract_type": "REST_OPENAPI",
            "schema": {
                "paths": {
                    "/api/v1/items": {"get": {"responses": {"200": {}}}}
                }
            }
        }
        # Add new endpoint
        new_spec = {
            "contract_id": "CTR-02",
            "contract_type": "REST_OPENAPI",
            "schema": {
                "paths": {
                    "/api/v1/items": {"get": {"responses": {"200": {}}}},
                    "/api/v1/items/export": {"get": {"responses": {"200": {}}}}
                }
            }
        }
        res = contract_sentinel.compare_contracts(old_spec, new_spec)
        self.assertFalse(res["is_breaking"])
        self.assertIn("MINOR", res["semver_recommendation"])

    def test_api_endpoints_audit_and_diff(self):
        # 1. Test POST /api/projects/{pid}/contracts/diff
        diff_payload = {
            "old_contract": {
                "contract_id": "CTR-DIFF-01",
                "contract_type": "EVENT_SCHEMA",
                "schema": {"type": "object", "properties": {"user_id": {"type": "string"}}}
            },
            "new_contract": {
                "contract_id": "CTR-DIFF-01",
                "contract_type": "EVENT_SCHEMA",
                "schema": {"type": "object", "properties": {"user_id": {"type": "integer"}}}
            }
        }
        r_diff = self.client.post(f"/api/projects/{self.pid}/contracts/diff", json=diff_payload)
        self.assertEqual(r_diff.status_code, 200)
        data = r_diff.json()
        self.assertTrue(data["is_breaking"])
        self.assertEqual(data["critical_count"], 1)

        # 2. Test POST /api/projects/{pid}/contracts/audit
        r_audit = self.client.post(f"/api/projects/{self.pid}/contracts/audit", json={})
        self.assertEqual(r_audit.status_code, 200)
        audit_data = r_audit.json()
        self.assertIn("total_contracts_checked", audit_data)
        self.assertFalse(audit_data["has_breaking_changes"])


if __name__ == "__main__":
    unittest.main()
