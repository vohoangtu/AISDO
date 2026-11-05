"""
Spec Clarifier & Ambiguity Detection Engine
============================================

Inspired by GitHub Spec Kit's `/speckit-clarify` and `/speckit-analyze` workflows.
Analyzes Stage 02 PRD and Specifications before Gate 1 approval to detect:
1. Ambiguous qualitative words lacking measurable metrics
2. Missing edge cases & negative flows in User Stories
3. Implicit assumptions and unquantified Non-Functional Requirements (NFRs)
4. Missing authentication / authorization boundary definitions

Provides interactive dialogue items that the human product owner can answer
directly in the UI before signing Gate 1 approval.
"""

from __future__ import annotations

import re
import hashlib
from datetime import datetime
from typing import Any, Dict, List, Optional

# Keywords that indicate unquantified qualitative claims
AMBIGUOUS_PATTERNS = [
    (r"\b(nhanh|cực nhanh|nhanh chóng|fast|lightning fast)\b", "Định tính tốc độ", "Cần định lượng bằng SLA p95 latency (ví dụ: < 200ms, < 100ms)"),
    (r"\b(bảo mật cao|an toàn tuyệt đối|secure|bulletproof)\b", "Định tính bảo mật", "Cần quy định chuẩn cụ thể: OWASP Top 10, AES-256-GCM, RBAC, HMAC-SHA256"),
    (r"\b(dễ sử dụng|thân thiện|user friendly|intuitive)\b", "Định tính trải nghiệm", "Cần xác định chỉ số đo lường như thời gian hoàn thành tác vụ (< 3 bước) hoặc SUS score"),
    (r"\b(chịu tải cao|scalable|khả năng mở rộng tốt)\b", "Định tính quy mô", "Cần quy định mức tải cực đại: số lượng người dùng đồng thời (CCU) hoặc Requests/Second (RPS)"),
    (r"\b(thời gian thực|real-time|ngay lập tức|instant)\b", "Định tính thời gian thực", "Cần xác định công nghệ truyền tải (WebSocket, SSE, Polling) và độ trễ tối đa cho phép (ví dụ: < 50ms)"),
    (r"\b(tối ưu|linh hoạt|mạnh mẽ|powerful|flexible)\b", "Từ ngữ mơ hồ", "Cần cụ thể hóa hành vi kỹ thuật hoặc phạm vi hỗ trợ có thể kiểm thử được"),
]


def analyze_spec_ambiguities(prd_content: str, project_id: str = "") -> List[Dict[str, Any]]:
    """Scans the PRD specification text and returns structured clarification items."""
    if not prd_content or len(prd_content.strip()) < 50:
        return []

    items: List[Dict[str, Any]] = []
    seen_hashes = set()
    counter = 1

    # 1. Ambiguity detection
    for pattern, label, suggestion in AMBIGUOUS_PATTERNS:
        matches = list(re.finditer(pattern, prd_content, re.IGNORECASE))
        if matches:
            first_match = matches[0]
            # Extract surrounding context (100 chars around)
            start = max(0, first_match.start() - 60)
            end = min(len(prd_content), first_match.end() + 60)
            context_snippet = prd_content[start:end].replace("\n", " ").strip()
            
            sig = hashlib.sha256(f"amb_{label}_{pattern}".encode("utf-8")).hexdigest()[:8]
            if sig in seen_hashes:
                continue
            seen_hashes.add(sig)

            items.append({
                "id": f"CLR-0{counter}" if counter < 10 else f"CLR-{counter}",
                "category": "AMBIGUITY",
                "label": label,
                "target_snippet": f"...{context_snippet}...",
                "question": f"Thuật ngữ '{first_match.group(0)}' được dùng mà chưa có chỉ số định lượng. Cần làm rõ tiêu chuẩn cụ thể?",
                "recommendation": suggestion,
                "status": "PENDING",
                "suggested_options": [
                    f"Tiêu chuẩn đề xuất: {suggestion}",
                    "Giữ định tính ở pha MVP, bổ sung benchmark chi tiết tại Stage 08 (Ops/SLA)",
                    "Chỉ định giá trị cụ thể từ PO"
                ],
                "user_resolution": "",
                "resolved_at": None,
            })
            counter += 1

    # 2. Check for User Stories missing Error/Boundary AC
    us_matches = list(re.finditer(r"(US-?\d{1,3})[:\s\-]+([^\n]+)", prd_content))
    for m in us_matches[:4]:  # Limit to first few to avoid noise
        us_id = m.group(1).upper()
        us_title = m.group(2).strip()
        # Check if negative/error cases are mentioned near this story
        story_pos = m.start()
        story_section = prd_content[story_pos:story_pos + 1000]
        has_error_handling = any(k in story_section.lower() for k in ["lỗi", "thất bại", "fail", "error", "ngoại lệ", "unhappy", "invalid", "từ chối"])
        
        if not has_error_handling:
            items.append({
                "id": f"CLR-0{counter}" if counter < 10 else f"CLR-{counter}",
                "category": "EDGE_CASE",
                "label": f"Kịch bản lỗi cho {us_id}",
                "target_snippet": f"{us_id}: {us_title}",
                "question": f"User Story {us_id} ({us_title}) chưa nêu rõ hành vi khi gặp lỗi nhập liệu, mất kết nối hoặc truy cập trái phép. Kịch bản ứng phó là gì?",
                "recommendation": "Quy định mã lỗi HTTP (400, 401, 403, 422) và thông báo thân thiện trả về cho người dùng.",
                "status": "PENDING",
                "suggested_options": [
                    "Trả về lỗi chuẩn RFC 7807 (Problem Details) kèm HTTP status code phù hợp",
                    "Hiển thị thông báo toast lỗi trên giao diện và ghi log vào audit log",
                    "Thực hiện retry tự động tối đa 3 lần với exponential backoff"
                ],
                "user_resolution": "",
                "resolved_at": None,
            })
            counter += 1
            if counter > 8:
                break

    # 3. Check for Security & Auth Invariant
    has_auth_mention = any(k in prd_content.lower() for k in ["xác thực", "phân quyền", "auth", "token", "jwt", "session", "rbac", "role"])
    if not has_auth_mention:
        items.append({
            "id": f"CLR-0{counter}" if counter < 10 else f"CLR-{counter}",
            "category": "SECURITY_ASSUMPTION",
            "label": "Cơ chế Xác thực & Phân quyền",
            "target_snippet": "Toàn bộ tài liệu PRD",
            "question": "PRD chưa nêu rõ mô hình xác thực người dùng và phân quyền truy cập (RBAC / ABAC).",
            "recommendation": "Áp dụng cơ chế JWT / Session Auth với phân quyền tối thiểu 2 vai trò: Admin và Member.",
            "status": "PENDING",
            "suggested_options": [
                "RBAC đơn giản (Admin, Member, Guest) sử dụng JWT Token Bearer",
                "Hệ thống nội bộ / Single-tenant với API Key bảo vệ",
                "Dự án public không yêu cầu login ở giai đoạn này"
            ],
            "user_resolution": "",
            "resolved_at": None,
        })
        counter += 1

    return items
