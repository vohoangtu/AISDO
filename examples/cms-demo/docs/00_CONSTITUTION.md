# HIẾN PHÁP DỰ ÁN (PROJECT CONSTITUTION)
## 1. Nguyên Tắc Cốt Lõi (Core Principles)
- **Specification as Truth:** Mọi dòng mã nguồn và test case phải bắt nguồn từ các mã yêu cầu (REQ/US/INV) đã được phê duyệt tại Gate. Tuyệt đối không tự suy diễn thêm tính năng ngoài phạm vi.
- **Strict Separation of Concerns:** Tách biệt rõ ràng tầng nghiệp vụ (Domain Logic) khỏi tầng hạ tầng (Database, Network, UI).
- **Determinism & Reproducibility:** Các quy trình build, test và migrate phải chạy được hoàn toàn độc lập, không phụ thuộc tài nguyên bên ngoài không kiểm soát.

## 2. Tiêu Chuẩn Bảo Mật & An Toàn (Security Baseline)
- **Zero Hardcoded Secrets:** Tuyệt đối không ghi cứng mật khẩu, token, API key, private key vào mã nguồn. Sử dụng biến môi trường hoặc Secret Manager.
- **Defense in Depth:** Xác thực và validate dữ liệu ở mọi tầng biên tiếp nhận (Input Validation, Sanitization, Parameterized SQL queries, No raw OS exec injection).
- **Tamper-Evident Integrity:** Mọi thay đổi tài liệu và mã nguồn phải được kiểm toán qua chuỗi băm bảo mật.

## 3. Quy Chuẩn Kiểm Thử & Chất Lượng (Quality & Testing Standards)
- **Test-Driven Development (TDD):** Mọi module phải có unit test bao phủ Happy path, Error cases, Boundary conditions (8 biên ECC).
- **Code Coverage Target:** Tối thiểu 80% coverage cho core domain logic.
- **Fail Fast, Self-Healing:** Khi phát hiện lỗi hoặc sai lệch so với Spec, hệ thống phải ngắt mạch hoặc tự động đề xuất bản vá có căn cứ.
