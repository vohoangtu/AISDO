"""Safe, actionable errors for document generation; never expose provider output."""


class GenerationError(RuntimeError):
    def __init__(self, code, message, action, *, engine=None, stage_id=None):
        self.code = code
        self.message = message
        self.action = action
        self.engine = engine
        self.stage_id = stage_id
        super().__init__(message)

    def as_dict(self):
        return {"code": self.code, "message": self.message, "action": self.action,
                "engine": self.engine, "stage_id": self.stage_id}


def engine_failure(output):
    # Use diagnostics only to classify, never return raw stdout/stderr or credentials.
    diagnostic = (output.error or '').lower()
    engine = output.engine_used if output.engine_used in {
        'antigravity', 'openai_compat', 'claude_code', 'codex', 'orca', 'mock', 'fake'
    } else 'unknown'
    if 'resource temporarily unavailable' in diagnostic or 'os error 11' in diagnostic:
        code, message, action = 'AI_RESOURCE_EXHAUSTED', 'CLI không khởi động được vì hệ điều hành thiếu tài nguyên tiến trình hoặc thread.', 'Đợi tác vụ khác kết thúc; kiểm tra giới hạn tiến trình/thread của tài khoản và dịch vụ AISDO, sau đó thử lại.'
    elif 'output limit' in diagnostic or 'per-stream output' in diagnostic:
        code, message, action = 'AI_OUTPUT_LIMIT', 'Output của CLI vượt giới hạn cho phép.', 'Kiểm tra CLI có in log khởi động bất thường; cập nhật CLI và thử lại.'
    elif 'error loading config' in diagnostic or 'filesystempermissiontoml' in diagnostic or 'strict-config' in diagnostic:
        code, message, action = 'AI_ENGINE_CONFIG_INVALID', 'Codex CLI từ chối cấu hình được truyền khi khởi chạy.', 'Kiểm tra cấu hình Codex CLI và cập nhật AISDO để dùng đúng tùy chọn của phiên bản CLI hiện tại.'
    elif any(term in diagnostic for term in ('401 unauthorized', 'unauthenticated', 'authentication required', 'not logged in')):
        code, message, action = 'AI_AUTHENTICATION_FAILED', 'Codex CLI chưa xác thực được tài khoản.', 'Đăng nhập Codex CLI bằng tài khoản đã cấu hình rồi thử lại.'
    elif 'privacy mode' in diagnostic or 'loopback' in diagnostic:
        code, message, action = 'AI_PRIVACY_ENDPOINT_REQUIRED', 'Dự án đang bật chế độ riêng tư và chỉ cho phép API AI trên loopback; Antigravity CLI không được gọi.', 'Nếu muốn dùng Antigravity CLI đã đăng nhập, hãy tắt Chế độ riêng tư trong cài đặt dự án. Nếu cần giữ riêng tư, hãy khởi chạy API tương thích OpenAI tại loopback.'
    elif any(term in diagnostic for term in ('connecterror', 'connection refused', 'connection error', 'all connection attempts failed', 'cannot connect')):
        code, message, action = 'AI_LOCAL_PROVIDER_UNAVAILABLE', 'Không kết nối được tới API AI local đã cấu hình.', 'Kiểm tra dịch vụ tại Base URL loopback, model và cổng đang chạy trong Cấu hình AI.'
    elif 'http 503' in diagnostic or '503 service unavailable' in diagnostic:
        code, message, action = 'AI_PROVIDER_UNAVAILABLE', 'API AI đã nhận yêu cầu nhưng đang trả về 503 (Service Unavailable).', 'Kiểm tra trạng thái model hoặc dịch vụ tại Base URL trong Cấu hình AI. AISDO không tự chuyển sang engine khác.'
    elif any(status in diagnostic for status in ('http 502', 'http 504', '502 bad gateway', '504 gateway timeout')):
        code, message, action = 'AI_PROVIDER_GATEWAY_ERROR', 'Gateway của API AI đang gặp lỗi upstream.', 'Kiểm tra trạng thái dịch vụ AI tại Base URL trong Cấu hình AI rồi thử lại.'
    elif 'unavailable' in diagnostic or 'not found' in diagnostic:
        code, message, action = 'AI_ENGINE_UNAVAILABLE', 'Engine AI đang cấu hình không khả dụng.', 'Mở Cấu hình AI, kiểm tra cài đặt engine và kiểm tra kết nối trước khi thử lại.'
    elif 'timed out' in diagnostic or 'timeout' in diagnostic:
        code, message, action = 'AI_TIMEOUT', 'AI không phản hồi trong thời gian cho phép.', 'Kiểm tra kết nối và tình trạng model, sau đó thử lại.'
    elif output.exit_code == 0 and not output.error:
        code, message, action = 'AI_EMPTY_RESPONSE', 'AI trả về nội dung rỗng.', 'Kiểm tra model và thử sinh lại tài liệu.'
    else:
        code, message, action = 'AI_REQUEST_FAILED', 'Yêu cầu tới AI thất bại.', 'Kiểm tra kết nối, cấu hình xác thực và trạng thái engine, sau đó thử lại.'
    return GenerationError(code, message, action, engine=engine)
