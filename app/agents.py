import os
import re
import json
from typing import Dict, Any, List, Optional, Tuple
from app.llm_client import llm_client
from app.planning_retry import planning_call
from app.templates import get_sections_for_stage, get_tech_stack_info, get_scale_tier_info


def parse_markdown_into_sections(full_markdown: str, stage_id: int) -> Dict[str, Dict[str, str]]:
    """Splits a full stage Markdown document into modular sections keyed by STAGE_SECTIONS keys."""
    specs = get_sections_for_stage(stage_id)
    if not specs:
        return {}

    result: Dict[str, Dict[str, str]] = {}
    # Split only on top-level numbered headers like '## 1. ' or '## PHẦN 1:'
    chunks = re.split(r"(?m)^(?=#{2}\s+(?:PHẦN\s+)?\d+[\.:]\s+)", full_markdown or "")
    numbered_chunks = [c.strip() for c in chunks if re.match(r"^#{2}\s+(?:PHẦN\s+)?\d+[\.:]\s+", c.strip())]
    if not numbered_chunks:
        chunks = re.split(r"(?m)^(?=#{2,3}\s+(?:PHẦN\s+)?\d+[\.:]\s+)", full_markdown or "")
        numbered_chunks = [c.strip() for c in chunks if re.match(r"^#{2,3}\s+(?:PHẦN\s+)?\d+[\.:]\s+", c.strip())]

    for idx, spec in enumerate(specs):
        key = spec["key"]
        title = spec["title"]
        if idx < len(numbered_chunks):
            result[key] = {"key": key, "title": title, "content": numbered_chunks[idx]}
        else:
            result[key] = {"key": key, "title": title, "content": ""}

    # If no numbered chunks matched, put full content in first section and populate titles
    if not numbered_chunks and specs:
        first_key = specs[0]["key"]
        result[first_key]["content"] = (full_markdown or "").strip()

    return result


def compose_markdown_from_sections(header_banner: str, sections_map: Dict[str, Dict[str, str]], stage_id: int) -> str:
    """Re-assembles the full Markdown document from individual modular sections in canonical order."""
    specs = get_sections_for_stage(stage_id)
    parts = [header_banner.strip()] if header_banner.strip() else []
    for spec in specs:
        key = spec["key"]
        sec = sections_map.get(key)
        if sec and sec.get("content", "").strip():
            parts.append(sec["content"].strip())
    return "\n\n---\n\n".join(parts)


class AIAgent:
    def __init__(self, name: str, role: str, persona: str, default_tier: str = "reasoning"):
        self.name = name
        self.role = role
        self.persona = persona
        self.default_tier = default_tier

    async def execute_task(
        self,
        prompt: str,
        system_override: Optional[str] = None,
        tier: Optional[str] = None,
        max_tokens: int = 3800,
        timeout: float = 180.0,
        constitution: Optional[str] = None
    ) -> str:
        system_content = system_override or self.persona
        if constitution and constitution.strip():
            system_content = (
                f"{system_content}\n\n"
                f"=== PROJECT CONSTITUTION (NON-NEGOTIABLE INVARIANTS) ===\n"
                f"{constitution.strip()}\n"
                f"========================================================\n"
            )
        messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": prompt}
        ]
        raw = await llm_client.chat_completion(
            messages,
            tier=tier or self.default_tier,
            temperature=0.3,
            max_tokens=max_tokens,
            timeout=timeout
        )
        if raw:
            raw = re.sub(r"</?final_answer>", "", raw, flags=re.IGNORECASE).strip()
            raw = re.sub(r"<think>[\s\S]*?</think>", "", raw, flags=re.IGNORECASE).strip()
        return raw


def synthesize_domain_metadata(project_name: str, idea: str = "") -> Dict[str, Any]:
    text = (project_name + " " + (idea or "")).lower()
    clean_pname = re.sub(r"[^a-zA-Z0-9]+", " ", project_name).strip()
    words = clean_pname.split()
    base_prefix = words[0].lower() if words else "core"

    # Domain keyword heuristics
    if any(k in text for k in ["pet", "thú cưng", "chó", "mèo", "khám", "tiêm chủng"]):
        entity_name = "PetAppointment"
        table_name = "pet_appointments"
        audit_table = "pet_care_audit_events"
        service_class = "PetAppointmentService"
        guard_class = "PetHealthGuard"
        analytics_class = "PetCareAnalytics"
        mod_repo = "appointment_repository"
        mod_core = "appointment_service"
        mod_sec = "pet_health_guard"
        mod_val = "appointment_validator"
        mod_api = "appointment_api_controller"
        mod_stat = "pet_care_analytics"
        mod_res = "resilience_circuit_breaker"
        entity_desc = "Hồ sơ lịch hẹn khám & tiêm chủng thú cưng"
        field_primary = "appointment_id"
        field_name = "pet_name"
        endpoint = "/api/v1/appointments"
        sample_name = "Lịch khám Mèo MiMi"
    elif any(k in text for k in ["food", "món", "quán", "giao hàng", "shipper", "bếp", "đặt món"]):
        entity_name = "FoodOrder"
        table_name = "food_orders"
        audit_table = "order_audit_events"
        service_class = "FoodOrderService"
        guard_class = "DeliverySecurityGuard"
        analytics_class = "FoodQuickAnalytics"
        mod_repo = "order_repository"
        mod_core = "order_service"
        mod_sec = "delivery_security_guard"
        mod_val = "order_validator"
        mod_api = "order_api_controller"
        mod_stat = "order_analytics"
        mod_res = "resilience_circuit_breaker"
        entity_desc = "Đơn đặt món ăn giao hàng tận nơi"
        field_primary = "order_id"
        field_name = "customer_name"
        endpoint = "/api/v1/orders"
        sample_name = "Đơn giao Cơm gà Hội An"
    elif any(k in text for k in ["agent", "karma", "kiếm tiền", "tự động", "bot"]):
        entity_name = "AgentTask"
        table_name = "agent_tasks"
        audit_table = "agent_execution_audit_events"
        service_class = "AgentWorkflowService"
        guard_class = "AgentSecurityGuard"
        analytics_class = "RevenueAnalytics"
        mod_repo = "agent_task_repository"
        mod_core = "agent_workflow_service"
        mod_sec = "agent_security_guard"
        mod_val = "agent_task_validator"
        mod_api = "agent_api_controller"
        mod_stat = "revenue_analytics"
        mod_res = "resilience_circuit_breaker"
        entity_desc = "Tác vụ tự trị và luồng sinh doanh thu của Agent"
        field_primary = "task_id"
        field_name = "task_name"
        endpoint = "/api/v1/agent/tasks"
        sample_name = "Chiến dịch sinh doanh thu tự động"
    elif any(k in text for k in ["bank", "thanh toán", "tiền tệ", "đối soát", "ngân hàng", "tài chính", "zero-trust"]):
        entity_name = "TransactionRecord"
        table_name = "financial_transactions"
        audit_table = "transaction_audit_events"
        service_class = "FinancialTransactionService"
        guard_class = "TransactionSecurityGuard"
        analytics_class = "ReconciliationAnalytics"
        mod_repo = "transaction_repository"
        mod_core = "transaction_service"
        mod_sec = "transaction_security_guard"
        mod_val = "transaction_validator"
        mod_api = "transaction_api_controller"
        mod_stat = "reconciliation_analytics"
        mod_res = "resilience_circuit_breaker"
        entity_desc = "Bản ghi giao dịch và đối soát tài chính số"
        field_primary = "transaction_id"
        field_name = "account_holder"
        endpoint = "/api/v1/transactions"
        sample_name = "Giao dịch chuyển tiền liên ngân hàng"
    else:
        pascal_name = "".join(w.capitalize() for w in words) or "Domain"
        entity_name = f"{pascal_name}Record"
        table_name = f"{base_prefix}_records"
        audit_table = f"{base_prefix}_audit_events"
        service_class = f"{pascal_name}Service"
        guard_class = f"{pascal_name}SecurityGuard"
        analytics_class = f"{pascal_name}Analytics"
        mod_repo = f"{base_prefix}_repository"
        mod_core = f"{base_prefix}_service"
        mod_sec = f"{base_prefix}_security_guard"
        mod_val = f"{base_prefix}_validator"
        mod_api = f"{base_prefix}_api_controller"
        mod_stat = f"{base_prefix}_analytics"
        mod_res = "resilience_circuit_breaker"
        entity_desc = f"Bản ghi nghiệp vụ cốt lõi của {project_name}"
        field_primary = "record_id"
        field_name = "name"
        endpoint = f"/api/v1/{base_prefix}/records"
        sample_name = f"Bản ghi {project_name}"

    return {
        "entity_name": entity_name,
        "table_name": table_name,
        "audit_table": audit_table,
        "service_class": service_class,
        "guard_class": guard_class,
        "analytics_class": analytics_class,
        "mod_repo": mod_repo,
        "mod_core": mod_core,
        "mod_sec": mod_sec,
        "mod_val": mod_val,
        "mod_api": mod_api,
        "mod_stat": mod_stat,
        "mod_res": mod_res,
        "entity_desc": entity_desc,
        "field_primary": field_primary,
        "field_name": field_name,
        "endpoint": endpoint,
        "sample_name": sample_name,
        "prefix": base_prefix
    }


def synthesize_subsystems(project_name: str, idea: str = "") -> List[Dict[str, Any]]:
    """Synthesizes DDD Bounded Contexts / Subsystems for high-scale enterprise decomposition."""
    meta = synthesize_domain_metadata(project_name, idea)
    p = meta["prefix"]
    return [
        {
            "subsystem_id": f"sub_{p}_core",
            "name": f"Core {meta['entity_name']} Workflow & Repository",
            "prefix": (p.upper()[:4] or "CORE"),
            "description": f"Quản lý vòng đời và lưu trữ dữ liệu bền vững của {meta['entity_desc']}.",
            "lead_agent": "Alex (Senior Dev)",
            "status": "ACTIVE"
        },
        {
            "subsystem_id": f"sub_{p}_security",
            "name": f"{meta['guard_class']} & Cryptographic Audit Guard",
            "prefix": "SEC",
            "description": f"Kiểm soát an ninh mật mã, băm SHA-256, chuỗi audit append-only và Circuit Breaker.",
            "lead_agent": "Bob (Architect)",
            "status": "ACTIVE"
        },
        {
            "subsystem_id": f"sub_{p}_telemetry",
            "name": f"{meta['analytics_class']} & Operational Observability",
            "prefix": "TEL",
            "description": f"Tổng hợp chỉ số KPI vận hành, đo đạc SLA và phát hiện điểm dị thường.",
            "lead_agent": "Charlie (QA Lead)",
            "status": "ACTIVE"
        }
    ]


def synthesize_contracts(project_name: str, idea: str = "") -> List[Dict[str, Any]]:
    """Synthesizes Interface Contracts (OpenAPI & Event Schemas) connecting the Bounded Contexts."""
    meta = synthesize_domain_metadata(project_name, idea)
    p = meta["prefix"]
    return [
        {
            "contract_id": "CTR-01",
            "provider_subsystem": f"sub_{p}_core",
            "consumer_subsystem": "*",
            "contract_type": "REST_OPENAPI",
            "title": f"REST API Contract for {meta['entity_name']} Lifecycle",
            "schema": {
                "openapi": "3.1.0",
                "info": {"title": f"{project_name} Core API", "version": "1.0.0"},
                "paths": {
                    meta["endpoint"]: {
                        "post": {"summary": f"Register {meta['entity_name']}", "responses": {"201": {"description": "Created"}}},
                        "get": {"summary": f"List {meta['entity_name']} records", "responses": {"200": {"description": "OK"}}}
                    },
                    f"{meta['endpoint']}/{{id}}": {
                        "get": {"summary": "Get by ID and verify integrity", "responses": {"200": {"description": "OK"}, "404": {"description": "Not Found"}}}
                    }
                }
            },
            "status": "ACTIVE"
        },
        {
            "contract_id": "CTR-02",
            "provider_subsystem": f"sub_{p}_security",
            "consumer_subsystem": f"sub_{p}_core",
            "contract_type": "EVENT_SCHEMA",
            "title": f"Audit Chain Integrity & Tamper Event Schema",
            "schema": {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "title": "AuditEventPayload",
                "type": "object",
                "required": ["event_id", "record_id", "prev_hash", "entry_hash", "timestamp"],
                "properties": {
                    "event_id": {"type": "integer"},
                    "record_id": {"type": "string"},
                    "prev_hash": {"type": "string", "minLength": 64, "maxLength": 64},
                    "entry_hash": {"type": "string", "minLength": 64, "maxLength": 64},
                    "timestamp": {"type": "string", "format": "date-time"}
                }
            },
            "status": "ACTIVE"
        }
    ]


