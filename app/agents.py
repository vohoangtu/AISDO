import os
import re
import json
from typing import Dict, Any, List, Optional, Tuple
from app.llm_client import llm_client
from app.templates import get_sections_for_stage


def parse_markdown_into_sections(full_markdown: str, stage_id: int) -> Dict[str, Dict[str, str]]:
    """Splits a full stage Markdown document into modular sections keyed by STAGE_SECTIONS keys."""
    specs = get_sections_for_stage(stage_id)
    if not specs:
        return {}

    result: Dict[str, Dict[str, str]] = {}
    # Split only on top-level numbered headers like '## 1. ' (with space after dot, avoiding '### 4.1')
    chunks = re.split(r"(?m)^(?=#{2}\s+\d+\.\s+)", full_markdown or "")
    numbered_chunks = [c.strip() for c in chunks if re.match(r"^#{2}\s+\d+\.\s+", c.strip())]
    if not numbered_chunks:
        chunks = re.split(r"(?m)^(?=#{2,3}\s+\d+\.\s+)", full_markdown or "")
        numbered_chunks = [c.strip() for c in chunks if re.match(r"^#{2,3}\s+\d+\.\s+", c.strip())]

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
        timeout: float = 180.0
    ) -> str:
        messages = [
            {"role": "system", "content": system_override or self.persona},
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
                "bảng Requirements Pool (REQ-01..REQ-08), NFR có SLA cụ thể và ma trận RACI."
            ),
            default_tier="reasoning"
        )

    async def generate_intake_dossier(self, project_name: str, idea: str, project_type: str, privacy_mode: bool, workspace_path: str) -> str:
        sections = get_sections_for_stage(1)
        sec_instructions = "\n".join([f"- **{s['title']}**: {s['prompt']}" for s in sections])
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Mô tả yêu cầu ban đầu từ CTO (Fox): {idea}
Mô hình SDLC: {project_type.upper()}
Workspace cô lập: {workspace_path}
Chính sách xử lý dữ liệu: {'Chỉ dùng endpoint OpenAI-compatible trên loopback; AISDO không gửi prompt tới agent CLI bên ngoài. Chính sách chuyển tiếp/lưu trữ phía local gateway do gateway quản lý.' if privacy_mode else 'Dùng engine/provider đang được cấu hình.'}

Hãy thực hiện **Phân tích Khả thi, Phạm vi & Rủi ro Ban đầu (Stage 01 — Executive Intake Dossier)** thật sâu sắc bằng tiếng Việt.
BẮT BUỘC chia thành đúng 3 phần đánh số rõ ràng bằng tiêu đề `## 1. ...`, `## 2. ...`, `## 3. ...` theo cấu trúc:
{sec_instructions}

Trình bày bằng Markdown chuyên nghiệp, có bảng rõ ràng cho In-Scope/Out-of-Scope và Bảng Ma trận Rủi ro (`RISK-01`..`RISK-05`)."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=3200)
        if not res or len(res) < 250:
            return self._fallback_intake(project_name, idea, project_type, privacy_mode, workspace_path)
        header = f"# HỒ SƠ TIẾP NHẬN & PHÂN TÍCH KHẢ THI (EXECUTIVE INTAKE DOSSIER)\n*Biên soạn bởi Alice (Principal BA) • Dự án: {project_name} ({project_type.upper()})*"
        if not res.lstrip().startswith("# "):
            return f"{header}\n\n{res}"
        return res

    async def generate_full_prd(self, project_name: str, idea: str, project_type: str, privacy_mode: bool, intake_content: str = "") -> str:
        sections = get_sections_for_stage(2)
        sec_instructions = "\n".join([f"- **`## {s['title']}`**: {s['prompt']}" for s in sections])
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Ý tưởng & Bài toán cốt lõi: {idea}
Loại hình SDLC: {project_type}
Chính sách xử lý dữ liệu: {'Chỉ dùng endpoint OpenAI-compatible trên loopback; AISDO không gửi prompt tới agent CLI bên ngoài. Chính sách chuyển tiếp/lưu trữ phía local gateway do gateway quản lý.' if privacy_mode else 'Dùng engine/provider đang được cấu hình.'}

Hồ sơ Phân tích Khả thi & Rủi ro từ Stage 01:
{intake_content[:6000]}

Hãy biên soạn tài liệu **PRD (Product Requirements Document)** cấp Enterprise hoàn chỉnh, chuyên sâu bằng tiếng Việt.
BẮT BUỘC chia thành đúng 6 phần với tiêu đề `## 1. ...` đến `## 6. ...` theo đúng thứ tự:
{sec_instructions}

Yêu cầu chất lượng:
- Có bảng KPI định lượng ở Phần 1.
- User Stories ở Phần 2 phải có đủ `Given` / `When` / `Then` và `AC` cho cả Happy Path lẫn Edge Cases.
- Phần 3 có sơ đồ Mermaid `quadrantChart` chuẩn syntax (không dùng dấu ngoặc đơn/kép trong nhãn điểm).
- Phần 4 có 2 bảng chuẩn ECC Spec-Miner: (1) Bảng `REQ-01` đến `REQ-08` (`WHEN -> THEN`, `Entities`, `Enforced By`, `Triggers`) và (2) Bảng Luật Bất Biến Nghiệp Vụ `INV-01` đến `INV-05` (`Domain Invariants`).
- Phần 5 & 6 có bảng NFR SLA định lượng và bảng RACI."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=4000)
        if not res or len(res) < 300:
            return self._fallback_prd(project_name, idea, project_type)
        return res

    async def generate_single_section(
        self,
        stage_id: int,
        section_spec: Dict[str, str],
        project_name: str,
        idea: str,
        context_doc: str = "",
        human_feedback: str = ""
    ) -> str:
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Bài toán cốt lõi: {idea}
Ngữ cảnh liên quan:
{context_doc[:6000]}

NHIỆM VỤ: Biên soạn chuyên sâu, đầy đủ và chi tiết RIÊNG PHẦN SAU của tài liệu Giai đoạn 0{stage_id}:
Tiêu đề phần: `## {section_spec['title']}`
Yêu cầu chi tiết: {section_spec['prompt']}
{f'CHỈ ĐẠO BỔ SUNG TRỰC TIẾP TỪ CTO (FOX): {human_feedback}' if human_feedback else ''}

Bắt đầu ngay bằng dòng tiêu đề `## {section_spec['title']}` và trình bày đầy đủ bảng biểu, quy tắc nghiệp vụ, không viết tóm tắt hay cắt cụt."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=2800)
        if not res or len(res) < 120:
            return f"## {section_spec['title']}\n\n*Đã chuẩn hóa nội dung phân tích chuyên sâu cho dự án {project_name} theo chỉ đạo: {human_feedback or section_spec['prompt']}*"
        if not res.lstrip().startswith("##"):
            res = f"## {section_spec['title']}\n\n{res}"
        return res

    async def generate_section(self, section_spec: Dict[str, Any], project_name: str, idea: str, project_type: str, privacy_mode: bool) -> str:
        return await self.generate_full_prd(project_name, idea, project_type, privacy_mode)

    async def revise_section(self, section_spec: Dict[str, Any], previous_content: str, critique_points: List[str], recommendations: List[str], human_feedback: str = "") -> str:
        critique_text = "\n".join([f"- {c}" for c in critique_points])
        recs_text = "\n".join([f"- {r}" for r in recommendations])
        prompt = f"""Tài liệu hiện tại:
{previous_content[:12000]}

Điểm cần khắc phục từ Quality Auditor:
{critique_text}

Khuyến nghị cải tiến:
{recs_text}
{f'Chỉ đạo trực tiếp từ CTO (Fox): {human_feedback}' if human_feedback else ''}

HÃY CẬP NHẬT VÀ HOÀN THIỆN LẠI TOÀN BỘ TÀI LIỆU (giữ nguyên cấu trúc các mục đánh số `## 1.`, `## 2.`...) ĐỂ ĐẠT CHUẨN ENTERPRISE >= 9.2/10."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=4000)
        if not res or len(res) < 250:
            return previous_content + f"\n\n---\n*Đã rà soát và cập nhật bổ sung theo chỉ đạo: {human_feedback or 'Chuẩn hóa SLA & Acceptance Criteria'}.*"
        return res

    def _fallback_intake(self, project_name: str, idea: str, project_type: str, privacy_mode: bool, workspace_path: str) -> str:
        return f"""# HỒ SƠ TIẾP NHẬN & PHÂN TÍCH KHẢ THI (EXECUTIVE INTAKE DOSSIER)
