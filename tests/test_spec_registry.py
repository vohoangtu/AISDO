import os
import uuid
import urllib.parse
import unittest
from tests.aisdo_client import open_client
from app.main import project_storage
from app.spec_registry import (
    extract_spec_items,
    build_prompt_context,
    validate_document,
    format_violations,
    extract_links,
    items_to_prototype_spec
)


class TestSpecRegistry(unittest.TestCase):
    def setUp(self):
        self.client = open_client()
        self.sample_prd = """# Product Requirement Document (PRD)

## 1. Mục Tiêu Định Lượng
| Goal ID | Chỉ số KPI | Mức cơ sở | Mục tiêu cam kết |
| :--- | :--- | :--- | :--- |
| **G-01** | Tốc độ tải trang | 2.5s | P95 <= 150ms |
| **G-02** | Tỷ lệ chuyển đổi | 2% | >= 12% |

## 2. Đặc Tả Màn Hình
| Screen/View ID | Tên Màn Hình & URL | Mục Đích | Loading | Empty | Error | Success |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **SCR-01** | Trang Chủ (`/`) | Showcase sản phẩm | Shimmer Card | Rỗng | Báo lỗi | Danh sách |
| **SCR-02** | Chi Tiết (`/products/:id`) | Xem thông số kỹ thuật | Skeleton | Rỗng | Báo lỗi | Chi tiết |

## 3. User Stories
### US01: Tra cứu & Tìm kiếm sản phẩm
- **As a** khách hàng tìm mua máy,
- **I want to** tìm kiếm không dấu,
- **So that** tìm ra sản phẩm ngay.
- **AC-01.1:** Phản hồi dưới 200ms.
- **AC-01.2:** Unaccent tiếng Việt chính xác.

### US02: Đặt giữ hàng O2O
- **As a** khách hàng đã chọn được máy,
- **I want to** giữ hàng 24h không cần cọc,
- **So that** yên tâm đến showroom nhận máy.
- **AC-02.1:** Cấp mã TZ duy nhất.

## 4. Danh Mục Yêu Cầu & Bất Biến
| Mã REQ | Ưu Tiên | Thực Thể | Hành Vi Kích Hoạt (WHEN -> THEN) |
| :--- | :--- | :--- | :--- |
| **REQ-01** | **P0** | Product | **WHEN** người dùng tìm kiếm **THEN** trả về kết quả |
| **REQ-02** | **P0** | Lead | **WHEN** người dùng gửi form **THEN** cấp mã giữ chỗ |

| Mã INV | Quy Tắc Bất Biến | Tầng Cưỡng Chế | Hành Động Khi Vi Phạm |
| :--- | :--- | :--- | :--- |
| **INV-01** | **Bất Biến Giá Dương:** Giá niêm yết >= 10.000 VNĐ | DB Constraint | Báo lỗi |
| **INV-02** | **Mã Giữ Chỗ Duy Nhất:** Mã TZ- có 6 ký tự | DB Index | Báo lỗi trùng |
"""

    def test_01_extract_spec_items(self):
        items = extract_spec_items(self.sample_prd)
        self.assertTrue(len(items) >= 10)
        by_type = {}
        for it in items:
            by_type[it["item_type"]] = by_type.get(it["item_type"], 0) + 1

        self.assertEqual(by_type.get("GOAL"), 2)
        self.assertEqual(by_type.get("SCR"), 2)
        self.assertEqual(by_type.get("US"), 2)
        self.assertEqual(by_type.get("AC"), 3)
        self.assertEqual(by_type.get("REQ"), 2)
        self.assertEqual(by_type.get("INV"), 2)

    def test_02_build_prompt_context(self):
        items = extract_spec_items(self.sample_prd)
        ctx = build_prompt_context(items, stage_id=3)
        self.assertIn("SPEC REGISTRY (LOCKED", ctx)
        self.assertIn("REQ-01", ctx)
        self.assertIn("INV-01", ctx)
        self.assertIn("SCR-01", ctx)

    def test_03_validate_document_success(self):
        items = extract_spec_items(self.sample_prd)
        valid_doc = """# Kiến trúc giải pháp
## Ma trận yêu cầu
| Mã | Mô tả |
| :--- | :--- |
| REQ-01 | người dùng tìm kiếm trả về kết quả |
| REQ-02 | người dùng gửi form cấp mã giữ chỗ |
| INV-01 | Giá niêm yết >= 10.000 VNĐ |
| INV-02 | Mã Giữ Chỗ Duy Nhất |
| SCR-01 | Trang Chủ Showcase |
| SCR-02 | Chi Tiết |
"""
        report = validate_document(valid_doc, items, stage_id=3)
        self.assertTrue(report["passed"])
        self.assertEqual(len(report["drift"]), 0)
        self.assertEqual(len(report["missing"]), 0)

    def test_04_validate_document_drift(self):
        items = extract_spec_items(self.sample_prd)
        drifted_doc = """# Kiến trúc
| Mã | Mô tả |
| :--- | :--- |
| REQ-01 | Quản trị viên xóa toàn bộ database |
"""
        report = validate_document(drifted_doc, items, stage_id=3)
        self.assertFalse(report["passed"])
        self.assertTrue(len(report["drift"]) > 0)
        violations = format_violations(report)
        self.assertTrue(any("định nghĩa lại" in v for v in violations))

    def test_05_storage_spec_items_crud(self):
        project_id = f"test_spec_{uuid.uuid4().hex[:8]}"
        items = extract_spec_items(self.sample_prd)
        saved = project_storage.save_spec_items(project_id, items, version=1)
        self.assertEqual(saved, len(items))

        loaded = project_storage.get_spec_items(project_id)
        self.assertEqual(len(loaded), len(items))

        # Filter by type
        invs = project_storage.get_spec_items(project_id, item_type="INV")
        self.assertEqual(len(invs), 2)

    def test_06_storage_spec_links_and_matrix(self):
        project_id = f"test_spec_{uuid.uuid4().hex[:8]}"
        items = extract_spec_items(self.sample_prd)
        project_storage.save_spec_items(project_id, items, version=1)

        links = [
            {"from_id": "REQ-01", "to_id": "US01", "relation": "traces", "stage": 4},
            {"from_id": "REQ-01", "to_id": "TSK-01", "relation": "implemented_by", "stage": 4},
            {"from_id": "INV-01", "to_id": "UAT-01", "relation": "tested_by", "stage": 4},
        ]
        saved_l = project_storage.save_spec_links(project_id, links)
        self.assertEqual(saved_l, 3)

        matrix = project_storage.get_spec_traceability_matrix(project_id)
        self.assertEqual(matrix["total_requirements"], 4) # 2 REQ + 2 INV
        self.assertTrue(matrix["covered_requirements"] >= 2)

    def test_07_fastapi_spec_endpoints(self):
        raw_id = "shop_" + uuid.uuid4().hex[:8]
        project_storage.save_project({
            "id": raw_id,
            "name": "Cửa hàng",
            "idea": "Bán điện thoại",
            "privacy_mode": False,
            "project_type": "enterprise",
        })
        items = extract_spec_items(self.sample_prd)
        project_storage.save_spec_items(raw_id, items, version=1)
        self.addCleanup(lambda: project_storage.delete_project(raw_id) if project_storage.get_project(raw_id) else None)
        project_id = urllib.parse.quote(raw_id)
        res = self.client.get(f"/api/projects/{project_id}/spec/items")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["total_items"] >= 10)

        res_matrix = self.client.get(f"/api/projects/{project_id}/spec/matrix")
        self.assertEqual(res_matrix.status_code, 200)
        m_data = res_matrix.json()
        self.assertIn("traceability_matrix", m_data)


if __name__ == "__main__":
    unittest.main()