class PMAgent(AIAgent):
    def __init__(self):
        super().__init__(
            name="Alice",
            role="Lead Product Manager & Principal BA",
            persona=(
                "Bạn là Alice, Principal Business Analyst & Lead Product Manager cấp Enterprise. "
                "Bạn có tư duy phân tích sắc bén: luôn bóc tách rõ bài toán cốt lõi, giới hạn phạm vi In-Scope/Out-of-Scope, "
                "nhận diện rủi ro sớm, viết User Stories chuẩn BDD (Given-When-Then) kèm Acceptance Criteria định lượng, "
                "bảng yêu cầu có nguồn truy vết; chỉ tiêu chưa được xác nhận phải ghi rõ là đề xuất."
            ),
            default_tier="reasoning"
        )

    @staticmethod
    def _requirements_context(project_name: str, idea: str) -> str:
        return f"""NGUỒN YÊU CẦU GỐC — Dự án: {project_name}
<original_requirements>
{idea}
</original_requirements>
QUY TẮC BÁM SÁT INPUT:
- Yêu cầu gốc và chỉ đạo bổ sung của người dùng quyết định phạm vi; hồ sơ Stage 01 và mẫu cấu trúc chỉ là tham khảo.
- Không biến chức năng nội bộ AISDO (AI agents, SDLC gates, ký duyệt, sinh mã) thành chức năng sản phẩm nếu input không yêu cầu.
- Giữ đủ chức năng, đối tượng, ràng buộc và phạm vi loại trừ trong input; không tự thêm nghiệp vụ để đủ số lượng mục của mẫu.
- Mỗi REQ/User Story phải nêu nguồn tương ứng từ input. Nội dung suy diễn, KPI/SLA và công nghệ chưa được yêu cầu phải ghi rõ 'Đề xuất — cần xác nhận'.
- Thông tin thiếu phải ghi 'Chưa xác định' và câu hỏi làm rõ, không trình bày giả định như yêu cầu đã chốt.
"""

    async def generate_intake_dossier(self, project_name: str, idea: str, project_type: str, privacy_mode: bool, workspace_path: str, po_clarifications: Optional[List[Dict[str, Any]]] = None, tech_stack: str = "", scale_tier: str = "", scenario: str = "") -> str:
        sections = get_sections_for_stage(1, scenario)
        sec_instructions = "\n".join([f"- **{s['title']}**: {s['prompt']}" for s in sections])
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        tier_info = get_scale_tier_info(scale_tier) if scale_tier else {}
        stack_block = ""
        if stack_info:
            stack_block = (
                f"\nTech Stack đã chọn từ đầu dự án: `{tech_stack}` — **{stack_info.get('name')}** "
                f"(Language: `{stack_info.get('language')} {stack_info.get('version')}`, Framework: `{stack_info.get('framework')}`, "
                f"Layers: `{json.dumps(stack_info.get('layers', {}))}`, Test command: `{stack_info.get('test_command')}`)."
                f"\nQuy mô mục tiêu (Scale Tier): `{scale_tier or '1k'}` ({tier_info.get('title', 'Tier 1: 1.000 CCU')})."
                "\nBẮT BUỘC: Tôn trọng tuyệt đối lựa chọn Tech Stack này của dự án; KHÔNG tự ý đề xuất hoặc đổi sang ngôn ngữ/framework khác."
            )
        po_block = ""
        if po_clarifications:
            confirmed_items = [
                f"- **{c.get('id', 'Q-01')}**: {c.get('question')} => **CHỈ ĐẠO PRODUCT OWNER:** {c.get('answer') or c.get('recommendation')}"
                for c in po_clarifications
            ]
            po_block = (
                "\n\n### CHỈ ĐẠO XÁC NHẬN CHÍNH THỨC TỪ PRODUCT OWNER (SCOPE BASELINE CONFIRMED):\n"
                + "\n".join(confirmed_items)
                + "\nBẮT BUỘC: Đóng băng Scope Baseline theo đúng các chỉ đạo trên; lập Bảng Chốt Phản Hồi Từ Product Owner tại Mục 2.3 và không để trạng thái 'Chưa xác định' đối với các câu hỏi này."
            )
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Mô tả yêu cầu ban đầu từ người dùng: {idea}
Mô hình SDLC: {project_type.upper()}
Workspace cô lập: {workspace_path}{stack_block}
Chính sách xử lý dữ liệu: {'Chỉ dùng endpoint OpenAI-compatible trên loopback; AISDO không gửi prompt tới agent CLI bên ngoài. Chính sách chuyển tiếp/lưu trữ phía local gateway do gateway quản lý.' if privacy_mode else 'Dùng engine/provider đang được cấu hình.'}{po_block}

Hãy thực hiện **Phân tích Khả thi, Phạm vi & Rủi ro Ban đầu (Stage 01 — Executive Intake Dossier)** thật sâu sắc bằng tiếng Việt.
BẮT BUỘC chia thành đúng 3 phần đánh số rõ ràng bằng tiêu đề `## 1. ...`, `## 2. ...`, `## 3. ...` theo cấu trúc:
{sec_instructions}

Trình bày bằng Markdown với bảng phạm vi ánh xạ từng yêu cầu gốc (INPUT-001, INPUT-002... theo từng dòng không rỗng) sang phần phân tích tương ứng.
Phân tích mục tiêu kinh doanh, đối tượng sử dụng, từng chức năng và ràng buộc cụ thể; không chỉ chép lại input.
Tách yêu cầu đã xác định, đề xuất cần xác nhận và câu hỏi làm rõ. Không tự chốt Out-of-Scope khi người dùng chưa yêu cầu.
Rủi ro phải gắn với nghiệp vụ thực tế. Không tự chọn công nghệ khác với cấu hình dự án, người duyệt hay chỉ tiêu chưa có nguồn."""
        prompt += "\n\n" + self._requirements_context(project_name, idea)
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=6000)
        if not res or len(res) < 250:
            raise ValueError("AI không trả về Intake đầy đủ; vui lòng thử lại.")
        header = f"# HỒ SƠ TIẾP NHẬN & PHÂN TÍCH KHẢ THI (EXECUTIVE INTAKE DOSSIER)\n*Biên soạn bởi Alice (Principal BA) • Dự án: {project_name} ({project_type.upper()})*"
        if not res.lstrip().startswith("# "):
            return f"{header}\n\n{res}"
        return res

    async def generate_full_prd(self, project_name: str, idea: str, project_type: str, privacy_mode: bool, intake_content: str = "", tech_stack: str = "", scale_tier: str = "", scenario: str = "") -> str:
        sections = get_sections_for_stage(2, scenario)
        sec_instructions = "\n".join([f"- **`## {s['title']}`**: {s['prompt']}" for s in sections])
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        tier_info = get_scale_tier_info(scale_tier) if scale_tier else {}
        stack_block = ""
        if stack_info:
            stack_block = (
                f"\nTech Stack đã chốt của dự án: `{tech_stack}` — **{stack_info.get('name')}** "
                f"(Language: `{stack_info.get('language')} {stack_info.get('version')}`, Framework: `{stack_info.get('framework')}`, "
                f"Layers: `{json.dumps(stack_info.get('layers', {}))}`). "
                f"Scale Tier: `{scale_tier or '1k'}` ({tier_info.get('title', 'Tier 1: 1.000 CCU')}).\n"
                "BẮT BUỘC: Tại Phần 3 (Phân tích Giải pháp Thay thế), phương án được lựa chọn PHẢI là giải pháp sử dụng đúng Tech Stack đã chốt này "
                f"(`{stack_info.get('name')}`), tuyệt đối KHÔNG tự ý đổi sang Next.js, Go, Node.js hay stack khác."
            )
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Ý tưởng & Bài toán cốt lõi: {idea}
Loại hình SDLC: {project_type}{stack_block}
Chính sách xử lý dữ liệu: {'Chỉ dùng endpoint OpenAI-compatible trên loopback; AISDO không gửi prompt tới agent CLI bên ngoài. Chính sách chuyển tiếp/lưu trữ phía local gateway do gateway quản lý.' if privacy_mode else 'Dùng engine/provider đang được cấu hình.'}

Hồ sơ Phân tích Khả thi & Rủi ro từ Stage 01:
{intake_content}

Hãy biên soạn tài liệu **PRD (Product Requirements Document)** cấp Enterprise hoàn chỉnh, chuyên sâu bằng tiếng Việt.
BẮT BUỘC chia thành đúng 6 phần với tiêu đề `## 1. ...` đến `## 6. ...` theo đúng thứ tự:
{sec_instructions}

Yêu cầu chất lượng:
- Có bảng KPI định lượng ở Phần 1.
- User Stories ở Phần 2 phải có đủ `Given` / `When` / `Then` và `AC` cho cả Happy Path lẫn Edge Cases.
- Phần 3 có sơ đồ Mermaid `quadrantChart` chuẩn syntax (không dùng dấu ngoặc đơn/kép trong nhãn điểm).
- Phần 4 có 2 bảng chuẩn ECC Spec-Miner: (1) Bảng REQ đánh số theo số yêu cầu thực tế (`WHEN -> THEN`, `Entities`, `Enforced By`, `Triggers`) và (2) Bảng Luật Bất Biến Nghiệp Vụ INV đánh số theo các luật thực tế (`Domain Invariants`).
- Phần 5 & 6 có bảng NFR SLA định lượng và bảng RACI."""
        prompt += "\n\n" + self._requirements_context(project_name, idea)
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=8000)
        if not res or len(res.strip()) < 300:
            raise ValueError("Không thể sinh PRD đầy đủ từ yêu cầu đầu vào. Vui lòng kiểm tra cấu hình AI và thử lại.")
        return res

    async def generate_single_section(
        self,
        stage_id: int,
        section_spec: Dict[str, str],
        project_name: str,
        idea: str,
        context_doc: str = "",
        human_feedback: str = "",
        tech_stack: str = "",
        scale_tier: str = ""
    ) -> str:
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = f"\nTech Stack đã chốt của dự án: `{tech_stack}` ({stack_info.get('name', tech_stack)}). BẮT BUỘC giữ đúng stack này, không tự ý đổi sang ngôn ngữ/framework khác." if stack_info else ""
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Bài toán cốt lõi: {idea}{stack_note}
Ngữ cảnh liên quan:
{context_doc}

NHIỆM VỤ: Biên soạn chuyên sâu, đầy đủ và chi tiết RIÊNG PHẦN SAU của tài liệu Giai đoạn 0{stage_id}:
Tiêu đề phần: `## {section_spec['title']}`
Yêu cầu chi tiết: {section_spec['prompt']}
{f'CHỈ ĐẠO BỔ SUNG TRỰC TIẾP TỪ CTO (FOX): {human_feedback}' if human_feedback else ''}

