"""Offline engine for tests and demos. It never opens a socket."""

import re

from app.engines.base import (
    BaseComputeEngine,
    EngineInput,
    EngineOutput,
    EngineKind,
    WorkspaceAgentMission,
    WorkspaceAgentResult,
)

_EVIDENCE = "Phân tích CMS: bài viết, trang, media, người dùng, hook, theme, REST, tiếng Việt và tiếng Anh."


class FakeEngine(BaseComputeEngine):
    def engine_kind(self) -> EngineKind:
        return EngineKind.FAKE

    def is_available(self) -> bool:
        return True

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        prompt = input_data.prompt_or_command or ""
        if "overall_score" in prompt or "requirements_coverage" in prompt:
            text = _review(prompt)
        else:
            text = _document(prompt)
        return EngineOutput(
            stdout_content=text,
            exit_code=0,
            execution_duration_ms=1.0,
            engine_used=EngineKind.FAKE.value,
            model_used="fake-offline",
        )

    async def execute_workspace_agent(self, mission: WorkspaceAgentMission) -> WorkspaceAgentResult:
        from app.engines.mock_engine import MockComputeEngine
        return await MockComputeEngine().execute_workspace_agent(mission)


def _document(prompt: str) -> str:
    ids = _input_ids(prompt) or ["INPUT-001"]
    rows = "\n".join(f"| {item} | {_EVIDENCE} |" for item in ids)
    sections = "\n\n".join(
        f"## {number}. Phần {number}\n\n{_EVIDENCE} {ids[0]} được giữ trong hồ sơ."
        for number in range(1, 7)
    )
    return (
        "# HỒ SƠ SINH BỞI ENGINE GIẢ\n\n"
        "Bản này cố định, không gọi mạng, để giai đoạn tài liệu chạy được khi chưa có engine thật.\n\n"
        f"{sections}\n\n"
        "## Đối chiếu yêu cầu\n\n"
        "| Mã | Bằng chứng |\n| :--- | :--- |\n"
        f"{rows}\n"
    )


def _review(prompt: str) -> str:
    ids = _input_ids(prompt) or ["INPUT-001"]
    coverage = ",\n".join(
        '{"input_id": "%s", "status": "covered", "evidence": "%s"}' % (item, _EVIDENCE)
        for item in ids
    )
    return (
        "{\n"
        '  "overall_score": 9.0,\n'
        '  "scores": {"completeness": 9.0, "feasibility": 9.0, "security": 9.0, "clarity": 9.0},\n'
        '  "verdict": "APPROVED",\n'
        '  "summary": "Engine giả đã đối chiếu yêu cầu, không gọi mạng.",\n'
        '  "critique_points": [],\n'
        '  "recommendations": [],\n'
        '  "unsupported_requirements": [],\n'
        '  "requirements_coverage": [\n'
        f"{coverage}\n"
        "  ]\n"
        "}\n"
    )


def _input_ids(prompt: str) -> list:
    quoted = re.findall(r'"(INPUT-\d{3})"\s*:', prompt)
    if quoted:
        return sorted(set(quoted))
    return sorted(set(re.findall(r"INPUT-\d{3}", prompt)))
