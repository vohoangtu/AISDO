"""In-process Cross-Context Event Bus for AISDO.
Validates event payloads against EVENT_SCHEMA interface contracts and simulates
provider -> consumer message flow between Bounded Contexts for E2E integration tests.
"""
import hashlib
from datetime import datetime
from typing import Dict, Any, List, Callable, Optional

_TYPE_MAP = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "object": dict,
    "array": list,
}


def validate_against_schema(payload: Dict[str, Any], schema: Dict[str, Any]) -> List[str]:
    """Minimal JSON-Schema validator (required, type, minLength, maxLength). Returns error list."""
    errors: List[str] = []
    if not isinstance(payload, dict):
        return ["payload must be an object"]
    for key in schema.get("required", []):
        if key not in payload:
            errors.append(f"missing required field '{key}'")
    for key, spec in (schema.get("properties") or {}).items():
        if key not in payload:
            continue
        val = payload[key]
        expected = _TYPE_MAP.get(spec.get("type", ""))
        if expected and (not isinstance(val, expected) or (spec.get("type") == "integer" and isinstance(val, bool))):
            errors.append(f"field '{key}' must be {spec.get('type')}")
            continue
        if isinstance(val, str):
            if "minLength" in spec and len(val) < spec["minLength"]:
                errors.append(f"field '{key}' shorter than {spec['minLength']}")
            if "maxLength" in spec and len(val) > spec["maxLength"]:
                errors.append(f"field '{key}' longer than {spec['maxLength']}")
    return errors


class EventBus:
    def __init__(self) -> None:
        self._subs: Dict[str, List[Callable[[Dict[str, Any]], None]]] = {}
        self._schemas: Dict[str, Dict[str, Any]] = {}
        self.dead_letters: List[Dict[str, Any]] = []

    def register_topic(self, topic: str, schema: Dict[str, Any]) -> None:
        self._schemas[topic] = schema

    def subscribe(self, topic: str, handler: Callable[[Dict[str, Any]], None]) -> None:
        self._subs.setdefault(topic, []).append(handler)

    def publish(self, topic: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        errors = validate_against_schema(payload, self._schemas.get(topic, {}))
        if errors:
            self.dead_letters.append({"topic": topic, "payload": payload, "errors": errors})
            return {"delivered": 0, "errors": errors}
        delivered = 0
        for h in self._subs.get(topic, []):
            h(payload)
            delivered += 1
        return {"delivered": delivered, "errors": []}


def run_event_contract_e2e(contracts: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Simulates provider->consumer flow for every EVENT_SCHEMA contract, including a negative (malformed) case."""
    event_contracts = [c for c in contracts if c.get("contract_type") == "EVENT_SCHEMA"]
    findings: List[str] = []
    for c in event_contracts:
        cid = c.get("contract_id", "CTR")
        schema = c.get("schema", {}) or {}
        bus = EventBus()
        bus.register_topic(cid, schema)
        received: List[Dict[str, Any]] = []
        bus.subscribe(cid, received.append)

        good: Dict[str, Any] = {}
        for k, spec in (schema.get("properties") or {}).items():
            t = spec.get("type")
            if t == "integer":
                good[k] = 1
            elif t == "string" and "minLength" in spec:
                good[k] = hashlib.sha256(k.encode()).hexdigest()[: spec["minLength"]].ljust(spec["minLength"], "0")
            elif t == "string":
                good[k] = datetime.now().isoformat() if spec.get("format") == "date-time" else f"{k}-1"
            elif t == "boolean":
                good[k] = True
            elif t == "number":
                good[k] = 1.0
            elif t == "object":
                good[k] = {}
            elif t == "array":
                good[k] = []
        if bus.publish(cid, good)["delivered"] != 1 or len(received) != 1:
            findings.append(f"{cid}: consumer did not receive a valid event")
        if schema.get("required") and bus.publish(cid, {})["delivered"] != 0:
            findings.append(f"{cid}: malformed event was not rejected")
    return {"passed": not findings, "contracts_checked": len(event_contracts), "findings": findings}