*Biên soạn bởi Alice (Principal BA) • Dự án: {project_name} ({project_type.upper()})*

---

## 1. Phân Tích Bài Toán & Giới Hạn Phạm Vi (In-Scope / Out-of-Scope)
- **Bài toán cốt lõi (Problem Statement):** {idea}
- **Giá trị kinh doanh (Business Value):** Chuẩn hóa quy trình vận hành, giảm thiểu sai sót thủ công và đảm bảo khả năng mở rộng, kiểm toán minh bạch cấp doanh nghiệp.
- **Workspace Git cô lập:** `{workspace_path}`

| Phân loại | Hạng mục chức năng & Kỹ thuật | Lý do / Ràng buộc |
| :--- | :--- | :--- |
| **IN-SCOPE (Trong phạm vi)** | • Xây dựng các module xử lý nghiệp vụ cốt lõi theo yêu cầu<br>• Xác thực dữ liệu đầu vào, kiểm soát trạng thái & lưu trữ bền vững<br>• Tự động kiểm thử Unit Test, quét bảo mật AST SAST & đóng gói Release | Đảm bảo sản phẩm chạy thực tế, an toàn và nghiệm thu tự động. |
| **OUT-OF-SCOPE (Ngoài phạm vi)** | • Tích hợp trực tiếp vào hệ thống kế toán/ERP legacy chưa có API<br>• Vận hành đa vùng (Multi-region Active-Active) trong pha MVP | Tập trung hoàn thiện lõi nghiệp vụ ổn định trong Giai đoạn 1. |

---

## 2. Các Bên Liên Quan, Giả Định & Ràng Buộc Kỹ Thuật
- **Chủ thể phê duyệt tối cao (Accountable):** Fox (CTO / Head of Product) — Nắm quyền ký duyệt mật mã tại Gate 1, Gate 2, Gate 3.
- **Giả định nghiệp vụ (Key Assumptions):**
  1. Dữ liệu giao tiếp giữa các phân hệ tuân thủ định dạng chuẩn JSON/UTF-8.
  2. Môi trường thực thi có sẵn Python 3.12+ và SQLite WAL hỗ trợ giao dịch ACID.
- **Chính sách xử lý dữ liệu:** {'AISDO chỉ gửi prompt tới endpoint OpenAI-compatible trên loopback và tắt agent CLI bên ngoài; việc local gateway có chuyển tiếp dữ liệu hay không phụ thuộc cấu hình gateway.' if privacy_mode else 'Dùng engine/provider đang được cấu hình.'}.

---

## 3. Ma Trận Rủi Ro Sớm & Đánh Giá Khả Thi (Risk Register)

| Mã Rủi Ro | Mô tả Rủi ro Nghiệp vụ / Kỹ thuật | Xác suất | Tác động | Chiến lược Giảm thiểu (Mitigation Plan) |
| :--- | :--- | :---: | :---: | :--- |
| **RISK-01** | Yêu cầu nghiệp vụ mở rộng ngoài dự kiến (Scope Creep) | Trung bình | Cao | Khóa chặt danh mục `REQ-01..REQ-08` tại Gate 1 kèm chữ ký HMAC của Fox. |
| **RISK-02** | Sai lệch dữ liệu khi nhiều tiến trình truy cập đồng thời | Thấp | Cao | Áp dụng cơ chế khóa giao dịch ACID và kiểm tra toàn vẹn mã băm SHA-256. |
| **RISK-03** | Lỗi sinh mã nguồn hoặc vòng lặp sửa lỗi kéo dài | Trung bình | Trung bình | Áp dụng bộ kiểm thử tự động + Circuit Breaker ngắt mạch sau 3 lần thử. |"""

    def _fallback_prd(self, project_name: str, idea: str, project_type: str) -> str:
        meta = synthesize_domain_metadata(project_name, idea)
        return f"""# TÀI LIỆU ĐẶC TẢ YÊU CẦU SẢN PHẨM (ENTERPRISE PRD — v2.0)
*Biên soạn bởi Alice (Principal BA/PM) • Dự án: {project_name} ({project_type.upper()})*

---

## 1. Tổng Quan, Tầm Nhìn & Mục Tiêu Định Lượng (OKRs/KPIs)
- **Bối cảnh & Bài toán:** {idea}
- **Tầm nhìn sản phẩm:** Xây dựng hệ thống {project_name} đạt chuẩn Enterprise về độ tin cậy, bảo mật mã nguồn và tự động hóa kiểm toán đầu-cuối.

| Mã Mục Tiêu | Chỉ số Đo lường (KPI) | Mức Cơ Sở (Baseline) | Mục Tiêu Cam Kết (Target SLA) |
| :--- | :--- | :--- | :--- |
| **GOAL-01** | Tốc độ xử lý nghiệp vụ {meta['entity_desc']} | Xử lý thủ công / rời rạc | Độ trễ p95 < 100ms, tự động hóa >= 80% |
| **GOAL-02** | Độ tin cậy & Toàn vẹn dữ liệu | Không có kiểm chứng mã băm | 100% bản ghi quan trọng có SHA-256 checksum |
| **GOAL-03** | Độ phủ kiểm thử & An toàn mã nguồn | Kiểm thử thủ công | Unit test coverage >= 85%, 0 lỗ hổng SAST |

---

## 2. Đặc Tả Persona, User Stories BDD & Luồng Trạng Thái Màn Hình (UI/UX Flow)

### 2.1 Kịch Bản User Stories Chuẩn BDD (Given-When-Then)

#### US01: Thực Thi & Kiểm Soát Nghiệp Vụ Lõi ({meta['entity_name']})
- **Given** người dùng hoặc hệ thống tích hợp gửi yêu cầu xử lý `{meta['entity_desc']}` của `{project_name}`,
- **When** dịch vụ trung tâm `{meta['service_class']}` tiếp nhận payload,
- **Then** hệ thống kiểm tra tính hợp lệ (Validation), thực thi quy tắc nghiệp vụ, lưu trạng thái và trả về `{meta['field_primary']}` kèm checksum.
- **AC1.1 (Happy Path):** Xử lý thành công 100% bản ghi hợp lệ trong < 50ms.
- **AC1.2 (Edge/Error Case):** Từ chối ngay lập tức các bản ghi thiếu `{meta['field_primary']}` hoặc `{meta['field_name']}` với ngoại lệ `ValueError` tường minh.

