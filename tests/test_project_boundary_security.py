import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from starlette.requests import Request
from starlette.responses import Response

from app import main


class ProjectBoundarySecurityTests(unittest.IsolatedAsyncioTestCase):
    def request(self, path):
        return Request({
            "type": "http", "method": "GET", "path": path, "scheme": "http",
            "query_string": b"", "headers": [(b"host", b"localhost")],
            "server": ("localhost", 80), "client": ("127.0.0.1", 12345),
        })

    async def test_unknown_and_invalid_projects_never_reach_resource_handlers(self):
        for path in ("/api/projects/deleted/workspace", "/api/projects/invalid.id/workspace"):
            with self.subTest(path=path):
                handler = AsyncMock(return_value=Response(status_code=204))
                with patch.object(main.project_storage, "auth_session_is_valid", return_value=True), \
                     patch.object(main.project_storage, "get_project_privacy_mode", return_value=None):
                    response = await main.require_admin_session(self.request(path), handler)
                self.assertEqual(response.status_code, 404)
                handler.assert_not_awaited()

    async def test_existing_project_and_project_listing_reach_handlers(self):
        for path in ("/api/projects/live/workspace", "/api/projects/"):
            with self.subTest(path=path):
                handler = AsyncMock(return_value=Response(status_code=204))
                with patch.object(main.project_storage, "auth_session_is_valid", return_value=True), \
                     patch.object(main.project_storage, "get_project_privacy_mode", return_value=False):
                    response = await main.require_admin_session(self.request(path), handler)
                self.assertEqual(response.status_code, 204)
                handler.assert_awaited_once()

    async def test_delete_waits_for_existing_project_execution(self):
        execution_lock = asyncio.Lock()
        await execution_lock.acquire()
        with patch.object(main.orchestrator, "_get_lock", return_value=execution_lock), \
             patch.object(main.orchestrator, "delete_project", return_value={"deleted": True}) as delete:
            task = asyncio.create_task(main.delete_project("live"))
            try:
                await asyncio.sleep(0)
                delete.assert_not_called()
                self.assertFalse(task.done())
                execution_lock.release()
                self.assertTrue((await asyncio.wait_for(task, timeout=2))["deleted"])
                delete.assert_called_once_with("live")
            finally:
                if execution_lock.locked():
                    execution_lock.release()
                if not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)


if __name__ == "__main__":
    unittest.main()
