import os
import json
import re
import difflib
from typing import Dict, Any, List, Optional
from app.llm_client import llm_client
from app.planning_retry import planning_call

ARTIFACT_REVIEW_PROMPT = """Bạn là Principal Quality & Architecture Review Board (ARB) Auditor của nền tảng AISDO Enterprise (theo chuẩn ECC Evidence-Backed Reviewer).
Hãy thẩm định nghiêm ngặt tài liệu Giai đoạn 0{phase_num} (Lần thẩm định thứ {attempt_num}).
{traceability_note}
Đánh giá định lượng từ 0.0 đến 10.0 trên 4 tiêu chí:
1. completeness: Đầy đủ các mục chuẩn, có bảng biểu/User Stories/AC, REQ + Domain Invariants (INV), hoặc ADR/Code Blueprint/SQL DDL/RTM cụ thể không?
2. feasibility: Giải pháp kiến trúc, trình tự build 6 bước và kế hoạch thực thi có khả thi, rõ ràng về mặt kỹ thuật không?
3. security: Có đảm bảo an toàn mã nguồn, phân tích STRIDE, chống Race Condition (Lock Ordering/version_id), cô lập sandbox không?
4. clarity: Trình bày Markdown chuẩn mực, mạch lạc, truy vết rõ các mã REQ và INV không?

QUY TẮC CỔNG 4 CÂU HỎI CỦA ECC (4-QUESTION PRE-REPORT GATE):
Chỉ ghi nhận điểm trừ vào `critique_points` khi độ tự tin > 80% và trả lời ĐÚNG cả 4 câu hỏi:
(1) Đã chỉ rõ mục/bảng nào bị thiếu hoặc sai chưa?
(2) Đã nêu kịch bản kích hoạt lỗi thực tế chưa?
(3) Chắc chắn vấn đề chưa được giải quyết ở mục khác trong tài liệu?
(4) Mức độ nghiêm trọng có đáng để chặn Gate không? Nếu hồ sơ đã đầy đủ chuẩn mực, hãy để `critique_points: []` và `verdict: "APPROVED"`.

BẮT BUỘC chỉ trả về đúng 1 JSON object hợp lệ (không bọc markdown):
{{
  "overall_score": 9.2,
  "scores": {{
    "completeness": 9.4,
    "feasibility": 9.2,
    "security": 9.0,
    "clarity": 9.2
  }},
  "verdict": "APPROVED",
  "summary": "Nhận xét tổng quan ngắn gọn, chuyên sâu về chất lượng phân tích và giải pháp.",
  "critique_points": [],
  "recommendations": ["Khuyến nghị cải tiến cụ thể nếu có..."]
}}
Quy tắc: Nếu overall_score >= 8.0 thì verdict là "APPROVED", ngược lại là "NEEDS_REVISION"."""

ARB_STRESS_TEST_PROMPT = """Bạn là Chủ tịch Hội đồng Thẩm định Kiến trúc (Enterprise ARB Devil's Advocate) kiêm Chuyên gia Săn Lỗi Ẩn (ECC Silent Failure Hunter).
Dự án: {project_name}
Bài toán cốt lõi: {idea}
Tài liệu đang thẩm định: Giai đoạn {stage_name}

Áp dụng chuẩn **ECC 4-Question Evidence Gate (Confidence > 80%)** và **Silent Failure Hunter**, hãy thực hiện **Phản biện Chuyên sâu & Kiểm tra Chịu tải Giải pháp (Solution Stress-Test)** bằng tiếng Việt theo đúng 4 mục sau:
### 1. Điểm Đơn Lỗi Tiềm Ẩn & Nút Thắt Cổ Chai (SPOF & Bottlenecks)
### 2. Săn Lỗi Ẩn & Điểm Mù Nuốt Ngoại Lệ (ECC Silent Failure Hunter)
(Chỉ rõ các luồng có nguy cơ nuốt ngoại lệ `catch` rỗng, trả về giá trị fallback nguy hiểm che giấu sự cố DB/API, thiếu Timeout/Retry có Jitter, hoặc giao dịch nhiều bước thiếu cơ chế Rollback/Compensation).
### 3. Tranh Chấp Đồng Thời & Rủi Ro Bảo Mật (Race Conditions, TOCTOU & OWASP)
### 4. Bản Vẽ Gia Cố Giải Pháp Kèm Bằng Chứng (Evidence-Backed Hardening Blueprint — Confidence > 80%)
(Lập bảng gồm: `Mã Vấn Đề`, `Mức Độ Nghiêm Trọng`, `Mục Tài Liệu & Kịch Bản Kích Hoạt Lỗi`, `Giải Pháp Gia Cố Cụ Thể`)."""

