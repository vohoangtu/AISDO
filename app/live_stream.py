import asyncio
import json
from datetime import datetime
from typing import Dict, Set, Any, AsyncGenerator, Callable, Optional


MAX_QUEUED_EVENTS_PER_LISTENER = 64
MAX_STREAM_EVENT_BYTES = 256 * 1024


class LiveStreamManager:
    """Enterprise Real-time Event Stream Manager for AISDO.
    Distributes live agent thoughts, activity progress, and audit logs
    to browser clients via Server-Sent Events (SSE).
    """

    def __init__(self):
        self._listeners: Dict[str, Set[asyncio.Queue]] = {}

    def subscribe(self, project_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=MAX_QUEUED_EVENTS_PER_LISTENER)
        if project_id not in self._listeners:
            self._listeners[project_id] = set()
        self._listeners[project_id].add(queue)
        return queue

    def unsubscribe(self, project_id: str, queue: asyncio.Queue):
        if project_id in self._listeners:
            self._listeners[project_id].discard(queue)
            if not self._listeners[project_id]:
                del self._listeners[project_id]

    def broadcast(self, project_id: str, event_type: str, data: Dict[str, Any]):
        """Non-blocking broadcast to all active SSE subscribers of a project."""
        if project_id not in self._listeners:
            return

        payload = {
            "project_id": project_id,
            "event": event_type,
            "timestamp": datetime.now().isoformat(),
            "data": data
        }

        try:
            encoded_size = len(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        except (TypeError, ValueError, OverflowError):
            return
        if encoded_size > MAX_STREAM_EVENT_BYTES:
            payload["data"] = {
                "truncated": True,
                "reason": "Event exceeded the stream size limit",
            }

        # Deliver to queues without blocking
        dead_queues = set()
        for q in self._listeners[project_id]:
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                # A slow client must not grow memory without bound or block
                # producers. Keep the newest activity and discard stale items.
                try:
                    q.get_nowait()
                    q.put_nowait(payload)
                except (asyncio.QueueEmpty, asyncio.QueueFull):
                    dead_queues.add(q)
            except Exception:
                dead_queues.add(q)

        for dq in dead_queues:
            self._listeners[project_id].discard(dq)
        if project_id in self._listeners and not self._listeners[project_id]:
            del self._listeners[project_id]

    async def event_generator(
        self,
        project_id: str,
        request: Any = None,
        *,
        auth_check: Optional[Callable[[], bool]] = None,
    ) -> AsyncGenerator[str, None]:
        """Yields SSE formatted data lines: 'event: <type>\\ndata: <json>\\n\\n'"""
        queue = self.subscribe(project_id)
        # Send initial keep-alive / connection message
        init_msg = {
            "project_id": project_id,
            "event": "connected",
            "timestamp": datetime.now().isoformat(),
            "data": {"status": "STREAM_ESTABLISHED"}
        }

        try:
            if auth_check is not None and not auth_check():
                return
            yield f"event: connected\ndata: {json.dumps(init_msg, ensure_ascii=False)}\n\n"
            while True:
                if auth_check is not None and not auth_check():
                    break
                if request is not None:
                    try:
                        if await request.is_disconnected():
                            break
                    except Exception:
                        pass

                try:
                    # Wait for next event with a 15-second heartbeat timeout
                    item = await asyncio.wait_for(queue.get(), timeout=15.0)
                    if auth_check is not None and not auth_check():
                        break
                    evt_type = item.get("event", "message")
                    yield f"event: {evt_type}\ndata: {json.dumps(item, ensure_ascii=False)}\n\n"
                except asyncio.TimeoutError:
                    # Heartbeat comment to keep connection alive through proxies
                    if auth_check is not None and not auth_check():
                        break
                    yield ": ping\n\n"
        except (asyncio.CancelledError, GeneratorExit):
            pass
        except Exception:
            pass
        finally:
            self.unsubscribe(project_id, queue)


live_stream = LiveStreamManager()