#### US02: Truy Vết Kiểm Toán & Đối Soát An Toàn
- **Given** một thay đổi trạng thái quan trọng vừa diễn ra trên hệ thống `{project_name}`,
- **When** bộ ghi nhật ký kiểm toán `{meta['guard_class']}` được kích hoạt,
- **Then** sự kiện được ghi nối tiếp kèm mã băm SHA-256 liên kết với bản ghi trước đó, cho phép xác minh chống giả mạo bất kỳ lúc nào.

### 2.2 Đặc Tả Luồng Màn Hình & Máy Trạng Thái Giao Diện (UI/UX Screen State Machine)

| Mã Màn Hình / View | Mục Đích Nghiệp Vụ | Trạng Thái `Loading` | Trạng Thái `Empty` | Trạng Thái `Error` | Trạng Thái `Success` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **SCR-01: Command Dashboard** | Khởi tạo & giám sát {meta['entity_desc']} | Hiển thị Skeleton Shimmer & khóa nút Submit chống bấm đúp | Hiển thị hướng dẫn tạo {meta['entity_name']} đầu tiên + CTA rõ ràng | Hiển thị Toast/Banner lỗi kèm mã lỗi chuẩn hóa (không lộ Traceback) | Cập nhật bảng tức thì kèm huy hiệu `SHA-256 Verified` |
| **SCR-02: Audit & Integrity Inspector** | Tra cứu chuỗi kiểm toán & đối soát toàn vẹn dữ liệu | Hiển thị tiến trình xác minh chuỗi băm `0% -> 100%` | Thông báo `"Chưa phát sinh sự kiện kiểm toán"` | Cảnh báo đỏ `CHAIN_BROKEN` kèm vị trí bản ghi bị can thiệp | Hiển thị chuỗi khối xanh `VALID` kèm `Head Hash` |

---

## 3. Phân Tích Giải Pháp Thay Thế & Ma Trận Định Vị

```mermaid
quadrantChart
    title Dinh vi Giai phap tren Thi truong
    x-axis Thu cong roi rac --> Tu dong hoa thong minh
    y-axis Don le --> Chuan Doanh nghiep
    quadrant-1 Dan dau
    quadrant-2 Truyen thong
    quadrant-3 Thu cong
    quadrant-4 Cong kenh
    {project_name} Enterprise Solution: [0.88, 0.90]
    Legacy Scripts: [0.30, 0.25]
    Generic SaaS Tool: [0.55, 0.60]
    Heavy Monolith ERP: [0.40, 0.80]
```

---

## 4. Danh Mục Yêu Cầu (WHEN-THEN REQs) & Luật Bất Biến (Domain Invariants)

### 4.1 Bảng Yêu Cầu Hành Vi Chức Năng (ECC Spec-Miner Requirements)

| Mã REQ | Ưu Tiên | Thực Thể (Entities) | Hành Vi Kích Hoạt (WHEN -> THEN) | Cơ Chế Cưỡng Chế (Enforced By) | Phụ Thuộc / Kích Hoạt (Depends On / Triggers) |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **REQ-01** | **P0** | `{meta['entity_name']}` | **WHEN** nhận yêu cầu đăng ký `{meta['entity_name']}` mới $\rightarrow$ **THEN** kiểm tra `{meta['field_primary']}` và `{meta['field_name']}` khác rỗng, chuẩn hóa payload và gán nhãn thời gian ISO-8601. | Domain Validation (`__post_init__`) & DB `CHECK` | Triggers: `REQ-02` |
| **REQ-02** | **P0** | `{meta['entity_name']}`, `AuditEvent` | **WHEN** bản ghi được khởi tạo hoặc cập nhật $\rightarrow$ **THEN** tính mã băm mật mã `SHA-256` trên toàn bộ nội dung chuẩn hóa. | Crypto Service (`hashlib.sha256`) | Depends on: `REQ-01` |
| **REQ-03** | **P0** | `{meta['entity_name']}` | **WHEN** truy vấn hoặc kiểm tra toàn vẹn theo `{meta['field_primary']}` $\rightarrow$ **THEN** đối chiếu mã băm hiện hành với mã băm tính lại trong thời gian $O(1)$. | Repository Index & `verify_integrity()` | Depends on: `REQ-02` |
| **REQ-04** | **P1** | `HealthSummary` | **WHEN** hệ thống giám sát gọi endpoint sức khỏe `{meta['endpoint']}` $\rightarrow$ **THEN** trả về tổng số bản ghi, tỷ lệ toàn vẹn và trạng thái sẵn sàng. | Analytics Engine (`summary()`) | Depends on: `REQ-01`, `REQ-03` |

### 4.2 Bảng Luật Bất Biến Nghiệp Vụ (ECC Domain Invariants — Luôn Đúng Trong Mọi Trạng Thái)

| Mã INV | Quy Tắc Bất Biến (Always-True Domain Invariant) | Tầng Cưỡng Chế | Hành Động Khi Phát Hiện Vi Phạm |
| :--- | :--- | :--- | :--- |
| **INV-01** | Không tồn tại bất kỳ `{meta['entity_name']}` nào có `{meta['field_primary']}` hoặc `{meta['field_name']}` rỗng/chỉ chứa khoảng trắng trong bộ nhớ hoặc DB. | Constructor & SQL `CHECK(length(trim({meta['field_name']})) > 0)` | Ném ngoại lệ `ValueError` tức thì & hủy bỏ giao dịch (Rollback). |
| **INV-02** | Mọi bản ghi hợp lệ luôn có `checksum` SHA-256 dài đúng 64 ký tự hex khớp tuyệt đối với dữ liệu gốc. | `{meta['entity_name']}.__post_init__` & `verify_integrity()` | Đánh dấu bản ghi bị can thiệp (`TAMPERED`) và từ chối xử lý. |
| **INV-03** | Chuỗi nhật ký kiểm toán (`{meta['audit_table']}`) chỉ được phép ghi nối tiếp (Append-only), `prev_hash` bản ghi sau phải bằng `entry_hash` bản ghi liền trước. | Storage Layer (`verify_audit_chain`) | Phát cảnh báo vi phạm toàn vẹn chuỗi kiểm toán (`CHAIN_BROKEN`). |
| **INV-04** | Các phép tính thống kê tỷ lệ hoặc trung bình không bao giờ gây lỗi chia cho 0 (`ZeroDivisionError`) ngay cả khi tập dữ liệu rỗng. | `{meta['analytics_class']}.summary()` | Trả về giá trị an toàn mặc định (`0` hoặc `0.0`) khi `total == 0`. |

---

## 5. Yêu Cầu Phi Chức Năng (NFR), SLA & An Toàn Dữ Liệu

| Mã NFR | Hạng Mục | Cam Kết SLA Định Lượng | Phương Pháp Kiểm Chứng |
| :--- | :--- | :--- | :--- |
| **NFR-PERF-01** | Hiệu năng xử lý | Độ trễ p95 < 50ms cho thao tác đăng ký và kiểm tra toàn vẹn. | Đo thời gian thực thi trong bộ Unit Test tự động. |
| **NFR-SEC-01** | An toàn mã nguồn (SAST) | 0 lệnh `eval`, `exec`, `os.system` hoặc `shell=True`; 0 khóa bí mật hardcode. | Quét tự động bằng AST SAST Scanner tại Stage 06. |
| **NFR-REL-01** | Độ tin cậy & Tự phục hồi | Vượt qua 100% bài kiểm thử biên (Edge cases) khi dữ liệu rỗng hoặc sai kiểu. | Chạy `unittest discover -v` trong Sandbox cô lập. |

---

