"""Native Tmux Persistent Agent Harness for AISDO (OpenRig-inspired Architecture).

Manages persistent agent "seats" in background tmux sessions, enabling:
- Detached, long-running agent execution (survives SSH/terminal disconnects)
- Interactive terminal observation via `tmux attach -t <session>` or Web Dashboard
- Declarative OpenRig `rig.yaml` generation for mixed-harness team orchestration
- Live terminal pane buffer capture and snapshot-and-restore
"""
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from typing import Dict, Any, List, Optional


SESSION_PREFIX = "aisdo"

AGENT_SEAT_ROLES = {
    "alex_dev": {
        "slug": "alex_dev",
        "name": "Alex",
        "role": "Senior Developer",
        "default_harness": "antigravity",
        "description": "Code generation, Two-Agent TDD implementation, and Self-Healing."
    },
    "charlie_qa": {
        "slug": "charlie_qa",
        "name": "Charlie",
        "role": "QA Lead",
        "default_harness": "claude",
        "description": "Red-Phase unit tests, AST SAST scanning, and security audits."
    },
    "bob_architect": {
        "slug": "bob_architect",
        "name": "Bob",
        "role": "Principal Solution Architect",
        "default_harness": "claude",
        "description": "ADRs, System Component Flowcharts, DDL 3NF schemas, and API Contracts."
    },
    "alice_pm": {
        "slug": "alice_pm",
        "name": "Alice",
        "role": "Lead Product Manager",
        "default_harness": "claude",
        "description": "Intake Dossier, BDD PRD specifications, and Close & Learn dossier."
    },
    "david_ops": {
        "slug": "david_ops",
        "name": "David",
        "role": "DevOps Engineer",
        "default_harness": "codex",
        "description": "Artifact packaging, SHA-256 integrity hashing, and smoke tests."
    }
}


