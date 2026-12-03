# SỔ ĐĂNG KÝ & KIỂM SOÁT HỒ SƠ DỰ ÁN (MASTER DOCUMENT REGISTER)
*Hệ thống Quản trị Tài liệu Liên tục (Docs-as-Code) • Dự án: **CMS Song Ngu** (`cms_song_ngu`)*
- **Phiên bản Phát hành Hiện hành (Active Release):** `v1.0.0` (**Sprint 1**)
- **Trạng thái Vòng đời Dự án:** `ACTIVE` (Stage hiện tại: `01`)
- **Cập nhật lần cuối:** `2026-12-03 17:02:07`

---

## 1. Danh Mục Hồ Sơ Quy Trình Sản Xuất Phần Mềm (9-Stage SDLC Document Matrix)

| Mã Hồ Sơ | Đường Dẫn Git (`docs/`) | Tên Hồ Sơ Kỹ Thuật | Phiên Bản | Trạng Thái | Điểm ARB | Phê Duyệt Gate | Checksum SHA-256 |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| **DOC-01** | [`docs/01_INTAKE_FEASIBILITY.md`](01_INTAKE_FEASIBILITY.md) | Hồ Sơ Tiếp Nhận, Phạm Vi & Ma Trận Rủi Ro | `v1.0.0 / v1.1` | `COMPLETED` | **0.0/10** | `Auto-Verified` | `859b3b41ba7dcf64...` |
| **DOC-02** | [`docs/02_PRD_SPECIFICATION.md`](02_PRD_SPECIFICATION.md) | Đặc Tả Yêu Cầu Sản Phẩm (PRD), UI Flow & Invariants | `v1.0.0 / v1.2` | `COMPLETED` | **0.0/10** | `PENDING (Unsigned)` | `c17a5bf7c2f48264...` |
| **DOC-03** | [`docs/03_SOLUTION_ARCHITECTURE.md`](03_SOLUTION_ARCHITECTURE.md) | Kiến Trúc Giải Pháp, Code Blueprint, SQL & Migration | `v1.0.0 / v1.2` | `COMPLETED` | **0.0/10** | `PENDING (Unsigned)` | `4dc3962c5b79cf43...` |
| **DOC-04** | [`docs/04_RTM_WBS_AND_UAT_PLAN.md`](04_RTM_WBS_AND_UAT_PLAN.md) | Ma Trận Truy Vết RTM, WBS Đa Sprint & Kịch Bản UAT | `v1.0.0 / v1.8` | `COMPLETED` | **0.0/10** | `Auto-Verified` | `daca8d0b549ed95f...` |
| **DOC-ENG** | [`docs/ENGAGEMENT/CONTEXT.md`](ENGAGEMENT/CONTEXT.md) | Bối cảnh kịch bản `greenfield` | `v1.0.0` | `LIVING` | **—** | `Hồ sơ sống` | `context` |
| **DOC-MAP** | [`docs/CODEMAPS/INDEX.md`](CODEMAPS/INDEX.md) | Bản Đồ Kiến Trúc Mã Nguồn (AST Codemap) | `v1.0.0` | `SYNCED` | **Auto** | `AST Verified` | `AST-Live-Sync` |

---

## 2. Lịch Sử Yêu Cầu Thay Đổi & Tiến Hóa Đa Chu Kỳ (Change Requests & Project Continuity Log)

| Mã CR | Hồ Sơ Đánh Giá Tác Động | Nội Dung Thay Đổi / Tính Năng Mới | Phiên Bản Đích | Trạng Thái | Thời Điểm Khởi Tạo |
| :--- | :--- | :--- | :---: | :---: | :--- |
| *Chưa phát sinh CR* | - | Dự án đang ở chu kỳ cơ sở (Baseline `v1.0`) | `v1.0` | `BASELINE` | - |

---

## 3. Lịch Sử Công Việc Đa Sprint (Multi-Sprint WBS Continuity Ledger)

| Task ID | Chu Kỳ (Sprint) | Tên Module / Công Việc | File Thực Thi | Trạng Thái | Điểm Nỗ Lực |
| :--- | :---: | :--- | :--- | :---: | :---: |
| **TSK-01** | `v1.0` | Persistence — cms_records | `src/cms_repository.py` | `PENDING` | 8 pts |
| **TSK-02** | `v1.0` | CmsSongNguService — CMS Song Ngu | `src/cms_service.py` | `PENDING` | 8 pts |
| **TSK-03** | `v1.0` | CmsSongNguSecurityGuard — audit hash chain | `src/cms_security_guard.py` | `PENDING` | 8 pts |
| **TSK-04** | `v1.0` | Invariants — CmsSongNguRecord | `src/cms_validator.py` | `PENDING` | 5 pts |
| **TSK-05** | `v1.0` | REST API /api/v1/cms/records | `src/cms_api_controller.py` | `PENDING` | 5 pts |
| **TSK-06** | `v1.0` | CmsSongNguAnalytics — telemetry | `src/cms_analytics.py` | `PENDING` | 5 pts |
| **TSK-07** | `v1.0` | Circuit breaker — CMS Song Ngu | `src/resilience_circuit_breaker.py` | `PENDING` | 5 pts |
