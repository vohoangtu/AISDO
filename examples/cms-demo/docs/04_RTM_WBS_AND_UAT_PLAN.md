<!-- AISDO_DOC_CONTROL_START -->
> **📋 HỒ SƠ KIỂM SOÁT TÀI LIỆU DOANH NGHIỆP (ENTERPRISE DOCUMENT CONTROL)**
> - **Mã Tài Liệu:** `DOC-04` • **Tệp Git:** `docs/04_RTM_WBS_AND_UAT_PLAN.md`
> - **Dự Án:** CMS Song Ngu (`cms_song_ngu`) • **Chu Kỳ / Phiên Bản:** `v1.0.0 (Sprint 1)` • **Bản Lưu Tài Liệu:** `v1.8`
> - **Trạng Thái Giai Đoạn:** `COMPLETED` • **Điểm Thẩm Định ARB:** `0.0/10` • **Cổng Phê Duyệt:** `Auto-Verified`
> - **Mã Băm Toàn Vẹn (SHA-256):** `daca8d0b549ed95fa52afbaf13a8be0304a13b09e2049460abc9bcd269eeb3d5`
<!-- AISDO_DOC_CONTROL_END -->

# MA TRẬN TRUY VẾT RTM, WBS VÀ UAT
*Dự án: CMS Song Ngu*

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
| **TSK-01** | `cms_repository` | — | Persistence — cms_records |
| **TSK-02** | `cms_service` | TSK-01 | CmsSongNguService — CMS Song Ngu |
| **TSK-03** | `cms_security_guard` | TSK-01 | CmsSongNguSecurityGuard — audit hash chain |
| **TSK-04** | `cms_validator` | — | Invariants — CmsSongNguRecord |
| **TSK-05** | `cms_api_controller` | TSK-02 | REST API /api/v1/cms/records |
| **TSK-06** | `cms_analytics` | TSK-02 | CmsSongNguAnalytics — telemetry |
| **TSK-07** | `resilience_circuit_breaker` | TSK-03 | Circuit breaker — CMS Song Ngu |

Thực thể `CmsSongNguRecord` nằm trong phân hệ lõi.

## 3. Kế Hoạch Kiểm Thử Tổng Thể & Kịch Bản Nghiệm Thu UAT
| Mã | Kỳ vọng |
| :--- | :--- |
| UAT-01 | REQ-01 từ chối dữ liệu rỗng. |
| UAT-02 | REQ-02 phát hiện sửa dữ liệu. |
| UAT-03 | REQ-03 từ chối bản ghi có mã băm lệch. |
| UAT-04 | REQ-04 trả tổng số bản ghi và trạng thái sẵn sàng. |

```json
[
  {
    "task_id": "TSK-01",
    "title": "Persistence — cms_records",
    "module_name": "cms_repository",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "description": "Persistence — cms_records. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_core",
    "epic_id": "EPC-01",
    "status": "PENDING",
    "depends_on": "",
    "tdd_workflow": "two_agent"
  },
  {
    "task_id": "TSK-02",
    "title": "CmsSongNguService — CMS Song Ngu",
    "module_name": "cms_service",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "description": "CmsSongNguService — CMS Song Ngu. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_core",
    "epic_id": "EPC-01",
    "status": "PENDING",
    "depends_on": "TSK-01",
    "tdd_workflow": "two_agent"
  },
  {
    "task_id": "TSK-03",
    "title": "CmsSongNguSecurityGuard — audit hash chain",
    "module_name": "cms_security_guard",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "description": "CmsSongNguSecurityGuard — audit hash chain. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_security",
    "epic_id": "EPC-02",
    "status": "PENDING",
    "depends_on": "TSK-01",
    "tdd_workflow": "two_agent"
  },
  {
    "task_id": "TSK-04",
    "title": "Invariants — CmsSongNguRecord",
    "module_name": "cms_validator",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "description": "Invariants — CmsSongNguRecord. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_core",
    "epic_id": "EPC-01",
    "status": "PENDING",
    "depends_on": "",
    "tdd_workflow": "two_agent"
  },
  {
    "task_id": "TSK-05",
    "title": "REST API /api/v1/cms/records",
    "module_name": "cms_api_controller",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "description": "REST API /api/v1/cms/records. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_core",
    "epic_id": "EPC-01",
    "status": "PENDING",
    "depends_on": "TSK-02",
    "tdd_workflow": "two_agent"
  },
  {
    "task_id": "TSK-06",
    "title": "CmsSongNguAnalytics — telemetry",
    "module_name": "cms_analytics",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "description": "CmsSongNguAnalytics — telemetry. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_telemetry",
    "epic_id": "EPC-03",
    "status": "PENDING",
    "depends_on": "TSK-02",
    "tdd_workflow": "two_agent"
  },
  {
    "task_id": "TSK-07",
    "title": "Circuit breaker — CMS Song Ngu",
    "module_name": "resilience_circuit_breaker",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "description": "Circuit breaker — CMS Song Ngu. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng.",
    "subsystem_id": "sub_cms_security",
    "epic_id": "EPC-02",
    "status": "PENDING",
    "depends_on": "TSK-03",
    "tdd_workflow": "two_agent"
  }
]
```


