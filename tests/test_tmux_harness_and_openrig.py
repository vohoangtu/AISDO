import unittest
import uuid
from tests.aisdo_client import open_client
from app.storage import project_storage
from app.tmux_runner import tmux_harness


class TestTmuxHarnessAndOpenRig(unittest.TestCase):
    """Test suite for Native Tmux Persistent Agent Harness and OpenRig integration."""

    def setUp(self) -> None:
        self.client = open_client()
        self.test_session = "aisdo_test_unit_seat"

    def tearDown(self) -> None:
        if tmux_harness.session_exists(self.test_session):
            tmux_harness.kill_session(self.test_session)

    def test_01_tmux_availability(self) -> None:
        """Verifies that tmux is detected and functional on the host environment."""
        self.assertTrue(tmux_harness.is_available())

    def test_02_session_lifecycle_and_keystrokes(self) -> None:
        """Verifies creation, keystroke dispatch, pane buffer capture, and destruction."""
        # 1. Ensure session
        created = tmux_harness.ensure_session(self.test_session)
        self.assertTrue(created, getattr(tmux_harness, "last_error", ""))
        self.assertTrue(tmux_harness.session_exists(self.test_session))

        # 2. Send command into tmux pane
        sent = tmux_harness.send_keys(self.test_session, "echo 'PING_AISDO_TMUX'", enter=True)
        self.assertTrue(sent)

        # 3. Capture pane buffer
        output = tmux_harness.capture_pane(self.test_session, lines=30)
        self.assertIn("PING_AISDO_TMUX", output)

        # 4. Kill session
        killed = tmux_harness.kill_session(self.test_session)
        self.assertTrue(killed)
        self.assertFalse(tmux_harness.session_exists(self.test_session))

    def test_03_seats_status_and_listing(self) -> None:
        """Verifies seat status mapping for all 5 standard roles."""
        seats = tmux_harness.get_seats_status("proj_test")
        self.assertEqual(len(seats), 5)
        slugs = [s["seat_id"] for s in seats]
        self.assertIn("alex_dev", slugs)
        self.assertIn("charlie_qa", slugs)
        self.assertIn("bob_architect", slugs)
        self.assertIn("alice_pm", slugs)
        self.assertIn("david_ops", slugs)

    def test_04_openrig_rigspec_yaml_generation(self) -> None:
        """Verifies that generate_openrig_spec creates valid OpenRig specification."""
        yaml_spec = tmux_harness.generate_openrig_spec(
            project_id="fintech_core",
            project_name="Fintech Platform Core",
            workspace_path="/home/fox/orca/AISDO/workspaces/fintech_core"
        )
        self.assertIn("version: \"1.0\"", yaml_spec)
        self.assertIn("alex-dev", yaml_spec)
        self.assertIn("charlie-qa", yaml_spec)
        self.assertIn("bob-architect", yaml_spec)
        self.assertIn("tdd_loop", yaml_spec)
        self.assertIn("continuity:", yaml_spec)

    def test_05_fastapi_tmux_rest_endpoints(self) -> None:
        """Verifies REST API endpoints for tmux seats and OpenRig spec."""
        project_id = "tmux_api_" + uuid.uuid4().hex[:10]
        project_storage.save_project({
            "id": project_id,
            "name": "Tmux API",
            "idea": "non-private seat",
            "privacy_mode": False,
            "project_type": "enterprise",
        })
        self.addCleanup(lambda: project_storage.delete_project(project_id) if project_storage.get_project(project_id) else None)
        # 1. Get status
        st_res = self.client.get(f"/api/tmux/status?project_id={project_id}")
        self.assertEqual(st_res.status_code, 200)
        data = st_res.json()
        self.assertTrue(data.get("tmux_available"))
        self.assertEqual(len(data.get("seats", [])), 5)

        # 2. Start a seat
        start_res = self.client.post("/api/tmux/seats/start", json={
            "seat_id": "alex_dev",
            "project_id": project_id
        })
        self.assertEqual(start_res.status_code, 200)
        s_data = start_res.json()
        s_name = s_data["session_name"]
        self.assertTrue(s_data["success"])

        # 3. Send command to seat
        send_res = self.client.post(f"/api/tmux/seats/{s_name}/send", json={
            "command": "echo 'REST_API_VERIFIED'"
        })
        self.assertEqual(send_res.status_code, 200)

        # 4. Capture output
        out_res = self.client.get(f"/api/tmux/seats/{s_name}/output?lines=20")
        self.assertEqual(out_res.status_code, 200)
        self.assertIn("REST_API_VERIFIED", out_res.json().get("output", ""))

        # 5. Snapshot
        snap_res = self.client.post("/api/tmux/snapshot")
        self.assertEqual(snap_res.status_code, 200)
        self.assertGreaterEqual(snap_res.json().get("total_active_seats", 0), 1)

        # 6. OpenRig spec export
        spec_res = self.client.get(f"/api/openrig/spec?project_id={project_id}")
        self.assertEqual(spec_res.status_code, 200)
        self.assertIn("alex-dev", spec_res.text)

        # Cleanup created session
        del_res = self.client.delete(f"/api/tmux/seats/{s_name}")
        self.assertEqual(del_res.status_code, 200)


if __name__ == "__main__":
    unittest.main()
