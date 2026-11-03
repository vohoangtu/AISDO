"""Bounded retries for individual Planning AI calls."""
import logging
import os
import time

from app.generation_errors import GenerationError

logger = logging.getLogger(__name__)


def effective_timeout(timeout):
    cap = os.getenv("AISDO_LLM_TIMEOUT_CAP", "").strip()
    if cap:
        try:
            timeout = min(timeout, float(cap))
        except ValueError:
            pass
    return int(timeout)


async def planning_call(step, operation, *, timeout):
    """Retry only a timeout, once; operation creates a fresh awaitable."""
    limit = effective_timeout(timeout)
    for attempt in (1, 2):
        started = time.monotonic()
        outcome = "success"
        try:
            return await operation()
        except GenerationError as error:
            outcome = error.code
            if error.code != "AI_TIMEOUT":
                raise
            if attempt == 2:
                raise GenerationError(
                    error.code,
                    f"04 Planning — {step}: AI hết thời gian chờ sau 2 lần gọi.",
                    "Kiểm tra kết nối và tình trạng model, sau đó thử lại bước 04.",
                    engine=error.engine, stage_id=4,
                ) from None
        finally:
            logger.info(
                "Planning step=%s attempt=%d timeout_seconds=%d elapsed_seconds=%.3f outcome=%s",
                step, attempt, limit, time.monotonic() - started, outcome,
            )