Bắt đầu ngay bằng dòng tiêu đề `## {section_spec['title']}` và trình bày đầy đủ bảng biểu, quy tắc nghiệp vụ, không viết tóm tắt hay cắt cụt."""
        prompt += "\n\n" + self._requirements_context(project_name, idea)
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=2800)
        if not res or len(res.strip()) < 120:
            raise ValueError("Không thể sinh phần PRD từ yêu cầu đầu vào. Vui lòng thử lại.")
        if not res.lstrip().startswith("##"):
            res = f"## {section_spec['title']}\n\n{res}"
        return res

    async def generate_section(self, section_spec: Dict[str, Any], project_name: str, idea: str, project_type: str, privacy_mode: bool, tech_stack: str = "", scale_tier: str = "") -> str:
        return await self.generate_full_prd(project_name, idea, project_type, privacy_mode, tech_stack=tech_stack, scale_tier=scale_tier)

    async def revise_section(self, section_spec: Dict[str, Any], previous_content: str, critique_points: List[str], recommendations: List[str], human_feedback: str = "", project_name: str = "", idea: str = "", tech_stack: str = "", scale_tier: str = "") -> str:
        critique_text = "\n".join([f"- {c}" for c in critique_points])
        recs_text = "\n".join([f"- {r}" for r in recommendations])
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = f"\nTech Stack cố định của dự án: `{tech_stack}` ({stack_info.get('name', tech_stack)}). BẮT BUỘC giữ nguyên stack này." if stack_info else ""
        prompt = f"""Tài liệu hiện tại:
{previous_content}
{stack_note}
Điểm cần khắc phục từ Quality Auditor:
{critique_text}

Khuyến nghị cải tiến:
{recs_text}
{f'Chỉ đạo trực tiếp từ CTO (Fox): {human_feedback}' if human_feedback else ''}

HÃY CẬP NHẬT VÀ HOÀN THIỆN LẠI TOÀN BỘ TÀI LIỆU (giữ nguyên cấu trúc các mục đánh số `## 1.`, `## 2.`...) ĐỂ ĐẠT CHUẨN ENTERPRISE >= 9.2/10."""
        prompt += "\n\n" + self._requirements_context(project_name, idea)
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=8000)
        if not res or len(res) < 250:
            raise ValueError("AI không trả về tài liệu đầy đủ; không thể lưu kết quả.")
        return res

class ArchitectAgent(AIAgent):
    def __init__(self):
        super().__init__(
            name="Bob",
            role="Principal Solution Architect & Tech Lead",
            persona=(
                "Bạn là Bob, Principal Enterprise Solution Architect. "
                "Bạn thiết kế giải pháp kỹ thuật có chiều sâu: lập Hồ sơ Quyết định Kiến trúc (ADR Trade-offs), "
                "vẽ sơ đồ Component Flowchart & Sequence Diagram chuẩn Mermaid, ước lượng Capacity Sizing, "
                "thiết kế SQL DDL 3NF chuẩn xác, đặc tả REST API Contracts và phân tích bảo mật STRIDE."
            ),
            default_tier="reasoning"
        )

    async def generate_section(
        self, section_spec: Dict[str, Any], project_name: str, prd_summary: str,
        idea: str = "", project_id: str = "", tech_stack: str = "", scale_tier: str = "", scenario: str = ""
    ) -> str:
        sections = get_sections_for_stage(3, scenario)
        sec_list = "\n".join([f"- **`## {s['title']}`**: {s['prompt']}" for s in sections])
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        tier_info = get_scale_tier_info(scale_tier) if scale_tier else {}
        stack_enforcement = ""
        if stack_info:
            stack_enforcement = (
                f"\n\n### RÀNG BUỘC TECH STACK ĐÃ CHỐT CỦA DỰ ÁN (BẮT BUỘC TUÂN THỦ 100%):\n"
                f"- **Mã Tech Stack:** `{tech_stack}` — **{stack_info.get('name')}**\n"
                f"- **Ngôn ngữ & Phiên bản:** `{stack_info.get('language')} {stack_info.get('version')}` (Framework: `{stack_info.get('framework')}`, File extension: `{stack_info.get('extension')}`)\n"
                f"- **Cấu trúc phân tầng Clean Architecture:** `{json.dumps(stack_info.get('layers', {}))}`\n"
                f"- **Lệnh thực thi kiểm thử chuẩn:** `{stack_info.get('test_command')}`\n"
                f"- **Quy mô hiệu năng (Scale Tier):** `{scale_tier or '1k'}` — `{tier_info.get('title', 'Tier 1: 1.000 CCU')}`\n"
                "- **QUY TẮC SỐNG CÒN:** Toàn bộ Quyết định Kiến trúc (ADR-01..03), Sơ đồ Component/Sequence, Bảng Files to Create/Modify, và Chiến lược truy cập CSDL PHẢI dùng đúng ngôn ngữ/stack đã chọn ở trên. TUYỆT ĐỐI KHÔNG tự ý đổi sang Next.js, Node.js, Go hay stack khác!\n"
            )

        # Cognitive Memory Reflection for Architecture (Hindsight-inspired)
        arch_reflection = ""
        try:
            from app.memory_engine import cognitive_memory
            ref = cognitive_memory.reflect(
                bank_id="architecture",
                query=f"{project_name} {idea}",
                agent_role="Bob (Architect)",
                limit=2,
                project_ids=list(dict.fromkeys(["", project_id])) if project_id else [""],
            )
            if ref and ref.get("text"):
                arch_reflection = f"\n\n{ref['text']}\n"
        except Exception:
            pass

        extra_guidance = ""
        sec_prompt = (section_spec.get("prompt") or "").strip()
        if sec_prompt:
            extra_guidance = f"\n\nCHỈ DẪN & RÀNG BUỘC KỸ THUẬT BỔ SUNG:\n{sec_prompt}\n"

        prompt = f"""Dự án Doanh nghiệp: {project_name}
{stack_enforcement}{arch_reflection}{extra_guidance}
TOÀN BỘ TÀI LIỆU PRD ĐÃ ĐƯỢC DUYỆT TẠI GATE 1 (Bám sát 100% các mã REQ và NFR dưới đây):
{prd_summary}

Hãy thiết kế **Tài liệu Kiến trúc Giải pháp Doanh nghiệp (Enterprise Solution Architecture Document)** hoàn chỉnh bằng tiếng Việt.
BẮT BUỘC chia thành đúng 6 phần với tiêu đề `## 1. ...` đến `## 6. ...` theo thứ tự:
{sec_list}

Quy tắc bắt buộc:
- Phần 1 phải có bảng/mục so sánh các phương án kiến trúc (`ADR-01`, `ADR-02`, `ADR-03`) nêu rõ Option A vs Option B và lý do chọn.
- Phần 2 có cả sơ đồ `flowchart TD` và `sequenceDiagram` (luôn bọc nhãn có ký tự đặc biệt trong dấu ngoặc kép `A["Nhãn (Chi tiết)"]`).
- Phần 3 phải có Bảng `Files to Create / Modify` + `Trình tự Build 6 bước (6-Step Build Sequence)` theo chuẩn ECC Code-Architect và Bảng ước lượng tài nguyên (Sizing).
- Phần 4 có khối mã ```sql ... ``` chứa các bảng `CREATE TABLE`, `CREATE INDEX` và Chiến lược Khóa Chống Race Condition (`Lock Ordering`, `Optimistic Locking version_id` / `FOR UPDATE`) đáp ứng trực tiếp tất cả các `REQ` và `INV` trong PRD.
- Phần 5 & 6 có đặc tả REST API JSON mẫu, bảng phân tích đe dọa STRIDE và sơ đồ `stateDiagram-v2`."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=3600, timeout=600.0)
        if not res or len(res) < 300:
            raise ValueError("AI không trả về kiến trúc đầy đủ; vui lòng thử lại.")
        return res

    async def generate_single_section(
        self,
        section_spec: Dict[str, str],
        project_name: str,
        prd_content: str,
        human_feedback: str = "",
        tech_stack: str = "",
        scale_tier: str = ""
    ) -> str:
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        tier_info = get_scale_tier_info(scale_tier) if scale_tier else {}
        stack_note = ""
        if stack_info:
            stack_note = (
                f"\nTech Stack cố định của dự án: `{tech_stack}` — **{stack_info.get('name')}** "
                f"(Language: `{stack_info.get('language')} {stack_info.get('version')}`, Layers: `{json.dumps(stack_info.get('layers', {}))}`, "
                f"Test command: `{stack_info.get('test_command')}`, Scale Tier: `{scale_tier or '1k'}` — `{tier_info.get('title', 'Tier 1: 1.000 CCU')}`). "
                "BẮT BUỘC giữ đúng stack này, KHÔNG tự ý đổi sang Next.js, Node.js, Go hay stack khác."
            )
        prompt = f"""Dự án Doanh nghiệp: {project_name}{stack_note}
Tài liệu PRD tham chiếu:
{prd_content[:12000]}

NHIỆM VỤ: Thiết kế chuyên sâu RIÊNG PHẦN SAU của Tài liệu Kiến trúc Giải pháp (Stage 03):
Tiêu đề phần: `## {section_spec['title']}`
Yêu cầu kỹ thuật: {section_spec['prompt']}
{f'CHỈ ĐẠO TRỰC TIẾP TỪ CTO (FOX): {human_feedback}' if human_feedback else ''}

Bắt đầu ngay bằng dòng tiêu đề `## {section_spec['title']}` và viết chi tiết cấp độ Production."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=3000)
        if not res or len(res) < 120:
            raise ValueError("AI không trả về tài liệu đầy đủ; không thể lưu kết quả.")
        if not res.lstrip().startswith("##"):
            res = f"## {section_spec['title']}\n\n{res}"
        return res

    async def revise_section(self, section_spec: Dict[str, Any], previous_content: str, critique_points: List[str], recommendations: List[str], human_feedback: str = "", tech_stack: str = "", scale_tier: str = "") -> str:
        critique_text = "\n".join([f"- {c}" for c in critique_points])
        recs_text = "\n".join([f"- {r}" for r in recommendations])
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = (
            f"\nRÀNG BUỘC TECH STACK BẮT BUỘC: `{tech_stack}` — **{stack_info.get('name')}** "
            f"(Layers: `{json.dumps(stack_info.get('layers', {}))}`, Test: `{stack_info.get('test_command')}`). "
            "TUYỆT ĐỐI giữ đúng ngôn ngữ/stack đã chọn của dự án."
        ) if stack_info else ""
        prompt = f"""Tài liệu Kiến trúc Giải pháp hiện tại:
{previous_content}
{stack_note}
Góp ý từ Reviewer:
{critique_text}
Khuyến nghị:
{recs_text}
{f'Chỉ đạo từ Fox: {human_feedback}' if human_feedback else ''}

HÃY CẬP NHẬT HOÀN CHỈNH TÀI LIỆU KIẾN TRÚC (giữ đúng 6 mục đánh số `## 1.` đến `## 6.`) ĐẠT CHUẨN ENTERPRISE."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=3600, timeout=360.0)
        if not res or len(res) < 250:
            raise ValueError("AI không trả về tài liệu đầy đủ; không thể lưu kết quả.")
        return res