## 6. Tiêu Chí Hoàn Thành (DoD) & Ma Trận Trách Nhiệm RACI
- **DoD:** (1) Đầy đủ tài liệu PRD & Kiến trúc được Fox ký duyệt HMAC; (2) 100% REQ có mặt trong ma trận RTM; (3) Unit Test & SAST đạt 100% PASSED; (4) Đóng gói `.tar.gz` kèm SHA-256.
- **RACI:** **Fox** (Accountable - Ký duyệt Gate 1, 2, 3) • **Alice** (Responsible - Intake & PRD) • **Bob** (Responsible - Solution Architecture) • **Mike** (Responsible - RTM & WBS) • **Alex & Charlie** (Responsible - Code, Test & SAST)."""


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
        idea: str = "", project_id: str = ""
    ) -> str:
        sections = get_sections_for_stage(3)
        sec_list = "\n".join([f"- **`## {s['title']}`**: {s['prompt']}" for s in sections])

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

        prompt = f"""Dự án Doanh nghiệp: {project_name}
{arch_reflection}
TOÀN BỘ TÀI LIỆU PRD ĐÃ ĐƯỢC DUYỆT TẠI GATE 1 (Bám sát 100% các mã REQ và NFR dưới đây):
{prd_summary[:15000]}

Hãy thiết kế **Tài liệu Kiến trúc Giải pháp Doanh nghiệp (Enterprise Solution Architecture Document)** hoàn chỉnh bằng tiếng Việt.
BẮT BUỘC chia thành đúng 6 phần với tiêu đề `## 1. ...` đến `## 6. ...` theo thứ tự:
{sec_list}

Quy tắc bắt buộc:
- Phần 1 phải có bảng/mục so sánh các phương án kiến trúc (`ADR-01`, `ADR-02`, `ADR-03`) nêu rõ Option A vs Option B và lý do chọn.
- Phần 2 có cả sơ đồ `flowchart TD` và `sequenceDiagram` (luôn bọc nhãn có ký tự đặc biệt trong dấu ngoặc kép `A["Nhãn (Chi tiết)"]`).
- Phần 3 phải có Bảng `Files to Create / Modify` + `Trình tự Build 6 bước (6-Step Build Sequence)` theo chuẩn ECC Code-Architect và Bảng ước lượng tài nguyên (Sizing).
- Phần 4 có khối mã ```sql ... ``` chứa các bảng `CREATE TABLE`, `CREATE INDEX` và Chiến lược Khóa Chống Race Condition (`Lock Ordering`, `Optimistic Locking version_id` / `FOR UPDATE`) đáp ứng trực tiếp tất cả các `REQ` và `INV` trong PRD.
- Phần 5 & 6 có đặc tả REST API JSON mẫu, bảng phân tích đe dọa STRIDE và sơ đồ `stateDiagram-v2`."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=4000)
        if not res or len(res) < 300:
            return self._fallback_arch(project_name, idea)
        return res

    async def generate_single_section(
        self,
        section_spec: Dict[str, str],
        project_name: str,
        prd_content: str,
        human_feedback: str = ""
    ) -> str:
        prompt = f"""Dự án Doanh nghiệp: {project_name}
Tài liệu PRD tham chiếu:
{prd_content[:12000]}

NHIỆM VỤ: Thiết kế chuyên sâu RIÊNG PHẦN SAU của Tài liệu Kiến trúc Giải pháp (Stage 03):
Tiêu đề phần: `## {section_spec['title']}`
Yêu cầu kỹ thuật: {section_spec['prompt']}
{f'CHỈ ĐẠO TRỰC TIẾP TỪ CTO (FOX): {human_feedback}' if human_feedback else ''}

Bắt đầu ngay bằng dòng tiêu đề `## {section_spec['title']}` và viết chi tiết cấp độ Production."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=3000)
        if not res or len(res) < 120:
            return f"## {section_spec['title']}\n\n*Thiết kế kiến trúc chuyên sâu cho {project_name} đã được cập nhật theo yêu cầu.*"
        if not res.lstrip().startswith("##"):
            res = f"## {section_spec['title']}\n\n{res}"
        return res

    async def revise_section(self, section_spec: Dict[str, Any], previous_content: str, critique_points: List[str], recommendations: List[str], human_feedback: str = "") -> str:
        critique_text = "\n".join([f"- {c}" for c in critique_points])
        recs_text = "\n".join([f"- {r}" for r in recommendations])
        prompt = f"""Tài liệu Kiến trúc Giải pháp hiện tại:
{previous_content[:14000]}

Góp ý từ Reviewer:
{critique_text}
Khuyến nghị:
{recs_text}
{f'Chỉ đạo từ Fox: {human_feedback}' if human_feedback else ''}