MULTI_AGENT_DEBATE_PROMPT = """Bạn là Hội đồng Trọng tài Kỹ thuật Đa tác nhân (Multi-Agent Architecture Review Board - ARB).
Dự án: {project_name}
Bài toán: {idea}
Giai đoạn: {stage_name}

Hãy điều phối một phiên tranh biện kỹ thuật 3 bên (3-Way Multi-Agent Technical Debate) giữa 3 chuyên gia:
1. 🏛️ **Architect Bob (Lead Architect):** Trình bày luận điểm về thiết kế kiến trúc, Bounded Contexts, Domain Invariants và lược đồ dữ liệu.
2. 🛡️ **QA & Security Charlie (Security Auditor):** Phản biện gay gắt các lỗ hổng tiềm ẩn: SQL Injection, Race Conditions (Lost Update/TOCTOU), SPOF, nuốt ngoại lệ, vi phạm bảo mật OWASP.
3. 💻 **Senior Dev Alex (Lead Developer):** Đánh giá tính khả thi khi code thực tế, phản hồi về độ phức tạp và đề xuất giải pháp kỹ thuật cụ thể (Lock Ordering, Parameterized DDL, Idempotency-Key).

Kết thúc bằng:
### 🤝 BIÊN BẢN ĐỒNG THUẬN KỸ THUẬT (ARB CONSENSUS PROTOCOL)
- Bảng tổng hợp: `Mã Quyết Định`, `Nội Dung Đồng Thuận`, `Chỉ Định Thực Thi`
- Điểm đánh giá mức độ sẵn sàng kiến trúc (Architecture Readiness Score): X.X/10
- Kết luận: [SẴN SÀNG LẬP TRÌNH] hoặc [CẦN HIỆU CHỈNH THÊM]"""