## CMS — nghiệm thu theo stack
- REQ-CMS-01 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-02 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-03 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-04 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-05 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-06 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-07 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-08 được kiểm bởi cổng i18n, hợp đồng và profile stack.
- REQ-CMS-09 được kiểm bởi cổng i18n, hợp đồng và profile stack.

<!-- LIVE_WBS_SYNC_START -->
---

## 4. Bảng Đồng Bộ Backlog & WBS Đa Sprint Trực Tiếp (Live Interactive WBS Register)
*Bảng này được đồng bộ hai chiều tự động khi Fox Thêm / Sửa / Xóa hoặc Chạy từng Task trên Bảng Điều Khiển.*

| Task ID | Sprint / Release | Hành Động | Tên Công Việc | Module Đích (`src/`) | Ưu Tiên / SP | Trạng Thái Thực Thi |
| :--- | :---: | :---: | :--- | :--- | :---: | :---: |
| **TSK-01** | `v1.0` | `CREATE` | Persistence — cms_records | `src/cms_repository.py` | `P0` (8 SP) | `PENDING` (0 LOC) |
| **TSK-02** | `v1.0` | `CREATE` | CmsSongNguService — CMS Song Ngu | `src/cms_service.py` | `P0` (8 SP) | `PENDING` (0 LOC) |
| **TSK-03** | `v1.0` | `CREATE` | CmsSongNguSecurityGuard — audit hash chain | `src/cms_security_guard.py` | `P0` (8 SP) | `PENDING` (0 LOC) |
| **TSK-04** | `v1.0` | `CREATE` | Invariants — CmsSongNguRecord | `src/cms_validator.py` | `P1` (5 SP) | `PENDING` (0 LOC) |
| **TSK-05** | `v1.0` | `CREATE` | REST API /api/v1/cms/records | `src/cms_api_controller.py` | `P1` (5 SP) | `PENDING` (0 LOC) |
| **TSK-06** | `v1.0` | `CREATE` | CmsSongNguAnalytics — telemetry | `src/cms_analytics.py` | `P1` (5 SP) | `PENDING` (0 LOC) |
| **TSK-07** | `v1.0` | `CREATE` | Circuit breaker — CMS Song Ngu | `src/resilience_circuit_breaker.py` | `P1` (5 SP) | `PENDING` (0 LOC) |

```json
[
  {
    "task_id": "TSK-01",
    "title": "Persistence — cms_records",
    "module_name": "cms_repository",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "Persistence — cms_records. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  },
  {
    "task_id": "TSK-02",
    "title": "CmsSongNguService — CMS Song Ngu",
    "module_name": "cms_service",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "CmsSongNguService — CMS Song Ngu. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  },
  {
    "task_id": "TSK-03",
    "title": "CmsSongNguSecurityGuard — audit hash chain",
    "module_name": "cms_security_guard",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P0",
    "points": 8,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "CmsSongNguSecurityGuard — audit hash chain. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  },
  {
    "task_id": "TSK-04",
    "title": "Invariants — CmsSongNguRecord",
    "module_name": "cms_validator",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "Invariants — CmsSongNguRecord. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  },
  {
    "task_id": "TSK-05",
    "title": "REST API /api/v1/cms/records",
    "module_name": "cms_api_controller",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "REST API /api/v1/cms/records. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  },
  {
    "task_id": "TSK-06",
    "title": "CmsSongNguAnalytics — telemetry",
    "module_name": "cms_analytics",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "CmsSongNguAnalytics — telemetry. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  },
  {
    "task_id": "TSK-07",
    "title": "Circuit breaker — CMS Song Ngu",
    "module_name": "resilience_circuit_breaker",
    "action_type": "CREATE",
    "assignee": "Alex (Dev)",
    "priority": "P1",
    "points": 5,
    "sprint_version": "v1.0",
    "status": "PENDING",
    "description": "Circuit breaker — CMS Song Ngu. Nguồn yêu cầu: Xây dựng một CMS kiểu WordPress: quản lý bài viết/trang, media, người dùng và phân quyền, plugin/hook, theme, REST API, đa ngôn ngữ vi/en",
    "acceptance_criteria": "Unit test phủ luồng chính, dữ liệu rỗng và sai định dạng."
  }
]
```
<!-- LIVE_WBS_SYNC_END -->