class TmuxAgentHarness:
    """Orchestrates persistent agent seats using native tmux multiplexer."""

    def __init__(self, prefix: str = SESSION_PREFIX):
        self.prefix = prefix
        self.tmux_bin = shutil.which("tmux") or "/usr/bin/tmux"

    def is_available(self) -> bool:
        """Returns True if tmux is installed and executable on the host."""
        if not self.tmux_bin:
            return False
        try:
            res = subprocess.run([self.tmux_bin, "-V"], capture_output=True, text=True, timeout=2)
            return res.returncode == 0
        except Exception:
            return False

    def build_session_name(self, seat_id: str, project_id: Optional[str] = None) -> str:
        clean_seat = re.sub(r"[^a-zA-Z0-9_\-]", "_", seat_id.strip().lower())
        if project_id and project_id.strip():
            clean_proj = re.sub(r"[^a-zA-Z0-9_\-]", "_", project_id.strip().lower())
            return f"{self.prefix}_{clean_proj}_{clean_seat}"
        return f"{self.prefix}_{clean_seat}"

    def session_exists(self, session_name: str) -> bool:
        if not self.is_available():
            return False
        res = subprocess.run(
            [self.tmux_bin, "has-session", "-t", session_name],
            capture_output=True,
            text=True
        )
        return res.returncode == 0

    def ensure_session(
        self,
        session_name: str,
        cwd: Optional[str] = None,
        env: Optional[Dict[str, str]] = None
    ) -> bool:
        """Ensures a detached tmux session exists with the specified working directory."""
        if not self.is_available():
            return False
        if self.session_exists(session_name):
            return True

        cmd = [self.tmux_bin, "new-session", "-d", "-s", session_name]
        if cwd and os.path.isdir(cwd):
            cmd.extend(["-c", cwd])

        proc_env = os.environ.copy()
        if env:
            proc_env.update(env)

        res = subprocess.run(cmd, env=proc_env, capture_output=True, text=True)
        return res.returncode == 0

    def send_keys(self, session_name: str, text: str, enter: bool = True) -> bool:
        """Sends keystrokes or commands into the designated tmux session pane."""
        if not self.is_available() or not self.session_exists(session_name):
            return False

        cmd = [self.tmux_bin, "send-keys", "-t", session_name, text]
        if enter:
            cmd.append("C-m")

        res = subprocess.run(cmd, capture_output=True, text=True)
        return res.returncode == 0

    def capture_pane(self, session_name: str, lines: int = 120) -> str:
        """Captures recent output lines from the tmux session's active pane buffer."""
        if not self.is_available() or not self.session_exists(session_name):
            return f"[Tmux] Session '{session_name}' is not currently running."

        cmd = [self.tmux_bin, "capture-pane", "-pt", session_name, "-S", f"-{lines}"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0:
            return res.stdout.rstrip()
        return f"[Tmux Error] Failed to capture pane: {res.stderr}"

    def kill_session(self, session_name: str) -> bool:
        if not self.is_available() or not self.session_exists(session_name):
            return False
        res = subprocess.run([self.tmux_bin, "kill-session", "-t", session_name], capture_output=True, text=True)
        return res.returncode == 0

    def kill_all_sessions(self) -> int:
        """Kills all active AISDO tmux sessions."""
        active = self.list_active_sessions()
        killed = 0
        for s in active:
            if self.kill_session(s["session_name"]):
                killed += 1
        return killed

    def list_active_sessions(self) -> List[Dict[str, Any]]:
        """Returns metadata for all running AISDO agent sessions."""
        if not self.is_available():
            return []

        # Query tmux for sessions formatted as name:created_timestamp:windows_count
        cmd = [self.tmux_bin, "list-sessions", "-F", "#{session_name}|#{session_created}|#{session_windows}"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            return []

        out = []
        for line in res.stdout.strip().splitlines():
            parts = line.split("|")
            if not parts or not parts[0].startswith(self.prefix):
                continue
            s_name = parts[0]
            created_ts = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else int(time.time())
            windows = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 1

            # Match seat role
            seat_info = None
            for slug, r in AGENT_SEAT_ROLES.items():
                if slug in s_name:
                    seat_info = r
                    break

            out.append({
                "session_name": s_name,
                "seat_slug": seat_info["slug"] if seat_info else "custom",
                "agent_name": seat_info["name"] if seat_info else s_name,
                "role": seat_info["role"] if seat_info else "Agent Seat",
                "harness": seat_info["default_harness"] if seat_info else "cli",
                "created_at": datetime.fromtimestamp(created_ts).isoformat(),
                "windows_count": windows,
                "attach_command": f"tmux attach -t {s_name}"
            })
        return out

    def get_seats_status(self, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns the full status matrix of all 5 standard agent seats."""
        active_map = {s["session_name"]: s for s in self.list_active_sessions()}
        result = []

        for slug, info in AGENT_SEAT_ROLES.items():
            expected_name = self.build_session_name(slug, project_id)
            is_active = expected_name in active_map
            active_data = active_map.get(expected_name, {})

            result.append({
                "seat_id": slug,
                "name": info["name"],
                "role": info["role"],
                "default_harness": info["default_harness"],
                "description": info["description"],
                "session_name": expected_name,
                "is_running": is_active,
                "created_at": active_data.get("created_at"),
                "attach_command": f"tmux attach -t {expected_name}"
            })
        return result

    def execute_in_seat(
        self,
        seat_id: str,
        command: str,
        cwd: Optional[str] = None,
        project_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Launches or injects a command into the persistent agent seat in tmux."""
        session_name = self.build_session_name(seat_id, project_id)
        self.ensure_session(session_name, cwd=cwd)
        success = self.send_keys(session_name, command, enter=True)
        return {
            "session_name": session_name,
            "seat_id": seat_id,
            "dispatched": success,
            "attach_command": f"tmux attach -t {session_name}",
            "timestamp": datetime.now().isoformat()
        }

    def delegate_mission_to_seat(
        self,
        seat_id: str,
        mission: Any,
        project_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Ensures the persistent agent seat is initialized in the target workspace/worktree,
        and broadcasts/logs the autonomous CLI mission into the seat pane buffer.
        """
        session_name = self.build_session_name(seat_id, project_id)
        ws = getattr(mission, "workspace_path", "")
        self.ensure_session(session_name, cwd=ws if ws and os.path.isdir(ws) else None)
        task_id = getattr(mission, "task_id", "TSK")
        task_title = getattr(mission, "task_title", "")
        mod_name = getattr(mission, "module_name", "")
        role = AGENT_SEAT_ROLES.get(seat_id, {}).get("name", seat_id)

        self.send_keys(session_name, "echo '=========================================================='", enter=True)
        self.send_keys(session_name, f"echo '[Agent Seat {role}] DELEGATED AUTONOMOUS MISSION: {task_id} ({mod_name})'", enter=True)
        self.send_keys(session_name, f"echo '[Workspace Path] {ws}'", enter=True)
        self.send_keys(session_name, f"echo '[Mission] {task_title}'", enter=True)
        self.send_keys(session_name, "echo '[Tool Execution] Autonomous Agent CLI operating directly on disk with self-healing...'", enter=True)
        self.send_keys(session_name, "echo '=========================================================='", enter=True)

        return {
            "session_name": session_name,
            "seat_id": seat_id,
            "workspace_path": ws,
            "dispatched": True,
            "attach_command": f"tmux attach -t {session_name}",
            "timestamp": datetime.now().isoformat()
        }

    def record_seat_completion(
        self,
        seat_id: str,
        task_id: str,
        success: bool,
        duration_ms: float = 0.0,
        project_id: Optional[str] = None
    ) -> None:
        session_name = self.build_session_name(seat_id, project_id)
        if self.session_exists(session_name):
            status_text = "PASSED & VERIFIED 100%" if success else "ATTENTION NEEDED"
            icon = "✅" if success else "⚠️"
            self.send_keys(session_name, f"echo '{icon} [{seat_id}] Task {task_id}: {status_text} ({duration_ms}ms)'", enter=True)


    def generate_openrig_spec(self, project_id: str, project_name: str = "", workspace_path: str = "") -> str:
        """Generates a declarative RigSpec (rig.yaml) compatible with OpenRig."""
        proj = project_id or "aisdo_project"
        p_name = project_name or proj
        ws = workspace_path or f"./workspaces/{proj}"

        return f"""# =============================================================================
# OpenRig Declarative Topology Specification (RigSpec)
# Generated automatically by AISDO Enterprise Platform v3.0
# =============================================================================
version: "1.0"
name: "{proj}"
description: "Multi-agent collaborative SDLC team for {p_name}"

workspace:
  root: "{ws}"

pods:
  - name: "sdlc-orchestration"
    description: "Core 9-stage software engineering pipeline pod"
    seats:
      - name: "alex-dev"
        role: "Senior Software Engineer"
        harness: "antigravity"
        description: "Two-Agent TDD, green-phase code generation, and self-healing"
        env:
          PYTHONUNBUFFERED: "1"
          AISDO_SEAT: "alex_dev"

      - name: "charlie-qa"
        role: "QA & Security Lead"
        harness: "claude-code"
        description: "Red-phase unit tests, AST SAST scanner, and security audit"
        env:
          AISDO_SEAT: "charlie_qa"

      - name: "bob-architect"
        role: "Principal Solution Architect"
        harness: "claude-code"
        description: "ADRs, component flowcharts, DDL 3NF schemas, and API contracts"

      - name: "alice-pm"
        role: "Product Manager"
        harness: "claude-code"
        description: "Intake dossier, BDD PRD specs, and Close & Learn review"

      - name: "david-ops"
        role: "DevOps Engineer"
        harness: "codex"
        description: "Artifact packaging, SHA-256 integrity, and smoke tests"

edges:
  - from: "alice-pm"
    to: "bob-architect"
    type: "handoff"
    condition: "gate_1_approved"

  - from: "bob-architect"
    to: "alex-dev"
    type: "handoff"
    condition: "gate_2_approved"

  - from: "charlie-qa"
    to: "alex-dev"
    type: "tdd_loop"
    description: "Maker-Checker red-phase test assertions handed to green-phase Alex"

  - from: "alex-dev"
    to: "charlie-qa"
    type: "verify_loop"
    description: "Source code handed to Charlie for unit test & AST SAST execution"

continuity:
  backend: "sqlite"
  snapshot_on_shutdown: true
  memory_bank: "dev_patterns"
"""

    def snapshot_seats(self) -> Dict[str, Any]:
        """Captures a snapshot of all active sessions and their terminal buffers."""
        active = self.list_active_sessions()
        snapshot_data = {
            "snapshot_id": f"snap_{int(time.time())}",
            "created_at": datetime.now().isoformat(),
            "total_active_seats": len(active),
            "seats": []
        }
        for s in active:
            s_name = s["session_name"]
            buf = self.capture_pane(s_name, lines=60)
            snapshot_data["seats"].append({
                **s,
                "terminal_tail": buf
            })
        return snapshot_data

    def broadcast_stage_event(
        self,
        stage_id: int,
        project_id: str,
        message: str,
        cwd: Optional[str] = None
    ) -> List[str]:
        """Broadcasts live progress notifications to the assigned Agent Tmux Seats for the stage."""
        if not self.is_available():
            return []

        stage_seat_map = {
            1: ["alice_pm"],
            2: ["alice_pm"],
            3: ["bob_architect"],
            4: ["alex_dev", "charlie_qa"],
            5: ["alex_dev", "charlie_qa"],
            6: ["charlie_qa"],
            7: ["david_ops"],
            8: ["david_ops"],
            9: ["alice_pm", "charlie_qa"]
        }
        seats = stage_seat_map.get(stage_id, ["alex_dev"])
        notified = []
        now_str = datetime.now().strftime("%H:%M:%S")

        for s in seats:
            s_name = self.build_session_name(s, project_id)
            self.ensure_session(s_name, cwd=cwd)
            # Send clean echo line to terminal
            clean_msg = message.replace('"', '\\"').replace("'", "\\'")
            self.send_keys(s_name, f'echo "[{now_str}][Stage 0{stage_id}] {clean_msg}"', enter=True)
            notified.append(s_name)

        return notified


tmux_harness = TmuxAgentHarness()