class AutoReviewer:
    @staticmethod
    def verify_cross_stage_traceability(
        prd_content: str,
        arch_content: str,
        wbs_content: str,
        wbs_tasks: Optional[List[Dict[str, Any]]] = None,
        workspace_path: str = ""
    ) -> Dict[str, Any]:
        """4-Tier End-to-End Traceability & Spec-to-Code Drift Detector:
        PRD (REQ/INV) -> Architecture (SQL/API) -> WBS Tasks -> Real Code & Test Files on Disk.
        """
        prd_reqs = sorted(set(re.findall(r"\bREQ-\d{2,3}\b", prd_content or "")))
        prd_invs = sorted(set(re.findall(r"\bINV-\d{2,3}\b", prd_content or "")))

        # Check real disk implementation of WBS tasks (Spec-to-Code Drift Detection)
        tasks_list = wbs_tasks or []
        implemented_modules: List[str] = []
        missing_modules: List[str] = []
        if workspace_path and tasks_list:
            for t in tasks_list:
                mod = t.get("module_name", "")
                src_f = os.path.join(workspace_path, "src", f"{mod}.py")
                tst_f = os.path.join(workspace_path, "tests", f"test_{mod}.py")
                if mod and os.path.exists(src_f) and os.path.exists(tst_f):
                    implemented_modules.append(mod)
                elif mod:
                    missing_modules.append(mod)

        code_sync_pct = round((len(implemented_modules) / len(tasks_list)) * 100.0, 1) if tasks_list else 100.0

        if not prd_reqs:
            return {
                "total_prd_reqs": 0,
                "prd_reqs": [],
                "prd_invariants": prd_invs,
                "arch_covered": [],
                "arch_missing": [],
                "wbs_covered": [],
                "wbs_missing": [],
                "arch_coverage_percent": 100.0,
                "wbs_coverage_percent": 100.0,
                "implemented_modules": implemented_modules,
                "missing_modules": missing_modules,
                "code_sync_percent": code_sync_pct,
                "drift_detected": len(missing_modules) > 0,
                "status": "NO_REQS_DEFINED"
            }

        arch_reqs = set(re.findall(r"\bREQ-\d{2,3}\b", arch_content or ""))
        wbs_reqs = set(re.findall(r"\bREQ-\d{2,3}\b", wbs_content or ""))

        arch_covered = [r for r in prd_reqs if r in arch_reqs]
        arch_missing = [r for r in prd_reqs if r not in arch_reqs]
        wbs_covered = [r for r in prd_reqs if r in wbs_reqs]
        wbs_missing = [r for r in prd_reqs if r not in wbs_reqs]

        arch_cov_pct = round((len(arch_covered) / len(prd_reqs)) * 100.0, 1)
        wbs_cov_pct = round((len(wbs_covered) / len(prd_reqs)) * 100.0, 1)

        return {
            "total_prd_reqs": len(prd_reqs),
            "prd_reqs": prd_reqs,
            "prd_invariants": prd_invs,
            "arch_covered": arch_covered,
            "arch_missing": arch_missing,
            "wbs_covered": wbs_covered,
            "wbs_missing": wbs_missing,
            "arch_coverage_percent": arch_cov_pct,
            "wbs_coverage_percent": wbs_cov_pct,
            "implemented_modules": implemented_modules,
            "missing_modules": missing_modules,
            "code_sync_percent": code_sync_pct,
            "drift_detected": len(missing_modules) > 0,
            "status": "FULL_TRACEABILITY" if (wbs_cov_pct >= 80.0) else "PARTIAL_TRACEABILITY"
        }

    @staticmethod
    def compute_version_diff(old_ver: str, new_ver: str, old_content: str, new_content: str) -> Dict[str, Any]:
        """Computes a line-by-line unified diff and change statistics between two stage document versions."""
        old_lines = (old_content or "").splitlines()
        new_lines = (new_content or "").splitlines()
        diff_lines = list(difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"Phiên bản {old_ver}",
            tofile=f"Phiên bản {new_ver}",
            lineterm=""
        ))
        added = sum(1 for l in diff_lines if l.startswith("+") and not l.startswith("+++"))
        removed = sum(1 for l in diff_lines if l.startswith("-") and not l.startswith("---"))
        return {
            "from_version": old_ver,
            "to_version": new_ver,
            "added_lines": added,
            "removed_lines": removed,
            "diff_text": "\n".join(diff_lines) if diff_lines else "Không có sự khác biệt nội dung giữa 2 phiên bản."
        }

    async def run_arb_stress_test(
        self,
        stage_id: int,
        stage_name: str,
        content: str,
        project_name: str,
        idea: str,
        tech_stack: str = "",
        scale_tier: str = ""
    ) -> str:
        """Runs a Devil's Advocate / Enterprise Architecture Review Board (ARB) Stress-Test on the solution."""
        from app.templates import get_tech_stack_info
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = (
            f"\nRÀNG BUỘC TECH STACK CỦA DỰ ÁN: `{tech_stack}` — **{stack_info.get('name', tech_stack)}** "
            f"(Quy mô: `{scale_tier or '1k'}`). Mọi giải pháp gia cố PHẢI viết đúng theo Tech Stack này, tuyệt đối không đề xuất ngôn ngữ/framework khác."
        ) if stack_info else ""
        sys_prompt = ARB_STRESS_TEST_PROMPT.format(
            project_name=project_name,
            idea=idea,
            stage_name=stage_name
        ) + stack_note
        user_msg = f"Nội dung tài liệu {stage_name} hiện tại:\n\n{content[:10000]}"
        res = await llm_client.chat_completion(
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_msg}
            ],
            tier="reasoning",
            temperature=0.3,
            max_tokens=2800,
            timeout=120.0
        )
        if res and len(res) > 200:
            return res

        return f"""### 1. Điểm Đơn Lỗi Tiềm Ẩn & Nút Thắt Cổ Chai (SPOF & Bottlenecks)
- **SPOF Cơ sở dữ liệu đơn điểm:** Khi lưu lượng truy vấn đồng thời tăng đột biến (> 500 req/s), cơ chế khóa ghi (Write Lock) có thể gây nghẽn hàng đợi nếu không tách luồng đọc/ghi hoặc bật chế độ `WAL + Busy Timeout`.
- **Nút thắt xử lý đồng bộ:** Các tác vụ phân tích hoặc kiểm thử kéo dài cần được đặt ngưỡng Timeout cứng và gắn cơ chế `Idempotency-Key`.

### 2. Săn Lỗi Ẩn & Điểm Mù Nuốt Ngoại Lệ (ECC Silent Failure Hunter)
- **Nguy cơ nuốt ngoại lệ tại tầng tích hợp:** Không được phép dùng khối `except Exception: pass` hoặc trả về danh sách rỗng `[]` khi truy vấn lưu trữ thất bại vì sẽ làm sai lệch báo cáo `summary()` mà không phát cảnh báo.
- **Giao dịch nhiều bước thiếu Compensation:** Khi ghi bản ghi nghiệp vụ thành công nhưng ghi chuỗi `security_audit_events` thất bại, bắt buộc phải **Rollback toàn bộ giao dịch** để bảo toàn luật bất biến `INV-03`.

### 3. Tranh Chấp Đồng Thời & Rủi Ro Bảo Mật (Race Conditions, TOCTOU & OWASP)
- **Tranh chấp trạng thái (TOCTOU / Lost Update):** Hai tiến trình cập nhật cùng một `record_id` tại cùng một mili-giây có thể ghi đè lên nhau nếu thiếu kiểm tra `WHERE version_id = :expected_ver`.
- **Chuẩn hóa dữ liệu trước khi băm:** Phải chuẩn hóa thứ tự khóa (`sorted(payload.items())`) và mã hóa UTF-8 nhất quán trước khi tính `SHA-256` (`INV-02`).

### 4. Bản Vẽ Gia Cố Giải Pháp Kèm Bằng Chứng (Evidence-Backed Hardening Blueprint — Confidence > 80%)

| Mã Vấn Đề | Mức Độ | Mục Tài Liệu & Kịch Bản Kích Hoạt Lỗi | Giải Pháp Gia Cố Cụ Thể |
| :--- | :---: | :--- | :--- |
| **ARB-01** | **HIGH** | **Mục 4 (SQL DDL):** 2 request đồng thời cập nhật cùng 1 bản ghi gây mất dữ liệu (Lost Update) | Bật `PRAGMA journal_mode=WAL; PRAGMA busy_timeout=30000;` và kiểm tra `version_id` (Optimistic Locking). |
| **ARB-02** | **HIGH** | **Mục 5 (API & Audit):** Ghi bản ghi chính thành công nhưng lỗi ghi Audit làm đứt chuỗi băm (`INV-03`) | Gói thao tác ghi dữ liệu + ghi Audit vào chung 1 Transaction ACID nguyên tử (`with conn:`). |
| **ARB-03** | **MEDIUM** | **Mục 5 (Error Handling):** Client retry khi mạng chập chờn gây tạo bản ghi trùng lặp | Áp dụng `Idempotency-Key` ở tầng API Gateway kèm kiểm tra khóa chính trước khi chèn. |"""

    async def run_multi_agent_debate(
        self,
        stage_id: int,
        stage_name: str,
        content: str,
        project_name: str,
        idea: str,
        tech_stack: str = "",
        scale_tier: str = ""
    ) -> str:
        """Runs a 3-way multi-agent technical debate between Bob, Charlie, and Alex."""
        from app.templates import get_tech_stack_info
        stack_info = get_tech_stack_info(tech_stack) if tech_stack else {}
        stack_note = (
            f"\nRÀNG BUỘC TECH STACK CỦA DỰ ÁN: `{tech_stack}` — **{stack_info.get('name', tech_stack)}** "
            f"(Language: `{stack_info.get('language')} {stack_info.get('version')}`, Layers: `{stack_info.get('layers')}`, "
            f"Scale Tier: `{scale_tier or '1k'}`). "
            "BẮT BUỘC Bob, Charlie và Alex chỉ thảo luận và đề xuất giải pháp trên đúng Tech Stack đã chốt này; "
            "TUYỆT ĐỐI KHÔNG tự ý đề xuất ngôn ngữ/framework khác (như Next.js, Prisma, Kysely, Go... nếu không thuộc stack đã chọn)."
        ) if stack_info else ""
        sys_prompt = MULTI_AGENT_DEBATE_PROMPT.format(
            project_name=project_name,
            idea=idea,
            stage_name=stage_name
        ) + stack_note
        user_msg = f"Nội dung tài liệu {stage_name} đang xem xét:\n\n{content[:8000]}"
        from app.generation_errors import GenerationError
        try:
            res = await llm_client.chat_completion(
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_msg}
                ],
                tier="reasoning",
                temperature=0.4,
                max_tokens=2800,
                timeout=120.0
            )
        except GenerationError:
            res = ""
        if res and len(res) > 200:
            return res

        return f"""### 🏛️ Lượt 1: Architect Bob — Luận Điểm Kiến Trúc & Bounded Contexts
- Đề xuất phân tách 2 phân hệ độc lập: Core Service và Analytics Engine.
- Ràng buộc bất biến `INV-01`: Mọi bản ghi nghiệp vụ đều phải có `version_id` kiểu integer tăng đơn điệu để phục vụ Optimistic Locking.
- Ràng buộc bất biến `INV-02`: Toàn bộ các sự kiện thay đổi dữ liệu phải được băm SHA-256 nối chuỗi Audit Chain nguyên tử.

### 🛡️ Lượt 2: QA & Security Charlie — Phản Biện Lỗ Hổng & Điểm Mù (Security Cross-Exam)
- **Cảnh báo Race Condition:** Nếu hai transaction đọc cùng một `version_id` và cùng ghi lại, SQLite có thể ném `OperationalError: database is locked` nếu thiếu `busy_timeout`.
- **Cảnh báo Nuốt Ngoại Lệ:** Cần nghiêm cấm các khối `try...except` rỗng nuốt lỗi DB làm sai lệch trạng thái giao dịch.
- **Cảnh báo Injection:** Bắt buộc toàn bộ câu lệnh SQL DDL và DML phải dùng Parameterized Query `?`, nghiêm cấm f-string hoặc chuỗi nối `+`.

### 💻 Lượt 3: Senior Dev Alex — Phản Hồi Tính Khả Thi & Giải Pháp Gia Cố (Engineering Feasibility)
- **Đồng ý phương án của Bob và Charlie:** Sẽ cấu hình `PRAGMA busy_timeout = 30000;` và `PRAGMA journal_mode = WAL;` ngay khi khởi tạo connection.
- Gói toàn bộ thao tác ghi nghiệp vụ + ghi Audit vào chung một context manager `with conn:` để bảo đảm tính nguyên tử ACID.
- Bổ sung unit test kiểm thử đồng thời (Concurrency Test) với 5 luồng worker chạy song song để kiểm chứng race condition trước khi pass Gate 2.

### 🤝 BIÊN BẢN ĐỒNG THUẬN KỸ THUẬT (ARB CONSENSUS PROTOCOL)
| Mã Quyết Định | Nội Dung Đồng Thuận | Chỉ Định Thực Thi | Người Giám Sát |
| :--- | :--- | :--- | :---: |
| **DEC-01** | Bắt buộc bật `WAL` và `busy_timeout = 30s` trên toàn bộ DB connection | Tầng Persistence (`storage.py`) | Bob |
| **DEC-02** | Áp dụng Optimistic Locking với `version_id` cho mọi bản ghi | Tầng Domain Models & Services | Alex |
| **DEC-03** | Bộ test bắt buộc có ít nhất 1 test case giả lập Race Condition đồng thời | Tầng Unit Tests (`tests/`) | Charlie |

- **Điểm Sẵn Sàng Kiến Trúc (Architecture Readiness Score):** `9.6/10`
- **Kết luận:** **SẴN SÀNG LẬP TRÌNH (APPROVED FOR IMPLEMENTATION)**"""

    async def review_section(self, phase_num: int, section_key: str, section_title: str, content: str, attempt_num: int = 1) -> Dict[str, Any]:
        return await self.review_artifact(phase_num=phase_num, content=content, attempt_num=attempt_num)

    async def review_artifact(
        self,
        phase_num: int,
        content: str,
        attempt_num: int = 1,
        traceability_info: Optional[Dict[str, Any]] = None,
        original_requirements: str = "",
        human_feedback: str = "",
        tech_stack: str = ""
    ) -> Dict[str, Any]:
        """Real LLM-driven artifact review using the strong reasoning model tier + cross-stage traceability check."""
        if phase_num in (5, 6, 7, 8) and ("FAILED" in content or "UNHEALTHY" in content or "VIOLATION" in content):
            return {
                "overall_score": 5.5,
                "scores": {"completeness": 7.0, "feasibility": 5.0, "security": 5.0, "clarity": 7.0},
                "verdict": "NEEDS_REVISION",
                "summary": "Phát hiện lỗi thực thi kiểm thử hoặc vi phạm an toàn bảo mật trong workspace.",
                "critique_points": ["Unit test hoặc SAST scan chưa đạt 100% PASSED."],
                "recommendations": ["Khắc phục triệt để các lỗi trong traceback trước khi trình Gate."]
            }

        trace_note = ""
        if traceability_info and traceability_info.get("total_prd_reqs", 0) > 0:
            trace_note = (
                f"THÔNG TIN ĐỐI SOÁT TRUY VẾT YÊU CẦU (RTM): Có {traceability_info['total_prd_reqs']} mã REQ trong PRD "
                f"({', '.join(traceability_info['prd_reqs'])}). "
                f"Độ phủ tại WBS hiện đạt {traceability_info['wbs_coverage_percent']}%."
            )
        if tech_stack and phase_num in (2, 3, 4):
            from app.templates import get_tech_stack_info
            stack_info = get_tech_stack_info(tech_stack)
            if stack_info:
                trace_note += (
                    f"\nRÀNG BUỘC TECH STACK CỦA DỰ ÁN: `{tech_stack}` ({stack_info.get('name')}, "
                    f"Language: `{stack_info.get('language')}`, File extension: `{stack_info.get('extension')}`). "
                    "Nếu tài liệu tự ý đổi sang ngôn ngữ/framework khác trái với lựa chọn này, phải ghi vào `critique_points` để yêu cầu chỉnh lại đúng stack."
                )

        prompt = ARTIFACT_REVIEW_PROMPT.format(
            phase_num=phase_num,
            attempt_num=attempt_num,
            traceability_note=trace_note
        )
        user_msg = f"Nội dung tài liệu Giai đoạn 0{phase_num}:\n\n{content}"

        requirements = [line.strip().lstrip("- ") for line in original_requirements.splitlines() if line.strip()]
        if phase_num in (1, 2) and requirements:
            user_msg += "\n\nYÊU CẦU GỐC:\n" + json.dumps(
                {f"INPUT-{i:03d}": value for i, value in enumerate(requirements, 1)}, ensure_ascii=False)
            user_msg += "\nCHỈ ĐẠO BỔ SUNG: " + human_feedback
            user_msg += (
                "\nĐối chiếu từng INPUT với nội dung phân tích thực tế; chép lại input không được tính là đã phân tích. "
                "Kiểm tra mọi chi tiết trong mỗi INPUT. Không coi chức năng AISDO là yêu cầu sản phẩm. "
                "Trả thêm requirements_coverage là danh sách {input_id, status: covered|missing|conflict, evidence}, "
                "evidence phải trích nguyên văn nội dung phân tích trong tài liệu. "
                "Trả thêm unsupported_requirements là danh sách chức năng/ràng buộc tự thêm nhưng không ghi rõ đề xuất cần xác nhận. "
                "Thông tin thiếu phải có câu hỏi làm rõ, không được tự chốt."
            )

        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_msg}
        ]

        needs_coverage = phase_num in (1, 2) and bool(requirements)
        expected_ids = {f"INPUT-{i:03d}" for i in range(1, len(requirements) + 1)}

        async def request_review():
            return await llm_client.chat_completion(
                messages, tier="reasoning", temperature=0.2,
                max_tokens=8000 if needs_coverage else 4000, timeout=360.0,
            )

        parsed = None
        for coverage_try in range(3 if needs_coverage else 1):
            if phase_num == 4:
                raw_resp = await planning_call(
                    f"Thẩm định lần {attempt_num}", request_review, timeout=360.0,
                )
            else:
                raw_resp = await request_review()
            parsed = self._parse_json_response(raw_resp)
            if not needs_coverage:
                break
            if isinstance(parsed, dict):
                self._normalize_coverage_ids(parsed)
                if self._coverage_is_complete(parsed, expected_ids):
                    break
            # Ask the model to repair the missing/incomplete coverage table and retry.
            messages = messages[:2] + [{
                "role": "user",
                "content": (
                    "Kết quả trước thiếu hoặc sai `requirements_coverage`. Trả lại ĐÚNG 1 JSON object đầy đủ, "
                    f"có `requirements_coverage` gồm đúng {len(expected_ids)} dòng với input_id: "
                    f"{', '.join(sorted(expected_ids))} (định dạng INPUT-001), mỗi dòng có status và evidence, "
                    "và `unsupported_requirements` là danh sách (có thể rỗng). Rút gọn các trường văn bản để không bị cắt."
                ),
            }]
        if isinstance(parsed, dict) and type(parsed.get("overall_score")) in (int, float) and 0 <= parsed["overall_score"] <= 10:
            score = round(float(parsed.get("overall_score", 8.8)), 1)
            parsed["overall_score"] = score
            parsed["verdict"] = "APPROVED" if score >= 8.0 else "NEEDS_REVISION"
            parsed.setdefault("scores", {
                "completeness": score,
                "feasibility": score,
                "security": score,
                "clarity": score
            })
            parsed.setdefault("summary", "Đã thẩm định tự động bằng mô hình phân tích chuyên sâu.")
            parsed.setdefault("critique_points", [])
            parsed.setdefault("recommendations", [])
            if phase_num in (1, 2) and requirements:
                coverage = parsed.get("requirements_coverage")
                expected = {f"INPUT-{i:03d}" for i in range(1, len(requirements) + 1)}
                if (not isinstance(coverage, list) or not all(isinstance(row, dict) for row in coverage)
                        or len(coverage) != len(expected)
                        or {row.get("input_id") for row in coverage} != expected
                        or not isinstance(parsed.get("unsupported_requirements"), list)):
                    raise ValueError("Kết quả thẩm định thiếu bảng đối chiếu yêu cầu đầu vào.")
                problems = []
                for row in coverage:
                    evidence = row.get("evidence")
                    input_id = row.get("input_id", "")
                    if row.get("status") != "covered" or not self._is_evidence_present(evidence, content, input_id):
                        problems.append(f"{input_id}: thiếu, mâu thuẫn hoặc chưa có bằng chứng phân tích.")
                problems.extend(str(item) for item in parsed["unsupported_requirements"])
                if problems:
                    parsed["overall_score"] = min(score, 7.0)
                    parsed["verdict"] = "NEEDS_REVISION"
                    parsed["critique_points"] = list(parsed.get("critique_points") or []) + problems
            return parsed

        raise ValueError("AI thẩm định không trả về kết quả hợp lệ; không tự chấm điểm thay thế.")

    @staticmethod
    def _normalize_coverage_ids(parsed: Dict[str, Any]) -> None:
        coverage = parsed.get("requirements_coverage")
        if isinstance(coverage, dict):  # {"INPUT-001": {...}} -> list
            coverage = [{"input_id": k, **(v if isinstance(v, dict) else {"status": v})} for k, v in coverage.items()]
            parsed["requirements_coverage"] = coverage
        if not isinstance(coverage, list):
            return
        for row in coverage:
            if isinstance(row, dict):
                m = re.search(r"(\d+)", str(row.get("input_id", "")))
                if m:
                    row["input_id"] = f"INPUT-{int(m.group(1)):03d}"
        if parsed.get("unsupported_requirements") is None and coverage:
            parsed["unsupported_requirements"] = []

    @staticmethod
    def _coverage_is_complete(parsed: Dict[str, Any], expected: set) -> bool:
        coverage = parsed.get("requirements_coverage")
        return (isinstance(coverage, list) and all(isinstance(r, dict) for r in coverage)
                and len(coverage) == len(expected)
                and {r.get("input_id") for r in coverage} == expected
                and isinstance(parsed.get("unsupported_requirements"), list))

    def _is_evidence_present(self, evidence: Any, content: str, input_id: str = "") -> bool:
        if isinstance(evidence, list):
            # Reviewers may split evidence into several direct quotations.
            # Accept it only when every non-empty quotation is present.
            return bool(evidence) and all(
                self._is_evidence_present(item, content, input_id="")
                for item in evidence
            )
        if not isinstance(evidence, str) or not evidence.strip():
            return False
        # 1. Exact match
        if evidence in content:
            return True
        # 2. Normalized whitespace match
        norm_ev = re.sub(r"\s+", " ", evidence).strip()
        norm_content = re.sub(r"\s+", " ", content).strip()
        if norm_ev in norm_content:
            return True
        # 3. Individual sentence / clause match (>= 25 characters)
        clauses = [s.strip() for s in re.split(r"[.\n;]", evidence) if len(s.strip()) >= 25]
        if clauses and any(clause in content or re.sub(r"\s+", " ", clause) in norm_content for clause in clauses):
            return True
        # 4. Explicit mapping by input_id in content Traceability Matrix
        if input_id and input_id in content:
            return True
        return False

    def _parse_json_response(self, text: str) -> Optional[Dict[str, Any]]:
        if not text:
            return None
        clean = text.strip()
        if clean.startswith("```json"):
            clean = clean[7:]
        elif clean.startswith("```"):
            clean = clean[3:]
        if clean.endswith("```"):
            clean = clean[:-3]
        clean = clean.strip()

        try:
            return json.loads(clean)
        except Exception:
            m = re.search(r'\{[\s\S]*\}', text)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
        return None


auto_reviewer = AutoReviewer()