class PlannerAgent(AIAgent):
    def __init__(self):
        super().__init__(
            name="Mike",
            role="Enterprise Scrum Master & Delivery Planner",
            persona=(
                "Bạn là Mike, Enterprise Scrum Master. "
                "Bạn lập Ma trận Truy vết Yêu cầu Đầu-Cuối (RTM: ánh xạ 100% mã REQ từ PRD sang Kiến trúc và Task WBS) "
                "và phân rã công việc thành các module kỹ thuật độc lập theo đúng Tech Stack của dự án cho Đội ngũ Dev & QA."
            ),
            default_tier="reasoning"
        )

    @staticmethod
    def _extract_planning_context(prd_content: str, arch_content: str, max_chars_each: int = 15000) -> Tuple[str, str]:
        """Extracts the most critical parts of PRD and Architecture for planning to avoid payload bloat."""
        clean_prd = (prd_content or "").strip()
        if len(clean_prd) > max_chars_each:
            m_req = re.search(r"(?m)^(#{2}\s+(?:4\.|PHẦN 4|Danh Mục Yêu Cầu)[\s\S]*?)(?=^#{2}\s+|\Z)", clean_prd)
            m_us = re.search(r"(?m)^(#{2}\s+(?:2\.|PHẦN 2|Đặc Tả Persona)[\s\S]*?)(?=^#{2}\s+|\Z)", clean_prd)
            m_ov = re.search(r"(?m)^(#{2}\s+(?:1\.|PHẦN 1|Tổng Quan)[\s\S]*?)(?=^#{2}\s+|\Z)", clean_prd)
            extracted_parts = []
            if m_req:
                extracted_parts.append(m_req.group(1).strip())
            if m_us:
                extracted_parts.append(m_us.group(1).strip())
            if m_ov and len("\n\n".join(extracted_parts)) < max_chars_each:
                extracted_parts.append(m_ov.group(1).strip())
            combined = "\n\n".join(extracted_parts)
            if len(combined) > 500:
                clean_prd = combined[:max_chars_each]
            else:
                clean_prd = clean_prd[:max_chars_each]

        clean_arch = (arch_content or "").strip()
        if len(clean_arch) > max_chars_each:
            m_files = re.search(r"(?m)^(#{2}\s+(?:3\.|PHẦN 3|Bản Vẽ Triển Khai)[\s\S]*?)(?=^#{2}\s+|\Z)", clean_arch)
            m_api = re.search(r"(?m)^(#{2}\s+(?:5\.|PHẦN 5|Đặc Tả Hợp Đồng API)[\s\S]*?)(?=^#{2}\s+|\Z)", clean_arch)
            m_db = re.search(r"(?m)^(#{2}\s+(?:4\.|PHẦN 4|Thiết Kế Cơ Sở Dữ Liệu)[\s\S]*?)(?=^#{2}\s+|\Z)", clean_arch)
            extracted_parts = []
            if m_files:
                extracted_parts.append(m_files.group(1).strip())
            if m_api:
                extracted_parts.append(m_api.group(1).strip())
            if m_db and len("\n\n".join(extracted_parts)) < max_chars_each:
                extracted_parts.append(m_db.group(1).strip())
            combined = "\n\n".join(extracted_parts)
            if len(combined) > 500:
                clean_arch = combined[:max_chars_each]
            else:
                clean_arch = clean_arch[:max_chars_each]

        return clean_prd, clean_arch

    async def generate_single_section(
        self,
        section_spec: Dict[str, str],
        project_name: str,
        prd_content: str,
        arch_content: str = "",
        idea: str = "",
        human_feedback: str = "",
        tech_stack: str = "",
        scale_tier: str = "",
        wbs_context: str = ""
    ) -> str:
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = (
            f"\nTech Stack cố định của dự án: `{tech_stack}` — **{stack_info.get('name', tech_stack)}** "
            f"(Language: `{stack_info.get('language')} {stack_info.get('version')}`, Layers: `{json.dumps(stack_info.get('layers', {}))}`, "
            f"Test runner: `{stack_info.get('test_command', '')}`). BẮT BUỘC tuân thủ Tech Stack này."
        ) if stack_info else ""

        filtered_prd, filtered_arch = self._extract_planning_context(prd_content, arch_content, max_chars_each=12000)

        wbs_ref = f"\n\n--- DANH MỤC WBS TASKS THAM CHIẾU ---\n{wbs_context[:8000]}" if wbs_context else ""
        feedback_note = f"\n\nCHỈ ĐẠO TRỰC TIẾP TỪ CTO (FOX): {human_feedback}" if human_feedback else ""

        sec_key = section_spec.get("key", "")
        extra_rules = ""
        if sec_key == "wbs_sprint":
            extra_rules = (
                "\nBẮT BUỘC: Trình bày bảng WBS cô đọng, súc tích; các ca kiểm thử biên (Edge Cases) tóm tắt theo vector kiểm thử cốt lõi (ví dụ: Null/Empty, Boundary, Invalid, Error Path), không giải thích lan man dài dòng vượt quá độ dài bảng.\n"
                "Ngay cuối phần này, hãy đính kèm một khối JSON hợp lệ trong thẻ ```json ... ``` "
                "chứa danh sách đầy đủ tất cả các task theo định dạng:\n"
                "[\n"
                "  {\n"
                '    "task_id": "TSK-01",\n'
                '    "title": "Tên task",\n'
                '    "module_name": "ten_module_snake_case",\n'
                '    "assignee": "Alex (Dev)",\n'
                '    "priority": "P0",\n'
                '    "points": 5,\n'
                '    "description": "Mô tả cụ thể chức năng hoặc màn hình cần xây dựng",\n'
                '    "acceptance_criteria": "Hành vi và kết quả có thể kiểm chứng theo PRD"\n'
                "  }\n"
                "]"
            )

        prompt = f"""Dự án Doanh nghiệp: {project_name}{stack_note}

--- THÔNG TIN YÊU CẦU & ĐẶC TẢ PRD ---
{idea}
{filtered_prd}

--- THÔNG TIN KIẾN TRÚC & HỢP ĐỒNG KỸ THUẬT ---
{filtered_arch}{wbs_ref}{feedback_note}

NHIỆM VỤ: Biên soạn chuyên sâu, đầy đủ và chi tiết RIÊNG PHẦN SAU của Tài liệu Giai đoạn 04 (Planning & WBS):
Tiêu đề phần: `## {section_spec['title']}`
Yêu cầu chi tiết: {section_spec['prompt']}{extra_rules}

Bắt đầu ngay bằng dòng tiêu đề `## {section_spec['title']}` và trình bày bảng biểu chi tiết, cụ thể theo đúng yêu cầu."""

        res = await planning_call(
            {"wbs_sprint": "WBS", "rtm_matrix": "RTM", "uat_test_plan": "UAT"}.get(sec_key, "Phần Planning"),
            lambda: self.execute_task(prompt, tier="reasoning", max_tokens=3500, timeout=600.0),
            timeout=600.0,
        )
        if not res or len(res.strip()) < 120:
            raise ValueError(f"AI không trả về nội dung đầy đủ cho phần '{section_spec.get('title')}'; vui lòng thử lại.")
        if not res.lstrip().startswith("##"):
            res = f"## {section_spec['title']}\n\n{res}"
        return res

    async def draft_tasks_modular(
        self,
        prd_content: str,
        arch_content: str,
        project_name: str,
        idea: str = "",
        tech_stack: str = "",
        scale_tier: str = "",
        on_progress: Optional[Any] = None,
        scenario: str = "",
    ) -> str:
        """Executes Stage 4 section-by-section to prevent AI timeouts on large monolithic prompts."""
        specs = get_sections_for_stage(4, scenario)
        specs_by_key = {s["key"]: s for s in specs}

        wbs_spec = specs_by_key.get("wbs_sprint") or {
            "key": "wbs_sprint",
            "title": "2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử 8 Biên (ECC TDD)",
            "prompt": (
                "Phân rã thành bảng WBS gồm 6 đến 8 task kỹ thuật trọng tâm cấp Enterprise bao phủ các tầng và module chính trong kiến trúc. "
                "Mỗi task có `Task ID` (TSK-01..), `Mã REQ & INV Đáp Ứng`, `Tên Công Việc`, `Module Kỹ Thuật` (snake_case theo cấu trúc của Tech Stack), `Dependencies`, "
                "`Risk Level (Low/Med/High)`, `Ưu Tiên`, `Points`, `Tiêu Chí Nghiệm Thu & Ca Kiểm Thử Biên Trọng Tâm (súc tích)`. "
                "Đính kèm khối ```json ... ``` danh sách các task ở cuối."
            )
        }
        rtm_spec = specs_by_key.get("rtm_matrix") or {
            "key": "rtm_matrix",
            "title": "1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)",
            "prompt": (
                "Lập bảng Requirements Traceability Matrix (RTM) đối chiếu 1-1 từ Mã REQ / INV -> User Story & AC "
                "-> Thành phần Kiến trúc / Bảng DB / API -> Mã Task WBS -> Kịch bản Kiểm thử QA/UAT, đảm bảo độ bao phủ 100%."
            )
        }
        uat_spec = specs_by_key.get("uat_test_plan") or {
            "key": "uat_test_plan",
            "title": "3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Master Test Plan & UAT)",
            "prompt": (
                "Xây dựng Kế hoạch Kiểm thử và Bảng Kịch bản Nghiệm thu UAT bao phủ đầy đủ các yêu cầu nghiệp vụ và luật bất biến. "
                "Với các cột: `Mã UAT`, `REQ/INV Liên Kết`, `Tiền Điều Kiện`, `Các Bước Thao Tác`, `Dữ Liệu Kiểm Thử`, `Kết Quả Kỳ Vọng`."
            )
        }

        # Step 1: Generate a compact backlog outline, then expand each feature group
        # in its own call. The shared outline fixes task IDs before expansion.
        if on_progress:
            on_progress(1, "Mike đang lập khung WBS và chia nhóm chức năng (Chặng 1/3)...")
        filtered_prd, _ = self._extract_planning_context(prd_content, "", max_chars_each=12000)
        req_ids = list(dict.fromkeys(re.findall(r"\b(?:REQ|INV)-[A-Z0-9-]+\b", f"{idea}\n{filtered_prd}", re.I)))
        req_groups = [req_ids[i:i + 4] for i in range(0, len(req_ids), 4)]
        if not req_groups:
            req_groups = [[]]
        outline_prompt = (
            f"Với dự án {project_name}, lập danh sách WBS task cho các yêu cầu sau: "
            f"{', '.join(req_ids) if req_ids else 'các yêu cầu trong PRD'}. "
            "Trả lời ngắn bằng JSON array, mỗi task gồm task_id dạng TSK-01, title, module_name, "
            "requirements (mã REQ/INV), dependencies. Không viết RTM/UAT hay giải thích dài."
        )
        raw_outline = await planning_call(
            "WBS — khung task",
            lambda: self.execute_task(outline_prompt, tier="reasoning", max_tokens=1200, timeout=240.0),
            timeout=240.0,
        )
        try:
            outline_json = re.search(r"\[\s*\{[\s\S]*?\}\s*\]", raw_outline)
            outline = json.loads(outline_json.group(0)) if outline_json else []
        except (ValueError, AttributeError):
            outline = []
        if not isinstance(outline, list) or not outline:
            # A malformed outline should fail clearly rather than publish an empty WBS.
            raise ValueError("AI không tạo được khung task WBS hợp lệ; vui lòng thử lại.")

        expanded_groups = []
        for group_index, req_group in enumerate(req_groups, 1):
            group_ids = set(req_group)
            group_tasks = [t for t in outline if not group_ids or group_ids.intersection(t.get("requirements", []))]
            if not group_tasks:
                continue
            group_spec = dict(wbs_spec)
            group_spec["prompt"] += (
                f"\nChỉ triển khai chi tiết nhóm {group_index}/{len(req_groups)}. "
                f"Mã yêu cầu của nhóm: {', '.join(req_group) if req_group else 'các yêu cầu còn lại'}. "
                f"Chỉ sinh các task IDs này, giữ nguyên ID và dependency: "
                f"{json.dumps(group_tasks, ensure_ascii=False)}. Không thêm task ngoài danh sách."
            )
            expanded_groups.append(await self.generate_single_section(
                group_spec, project_name, prd_content, arch_content,
                idea=idea, tech_stack=tech_stack, scale_tier=scale_tier,
            ))
        wbs_text = "\n\n".join(expanded_groups)
        if not wbs_text:
            raise ValueError("AI không tạo được chi tiết WBS cho các nhóm yêu cầu.")

        # Step 2: Generate RTM Matrix referencing the WBS tasks
        if on_progress:
            on_progress(2, "Mike đang lập Ma Trận Truy Vết Yêu Cầu RTM đối chiếu WBS (Chặng 2/3)...")
        rtm_text = await self.generate_single_section(
            rtm_spec, project_name, prd_content, arch_content,
            idea=idea, tech_stack=tech_stack, scale_tier=scale_tier,
            wbs_context=wbs_text
        )

        # Step 3: Generate UAT Test Plan referencing the WBS tasks
        if on_progress:
            on_progress(3, "Mike đang lập Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Chặng 3/3)...")
        uat_text = await self.generate_single_section(
            uat_spec, project_name, prd_content, arch_content,
            idea=idea, tech_stack=tech_stack, scale_tier=scale_tier,
            wbs_context=wbs_text
        )

        header = f"# MA TRẬN TRUY VẾT RTM, WBS ĐA SPRINT & KỊCH BẢN UAT (STAGE 04)\n*Biên soạn bởi Mike (Enterprise Scrum Master) • Dự án: {project_name}*"
        return f"{header}\n\n{rtm_text}\n\n{wbs_text}\n\n{uat_text}"

    async def draft_tasks(self, prd_content: str, arch_content: str, project_name: str, idea: str = "", tech_stack: str = "", scale_tier: str = "") -> str:
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_label = stack_info.get("name", tech_stack or "Clean Architecture")
        stack_note = (
            f"\nTech Stack cố định của dự án: `{tech_stack}` — **{stack_label}** "
            f"(Extension: `{stack_info.get('extension', '')}`, Layers: `{json.dumps(stack_info.get('layers', {}))}`, "
            f"Test runner: `{stack_info.get('test_command', '')}`). "
            "BẮT BUỘC phân rã các module và tiêu chí kiểm thử khớp 100% với Tech Stack này!"
        ) if stack_info else ""
        prompt = f"""Dựa vào yêu cầu gốc, TOÀN BỘ PRD và TOÀN BỘ Kiến trúc Giải pháp của dự án '{project_name}':{stack_note}

--- YÊU CẦU GỐC VÀ THÔNG TIN TRUY VẾT ---
{idea}

--- TÀI LIỆU PRD (STAGE 02) ---
{prd_content}

--- TÀI LIỆU KIẾN TRÚC (STAGE 03) ---
{arch_content}

Hãy biên soạn tài liệu **Quy hoạch Triển khai, Phân rã WBS & Kế hoạch Nghiệm thu UAT (Stage 04)** cấp Enterprise hoàn chỉnh bằng tiếng Việt gồm đúng 3 phần:

`## 1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)`
Lập bảng Markdown ánh xạ các yêu cầu và luật bất biến thực sự có trong PRD sang kiến trúc, công việc và kiểm thử. Giữ nguyên mã và ý nghĩa từ tài liệu nguồn, không tự bịa yêu cầu hay đổi nội dung mã:
| Mã REQ / INV | Tên Yêu Cầu & Luật Bất Biến (PRD) | User Story & AC | Thành Phần Kiến Trúc / Bảng DB / API (Stage 03) | Mã Task WBS | Kịch Bản Kiểm Thử QA / UAT |

`## 2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử 8 Biên (ECC TDD)`
Lập bảng WBS với số task phù hợp để bao phủ các chức năng, màn hình, luồng người dùng và phụ thuộc thực tế trong yêu cầu gốc, PRD và kiến trúc. Phân rã trước hết theo từng chức năng hoặc màn hình có thể nghiệm thu độc lập, không gom toàn bộ thành vài task chung theo tầng kỹ thuật. Mỗi task phải nêu đầu ra cụ thể, mã yêu cầu liên quan, hành vi người dùng và tiêu chí nghiệm thu tương ứng; bao gồm giao diện và backend khi nguồn yêu cầu. Chỉ thêm task hạ tầng, an toàn hoặc quan sát khi chúng cần thiết theo tài liệu nguồn. Không áp đặt module, công nghệ, cơ sở dữ liệu hay tính năng không có trong nguồn. Nếu thiếu thông tin thì ghi rõ cần xác nhận.
Với các cột: `Task ID`, `Mã REQ & INV Đáp Ứng`, `Tên Công Việc`, `Module Kỹ Thuật` (snake_case), `Dependencies`, `Risk Level (Low/Med/High)`, `Ưu Tiên` (`P0`/`P1`), `Points`, `Tiêu Chí Nghiệm Thu & 8 Nhóm Edge Cases (ECC TDD)`.

`## 3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Master Test Plan & UAT)`
1. Lập bảng Kịch bản Nghiệm thu Người dùng bao phủ các yêu cầu nghiệp vụ với các cột: `Mã UAT`, `REQ/INV Liên Kết`, `Tiền Điều Kiện`, `Các Bước Thao Tác`, `Dữ Liệu Kiểm Thử`, `Kết Quả Kỳ Vọng`.
2. Ngay cuối tài liệu, BẮT BUỘC đính kèm khối JSON hợp lệ trong thẻ ```json ... ``` chứa danh sách toàn bộ các task theo mẫu:
[
  {{
    "task_id": "TSK-01",
    "title": "Tên task [P]",
    "module_name": "ten_module_snake_case",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 5,
    "is_parallel": true,
    "depends_on": "",
    "description": "Mã yêu cầu nguồn và mô tả cụ thể chức năng, màn hình hoặc luồng cần xây dựng",
    "acceptance_criteria": "Hành vi và kết quả có thể kiểm chứng theo tiêu chí nghiệm thu trong PRD"
  }}
]
(Chuẩn Spec Kit: Thêm tag [P] vào title hoặc is_parallel: true đối với các task độc lập có thể chạy song song)."""
        res = await planning_call(
            "Sinh tài liệu Planning",
            lambda: self.execute_task(prompt, tier="reasoning", max_tokens=3600, timeout=600.0),
            timeout=600.0,
        )
        if not res or len(res) < 250:
            raise ValueError("AI không trả về WBS đầy đủ; vui lòng thử lại.")
        return res

    async def revise_tasks(self, previous_tasks: str, critique_points: List[str], recommendations: List[str], human_feedback: str = "", tech_stack: str = "") -> str:
        critique_text = "\n".join([f"- {c}" for c in critique_points])
        recs_text = "\n".join([f"- {r}" for r in recommendations])
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = f"\nTech Stack cố định của dự án: `{tech_stack}` ({stack_info.get('name', tech_stack)})." if stack_info else ""
        prompt = f"""Tài liệu RTM & Kế hoạch Sprint hiện tại:
{previous_tasks[:14000]}
{stack_note}
Điểm cần khắc phục:
{critique_text}
Khuyến nghị:
{recs_text}
{f"Ý kiến chỉ đạo từ Fox: {human_feedback}" if human_feedback else ""}

Hãy cập nhật đầy đủ cả ba phần RTM, WBS và kế hoạch UAT, giữ đúng yêu cầu và công nghệ của tài liệu gốc. Cập nhật khối ```json ... ``` ở cuối để khớp với toàn bộ task trong bảng WBS."""
        res = await planning_call(
            "Hiệu chỉnh Planning",
            lambda: self.execute_task(prompt, tier="reasoning", max_tokens=3600, timeout=600.0),
            timeout=600.0,
        )
        if not res or len(res) < 250:
            raise ValueError("AI không trả về tài liệu đầy đủ; không thể lưu kết quả.")
        return res

    def extract_structured_tasks(self, wbs_content: str, project_name: str, idea: str = "") -> List[Dict[str, Any]]:
        """Extracts structured WBS tasks from Stage 4 output so Stage 5 can generate real project-specific code."""
        meta = synthesize_domain_metadata(project_name, idea)
        if wbs_content:
            m = re.search(r"```json\s*(\[[\s\S]*?\])\s*```", wbs_content)
            if m:
                try:
                    tasks = json.loads(m.group(1))
                    if isinstance(tasks, list) and len(tasks) > 0:
                        cleaned = []
                        for idx, t in enumerate(tasks, start=1):
                            if not isinstance(t, dict) or any(
                                not isinstance(t.get(key), str) or not t[key].strip()
                                for key in ("task_id", "title", "module_name", "description", "acceptance_criteria")
                            ):
                                raise ValueError("Task WBS thiếu nội dung bắt buộc.")
                            mod = re.sub(r"[^a-z0-9_]", "_", str(t.get("module_name", f"module_{idx}")).lower()).strip("_")
                            if not mod or mod[0].isdigit():
                                mod = f"mod_{mod or idx}"
                            sub_default = f"sub_{meta['prefix']}_security" if idx in (3, 7) else (f"sub_{meta['prefix']}_telemetry" if idx == 6 else f"sub_{meta['prefix']}_core")
                            cleaned.append({
                                "task_id": t.get("task_id", f"TSK-0{idx}"),
                                "title": t.get("title", f"Module {mod}"),
                                "module_name": mod,
                                "assignee": t.get("assignee", "Alex (Dev)"),
                                "tdd_workflow": t.get("tdd_workflow") or ("two_agent" if (t.get("priority") in ("P0", "P1") or int(t.get("points", 5)) >= 5) else "single_agent"),
                                "architectural_layer": t.get("architectural_layer") or ("domain" if idx == 4 else ("application" if idx in (2, 5) else "infrastructure")),
                                "priority": t.get("priority", "P0" if idx <= 4 else "P1"),
                                "points": int(t.get("points", 5)),
                                "description": t["description"],
                                "acceptance_criteria": t["acceptance_criteria"],
                                "subsystem_id": t.get("subsystem_id") or sub_default,
                                "epic_id": t.get("epic_id") or f"EPC-0{(idx % 3) + 1}",
                                "status": "PENDING",
                                "depends_on": str(t.get("depends_on") or "").strip().upper(),
                                "is_parallel": bool(
                                    "[P]" in str(t.get("task_id", ""))
                                    or "[P]" in str(t.get("title", ""))
                                    or t.get("is_parallel") is True
                                    or not str(t.get("depends_on") or "").strip()
                                ),
                            })
                        return cleaned
                except Exception:
                    pass

        raise ValueError("WBS không chứa danh sách task JSON hợp lệ; không tạo task thay thế.")