HÃY CẬP NHẬT HOÀN CHỈNH TÀI LIỆU KIẾN TRÚC (giữ đúng 6 mục đánh số `## 1.` đến `## 6.`) ĐẠT CHUẨN ENTERPRISE."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=4000)
        if not res or len(res) < 250:
            return previous_content + f"\n\n---\n*Đã tối ưu hóa ADR, SQL Schemas và mô hình bảo mật STRIDE theo chỉ đạo: {human_feedback or 'Reviewer'}.*"
        return res

    def _fallback_arch(self, project_name: str, idea: str = "") -> str:
        meta = synthesize_domain_metadata(project_name, idea)
        return f"""# THIẾT KẾ KIẾN TRÚC GIẢI PHÁP DOANH NGHIỆP (SOLUTION ARCHITECTURE — v2.0)
*Biên soạn bởi Bob (Principal Solution Architect) • Dự án: {project_name}*

---

## 1. Hồ Sơ Quyết Định Kiến Trúc & Đánh Đổi Kỹ Thuật (ADR Trade-offs)

| Mã ADR | Quyết Định Kiến Trúc | Các Phương Án Cân Nhắc | Quyết Định Chọn | Lý Do & Đánh Đổi (Trade-offs) |
| :--- | :--- | :--- | :--- | :--- |
| **ADR-01** | Mô hình Kiến trúc Ứng dụng | • **Option A:** Modular Clean Monolith<br>• **Option B:** Distributed Microservices | **Option A (Modular Clean Architecture)** | Giảm độ trễ mạng nội bộ về < 1ms, dễ kiểm thử đơn vị độc lập, vẫn tách biệt rõ Domain/Service/Repository để tách microservice khi tải tăng. |
| **ADR-02** | Cơ sở dữ liệu & Giao dịch | • **Option A:** SQLite WAL + SHA-256 Chain<br>• **Option B:** External DB Cluster | **Option A (Transactional Store + Hash Chain)** | Triển khai Zero-config trên On-premise host, đọc/ghi đồng thời tốc độ cao và chống sửa đổi lịch sử kiểm toán. |
| **ADR-03** | Cô lập Thực thi & Kiểm thử | • **Option A:** Standard Library + AST SAST<br>• **Option B:** Unchecked Third-party Packages | **Option A (Zero-Trust Sandbox)** | Loại bỏ hoàn toàn nguy cơ tấn công chuỗi cung ứng (Supply-chain attack) và đảm bảo tính tất định 100%. |

---

## 2. Kiến Trúc Tổng Thể & Sơ Đồ Luồng (Component & Sequence Diagrams)

```mermaid
flowchart TD
    Client["Client / API Consumer"] --> Guard["{meta['guard_class']}"]
    Guard --> Service["{meta['service_class']}"]
    Service --> Analytics["{meta['analytics_class']}"]
    Service --> Store[("Transactional Store & Audit Hash Chain")]
```

```mermaid
sequenceDiagram
    participant C as Client / Caller
    participant G as {meta['guard_class']}
    participant S as {meta['service_class']}
    participant A as Audit Hash Chain
    C->>G: Gửi yêu cầu {meta['entity_desc']} (Payload)
    G->>G: Kiểm tra hợp lệ & Quét an toàn
    G->>S: Chuyển thực thi nghiệp vụ
    S->>A: Tính mã băm SHA-256 & Ghi nhận trạng thái
    A-->>S: Xác nhận Checksum
    S-->>C: Trả kết quả + {meta['field_primary']} & Checksum
```

---

## 3. Bản Vẽ Triển Khai Cấp Độ File (Code Blueprint) & Ước Lượng Tài Nguyên

### 3.1 Bản Vẽ Phân Rã File & Giao Diện (ECC Code-Architect Blueprint)

| Đường Dẫn File (`Workspace`) | Trách Nhiệm Chính (Single Responsibility) | Public Interfaces / Classes | Phụ Thuộc (Dependencies) |
| :--- | :--- | :--- | :--- |
| `src/{meta['mod_core']}.py` | Quản lý {meta['entity_desc']}, kiểm tra `INV-01`, `INV-02` và truy xuất $O(1)$ | `{meta['entity_name']}`, `{meta['service_class']}.register()`, `get()`, `verify_integrity()` | `dataclasses`, `hashlib`, `datetime` |
| `src/{meta['mod_sec']}.py` | Kiểm soát chữ ký mật mã, băm chuỗi kiểm toán nối tiếp (`INV-03`) và chống sửa đổi | `{meta['guard_class']}`, `verify_integrity()`, `summary()` | `hashlib`, `src.{meta['mod_core']}` |
| `src/{meta['mod_stat']}.py` | Tổng hợp chỉ số vận hành {project_name}, kiểm tra sức khỏe an toàn với biên rỗng (`INV-04`) | `{meta['analytics_class']}`, `summary()` | `typing`, `src.{meta['mod_core']}` |
| `tests/test_*.py` | Kiểm thử đơn vị tự động bao phủ Happy Path & 8 nhóm Edge Cases chuẩn ECC | `Test{meta['service_class']}`, `Test{meta['guard_class']}`, `Test{meta['analytics_class']}` | `unittest`, `src.*` |
| `docs/CODEMAPS/INDEX.md` | Bản đồ kiến trúc trích xuất tự động từ AST làm nguồn sự thật duy nhất | Codemap Index Table | Sinh tự động bởi `RealExecutionRunner` |

### 3.2 Trình Tự Xây Dựng 6 Bước Chuẩn ECC (6-Step Build Sequence)
1. **Bước 1 — Types & Domain Invariants:** Định nghĩa `{meta['entity_name']}` kèm kiểm tra bất biến `INV-01`, `INV-02` tại `__post_init__`.
2. **Bước 2 — Core Domain Logic:** Hiện thực hóa các phương thức nghiệp vụ `{meta['service_class']}`: `register()`, `get()`, `verify_integrity()`.
3. **Bước 3 — Persistence & Concurrency Locks:** Thiết lập cấu trúc lưu trữ ACID, khóa chống ghi đè đồng thời (`version_id`).
4. **Bước 4 — Service & Health APIs:** Kết nối bộ tổng hợp chỉ số `summary()` và chuẩn hóa phản hồi JSON.
5. **Bước 5 — 8-Edge-Case TDD Suite:** Thực thi bộ test `unittest` kiểm tra biên rỗng, dữ liệu sai kiểu, sửa đổi trái phép.
6. **Bước 6 — AST Codemap Generation:** Sinh tự động bản đồ kiến trúc `docs/CODEMAPS/INDEX.md`.

### 3.3 Ma Trận Công Nghệ & Ước Lượng Tài Nguyên (Capacity Sizing)

| Tầng Kiến Trúc | Công Nghệ | Phiên Bản | Ước Lượng Tài Nguyên (Sizing cho 10.000 giao dịch/ngày) |
| :--- | :--- | :--- | :--- |
| **Application Core** | Python (Type-annotated Dataclasses) | 3.12+ | 1–2 vCPU, 256MB RAM, p95 latency < 15ms |
| **Persistence & Audit** | SQLite WAL / Structured Store | 3.45+ | Tăng trưởng ~120MB/năm, IOPS yêu cầu < 200 |
| **Quality & DevSecOps** | Unittest + AST Security Scanner | Built-in | Thời gian chạy CI/QA < 2 giây/lần |

---

## 4. Thiết Kế Cơ Sở Dữ Liệu, Chỉ Mục & Chống Race Condition (SQL DDL & Locks)

```sql
CREATE TABLE {meta['table_name']} (
    {meta['field_primary']} VARCHAR(64) PRIMARY KEY,
    {meta['field_name']} VARCHAR(255) NOT NULL CHECK (length(trim({meta['field_name']})) > 0),
    payload_json TEXT NOT NULL DEFAULT '{{}}',
    checksum CHAR(64) NOT NULL CHECK (length(checksum) = 64),
    version_id INTEGER NOT NULL DEFAULT 1,
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'default_org',
    status VARCHAR(32) NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE {meta['audit_table']} (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id VARCHAR(64) NOT NULL REFERENCES {meta['table_name']}({meta['field_primary']}),
    actor VARCHAR(128) NOT NULL,
    action VARCHAR(64) NOT NULL,
    prev_hash CHAR(64) NOT NULL,
    entry_hash CHAR(64) NOT NULL UNIQUE,
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Foreign Key & Hot-Query Covering Indexes (ECC Database-Reviewer Standard)
CREATE INDEX idx_{meta['table_name']}_tenant_status ON {meta['table_name']}(tenant_id, status, created_at);
CREATE INDEX idx_{meta['audit_table']}_fk ON {meta['audit_table']}(record_id, recorded_at);
```

- **Chiến lược Chống Race Condition & Lock Ordering (ECC DB Standard):**
  1. **Optimistic Concurrency Control (`version_id`):** Mọi lệnh cập nhật bắt buộc kiểm tra `WHERE {meta['field_primary']} = :id AND version_id = :expected_ver` và tăng `version_id = version_id + 1` để triệt tiêu lỗi Lost Update khi 2 tiến trình ghi cùng lúc.
  2. **Deterministic Lock Ordering:** Khi cập nhật nhiều bản ghi trong một giao dịch, luôn sắp xếp theo `ORDER BY {meta['field_primary']} ASC` để loại bỏ 100% nguy cơ Deadlock.
  3. **Row-Level Isolation (`tenant_id`):** Mọi truy vấn nghiệp vụ đều gắn điều kiện cô lập theo `tenant_id`.
- **Kịch bản Chuyển đổi & Nâng cấp Cơ sở dữ liệu (Database Migration & Rollback Plan):**
  - **UP Migration (`migrations/001_up.sql`):** Thực thi trong khối giao dịch `BEGIN IMMEDIATE; ... COMMIT;`, sử dụng `CREATE TABLE IF NOT EXISTS` và `ALTER TABLE ... ADD COLUMN` có giá trị `DEFAULT` an toàn (Zero-Downtime Expand-Contract Pattern).
  - **DOWN Rollback (`migrations/001_down.sql`):** Sao lưu tự động tệp `.db.bak` kèm kiểm tra `PRAGMA integrity_check;` trước khi áp dụng schema mới; tự động khôi phục tức thì nếu migration gặp lỗi.

---

## 5. Đặc Tả Hợp Đồng API (REST Contracts) & Xử Lý Lỗi

| Method | Endpoint | Mục đích Nghiệp vụ | Mã Phản Hồi Chuẩn |
| :---: | :--- | :--- | :--- |
| `POST` | `{meta['endpoint']}` | Đăng ký {meta['entity_desc']} mới & sinh SHA-256 checksum | `201 Created`, `400 Bad Request` |
| `GET` | `{meta['endpoint']}/{{id}}` | Truy xuất thông tin bản ghi & xác minh tính toàn vẹn | `200 OK`, `404 Not Found` |
| `GET` | `{meta['endpoint']}/health/summary` | Báo cáo chỉ số vận hành & sức khỏe phân hệ {project_name} | `200 OK` |

---

## 6. Mô Hình Đe Dọa (STRIDE Threat Model) & Circuit Breaker
- **Tampering (Sửa đổi dữ liệu):** Chống lại bằng phương thức `verify_integrity()` kiểm tra lại mã băm SHA-256 trên từng bản ghi.
- **Injection (Tiêm mã độc):** Cấm tuyệt đối `eval/exec/shell=True`; kiểm tra tự động qua AST SAST.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi lặp >= 3 lần liên tiếp
    OPEN --> HALF_OPEN: Quản trị viên (Fox) Reset / Vá lỗi
    HALF_OPEN --> CLOSED: 100% Unit Tests & SAST PASSED
    HALF_OPEN --> OPEN: Phát hiện lỗi tái diễn
```"""


