"""Contract Breaking-Change Sentinel (BCS).
Phát hiện và phân tích các thay đổi phá vỡ tương thích ngược (Backward Incompatible / Breaking Changes)
giữa các phiên bản Interface Contracts (OpenAPI 3.1 REST APIs & Event-Driven JSON Schemas)
theo chuẩn Semantic Versioning (SemVer) cho kiến trúc phân tán Enterprise Multi-System.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class BreakingChangeFinding:
    change_type: str  # REMOVED_ENDPOINT, NEW_REQUIRED_FIELD, TYPE_MUTATION, REMOVED_FIELD, etc.
    severity: str     # CRITICAL, HIGH, MEDIUM, INFO
    location: str     # Path hoặc JSON pointer (vd: /api/v1/orders POST requestBody.amount)
    description: str
    impacted_consumers: List[str] = field(default_factory=list)
    suggested_fix: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "change_type": self.change_type,
            "severity": self.severity,
            "location": self.location,
            "description": self.description,
            "impacted_consumers": self.impacted_consumers,
            "suggested_fix": self.suggested_fix,
        }


class ContractBreakingChangeSentinel:
    """Sentinel kiểm soát và so sánh hợp đồng liên phân hệ, bảo vệ hệ thống khỏi runtime failure do phá vỡ API."""

    def compare_contracts(
        self,
        old_contract: Dict[str, Any],
        new_contract: Dict[str, Any],
        consumer_list: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """So sánh hai phiên bản contract (cũ vs mới) và trả về báo cáo Breaking Changes toàn diện."""
        contract_type = (new_contract.get("contract_type") or old_contract.get("contract_type") or "REST_OPENAPI").upper()
        old_schema = old_contract.get("schema") or {}
        new_schema = new_contract.get("schema") or {}
        
        default_consumers = []
        c_raw = new_contract.get("consumer_subsystem") or old_contract.get("consumer_subsystem") or "*"
        if c_raw != "*":
            default_consumers = [c_raw]
        elif consumer_list:
            default_consumers = [c for c in consumer_list if c != (new_contract.get("provider_subsystem") or "")]

        findings: List[BreakingChangeFinding] = []

        if contract_type == "REST_OPENAPI":
            findings.extend(self._diff_openapi(old_schema, new_schema, default_consumers))
        elif contract_type in ("EVENT_SCHEMA", "EVENT_DRIVEN"):
            findings.extend(self._diff_event_schema(old_schema, new_schema, default_consumers))
        else:
            findings.extend(self._diff_generic_json(old_schema, new_schema, default_consumers))

        has_critical = any(f.severity == "CRITICAL" for f in findings)
        has_high = any(f.severity == "HIGH" for f in findings)
        is_breaking = has_critical or has_high

        semver_rec = "PATCH (Tương thích 100%, chỉ cập nhật mô tả/tài liệu)"
        if is_breaking:
            semver_rec = "MAJOR (Bắt buộc tăng phiên bản Major v2.0 - Phá vỡ tương thích ngược!)"
        elif any(f.severity in ("MEDIUM", "INFO") for f in findings):
            semver_rec = "MINOR (Tương thích ngược - Có bổ sung endpoint/trường mới)"

        all_impacted: Set[str] = set()
        for f in findings:
            all_impacted.update(f.impacted_consumers)

        return {
            "contract_id": new_contract.get("contract_id") or old_contract.get("contract_id") or "UNKNOWN",
            "title": new_contract.get("title") or old_contract.get("title") or "Interface Contract",
            "contract_type": contract_type,
            "provider_subsystem": new_contract.get("provider_subsystem") or old_contract.get("provider_subsystem"),
            "timestamp": datetime.now().isoformat(),
            "is_breaking": is_breaking,
            "findings_count": len(findings),
            "critical_count": sum(1 for f in findings if f.severity == "CRITICAL"),
            "high_count": sum(1 for f in findings if f.severity == "HIGH"),
            "semver_recommendation": semver_rec,
            "impacted_subsystems": sorted(all_impacted),
            "findings": [f.to_dict() for f in findings],
        }

    # -------------------------------------------------------------------------
    # REST OpenAPI 3.x Diffing
    # -------------------------------------------------------------------------
    def _diff_openapi(
        self, old_spec: Dict[str, Any], new_spec: Dict[str, Any], consumers: List[str]
    ) -> List[BreakingChangeFinding]:
        findings: List[BreakingChangeFinding] = []
        old_paths: Dict[str, Any] = old_spec.get("paths", {})
        new_paths: Dict[str, Any] = new_spec.get("paths", {})

        # 1. Endpoint bị xóa (Path level)
        for path in old_paths:
            if path not in new_paths:
                findings.append(BreakingChangeFinding(
                    change_type="REMOVED_ENDPOINT",
                    severity="CRITICAL",
                    location=f"paths['{path}']",
                    description=f"Endpoint `{path}` đã bị xóa hoàn toàn khỏi hợp đồng API.",
                    impacted_consumers=consumers,
                    suggested_fix=f"Duy trì endpoint `{path}` với trạng thái @deprecated hoặc nâng Major Version."
                ))
            else:
                # 2. HTTP Method bị xóa (Method level)
                old_ops = old_paths[path]
                new_ops = new_paths[path]
                for method in ("get", "post", "put", "delete", "patch"):
                    if method in old_ops and method not in new_ops:
                        findings.append(BreakingChangeFinding(
                            change_type="REMOVED_METHOD",
                            severity="CRITICAL",
                            location=f"paths['{path}'].{method.upper()}",
                            description=f"Phương thức HTTP `{method.upper()} {path}` đã bị xóa.",
                            impacted_consumers=consumers,
                            suggested_fix=f"Giữ lại phương thức `{method.upper()}` hoặc chuyển hướng 301/308."
                        ))
                    elif method in old_ops and method in new_ops:
                        # 3. Phân tích chi tiết từng operation
                        findings.extend(self._diff_operation(
                            path, method.upper(), old_ops[method], new_ops[method], consumers
                        ))

        # Endpoint mới (Non-breaking INFO)
        for path in new_paths:
            if path not in old_paths:
                findings.append(BreakingChangeFinding(
                    change_type="NEW_ENDPOINT",
                    severity="INFO",
                    location=f"paths['{path}']",
                    description=f"Bổ sung endpoint mới `{path}` (Tương thích ngược).",
                    impacted_consumers=[]
                ))

        return findings

    def _diff_operation(
        self, path: str, method: str, old_op: Dict[str, Any], new_op: Dict[str, Any], consumers: List[str]
    ) -> List[BreakingChangeFinding]:
        findings: List[BreakingChangeFinding] = []

        # Parameters check
        old_params = {f"{p.get('name')}:{p.get('in')}": p for p in old_op.get("parameters", []) if isinstance(p, dict)}
        new_params = {f"{p.get('name')}:{p.get('in')}": p for p in new_op.get("parameters", []) if isinstance(p, dict)}

        for k, np in new_params.items():
            if k not in old_params and np.get("required") is True and "default" not in np:
                findings.append(BreakingChangeFinding(
                    change_type="NEW_REQUIRED_PARAM",
                    severity="CRITICAL",
                    location=f"{method} {path} -> parameter '{np.get('name')}' ({np.get('in')})",
                    description=f"Bổ sung tham số bắt buộc mới `{np.get('name')}` không có giá trị mặc định.",
                    impacted_consumers=consumers,
                    suggested_fix="Đặt `required: false` kèm giá trị `default` hợp lệ."
                ))
            elif k in old_params:
                op = old_params[k]
                ot = op.get("schema", {}).get("type") or op.get("type")
                nt = np.get("schema", {}).get("type") or np.get("type")
                if ot and nt and ot != nt:
                    findings.append(BreakingChangeFinding(
                        change_type="PARAM_TYPE_MUTATION",
                        severity="CRITICAL",
                        location=f"{method} {path} -> parameter '{np.get('name')}'",
                        description=f"Kiểu dữ liệu của tham số `{np.get('name')}` thay đổi từ `{ot}` sang `{nt}`.",
                        impacted_consumers=consumers,
                        suggested_fix="Hỗ trợ cả hai kiểu dữ liệu hoặc parse mềm."
                    ))

        # Request Body Schema check
        old_req_schema = self._extract_body_schema(old_op.get("requestBody", {}))
        new_req_schema = self._extract_body_schema(new_op.get("requestBody", {}))
        if old_req_schema and new_req_schema:
            findings.extend(self._diff_json_schema(
                old_req_schema, new_req_schema, f"{method} {path} -> requestBody", consumers, is_request=True
            ))

        # Response Status check
        old_resps = old_op.get("responses", {})
        new_resps = new_op.get("responses", {})
        for code in ("200", "201", "202", "204"):
            if code in old_resps and code not in new_resps:
                findings.append(BreakingChangeFinding(
                    change_type="REMOVED_SUCCESS_STATUS",
                    severity="CRITICAL",
                    location=f"{method} {path} -> responses['{code}']",
                    description=f"Mã phản hồi thành công `{code}` bị xóa khỏi endpoint.",
                    impacted_consumers=consumers,
                    suggested_fix=f"Duy trì mã phản hồi `{code}`."
                ))
            elif code in old_resps and code in new_resps:
                old_res_schema = self._extract_body_schema(old_resps[code])
                new_res_schema = self._extract_body_schema(new_resps[code])
                if old_res_schema and new_res_schema:
                    findings.extend(self._diff_json_schema(
                        old_res_schema, new_res_schema, f"{method} {path} -> response[{code}]", consumers, is_request=False
                    ))

        return findings

    def _extract_body_schema(self, body_obj: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(body_obj, dict):
            return {}
        content = body_obj.get("content", {})
        for media_type in ("application/json", "application/problem+json", "*/*"):
            if media_type in content and "schema" in content[media_type]:
                return content[media_type]["schema"]
        return body_obj.get("schema", {})

    # -------------------------------------------------------------------------
    # Event-Driven JSON Schema Diffing
    # -------------------------------------------------------------------------
    def _diff_event_schema(
        self, old_schema: Dict[str, Any], new_schema: Dict[str, Any], consumers: List[str]
    ) -> List[BreakingChangeFinding]:
        return self._diff_json_schema(old_schema, new_schema, "Event Payload", consumers, is_request=False)

    def _diff_json_schema(
        self,
        old_s: Dict[str, Any],
        new_s: Dict[str, Any],
        prefix: str,
        consumers: List[str],
        is_request: bool = False
    ) -> List[BreakingChangeFinding]:
        findings: List[BreakingChangeFinding] = []
        if not isinstance(old_s, dict) or not isinstance(new_s, dict):
            return findings

        # Kiểm tra kiểu schema gốc
        old_type = old_s.get("type", "object")
        new_type = new_s.get("type", "object")
        if old_type != new_type:
            findings.append(BreakingChangeFinding(
                change_type="SCHEMA_TYPE_MUTATION",
                severity="CRITICAL",
                location=prefix,
                description=f"Kiểu dữ liệu cấp cao nhất thay đổi từ `{old_type}` sang `{new_type}`.",
                impacted_consumers=consumers,
                suggested_fix="Giữ nguyên kiểu root container."
            ))
            return findings

        old_props = old_s.get("properties", {})
        new_props = new_s.get("properties", {})
        old_req = set(old_s.get("required") or [])
        new_req = set(new_s.get("required") or [])

        # Với Request Body: Thêm trường required mới -> BREAKING CRITICAL
        if is_request:
            added_req = new_req - old_req
            for fld in added_req:
                findings.append(BreakingChangeFinding(
                    change_type="NEW_REQUIRED_REQUEST_FIELD",
                    severity="CRITICAL",
                    location=f"{prefix}.{fld}",
                    description=f"Thêm trường bắt buộc mới `{fld}` vào Request Body.",
                    impacted_consumers=consumers,
                    suggested_fix=f"Đưa `{fld}` vào diện tùy chọn (optional) hoặc cung cấp default."
                ))

        # Với Response/Event Body: Xóa trường cũ -> BREAKING HIGH/CRITICAL (Consumer phụ thuộc sẽ nhận None)
        for fld, o_sub in old_props.items():
            if fld not in new_props:
                sev = "HIGH" if not is_request else "MEDIUM"
                findings.append(BreakingChangeFinding(
                    change_type="REMOVED_PAYLOAD_FIELD",
                    severity=sev,
                    location=f"{prefix}.{fld}",
                    description=f"Trường `{fld}` đã bị gỡ bỏ khỏi payload dữ liệu.",
                    impacted_consumers=consumers,
                    suggested_fix=f"Giữ lại `{fld}` và trả về null / default thay vì xóa."
                ))
            else:
                n_sub = new_props[fld]
                ot = o_sub.get("type") if isinstance(o_sub, dict) else None
                nt = n_sub.get("type") if isinstance(n_sub, dict) else None
                if ot and nt and ot != nt:
                    findings.append(BreakingChangeFinding(
                        change_type="FIELD_TYPE_MUTATION",
                        severity="CRITICAL",
                        location=f"{prefix}.{fld}",
                        description=f"Trường `{fld}` bị đổi kiểu dữ liệu từ `{ot}` sang `{nt}`.",
                        impacted_consumers=consumers,
                        suggested_fix=f"Giữ kiểu `{ot}` hoặc hỗ trợ Union/AnyOf `{ot} | {nt}`."
                    ))
                # Đệ quy nếu là object lồng nhau
                if isinstance(o_sub, dict) and isinstance(n_sub, dict):
                    if o_sub.get("type") == "object" and n_sub.get("type") == "object":
                        findings.extend(self._diff_json_schema(
                            o_sub, n_sub, f"{prefix}.{fld}", consumers, is_request=is_request
                        ))

        # Với Response/Event: Bổ sung trường mới -> Non-breaking (INFO)
        for fld in new_props:
            if fld not in old_props:
                findings.append(BreakingChangeFinding(
                    change_type="NEW_PAYLOAD_FIELD",
                    severity="INFO",
                    location=f"{prefix}.{fld}",
                    description=f"Bổ sung trường dữ liệu mới `{fld}` (Tương thích ngược).",
                    impacted_consumers=[]
                ))

        return findings

    def _diff_generic_json(
        self, old_obj: Any, new_obj: Any, consumers: List[str]
    ) -> List[BreakingChangeFinding]:
        findings: List[BreakingChangeFinding] = []
        if type(old_obj) != type(new_obj):
            findings.append(BreakingChangeFinding(
                change_type="ROOT_TYPE_MISMATCH",
                severity="CRITICAL",
                location="root",
                description=f"Kiểu dữ liệu thay đổi từ {type(old_obj).__name__} sang {type(new_obj).__name__}.",
                impacted_consumers=consumers
            ))
        return findings


contract_sentinel = ContractBreakingChangeSentinel()
