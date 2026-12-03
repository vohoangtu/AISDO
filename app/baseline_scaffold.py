"""Deterministic project scaffold.

New projects get subsystems, contracts, and stage 1–4 documents from the
project name and idea. No model call is involved. Later stage execution can
replace these documents with reviewed output.
"""

import json
from typing import Any, Dict, List

from app.agents import synthesize_contracts, synthesize_domain_metadata, synthesize_subsystems


def build_project_baseline(
    name: str,
    idea: str,
    project_type: str,
    privacy_mode: bool,
    workspace_path: str,
) -> Dict[str, Any]:
    meta = synthesize_domain_metadata(name, idea)
    subsystems = synthesize_subsystems(name, idea)
    contracts = synthesize_contracts(name, idea)
    tasks = _tasks(name, idea, meta)
    privacy = (
        "AISDO chỉ gửi prompt tới endpoint trên loopback khi một giai đoạn được thực thi."
        if privacy_mode else "Dùng engine đang được cấu hình khi một giai đoạn được thực thi."
    )
    return {
        "intake_md": _intake(name, idea, project_type, workspace_path, privacy),
        "prd_md": _prd(name, idea, project_type, meta),
        "arch_md": _arch(name, meta),
        "wbs_md": _wbs(name, meta, tasks),
        "tasks": tasks,
        "subsystems": subsystems,
        "contracts": contracts,
    }