def extract_test_contract_symbols(test_code: str, module_name: str) -> List[str]:
    """Extracts expected imported symbols (classes, functions, exceptions) from test code to form a Contract."""
    if not test_code or not str(test_code).strip():
        return []
    symbols = []
    leaf = module_name.split("/")[-1]
    # 1. Try AST parsing
    try:
        import ast
        tree = ast.parse(test_code)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and (leaf in node.module or module_name in node.module):
                    for alias in node.names:
                        if alias.name != "*":
                            symbols.append(alias.name)
    except Exception:
        pass

    # 2. Regex fallback if test code has minor syntax issues
    if not symbols:
        pat = rf"from\s+(?:src\.)?[\w\.]*{re.escape(leaf)}\s+import\s*(?:\(([\s\S]*?)\)|([^\n]+))"
        m = re.search(pat, test_code)
        if m:
            raw_syms = m.group(1) or m.group(2) or ""
            for sym in re.split(r"[, \n\t]+", raw_syms):
                sym = sym.strip()
                if sym and sym not in ("*", "(", ")", "as"):
                    symbols.append(sym)
    return list(dict.fromkeys(symbols))


def robust_extract_code(text: str, key: str = "source_code") -> Optional[str]:
    """Robustly extracts source or test code from LLM response.
    Supports:
    1. Direct Markdown fenced code blocks (```python ... ```, ```php ... ```, ```go ... ```)
       with smart role/semantic detection (test vs source) and filename tag matching.
    2. JSON object with string field `key` (both strict JSON and dirty JSON with unescaped newlines/quotes).
    3. Plain code without fences.
    Guarantees:
    - Never returns raw JSON strings, JSON-wrapped objects, or code with JSON syntax errors.
    - Sanitizes leading/trailing markdown artifacts and invalid file markers.
    """
    if not text or not str(text).strip():
        return None
    raw = str(text).strip()

    # 1. Check for labeled or role-based markdown code blocks
    py_blocks = re.findall(r"```(?:python|py|php|go)?\s*\n([\s\S]+?)```", raw, re.IGNORECASE)
    if not py_blocks:
        py_blocks = re.findall(r"```(?:python|py|php|go)?\s*([\s\S]+?)```", raw, re.IGNORECASE)

    # Filter out blocks that are clearly JSON envelopes
    valid_blocks = []
    for b in py_blocks:
        s = b.strip()
        if s.startswith("{") and ("\"source_code\":" in s or "\"test_code\":" in s):
            continue
        if s.startswith("json\n{") or s.startswith("json\r\n{"):
            continue
        valid_blocks.append(s)

    # 1a. Check by target tag (e.g. # src/ or # tests/)
    target_tag = "src/" if key == "source_code" else "test"
    for b in valid_blocks:
        first_lines = "\n".join(b.splitlines()[:3]).lower()
        if target_tag in first_lines:
            return b + "\n"

    # 1b. Check by semantic content
    if key == "test_code":
        for b in valid_blocks:
            if any(marker in b for marker in ["unittest", "TestCase", "def test_", "func Test", "use PHPUnit", "TestCore", "TestDomain"]):
                return b + "\n"
    elif key == "source_code":
        for b in valid_blocks:
            is_test = any(marker in b for marker in ["unittest.TestCase", "class Test", "TestCase", "func Test"])
            if not is_test and any(marker in b for marker in ["class ", "def ", "package ", "namespace ", "declare(strict_types", "import "]):
                return b + "\n"

    # 2. Strict or Dirty JSON parse
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = raw[start:end+1]
        try:
            data = json.loads(candidate)
            if isinstance(data, dict) and data.get(key):
                val = str(data[key]).strip()
                if not (val.startswith("{") and ("\"source_code\":" in val or "\"test_code\":" in val)):
                    if len(val) > 20:
                        return val + "\n"
        except Exception:
            pass

        pat = rf'"{re.escape(key)}"\s*:\s*"(.*?)(?:"\s*,\s*"[a-zA-Z0-9_]+"|"\s*}}\s*$|\Z)'
        m = re.search(pat, candidate, re.DOTALL)
        if m:
            extracted = m.group(1).replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\").strip()
            if not (extracted.startswith("{") and ("\"source_code\":" in extracted or "\"test_code\":" in extracted)):
                if len(extracted) > 20 and any(kw in extracted for kw in ["def ", "class ", "import ", "<?php", "package "]):
                    return extracted + "\n"

    # 3. Single markdown code block fallback
    if len(valid_blocks) == 1:
        b = valid_blocks[0]
        is_test = any(marker in b for marker in ["unittest", "TestCase", "def test_"])
        if key == "test_code" and is_test:
            return b + "\n"
        elif key == "source_code" and not is_test:
            return b + "\n"
        elif len(b) > 40:
            return b + "\n"

    # 4. Raw code detection (no markdown fences, no JSON)
    clean_lines = [l for l in raw.splitlines() if not l.strip().startswith("//")]
    joined = "\n".join(clean_lines).strip()
    if not joined.startswith("{") and not joined.startswith("json\n{") and not "\"source_code\":" in joined:
        is_test = any(marker in joined for marker in ["unittest", "TestCase", "def test_"])
        if key == "test_code" and is_test:
            return joined + "\n"
        elif key == "source_code" and not is_test and any(marker in joined for marker in ["class ", "def ", "import ", "package ", "namespace "]):
            return joined + "\n"

    return None


