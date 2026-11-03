import tempfile
import unittest
from unittest.mock import patch

from app.real_runner import real_runner


class PlanningExportTest(unittest.TestCase):
    def test_pending_legacy_plan_is_not_exported_but_completed_plan_is(self):
        with tempfile.TemporaryDirectory() as workspace:
            project = {"id": "test", "stages": {"4": {
                "status": "READY", "needs_execution": True, "content": "mock plan"
            }}}
            with patch.object(real_runner, "get_workspace_path", return_value=workspace), \
                 patch.object(real_runner, "commit_workspace", return_value="commit"):
                for status in ("READY", "NEEDS_RERUN", "FAILED"):
                    project["stages"]["4"]["status"] = status
                    project["stages"]["4"]["last_error"] = {"code": "AI_EMPTY_RESPONSE"} if status == "FAILED" else None
                    result = real_runner.sync_project_docs_to_workspace(project)
                    self.assertEqual(result["documents"], [])
                project["stages"]["4"].update(status="COMPLETED", needs_execution=False)
                result = real_runner.sync_project_docs_to_workspace(project)
                self.assertEqual([doc["stage_id"] for doc in result["documents"]], [4])


if __name__ == "__main__":
    unittest.main()