def _tasks(name: str, idea: str, meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    prefix = meta["prefix"]
    rows = [
        ("TSK-01", meta["mod_repo"], f"Persistence — {meta['table_name']}", f"sub_{prefix}_core", "EPC-01", "", 8),
        ("TSK-02", meta["mod_core"], f"{meta['service_class']} — {name}", f"sub_{prefix}_core", "EPC-01", "TSK-01", 8),
        ("TSK-03", meta["mod_sec"], f"{meta['guard_class']} — audit hash chain", f"sub_{prefix}_security", "EPC-02", "TSK-01", 8),
        ("TSK-04", meta["mod_val"], f"Invariants — {meta['entity_name']}", f"sub_{prefix}_core", "EPC-01", "", 5),
        ("TSK-05", meta["mod_api"], f"REST API {meta['endpoint']}", f"sub_{prefix}_core", "EPC-01", "TSK-02", 5),
        ("TSK-06", meta["mod_stat"], f"{meta['analytics_class']} — telemetry", f"sub_{prefix}_telemetry", "EPC-03", "TSK-02", 5),
        ("TSK-07", meta["mod_res"], f"Circuit breaker — {name}", f"sub_{prefix}_security", "EPC-02", "TSK-03", 5),
    ]
    tasks = []
    for task_id, module, title, subsystem, epic, depends, points in rows:
        tasks.append({
            "task_id": task_id,
            "title": title,
            "module_name": module,
            "assignee": "Alex (Dev)",
            "priority": "P0" if points >= 8 else "P1",
            "points": points,
            "description": f"{title}. Nguồn yêu cầu: {idea}",
            "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
            "subsystem_id": subsystem,
            "epic_id": epic,
            "status": "PENDING",
            "depends_on": depends,
            "tdd_workflow": "two_agent",
        })
    return tasks


def _intake(name: str, idea: str, project_type: str, workspace_path: str, privacy: str) -> str:
    return f"""# HỒ SƠ TIẾP NHẬN & PHÂN TÍCH KHẢ THI
*Dự án: {name} ({project_type})*

## 1. Phân Tích Bài Toán & Giới Hạn Phạm Vi (In-Scope / Out-of-Scope)
- **Bài toán cốt lõi:** {idea}
- **Workspace:** `{workspace_path}`
- **IN-SCOPE:** module nghiệp vụ, kiểm thử và lưu trữ bền vững theo yêu cầu gốc.
- **OUT-OF-SCOPE:** tích hợp hệ thống chưa có trong yêu cầu gốc.

## 2. Các Bên Liên Quan, Giả Định & Ràng Buộc Kỹ Thuật
- **Phê duyệt:** Fox (CTO).
- **Chính sách dữ liệu:** {privacy}
- Giả định dữ liệu trao đổi là JSON/UTF-8 cho đến khi giai đoạn đặc tả xác nhận khác.

## 3. Ma Trận Rủi Ro Sớm & Đánh Giá Khả Thi (Risk Register)
| Mã | Mô tả | Giảm thiểu |
| :--- | :--- | :--- |
| **RISK-01** | Trượt phạm vi | Khóa REQ đã ghi ở Gate 1 |
| **RISK-02** | Sai lệch dữ liệu đồng thời | Giao dịch và mã băm |
| **RISK-03** | Sinh mã lỗi | Circuit breaker sau 3 lần |
"""


def _prd(name: str, idea: str, project_type: str, meta: Dict[str, Any]) -> str:
    return f"""# TÀI LIỆU ĐẶC TẢ YÊU CẦU SẢN PHẨM
*Dự án: {name} ({project_type})*

## 1. Tổng Quan, Tầm Nhìn & Mục Tiêu Định Lượng (OKRs/KPIs)
- **Bối cảnh:** {idea}
- **GOAL-01:** xử lý {meta['entity_desc']} có kiểm tra toàn vẹn.

## 2. Đặc Tả Persona, User Stories BDD & Luồng Trạng Thái Màn Hình (UI/UX Flow)
- **US01:** Given yêu cầu `{meta['entity_name']}`, When `{meta['service_class']}` nhận payload, Then hệ thống kiểm tra `{meta['field_primary']}` và `{meta['field_name']}`.

## 3. Phân Tích Giải Pháp Thay Thế & Ma Trận Định Vị
Khung cục bộ này là điểm bắt đầu. Giai đoạn kiến trúc sẽ thay bằng quyết định đã duyệt.

## 4. Danh Mục Yêu Cầu (WHEN-THEN REQs) & Luật Bất Biến (Domain Invariants)
| Mã | Hành vi |
| :--- | :--- |
| **REQ-01** | WHEN đăng ký `{meta['entity_name']}` THEN kiểm tra `{meta['field_primary']}` và `{meta['field_name']}` khác rỗng. |
| **REQ-02** | WHEN bản ghi đổi THEN tính SHA-256. |
| **REQ-03** | WHEN truy vấn `{meta['field_primary']}` THEN đối chiếu mã băm. |
| **REQ-04** | WHEN gọi `{meta['endpoint']}` THEN trả tổng số bản ghi và trạng thái sẵn sàng. |
| **INV-01** | Không có `{meta['entity_name']}` với trường định danh rỗng. |
| **INV-02** | Mã băm hợp lệ dài 64 ký tự hex. |
| **INV-03** | Nhật ký kiểm toán chỉ ghi nối tiếp. |
| **INV-04** | Phép thống kê không chia cho 0. |
"""


def _arch(name: str, meta: Dict[str, Any]) -> str:
    return f"""# THIẾT KẾ KIẾN TRÚC GIẢI PHÁP
*Dự án: {name}*

## 1. Hồ Sơ Quyết Định Kiến Trúc
- **ADR-01:** Modular monolith cho `{meta['service_class']}` trước khi tách dịch vụ.
- **ADR-02:** SQLite WAL và chuỗi băm cho `{meta['audit_table']}`.

## 2. Luồng Thành Phần
`{meta['service_class']}` gọi `{meta['guard_class']}` rồi `{meta['table_name']}`.

## 3. Hợp Đồng và Lưu Trữ
REST `{meta['endpoint']}` và sự kiện kiểm toán. REQ-01, REQ-02, REQ-03, REQ-04 được giữ nguyên mã từ PRD.
"""


def _wbs(name: str, meta: Dict[str, Any], tasks: List[Dict[str, Any]]) -> str:
    rows = "\n".join(
        f"| **{task['task_id']}** | `{task['module_name']}` | {task['depends_on'] or '—'} | {task['title']} |"
        for task in tasks
    )
    return f"""# MA TRẬN TRUY VẾT RTM, WBS VÀ UAT
*Dự án: {name}*

## 1. Ma Trận Truy Vết Yêu Cầu Đầu Cuối (RTM Matrix)
| REQ | Task |
| :--- | :--- |
| REQ-01 / INV-01 | TSK-01, TSK-02, TSK-04 |
| REQ-02 / INV-02 | TSK-03 |
| REQ-03 / INV-03 | TSK-01, TSK-03 |
| REQ-04 / INV-04 | TSK-06 |

## 2. Phân Rã Sprint Backlog (WBS), Phụ Thuộc & Chiến Lược Kiểm Thử
| Task | Module | Phụ thuộc | Việc |
| :--- | :--- | :--- | :--- |
{rows}

Thực thể `{meta['entity_name']}` nằm trong phân hệ lõi.

## 3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT
| Mã | Kỳ vọng |
| :--- | :--- |
| UAT-01 | REQ-01 từ chối dữ liệu rỗng. |
| UAT-02 | REQ-02 phát hiện sửa dữ liệu. |
| UAT-03 | REQ-03 từ chối bản ghi có mã băm lệch. |
| UAT-04 | REQ-04 trả tổng số bản ghi và trạng thái sẵn sàng. |

```json
{json.dumps(tasks, ensure_ascii=False, indent=2)}
```
"""