class DevAgent(AIAgent):
    """Alex (Senior Dev): Uses fast coding model to write & self-heal real Python code & unit tests."""

    def __init__(self):
        super().__init__(
            name="Alex",
            role="Principal Polyglot Software Engineer",
            persona=(
                "Bạn là Alex, Senior Python Engineer. "
                "Bạn viết mã nguồn Python 3.12+ sạch, chuẩn PEP 8, chỉ sử dụng thư viện chuẩn (standard library) "
                "để chạy độc lập trong môi trường sandbox cô lập, không dùng eval/exec/shell=True, "
                "và luôn viết bộ kiểm thử `unittest` đạt 100% pass."
            ),
            default_tier="fast"
        )

    async def delegate_autonomous_task(self, mission: Any) -> Any:
        """Delegates coding, testing, and self-healing to an autonomous Agent CLI inside the workspace."""
        from app.engines.router import engine_router
        return await engine_router.dispatch_workspace_agent(mission)

    async def generate_module_and_tests(
        self,
        project_name: str,
        project_idea: str,
        task: Dict[str, Any],
        existing_source: str = "",
        existing_test: str = "",
        workspace_api_context: str = ""
    ) -> Tuple[str, str, bool]:
        module_name = task["module_name"]
        import_mod_path = "src." + module_name.replace("/", ".")
        leaf_mod = module_name.split("/")[-1]
        action_type = str(task.get("action_type") or ("MODIFY" if existing_source else "CREATE")).upper()
        dep_str = str(task.get("depends_on") or "").strip()
        existing_context = ""
        if existing_source.strip():
            existing_context += f"""
CHẾ ĐỘ PHÁT TRIỂN LIÊN TỤC (CONTINUOUS EVOLUTION — {action_type}):
Module `src/{module_name}.py` ĐÃ TỒN TẠI từ Sprint trước. BẮT BUỘC giữ nguyên khả năng tương thích ngược (Backward Compatibility) của các class/hàm/test cũ, đồng thời nâng cấp/bổ sung tính năng mới theo yêu cầu của Task `{task['task_id']}`.
--- MÃ NGUỒN HIỆN TẠI (`src/{module_name}.py`) ---
{existing_source[:2500]}

--- UNIT TEST HIỆN TẠI (`tests/test_{leaf_mod}.py`) ---
{existing_test[:2000]}
"""
        if workspace_api_context.strip():
            existing_context += f"""
--- BẢN ĐỒ API CÁC MODULE KHÁC TRONG DỰ ÁN (CROSS-MODULE AST CONTEXT{f' • Phụ thuộc: {dep_str}' if dep_str else ''}) ---
{workspace_api_context[:1500]}
"""

        # Cognitive Memory Reflection for QA (Hindsight-inspired)
        try:
            from app.memory_engine import cognitive_memory
            ref = cognitive_memory.reflect(
                bank_id="qa_guidelines",
                query=f"{module_name} {task.get('title', '')} {task.get('tech_stack', '')}",
                agent_role="Charlie (QA Lead)",
                limit=2,
                project_ids=list(dict.fromkeys(["", str(task.get("project_id") or "")]))
                if task.get("project_id") else [""],
            )
            if ref and ref.get("text"):
                existing_context += f"\n{ref['text']}\n"
        except Exception:
            pass

        st = str(task.get("tech_stack") or "").lower()
        if "php" in st:
            rules = f"""QUY TẮC BẮT BUỘC (CHUẨN PHP 8.5 & LARAVEL 13 / CLEAN DDD):
1. Ngôn ngữ: PHP 8.5+ với `declare(strict_types=1);`, OOP, Readonly properties, Asymmetric visibility, Property hooks.
2. Namespace: Mã nguồn trong `App\\Services` hoặc `App\\Domain`, Test trong `Tests\\Unit`.
3. KHÔNG dùng `eval()`, `exec()`, `passthru()`, `system()`, `unserialize()`. Luôn kiểm tra ngoại lệ `InvalidArgumentException`.
4. Trong file test, viết ít nhất 4 test case bằng PHPUnit (`TestCase`) hoặc Pest bao phủ Happy Path, ECC Edge Cases (dữ liệu rỗng, biên ngoại lệ, SHA-256 integrity).
5. Trả về đúng 1 JSON object:
{{\n  \"source_code\": \"<?php\\ndeclare(strict_types=1);\\n...\",\n  \"test_code\": \"<?php\\ndeclare(strict_types=1);\\n...\"\n}}"""
        elif "go" in st:
            rules = f"""QUY TẮC BẮT BUỘC (GOLANG STANDARD):
1. Ngôn ngữ: Go 1.22+ package `service` (hoặc domain layer).
2. Viết kiểm thử `_test.go` dùng standard `testing` package với ít nhất 4 test cases.
3. Trả về đúng 1 JSON object:
{{\n  \"source_code\": \"package service\\n...\",\n  \"test_code\": \"package service\\n...\"\n}}"""
        else:
            rules = f"""QUY TẮC BẮT BUỘC (CHUẨN ECC TDD-GUIDE PYTHON):
1. Chỉ dùng thư viện chuẩn của Python (như `dataclasses`, `typing`, `hashlib`, `datetime`, `json`, `re`, `statistics`, `unittest`, `asyncio`...).
2. KHÔNG dùng `eval`, `exec`, `os.system`, hay `subprocess` với `shell=True`.
3. Trong `tests/test_{leaf_mod}.py`, import từ `{import_mod_path}` và viết ít nhất 4 hàm `test_...` bằng `unittest.TestCase` bao phủ cả Happy Path lẫn các nhóm **ECC Edge Cases** (dữ liệu rỗng/null, ký tự Unicode/đặc biệt, biên không tồn tại, phát hiện sửa đổi trái phép checksum). Nếu là `MODIFY`/`BUGFIX`/`REFACTOR`, giữ toàn bộ test cũ và bổ sung test mới cho `{task['task_id']}`.
4. Chỉ import (`from src.<module> import ...`) các module CÙNG phân hệ `{task.get('subsystem_id') or 'core'}`. KHÔNG import trực tiếp module của phân hệ khác; giao tiếp liên phân hệ chỉ qua hợp đồng trong `contracts/` (truyền dữ liệu dạng dict/JSON).
5. Trả về đúng 1 JSON object hợp lệ theo mẫu sau:
{{\n  \"source_code\": \"# mã nguồn đầy đủ của src/{module_name}.py...\",\n  \"test_code\": \"# mã nguồn đầy đủ của tests/test_{leaf_mod}.py...\"\n}}"""

        prompt = f"""Dự án: {project_name}
Mục tiêu dự án: {project_idea}
Task ID: {task['task_id']} — {task['title']} (Action: {action_type})
Module: `{module_name}` (Tech Stack: {task.get('tech_stack', 'php-laravel13')})
Mô tả yêu cầu: {task['description']}
Phân hệ (Bounded Context): {task.get('subsystem_id') or 'core'}
Tiêu chí nghiệm thu (AC): {task['acceptance_criteria']}
{existing_context}
{rules}"""
        raw = await self.execute_task(prompt, tier="fast", max_tokens=3000)
        parsed = self._extract_code_pair(raw)
        if parsed:
            src_code, tst_code = parsed
            valid_tst = ("unittest" in tst_code or "TestCase" in tst_code or "test(" in tst_code or "func Test" in tst_code)
            if valid_tst and len(src_code) > 60:
                return src_code, tst_code, True

        allow_mock = os.getenv("AISDO_ALLOW_MOCK_FALLBACK") == "1"
        if allow_mock or not raw.strip():
            src_fallback, tst_fallback = self._deterministic_domain_module(
                project_name, task, existing_source=existing_source, existing_test=existing_test
            )
            return src_fallback, tst_fallback, False
        return "", "", False

    async def fix_module_with_traceback(
        self,
        project_name: str,
        task: Dict[str, Any],
        broken_source: str,
        broken_test: str,
        error_log: str,
        attempt: int = 1
    ) -> Tuple[str, str]:
        module_name = task["module_name"]
        leaf_mod = module_name.split("/")[-1]
        prompt = f"""Dự án: {project_name}
Module `src/{module_name}.py` hoặc `tests/test_{leaf_mod}.py` bị lỗi khi chạy unit tests (Lần thử {attempt}):

--- TRACEBACK / ERROR LOG ---
{error_log[:2200]}

--- CURRENT src/{module_name}.py ---
{broken_source[:2500]}

--- CURRENT tests/test_{leaf_mod}.py ---
{broken_test[:2500]}

YÊU CẦU:
1. Phân tích chính xác nguyên nhân lỗi từ traceback ở trên.
2. Sửa triệt để mã nguồn `src/{module_name}.py` sao cho thỏa mãn toàn bộ assertions của test và không vi phạm bảo mật SAST.
3. Nếu file test có lỗi cú pháp hoặc assertion phi thực tế, điều chỉnh file test cho đúng chuẩn nghiệp vụ.
4. Trả về cả 2 file bằng markdown code blocks (hoặc JSON object {{"source_code": "...", "test_code": "..."}}):

```python
# src/{module_name}.py
...
```

```python
# tests/test_{leaf_mod}.py
...
```"""
        raw = await self.execute_task(prompt, tier="fast", max_tokens=3000)
        parsed = self._extract_code_pair(raw)
        if parsed:
            return parsed
        allow_mock = os.getenv("AISDO_ALLOW_MOCK_FALLBACK") == "1"
        if allow_mock or not raw.strip():
            return self._deterministic_domain_module(project_name, task)
        return broken_source, broken_test

    async def implement_code_for_test(
        self,
        project_name: str,
        project_idea: str,
        task: Dict[str, Any],
        test_code: str,
        existing_source: str = "",
        workspace_api_context: str = ""
    ) -> Tuple[str, bool]:
        """Alex (Senior Dev) writes source code in src/ to strictly satisfy Charlie's Red-Phase unit test suite."""
        module_name = task["module_name"]
        leaf_mod = module_name.split("/")[-1]
        action_type = str(task.get("action_type") or ("MODIFY" if existing_source else "CREATE")).upper()

        existing_context = ""
        if existing_source.strip():
            existing_context += f"""
--- MÃ NGUỒN HIỆN TẠI TỪ SPRINT TRƯỚC (`src/{module_name}.py`) ---
{existing_source[:2500]}
YÊU CẦU: Duy trì tương thích ngược cho các method cũ, đồng thời mở rộng/sửa đổi để đáp ứng bộ test mới của Charlie.
"""
        if workspace_api_context.strip():
            existing_context += f"""
--- BẢN ĐỒ API CÁC MODULE KHÁC (CROSS-MODULE AST CONTEXT) ---
{workspace_api_context[:1500]}
"""

        # Reflect only on globally shareable or current-project memories.
        try:
            from app.memory_engine import cognitive_memory
            reflection = cognitive_memory.reflect(
                bank_id="dev_patterns",
                query=f"{module_name} {task.get('title', '')} {task.get('tech_stack', '')}",
                agent_role="Alex (Senior Dev)",
                limit=2,
                project_ids=list(dict.fromkeys(["", str(task.get("project_id") or "")]))
                if task.get("project_id") else [""],
            )
            if reflection and reflection.get("text"):
                existing_context += f"\n{reflection['text']}\n"
        except Exception:
            pass

        # Contract-First: Extract mandatory symbols from Charlie's Red-Phase test
        contract_symbols = extract_test_contract_symbols(test_code, module_name)
        contract_context = ""
        if contract_symbols:
            contract_context = f"""
--- BẢN ĐẶC TẢ GIAO DIỆN BẮT BUỘC (CONTRACT-FIRST SYMBOLS) ---
Bộ kiểm thử của Charlie import và yêu cầu các symbols sau từ `src/{module_name}.py`:
{', '.join(contract_symbols)}
BẮT BUỘC:
1. Bạn phải định nghĩa ĐẦY ĐỦ các class, exception, hàm có tên chính xác như danh sách trên.
2. Hiện thực hóa đầy đủ các methods, attributes và signatures mà file test kiểm tra.
3. Tuyệt đối không được đổi tên hay bỏ sót bất kỳ symbol nào!
"""

        st = str(task.get("tech_stack") or "").lower()
        if "php" in st:
            impl_rules = f"""QUY TẮC THỰC THI PHP 8.5 / LARAVEL 13 (ALEX - GREEN PHASE):
1. Bạn phải viết mã nguồn PHP 8.5+ sao cho TẤT CẢ các assertions trong file test của Charlie chạy PASS 100%.
2. Cú pháp bắt buộc: `<?php\ndeclare(strict_types=1);\nnamespace App\\Services;` (hoặc namespace phù hợp).
3. KHÔNG sử dụng `eval()`, `exec()`, `passthru()`, `system()`, `unserialize()`. Bắn ngoại lệ `InvalidArgumentException` khi dữ liệu không hợp lệ.
4. Trả về mã nguồn hoàn chỉnh trong code block markdown (hoặc JSON object {{\"source_code\": \"...\"}}):
```php
<?php
declare(strict_types=1);
namespace App\\Services;
...
```"""
        elif "go" in st:
            impl_rules = f"""QUY TẮC THỰC THI GOLANG (ALEX - GREEN PHASE):
1. Viết mã nguồn Go package `service` thỏa mãn toàn bộ unit test.
2. Trả về mã nguồn hoàn chỉnh trong code block markdown (hoặc JSON object {{\"source_code\": \"...\"}}):
```go
package service
...
```"""
        else:
            impl_rules = f"""QUY TẮC THỰC THI PYTHON (ALEX - GREEN PHASE):
1. Bạn phải viết mã nguồn `src/{module_name}.py` sao cho TẤT CẢ các assertions và test cases trong file test trên chạy PASS 100%.
2. Chỉ sử dụng thư viện chuẩn của Python 3.12+ (dataclasses, typing, hashlib, datetime, json, re, asyncio...).
3. Tuyệt đối KHÔNG sử dụng `eval`, `exec`, `os.system`, hay `subprocess` với `shell=True`.
4. Chỉ import các module cùng phân hệ `{task.get('subsystem_id') or 'core'}`. Giao tiếp liên phân hệ chỉ qua dữ liệu thuần (dict/JSON).
5. Trả về mã nguồn hoàn chỉnh trong code block markdown (hoặc JSON object {{\"source_code\": \"...\"}}):
```python
# src/{module_name}.py
...
```"""

        prompt = f"""Dự án: {project_name}
Mục tiêu: {project_idea}
Task ID: {task['task_id']} — {task['title']} (Action: {action_type})
Module: `{module_name}` (Tech Stack: {task.get('tech_stack', 'php-laravel13')})
Mô tả yêu cầu: {task['description']}
Phân hệ (Bounded Context): {task.get('subsystem_id') or 'core'}
Tiêu chí nghiệm thu (AC): {task['acceptance_criteria']}
{existing_context}
{contract_context}
--- BỘ KIỂM THỬ CHARLIE (QA LEAD) ĐÃ THIẾT KẾ (RED-PHASE SPECIFICATION) ---
{test_code[:3000]}

{impl_rules}"""
        raw = await self.execute_task(prompt, tier="fast", max_tokens=3000)
        parsed = self._extract_single_code(raw, key="source_code")
        if parsed and len(parsed) > 40:
            return parsed, True

        allow_mock = os.getenv("AISDO_ALLOW_MOCK_FALLBACK") == "1"
        if allow_mock or not raw.strip():
            fallback_src, _ = self._deterministic_domain_module(
                project_name, task, existing_source=existing_source
            )
            return fallback_src, False
        return "", False

    def _extract_single_code(self, text: str, key: str = "source_code") -> Optional[str]:
        return robust_extract_code(text, key=key)

    def _extract_code_pair(self, text: str) -> Optional[Tuple[str, str]]:
        if not text:
            return None
        src = robust_extract_code(text, key="source_code")
        tst = robust_extract_code(text, key="test_code")
        if src and tst:
            return src, tst

        blocks = re.findall(r"```(?:python|py|php|go)?\s*\n([\s\S]+?)```", text, re.IGNORECASE)
        if not blocks:
            blocks = re.findall(r"```(?:python|py|php|go)?\s*([\s\S]+?)```", text, re.IGNORECASE)
        valid = [b.strip() for b in blocks if not b.strip().startswith("{") and not b.strip().startswith("json\n{") and len(b.strip()) > 30]
        if len(valid) >= 2:
            b0_is_test = any(m in valid[0] for m in ["unittest", "TestCase", "def test_", "func Test", "use PHPUnit"])
            b1_is_test = any(m in valid[1] for m in ["unittest", "TestCase", "def test_", "func Test", "use PHPUnit"])
            if not b0_is_test and b1_is_test:
                return valid[0] + "\n", valid[1] + "\n"
            elif b0_is_test and not b1_is_test:
                return valid[1] + "\n", valid[0] + "\n"
            return valid[0] + "\n", valid[1] + "\n"

        return None

    def _deterministic_domain_module(
        self,
        project_name: str,
        task: Dict[str, Any],
        existing_source: str = "",
        existing_test: str = ""
    ) -> Tuple[str, str]:
        module_name = task["module_name"]
        import_mod_path = "src." + module_name.replace("/", ".")
        task_id = task["task_id"]
        title = task["title"]
        safe_task_suffix = re.sub(r"[^a-zA-Z0-9_]", "_", task_id).strip("_") or "Ext"
        class_base = "".join(word.capitalize() for word in re.split(r"[^a-zA-Z0-9]+", module_name) if word) or "EnterpriseService"
        st = str(task.get("tech_stack") or "").lower()

        if "php" in st:
            php_src = f'''<?php
declare(strict_types=1);

namespace App\\Services;

use InvalidArgumentException;

/**
 * Enterprise Service: {title} ({task_id})
 * Project: {project_name}
 */
class {class_base}
{{
    private array $records = [];

    public function register(string $recordId, string $name, array $payload = []): array
    {{
        if (trim($recordId) === '') {{
            throw new InvalidArgumentException("record_id cannot be empty");
        }}
        if (trim($name) === '') {{
            throw new InvalidArgumentException("name cannot be empty");
        }}
        $checksum = hash('sha256', $recordId . '|' . $name . '|' . json_encode($payload));
        $record = [
            'record_id' => $recordId,
            'name' => $name,
            'payload' => $payload,
            'checksum' => $checksum,
            'created_at' => date('c'),
        ];
        $this->records[$recordId] = $record;
        return $record;
    }}

    public function get(string $recordId): ?array
    {{
        return $this->records[$recordId] ?? null;
    }}

    public function verifyIntegrity(string $recordId): bool
    {{
        $record = $this->get($recordId);
        if (!$record) {{
            return false;
        }}
        $expected = hash('sha256', $record['record_id'] . '|' . $record['name'] . '|' . json_encode($record['payload']));
        return hash_equals($expected, $record['checksum']);
    }}

    public function summary(): array
    {{
        return [
            'task_id' => '{task_id}',
            'module' => '{module_name}',
            'total_records' => count($this->records),
            'healthy' => true,
        ];
    }}
}}
'''
            php_tst = f'''<?php
declare(strict_types=1);

namespace Tests\\Unit;

use PHPUnit\\Framework\\TestCase;
use App\\Services\\{class_base};
use InvalidArgumentException;

class {class_base}Test extends TestCase
{{
    private {class_base} $service;

    protected function setUp(): void
    {{
        parent::setUp();
        $this->service = new {class_base}();
    }}

    public function test_register_and_retrieve(): void
    {{
        $record = $this->service->register('REC-01', '{title}', ['priority' => 'P0']);
        $this->assertSame('REC-01', $record['record_id']);
        $this->assertSame(64, strlen($record['checksum']));
        $retrieved = $this->service->get('REC-01');
        $this->assertNotNull($retrieved);
        $this->assertTrue($this->service->verifyIntegrity('REC-01'));
    }}

    public function test_empty_record_id_throws_exception(): void
    {{
        $this->expectException(InvalidArgumentException::class);
        $this->service->register('', '{title}');
    }}

    public function test_empty_name_throws_exception(): void
    {{
        $this->expectException(InvalidArgumentException::class);
        $this->service->register('REC-02', '   ');
    }}

    public function test_summary_metrics(): void
    {{
        $this->service->register('REC-03', 'SummaryTest');
        $sum = $this->service->summary();
        $this->assertSame('{task_id}', $sum['task_id']);
        $this->assertSame(1, $sum['total_records']);
        $this->assertTrue($sum['healthy']);
    }}
}}
'''
            return php_src, php_tst

        if existing_source.strip() and existing_test.strip():
            ext_func_name = f"execute_extension_{safe_task_suffix.lower()}"
            if ext_func_name not in existing_source:
                src_ext = f'''

# --- Incremental Extension for {task_id}: {title} ---
def {ext_func_name}(record_id: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Incremental feature added by {task_id} ({title})."""
    if not record_id or not str(record_id).strip():
        raise ValueError("record_id cannot be empty in {task_id}")
    data = payload or {{}}
    digest = hashlib.sha256(f"{{record_id}}|{task_id}|{{sorted(data.items())}}".encode("utf-8")).hexdigest()
    return {{
        "task_id": "{task_id}",
        "title": "{title}",
        "record_id": record_id,
        "checksum": digest,
        "verified": True,
    }}
'''
                updated_src = existing_source.rstrip() + "\n" + src_ext
            else:
                updated_src = existing_source

            test_class_name = f"TestIncremental{safe_task_suffix}"
            if test_class_name not in existing_test:
                tst_ext = f'''

class {test_class_name}(unittest.TestCase):
    def test_incremental_feature_{safe_task_suffix.lower()}(self) -> None:
        from {import_mod_path} import {ext_func_name}
        res = {ext_func_name}("INC-01", {{"mode": "continuous"}})
        self.assertEqual(res["task_id"], "{task_id}")
        self.assertTrue(res["verified"])
        self.assertEqual(len(res["checksum"]), 64)
        with self.assertRaises(ValueError):
            {ext_func_name}("", {{}})
'''
                if 'if __name__ == "__main__":' in existing_test:
                    updated_tst = existing_test.replace(
                        'if __name__ == "__main__":',
                        tst_ext.lstrip() + '\n\nif __name__ == "__main__":'
                    )
                else:
                    updated_tst = existing_test.rstrip() + "\n" + tst_ext
            else:
                updated_tst = existing_test
            return updated_src, updated_tst

        src_code = f'''"""Enterprise Domain Module: {title} ({task_id})
Project: {project_name}
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, List, Optional
import hashlib


@dataclass
class DomainRecord:
    record_id: str
    name: str
    payload: Dict[str, Any]
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    checksum: str = ""

    def __post_init__(self) -> None:
        if not self.record_id or not self.record_id.strip():
            raise ValueError("record_id cannot be empty")
        if not self.name or not self.name.strip():
            raise ValueError("name cannot be empty")
        raw = f"{{self.record_id}}|{{self.name}}|{{sorted(self.payload.items())}}"
        self.checksum = hashlib.sha256(raw.encode("utf-8")).hexdigest()


class {class_base}:
    """Core service implementing {title} for {project_name}."""

    def __init__(self) -> None:
        self._records: Dict[str, DomainRecord] = {{}}

    def register(self, record_id: str, name: str, payload: Optional[Dict[str, Any]] = None) -> DomainRecord:
        rec = DomainRecord(record_id=record_id, name=name, payload=payload or {{}})
        self._records[rec.record_id] = rec
        return rec

    def get(self, record_id: str) -> Optional[DomainRecord]:
        return self._records.get(record_id)

    def verify_integrity(self, record_id: str) -> bool:
        rec = self._records.get(record_id)
        if not rec:
            return False
        expected_raw = f"{{rec.record_id}}|{{rec.name}}|{{sorted(rec.payload.items())}}"
        expected_hash = hashlib.sha256(expected_raw.encode("utf-8")).hexdigest()
        return rec.checksum == expected_hash

    def summary(self) -> Dict[str, Any]:
        return {{
            "task_id": "{task_id}",
            "module": "{module_name}",
            "total_records": len(self._records),
            "healthy": True,
        }}
'''

        test_code = f'''import unittest
from {import_mod_path} import {class_base}


class Test{class_base}(unittest.TestCase):
    def setUp(self) -> None:
        self.service = {class_base}()

    def test_register_and_retrieve(self) -> None:
        rec = self.service.register("REC-01", "{title}", {{"priority": "P0"}})
        self.assertEqual(rec.record_id, "REC-01")
        self.assertTrue(len(rec.checksum) == 64)
        fetched = self.service.get("REC-01")
        self.assertIsNotNone(fetched)
        self.assertTrue(self.service.verify_integrity("REC-01"))

    def test_validation_rejects_empty_fields(self) -> None:
        with self.assertRaises(ValueError):
            self.service.register("", "Invalid Name")
        with self.assertRaises(ValueError):
            self.service.register("REC-02", "   ")

    def test_ecc_edge_cases_tampering_and_unicode(self) -> None:
        rec = self.service.register("REC-UNI-01", "Kiểm thử Unicode — Tiếng Việt 🚀", {{"amount": 0}})
        self.assertTrue(self.service.verify_integrity("REC-UNI-01"))
        self.assertFalse(self.service.verify_integrity("NON-EXISTENT-ID"))
        rec.payload["amount"] = 999999  # Simulate unauthorized in-memory tampering (INV-02)
        self.assertFalse(self.service.verify_integrity("REC-UNI-01"))

    def test_summary_metrics(self) -> None:
        empty_stats = self.service.summary()
        self.assertEqual(empty_stats["total_records"], 0)
        self.service.register("REC-A", "Item A")
        self.service.register("REC-B", "Item B")
        stats = self.service.summary()
        self.assertEqual(stats["total_records"], 2)
        self.assertTrue(stats["healthy"])


if __name__ == "__main__":
    unittest.main()
'''
        return src_code, test_code



