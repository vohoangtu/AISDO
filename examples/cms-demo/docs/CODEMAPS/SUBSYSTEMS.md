# KIẾN TRÚC PHÂN TẦNG CÁC PHÂN HỆ (BOUNDED CONTEXTS CODEMAP)
*Dự án: CMS Song Ngu • Sinh tự động bởi AISDO Enterprise AST Engine*

## 1. Danh Mục Các Bounded Contexts
| Tiền Tố (Prefix) | Mã Phân Hệ (ID) | Tên Phân Hệ | Phụ Trách Kỹ Thuật | Trạng Thái |
| :---: | :--- | :--- | :--- | :---: |
| **CMS** | `sub_cms_core` | Core CmsSongNguRecord Workflow & Repository | Alex (Senior Dev) | `ACTIVE` |
| **SEC** | `sub_cms_security` | CmsSongNguSecurityGuard & Cryptographic Audit Guard | Bob (Architect) | `ACTIVE` |
| **TEL** | `sub_cms_telemetry` | CmsSongNguAnalytics & Operational Observability | Charlie (QA Lead) | `ACTIVE` |

## 2. Giao Tiếp Hợp Đồng Liên Phân Hệ (Contracts Repository)
Các phân hệ chỉ giao tiếp qua các tệp hợp đồng tại thư mục `contracts/`. Không có bất kỳ truy cập trực tiếp nào vào CSDL nội bộ của phân hệ khác.
