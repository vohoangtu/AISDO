import unittest
from app.event_bus import EventBus, validate_against_schema, run_event_contract_e2e
from app.agents import synthesize_contracts


class TestEventBus(unittest.TestCase):
    def test_01_schema_validation(self):
        schema = {"required": ["a"], "properties": {"a": {"type": "string", "minLength": 3}, "n": {"type": "integer"}}}
        self.assertEqual(validate_against_schema({"a": "abc", "n": 1}, schema), [])
        self.assertTrue(validate_against_schema({}, schema))
        self.assertTrue(validate_against_schema({"a": "ab"}, schema))
        self.assertTrue(validate_against_schema({"a": "abc", "n": "x"}, schema))

    def test_02_publish_subscribe_and_dead_letter(self):
        bus = EventBus()
        bus.register_topic("t", {"required": ["x"], "properties": {"x": {"type": "integer"}}})
        got = []
        bus.subscribe("t", got.append)
        self.assertEqual(bus.publish("t", {"x": 1})["delivered"], 1)
        self.assertEqual(bus.publish("t", {"y": 1})["delivered"], 0)
        self.assertEqual(len(got), 1)
        self.assertEqual(len(bus.dead_letters), 1)

    def test_03_e2e_on_synthesized_contracts(self):
        res = run_event_contract_e2e(synthesize_contracts("Pet Care", "thú cưng"))
        self.assertTrue(res["passed"], res["findings"])
        self.assertGreaterEqual(res["contracts_checked"], 1)


if __name__ == "__main__":
    unittest.main()