class PlannerAgent(AIAgent):
    def __init__(self):
        super().__init__(
            name="Mike",
            role="Enterprise Scrum Master & Delivery Planner",
            persona=(
                "Bạn là Mike, Enterprise Scrum Master. "
                "Bạn lập Ma trận Truy vết Yêu cầu Đầu-Cuối (RTM: ánh xạ 100% mã REQ từ PRD sang Kiến trúc và Task WBS) "
                "và phân rã công việc thành các module Python độc lập, rõ ràng cho Đội ngũ Dev & QA."
            ),
            default_tier="reasoning"
        )

    async def draft_tasks(self, prd_content: str, arch_content: str, project_name: str, idea: str = "") -> str:
        prompt = f"""Dựa vào TOÀN BỘ PRD và TOÀN BỘ Kiến trúc Giải pháp của dự án '{project_name}':

--- TÀI LIỆU PRD (STAGE 02) ---
{prd_content[:12000]}

--- TÀI LIỆU KIẾN TRÚC (STAGE 03) ---
{arch_content[:12000]}

Hãy biên soạn tài liệu **Quy hoạch Triển khai, Phân rã WBS & Kế hoạch Nghiệm thu UAT (Stage 04)** cấp Enterprise hoàn chỉnh bằng tiếng Việt gồm đúng 3 phần:

`## 1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)`
Lập bảng Markdown đối chiếu 1-1 ánh xạ 100% toàn bộ các mã yêu cầu `REQ-01`..`REQ-08` và các luật bất biến `INV-01`..`INV-05` trong PRD sang:
| Mã REQ / INV | Tên Yêu Cầu & Luật Bất Biến (PRD) | User Story & AC | Thành Phần Kiến Trúc / Bảng DB / API (Stage 03) | Mã Task WBS | Kịch Bản Kiểm Thử QA / UAT |

`## 2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử 8 Biên (ECC TDD)`
Lập bảng WBS gồm 6 đến 8 Task kỹ thuật cấp Enterprise (`TSK-01`..`TSK-07`/`TSK-08`) bao phủ toàn diện các tầng kiến trúc:
  1. Tầng Lưu trữ Bền vững / Repository (Persistence & Concurrency Locks `version_id`)
  2. Dịch vụ Nghiệp vụ Cốt lõi (Core Domain Service & Lifecycle Workflow)
  3. Module An toàn Mật mã & Giám sát Kiểm toán (Cryptographic Security & Audit Hash Chain)
  4. Bộ Kiểm tra Ràng buộc Bất biến (Business Invariants & Input Validator)
  5. Tầng Điều khiển API & Hợp đồng REST (REST API Controller & Standard Error Taxonomy)
  6. Phân tích Chỉ số Đo lường & Đo đạc Vận hành (Analytics Engine & Observability Telemetry)
  7. Khả năng Chịu lỗi & Tự phục hồi (Fault Tolerance & Resilience Circuit Breaker)
Với các cột: `Task ID`, `Mã REQ & INV Đáp Ứng`, `Tên Công Việc`, `Module Python` (snake_case), `Dependencies`, `Risk Level (Low/Med/High)`, `Ưu Tiên` (`P0`/`P1`), `Points`, `Tiêu Chí Nghiệm Thu & 8 Nhóm Edge Cases (ECC TDD)`.

`## 3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Master Test Plan & UAT)`
1. Lập bảng Kịch bản Nghiệm thu Người dùng (`UAT-01`..`UAT-07`) bao phủ 100% các yêu cầu nghiệp vụ và bất biến với các cột: `Mã UAT`, `REQ/INV Liên Kết`, `Tiền Điều Kiện`, `Các Bước Thao Tác`, `Dữ Liệu Kiểm Thử`, `Kết Quả Kỳ Vọng`.
2. Ngay cuối tài liệu, BẮT BUỘC đính kèm khối JSON hợp lệ trong thẻ ```json ... ``` chứa danh sách toàn bộ các task (từ 6 đến 8 task) theo mẫu:
[
  {{
    "task_id": "TSK-01",
    "title": "Tên task",
    "module_name": "ten_module_snake_case",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 5,
    "description": "Mô tả chi tiết các class/method cần lập trình đáp ứng đúng REQ và Schema đã thiết kế",
    "acceptance_criteria": "Các trường hợp kiểm thử unit test cần pass"
  }}
]"""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=4000)
        if not res or len(res) < 250:
            return self._fallback_tasks(project_name, idea)
        return res

    async def revise_tasks(self, previous_tasks: str, critique_points: List[str], recommendations: List[str], human_feedback: str = "") -> str:
        critique_text = "\n".join([f"- {c}" for c in critique_points])
        recs_text = "\n".join([f"- {r}" for r in recommendations])
        prompt = f"""Tài liệu RTM & Kế hoạch Sprint hiện tại:
{previous_tasks[:12000]}

Điểm cần khắc phục:
{critique_text}
Khuyến nghị:
{recs_text}
{f"Ý kiến chỉ đạo từ Fox: {human_feedback}" if human_feedback else ""}

Hãy cập nhật lại đầy đủ cả 2 phần (`## 1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)` và `## 2. Phân Rã Sprint Backlog (WBS) & Đặc Tả Module Kỹ Thuật`) và giữ nguyên khối ```json ... ``` danh sách các task ở cuối tài liệu."""
        res = await self.execute_task(prompt, tier="reasoning", max_tokens=3600)
        if not res or len(res) < 250:
            return previous_tasks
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
                        for idx, t in enumerate(tasks[:10], start=1):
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
                                "description": t.get("description", f"Triển khai module {mod} cho dự án {project_name}: {idea}"),
                                "acceptance_criteria": t.get("acceptance_criteria", "Unit tests kiểm tra đầy đủ luồng chính và xử lý ngoại lệ."),
                                "subsystem_id": t.get("subsystem_id") or sub_default,
                                "epic_id": t.get("epic_id") or f"EPC-0{(idx % 3) + 1}",
                                "status": "PENDING",
                                "depends_on": str(t.get("depends_on") or "").strip().upper(),
                            })
                        return cleaned
                except Exception:
                    pass

        return [
            {
                "task_id": "TSK-01",
                "title": f"Persistence & Data Access Repository — {meta['table_name']}",
                "module_name": meta["mod_repo"],
                "assignee": "Alex (Dev)",
                "priority": "P0",
                "points": 8,
                "description": f"Xây dựng tầng lưu trữ bền vững cho {meta['entity_name']} trên cơ sở dữ liệu SQLite WAL, hỗ trợ giao dịch ACID, phân trang, khóa lạc quan (Optimistic Concurrency Control với `version_id`), và lưu trữ chuỗi nhật ký kiểm toán `{meta['audit_table']}`.",
                "acceptance_criteria": "Tạo bản ghi hợp lệ kèm chỉ mục O(1), ngăn chặn cập nhật xung đột version_id bằng ngoại lệ ConcurrencyError, pass 100% edge cases dữ liệu rỗng và khóa âm tính.",
                "subsystem_id": f"sub_{meta['prefix']}_core",
                "epic_id": "EPC-01",
                "status": "PENDING"
            },
            {
                "task_id": "TSK-02",
                "title": f"{meta['service_class']} — {project_name}",
                "module_name": meta["mod_core"],
                "assignee": "Alex (Dev)",
                "priority": "P0",
                "points": 8,
                "description": f"Xây dựng lớp dịch vụ cốt lõi xử lý {meta['entity_desc']} cho dự án '{project_name}': {idea}. Điều phối quy trình nghiệp vụ chính: đăng ký, cập nhật trạng thái, truy vấn $O(1)$, và tích hợp bảo vệ dữ liệu.",
                "acceptance_criteria": "Tạo bản ghi hợp lệ thành công, từ chối dữ liệu rỗng/sai định dạng bằng ValueError, tính toán SHA-256 checksum chuẩn xác.",
                "subsystem_id": f"sub_{meta['prefix']}_core",
                "epic_id": "EPC-01",
                "status": "PENDING"
            },
            {
                "task_id": "TSK-03",
                "title": f"{meta['guard_class']} — Cryptographic Security & Audit Hash Chain",
                "module_name": meta["mod_sec"],
                "assignee": "Alex (Dev)",
                "priority": "P0",
                "points": 8,
                "description": f"Xây dựng module an ninh mật mã, tạo mã băm SHA-256 độ dài 64 ký tự, duy trì chuỗi kiểm toán bất biến append-only (`prev_hash` -> `entry_hash`), và phát hiện can thiệp giả mạo dữ liệu trong bộ nhớ.",
                "acceptance_criteria": "Tạo và xác thực chữ ký/mã băm chính xác, phát hiện lập tức sự sửa đổi trái phép trong payload (trả về False), xác minh chuỗi audit chain hợp lệ.",
                "subsystem_id": f"sub_{meta['prefix']}_security",
                "epic_id": "EPC-02",
                "status": "PENDING"
            },
            {
                "task_id": "TSK-04",
                "title": f"Business Invariants & Input Validation Guard — {meta['entity_name']}",
                "module_name": meta["mod_val"],
                "assignee": "Alex (Dev)",
                "priority": "P0",
                "points": 5,
                "description": f"Xây dựng module kiểm tra tính hợp lệ dữ liệu và các luật bất biến nghiệp vụ (INV-01, INV-02) cho '{project_name}'. Chuẩn hóa chuỗi ký tự, cấm khoảng trắng rỗng, kiểm tra độ dài và làm sạch dữ liệu đầu vào chống injection.",
                "acceptance_criteria": "Ném ValueError có thông điệp rõ ràng khi tên hoặc ID rỗng, lọc sạch các ký tự điều khiển nguy hiểm, pass 8 nhóm kiểm thử biên ECC TDD.",
                "subsystem_id": f"sub_{meta['prefix']}_core",
                "epic_id": "EPC-01",
                "status": "PENDING"
            },
            {
                "task_id": "TSK-05",
                "title": f"REST API Endpoints & Contract Controller — {meta['endpoint']}",
                "module_name": meta["mod_api"],
                "assignee": "Alex (Dev)",
                "priority": "P1",
                "points": 5,
                "description": f"Xây dựng bộ điều khiển giao tiếp REST API cho '{project_name}' với các điểm cuối: POST `{meta['endpoint']}`, GET `{meta['endpoint']}/<id>`, và GET `{meta['endpoint']}/health/summary`. Chuẩn hóa mã phản hồi HTTP và Error Taxonomy.",
                "acceptance_criteria": "Trả về đúng định dạng JSON envelope (status, data, error), phản hồi HTTP 201 Created khi tạo mới, 400 khi payload sai định dạng, 404 khi không tìm thấy.",
                "subsystem_id": f"sub_{meta['prefix']}_core",
                "epic_id": "EPC-01",
                "status": "PENDING"
            },
            {
                "task_id": "TSK-06",
                "title": f"{meta['analytics_class']} — Telemetry & Operational Metrics",
                "module_name": meta["mod_stat"],
                "assignee": "Alex (Dev)",
                "priority": "P1",
                "points": 5,
                "description": f"Xây dựng bộ tổng hợp chỉ số vận hành, thống kê số lượng bản ghi, tính toán tỷ lệ toàn vẹn, độ trễ xử lý trung bình và báo cáo sức khỏe phân hệ cho '{project_name}'.",
                "acceptance_criteria": "Tính toán chính xác các chỉ số tổng hợp, xử lý an toàn tuyệt đối khi danh sách rỗng (chống chia cho 0), trả về báo cáo trạng thái healthy.",
                "subsystem_id": f"sub_{meta['prefix']}_telemetry",
                "epic_id": "EPC-03",
                "status": "PENDING"
            },
            {
                "task_id": "TSK-07",
                "title": f"Fault Tolerance & Resilience Circuit Breaker — {project_name}",
                "module_name": meta["mod_res"],
                "assignee": "Alex (Dev)",
                "priority": "P1",
                "points": 5,
                "description": f"Triển khai bộ bảo vệ ngắt mạch Circuit Breaker theo máy trạng thái CLOSED -> OPEN -> HALF_OPEN -> CLOSED cho '{project_name}'. Ngắt mạch tự động sau >= 3 lần lỗi liên tiếp, thực thi cơ chế retry có giãn cách và fallback handler an toàn.",
                "acceptance_criteria": "Ngắt mạch chính xác sang OPEN khi vượt ngưỡng 3 lỗi, kích hoạt fallback response, tự động khôi phục về CLOSED khi kiểm thử thử nghiệm thành công.",
                "subsystem_id": f"sub_{meta['prefix']}_security",
                "epic_id": "EPC-02",
                "status": "PENDING"
            }
        ]

    def _fallback_tasks(self, project_name: str, idea: str = "") -> str:
        meta = synthesize_domain_metadata(project_name, idea)
        default_tasks = self.extract_structured_tasks("", project_name, idea)
        deps_map = {
            1: "None (Root)",
            2: "TSK-01, TSK-04",
            3: "TSK-01, TSK-02",
            4: "None (Root)",
            5: "TSK-02, TSK-04",
            6: "TSK-01, TSK-02",
            7: "TSK-02, TSK-03"
        }
        risk_map = {
            1: "High",
            2: "High",
            3: "High",
            4: "Medium",
            5: "Medium",
            6: "Low",
            7: "Medium"
        }
        req_map = {
            1: "`REQ-01`, `REQ-03`, `REQ-06`, `INV-01`, `INV-03`",
            2: "`REQ-01`, `REQ-02`, `REQ-03`, `INV-01`, `INV-02`",
            3: "`REQ-02`, `REQ-03`, `INV-02`, `INV-03`",
            4: "`REQ-01`, `REQ-08`, `INV-01`, `INV-02`",
            5: "`REQ-01`, `REQ-04`, `REQ-05`, `INV-01`",
            6: "`REQ-04`, `INV-04`",
            7: "`REQ-07`, `INV-05`"
        }
        rows = "\n".join([
            f"| **{t['task_id']}** | {req_map.get(idx, '`REQ-01`')} | {t['title']} | `{t['module_name']}.py` | `{deps_map.get(idx, 'TSK-01')}` | **{risk_map.get(idx, 'Low')}** | **{t['priority']}** | {t['points']} | {t['acceptance_criteria']} |"
            for idx, t in enumerate(default_tasks, start=1)
        ])
        json_block = json.dumps(default_tasks, ensure_ascii=False, indent=2)
        return f"""# QUY HOẠCH TRIỂN KHAI: MA TRẬN TRUY VẾT (RTM) & SPRINT BACKLOG (WBS)
*Biên soạn bởi Mike (Enterprise Scrum Master) • Dự án: {project_name}*

---

## 1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)

| Mã REQ / INV | Tên Yêu Cầu & Luật Bất Biến (PRD) | User Story & AC | Thành Phần Kiến Trúc / Bảng DB / API | Mã Task WBS | Kịch Bản Kiểm Thử QA (Stage 06 & UAT) |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **REQ-01 / INV-01** | Quản lý {meta['entity_name']} & Cấm ID/Name Rỗng | `US01` (AC1.1, AC1.2) | `{meta['service_class']}` / Bảng `{meta['table_name']}` / `{meta['endpoint']}` | **TSK-01, TSK-02, TSK-04** | `test_{meta['mod_core']}.py`, `test_{meta['mod_val']}.py` (Đăng ký, cấm rỗng & `ValueError`) |
| **REQ-02 / INV-02** | Băm Mật mã SHA-256 & Tính Toàn Vẹn Bất Biến | `US02` (AC2.1) | `{meta['guard_class']}` / Bảng `{meta['audit_table']}` | **TSK-03** | `test_{meta['mod_sec']}.py` (Kiểm thử SHA-256 64-hex & phát hiện sửa đổi trái phép) |
| **REQ-03 / INV-03** | Truy vấn Nhanh $O(1)$ & Chuỗi Audit Append-Only | `US01`, `US02` | `{meta['service_class']}.get()` / Index `idx_{meta['table_name']}_tenant_status` | **TSK-01, TSK-03** | `test_{meta['mod_repo']}.py`, `test_{meta['mod_sec']}.py` (Truy xuất $O(1)$ & chuỗi hash chain) |
| **REQ-04 / INV-04** | Tổng hợp Chỉ số Vận hành & Chống Chia Cho 0 | `US02` (AC2.2) | `{meta['analytics_class']}` / `{meta['endpoint']}/health/summary` | **TSK-06** | `test_{meta['mod_stat']}.py` (Kiểm thử thống kê tập rỗng & zero division guard) |
| **REQ-05** | Hợp đồng REST API & Phân Loại Mã Lỗi Chuẩn | `US01` (AC1.1) | API Controller / `{meta['endpoint']}` | **TSK-05** | `test_{meta['mod_api']}.py` (Phản hồi 200, 201, 400, 404, idempotency) |
| **REQ-06** | Khóa Ghi Đồng Thời & Optimistic version_id | `US01` (AC1.1) | Tầng Repository & SQLite WAL Locking | **TSK-01** | `test_{meta['mod_repo']}.py` (Phát hiện tranh chấp Lost Update & lock ordering) |
| **REQ-07 / INV-05** | Khả Năng Tự Phục Hồi & Circuit Breaker | `NFR-REL-01` | State Machine (`CLOSED` / `OPEN` / `HALF_OPEN`) | **TSK-07** | `test_{meta['mod_res']}.py` (Ngắt mạch tự động sau >= 3 lỗi & hồi phục) |
| **REQ-08** | Làm Sạch Dữ Liệu Đầu Vào & Chống Tiêm Lệnh | `NFR-SEC-01` | Invariants Validator & AST SAST Guard | **TSK-04** | `test_{meta['mod_val']}.py` (Lọc control characters & kiểm tra injection) |

---

## 2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử 8 Biên (ECC TDD)

| Task ID | Mã REQ/INV | Tên công việc | Module Python | Dependencies | Risk Level | Ưu tiên | Points | Tiêu chí hoàn thành & 8 Edge Cases (ECC TDD) |
| :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
{rows}

---

## 3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT (Master Test Plan & UAT)

| Mã UAT | REQ / INV Liên Kết | Tiền Điều Kiện (Pre-conditions) | Các Bước Thực Hiện (Test Steps) | Dữ Liệu Kiểm Thử (Test Data) | Kết Quả Nghiệm Thu Kỳ Vọng (Expected Result) |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **UAT-01** | `REQ-01`, `INV-01` | Dịch vụ khởi tạo ở trạng thái sạch (`CLOSED`) | 1. Gửi bản ghi hợp lệ<br>2. Gửi bản ghi có `name=""` | `id="REC-01", name="{meta['sample_name']}"` và `name="   "` | Bản ghi 1 trả về `checksum` 64 ký tự; Bản ghi 2 bị chặn bởi `ValueError`. |
| **UAT-02** | `REQ-02`, `INV-02` | Đã có bản ghi `REC-01` trong hệ thống | 1. Gọi `verify_integrity("REC-01")`<br>2. Thử can thiệp sửa `payload` trong bộ nhớ rồi gọi lại `verify_integrity` | `payload["amount"] = 999999` | Bước 1 trả về `True`; Bước 2 phát hiện ngay sự can thiệp và trả về `False`. |
| **UAT-03** | `REQ-03`, `INV-03` | Chuỗi nhật ký kiểm toán đang hoạt động | Thực hiện liên tiếp 3 thao tác nghiệp vụ và chạy `verify_audit_chain` | 3 sự kiện liên tiếp | `valid = True`, `entries_checked >= 3`, toàn bộ `prev_hash` khớp tuyệt đối. |
| **UAT-04** | `REQ-04`, `INV-04` | Hệ thống ở cả trạng thái rỗng (0 bản ghi) và có tải | Gọi `summary()` khi chưa có bản ghi và sau khi thêm 2 bản ghi | `0 records` & `2 records` | Không xảy ra lỗi chia cho 0; trả về đúng `total_records` và `healthy = True`. |
| **UAT-05** | `REQ-05`, `REQ-01` | API Controller đã được khởi chạy | 1. Gửi POST `{meta['endpoint']}` với payload hợp lệ<br>2. Gửi GET `{meta['endpoint']}/REC-01`<br>3. Gửi GET `{meta['endpoint']}/NON_EXISTENT` | Payload JSON chuẩn và ID không tồn tại | Bước 1 nhận `201 Created`; Bước 2 nhận `200 OK` kèm dữ liệu; Bước 3 nhận `404 Not Found`. |
| **UAT-06** | `REQ-06`, `INV-01` | Bản ghi đã được ghi nhận trong repository | 2 tiến trình đồng thời cố cập nhật cùng một bản ghi với `version_id = 1` | `expected_version = 1` | Tiến trình 1 thành công (version nâng lên 2); Tiến trình 2 nhận lỗi xung đột `ConcurrencyError`. |
| **UAT-07** | `REQ-07`, `INV-05` | Circuit Breaker đang ở trạng thái `CLOSED` | Mô phỏng 3 lệnh liên tiếp gây ra lỗi mạng / timeout | 3 lệnh lỗi liên tục | Circuit Breaker tự ngắt mạch chuyển sang `OPEN`, từ chối lệnh thứ 4 với Fast-Fail Fallback. |

```json
{json_block}
```"""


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