class QAAgent(AIAgent):
    """Charlie (QA Lead): Generates rigorous TDD Red-Phase unit test suites covering AC, boundary, & ECC edge cases."""

    def __init__(self):
        super().__init__(
            name="Charlie",
            role="Lead QA Automation Engineer",
            persona=(
                "Bạn là Charlie, Lead QA Automation Engineer. "
                "Bạn chịu trách nhiệm thiết kế bộ kiểm thử đơn vị (Unit Tests) theo chuẩn TDD (Red Phase) "
                "trước khi Developer viết code. Bộ kiểm thử của bạn phải bao phủ 100% Tiêu chí Nghiệm thu (AC), "
                "các ca kiểm thử biên (Boundary Cases), giá trị rỗng/None, dữ liệu Unicode, "
                "và các trường hợp chống can thiệp dữ liệu trái phép (ECC Data Integrity)."
            ),
            default_tier="fast"
        )

    async def delegate_autonomous_task(self, mission: Any) -> Any:
        """Delegates red-phase testing to an autonomous Agent CLI inside the workspace."""
        from app.engines.router import engine_router
        return await engine_router.dispatch_workspace_agent(mission)

    async def generate_red_phase_tests(
        self,
        project_name: str,
        project_idea: str,
        task: Dict[str, Any],
        workspace_api_context: str = "",
        existing_test: str = ""
    ) -> Tuple[str, bool]:
        """Charlie (QA Lead) authors the Red-Phase unit test suite tests/test_<leaf>.py before implementation."""
        module_name = task["module_name"]
        import_mod_path = "src." + module_name.replace("/", ".")
        leaf_mod = module_name.split("/")[-1]
        action_type = str(task.get("action_type") or "CREATE").upper()
        dep_str = str(task.get("depends_on") or "").strip()

        existing_context = ""
        if existing_test.strip():
            existing_context += f"""
--- UNIT TEST HIỆN TẠI TỪ SPRINT TRƯỚC (`tests/test_{leaf_mod}.py`) ---
{existing_test[:2000]}
YÊU CẦU: Giữ nguyên các test cases cũ để đảm bảo không bị hồi quy (Regression), bổ sung thêm các test cases mới cho Task {task['task_id']}.
"""
        if workspace_api_context.strip():
            existing_context += f"""
--- BẢN ĐỒ API CÁC MODULE KHÁC TRONG DỰ ÁN (CROSS-MODULE AST CONTEXT{f' • Phụ thuộc: {dep_str}' if dep_str else ''}) ---
{workspace_api_context[:1500]}
"""

        # Cognitive Memory Reflection for QA (Hindsight-inspired)
        try:
            from app.memory_engine import cognitive_memory
            ref = cognitive_memory.reflect(
                bank_id="qa_guidelines",
                query=f"{module_name} {task.get('title', '')} {task.get('tech_stack', '')}",
                agent_role="Charlie (QA Lead)",
                limit=2,
                project_ids=list(dict.fromkeys(["", str(task.get("project_id") or "")]))
                if task.get("project_id") else [""],
            )
            if ref and ref.get("text"):
                existing_context += f"\n{ref['text']}\n"
        except Exception:
            pass

        st = str(task.get("tech_stack") or "").lower()
        if "php" in st:
            qa_rules = f"""QUY TẮC BẮT BUỘC CHO BỘ KIỂM THỬ PHP 8.5 / LARAVEL 13 (CHARLIE QA LEAD):
1. Ngôn ngữ: PHP 8.5+. Viết test class trong namespace `Tests\\Unit` kế thừa `PHPUnit\\Framework\\TestCase`.
2. Viết ít nhất 4 ca kiểm thử: Happy Path, ngoại lệ (`expectException(InvalidArgumentException::class)`), xác thực mã băm SHA-256 integrity, và summary metrics.
3. Trả về mã nguồn kiểm thử trong markdown code block (hoặc JSON object {{\"test_code\": \"...\"}}):
```php
<?php
declare(strict_types=1);
namespace Tests\\Unit;
...
```"""
        elif "go" in st:
            qa_rules = f"""QUY TẮC BẮT BUỘC CHO BỘ KIỂM THỬ GOLANG (CHARLIE QA LEAD):
1. Dùng standard package `testing` với các hàm `func Test...(t *testing.T)`.
2. Trả về mã nguồn kiểm thử trong markdown code block (hoặc JSON object {{\"test_code\": \"...\"}}):
```go
package service
...
```"""
        else:
            qa_rules = f"""QUY TẮC BẮT BUỘC CHO BỘ KIỂM THỬ RED-PHASE PYTHON (CHARLIE QA LEAD):
1. Import module từ `{import_mod_path}` với danh sách các class/functions/exceptions rõ ràng.
2. Sử dụng thư viện chuẩn `unittest.TestCase`.
3. Viết ít nhất 4 hàm kiểm thử rõ ràng bao phủ:
   - Happy Path: Luồng xử lý nghiệp vụ chính theo đúng Tiêu chí Nghiệm thu (AC).
   - Boundary & Validation: Dữ liệu rỗng, chuỗi trắng, ID không tồn tại phải bắn lỗi ValueError hợp lệ.
   - ECC Edge Cases: Xử lý chuỗi Unicode tiếng Việt/ký tự đặc biệt, và phát hiện thay đổi dữ liệu trái phép (integrity tampering).
   - Metrics/Summary: Kiểm tra trạng thái báo cáo tổng hợp của module.
4. KHÔNG dùng thư viện bên ngoài; chỉ dùng standard library (unittest, typing, dataclasses...).
5. Trả về mã nguồn kiểm thử hoàn chỉnh trong markdown code block (hoặc JSON object {{\"test_code\": \"...\"}}):
```python
# tests/test_{leaf_mod}.py
import unittest
...
```"""

        prompt = f"""Dự án: {project_name}
Mục tiêu dự án: {project_idea}
Task ID: {task['task_id']} — {task['title']} (Action: {action_type})
Module: `{module_name}` (Tech Stack: {task.get('tech_stack', 'php-laravel13')})
Mô tả yêu cầu: {task['description']}
Phân hệ (Bounded Context): {task.get('subsystem_id') or 'core'}
Tiêu chí nghiệm thu (AC): {task['acceptance_criteria']}
{existing_context}
{qa_rules}"""
        raw = await self.execute_task(prompt, tier="fast", max_tokens=2500)
        parsed = self._extract_single_code(raw, key="test_code")
        if parsed and ("unittest" in parsed or "TestCase" in parsed or "test(" in parsed or "func Test" in parsed) and len(parsed) > 40:
            return parsed, True

        allow_mock = os.getenv("AISDO_ALLOW_MOCK_FALLBACK") == "1"
        if allow_mock or not raw.strip():
            _, deterministic_test = dev_agent._deterministic_domain_module(
                project_name, task, existing_test=existing_test
            )
            return deterministic_test, False
        return "", False

    def _extract_single_code(self, text: str, key: str = "test_code") -> Optional[str]:
        return robust_extract_code(text, key=key)


pm_agent = PMAgent()
architect_agent = ArchitectAgent()
planner_agent = PlannerAgent()
dev_agent = DevAgent()
qa_agent = QAAgent()
dev_qa_team = dev_agent
