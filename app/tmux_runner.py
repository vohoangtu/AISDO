"""Native Tmux Persistent Agent Harness for AISDO (OpenRig-inspired Architecture).

Manages persistent agent "seats" in background tmux sessions, enabling:
- Detached, long-running agent execution (survives SSH/terminal disconnects)
- Interactive terminal observation via `tmux attach -t <session>` or Web Dashboard
- Declarative OpenRig `rig.yaml` generation for mixed-harness team orchestration
- Live terminal pane buffer capture and snapshot-and-restore
"""
import os
import json
import re
import shlex
import subprocess
import time
import unicodedata
from datetime import datetime
from typing import Dict, Any, List, Optional
from app.process_env import BASE_ENV_KEYS, agent_process_environment
from app.command_runner import CommandOutputLimitExceeded, run_bounded_command
from app.system_binaries import trusted_system_binary


SESSION_PREFIX = "aisdo"
MAX_TMUX_INPUT_BYTES = 40_000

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
        try:
            self.tmux_bin = trusted_system_binary("tmux")
        except (OSError, RuntimeError, ValueError):
            self.tmux_bin = ""

    def is_managed_session_name(self, session_name: str) -> bool:
        return bool(
            isinstance(session_name, str)
            and re.fullmatch(rf"{re.escape(self.prefix)}_[A-Za-z0-9_-]+", session_name)
        )

    def is_available(self) -> bool:
        """Returns True if tmux is installed and executable on the host."""
        if not self.tmux_bin:
            return False
        try:
            res = run_bounded_command(self._tmux_command("-V"), text=True, timeout=2)
            return res.returncode == 0
        except Exception:
            return False

    def _tmux_command(self, *args: str) -> List[str]:
        """Run tmux without loading user configuration or its startup hooks."""
        if not self.tmux_bin:
            raise RuntimeError("A protected tmux executable is unavailable")
        return [self.tmux_bin, "-f", os.devnull, *args]

    @staticmethod
    def _project_allows_external_seats(project_id: Optional[str]) -> bool:
        """Fail closed unless a project explicitly permits persistent external seats."""
        if not project_id:
            return True
        try:
            from app.storage import project_storage
            return project_storage.get_project_privacy_mode(project_id) is False
        except Exception:
            return False

    def send_project_status_line(
        self, seat_id: str, project_id: Optional[str], text: str
    ) -> bool:
        """Write project-scoped status only when persisted policy permits tmux."""
        if not self._project_allows_external_seats(project_id):
            return False
        return self.send_status_line(self.build_session_name(seat_id, project_id), text)

    def build_session_name(self, seat_id: str, project_id: Optional[str] = None) -> str:
        clean_seat = re.sub(r"[^a-zA-Z0-9_\-]", "_", seat_id.strip().lower())
        if project_id and project_id.strip():
            # Project IDs are case-sensitive SQLite/filesystem keys. Preserve
            # their case in session names so IDs such as "Fox" and "fox" do
            # not share a persistent external-agent terminal.
            clean_proj = re.sub(r"[^a-zA-Z0-9_\-]", "_", project_id.strip())
            return f"{self.prefix}_{clean_proj}_{clean_seat}"
        return f"{self.prefix}_{clean_seat}"

    def session_exists(self, session_name: str) -> bool:
        if not self.is_managed_session_name(session_name) or not self.is_available():
            return False
        try:
            res = run_bounded_command(
                self._tmux_command("has-session", "-t", session_name),
                text=True,
                timeout=5
            )
        except (OSError, subprocess.TimeoutExpired, CommandOutputLimitExceeded):
            return False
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

        source_env = {**os.environ, **(env or {})}
        proc_env = agent_process_environment("tmux", source_env)
        proc_env.setdefault("TERM", "xterm-256color")
        unsafe_names = set()
        try:
            global_env = run_bounded_command(
                self._tmux_command("show-environment", "-g"),
                text=True, timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired, CommandOutputLimitExceeded):
            return False
        if global_env.returncode != 0:
            self.last_error = (global_env.stderr or global_env.stdout or "").strip()
        if global_env.returncode == 0:
            for line in global_env.stdout.splitlines():
                name = line[1:].split("=", 1)[0] if line.startswith("-") else line.split("=", 1)[0]
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) and name not in BASE_ENV_KEYS:
                    unsafe_names.add(name)

        cmd = self._tmux_command("new-session", "-d", "-s", session_name)
        # A pre-existing tmux server can contribute its global environment to
        # new sessions, independently of the sanitized client environment.
        for name in sorted(unsafe_names):
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
                cmd.extend(["-e", f"{name}="])
        for name, value in proc_env.items():
            cmd.extend(["-e", f"{name}={value}"])
        if cwd and os.path.isdir(cwd):
            cmd.extend(["-c", cwd])

        try:
            res = run_bounded_command(cmd, env=proc_env, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired, CommandOutputLimitExceeded) as exc:
            self.last_error = str(exc)
            return False
        self.last_error = (res.stderr or res.stdout or "").strip()
        return res.returncode == 0

    def send_keys(self, session_name: str, text: str, enter: bool = True) -> bool:
        """Sends keystrokes or commands into the designated tmux session pane."""
        if not isinstance(text, str) or len(text.encode("utf-8", errors="replace")) > MAX_TMUX_INPUT_BYTES:
            return False
        if not self.is_managed_session_name(session_name) or not self.is_available() or not self.session_exists(session_name):
            return False

        cmd = self._tmux_command("send-keys", "-t", session_name, text)
        if enter:
            cmd.append("C-m")

        try:
            res = run_bounded_command(cmd, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired, CommandOutputLimitExceeded):
            return False
        return res.returncode == 0

    def send_status_line(self, session_name: str, text: str) -> bool:
        """Print untrusted status text without interpolating it into shell syntax."""
        if not isinstance(text, str):
            return False
        clean_text = "".join(
            " " if unicodedata.category(char) == "Cc" else char
            for char in text
        )
        shell_command = f"printf '%s\\n' {shlex.quote(clean_text)}"
        return self.send_keys(session_name, shell_command, enter=True)

    def capture_pane(self, session_name: str, lines: int = 120) -> str:
        """Captures recent output lines from the tmux session's active pane buffer."""
        if not self.is_managed_session_name(session_name):
            return "[Tmux] Session name is outside the AISDO namespace."
        lines = max(1, min(int(lines), 1000))
        if not self.is_available() or not self.session_exists(session_name):
            return f"[Tmux] Session '{session_name}' is not currently running."

        cmd = self._tmux_command("capture-pane", "-pt", session_name, "-S", f"-{lines}")
        try:
            res = run_bounded_command(
                cmd, text=True, encoding="utf-8", errors="replace",
                timeout=10, max_output_bytes=1_000_000,
            )
        except CommandOutputLimitExceeded:
            return "[Tmux] Pane output exceeded the 1 MB display limit."
        except (OSError, subprocess.TimeoutExpired):
            return "[Tmux Error] Pane capture did not complete safely."
        if res.returncode == 0:
            return res.stdout.rstrip()
        return f"[Tmux Error] Failed to capture pane: {res.stderr}"

    def kill_session(self, session_name: str) -> bool:
        if not self.is_managed_session_name(session_name) or not self.is_available() or not self.session_exists(session_name):
            return False
        try:
            res = run_bounded_command(
                self._tmux_command("kill-session", "-t", session_name), text=True, timeout=10
            )
        except (OSError, subprocess.TimeoutExpired, CommandOutputLimitExceeded):
            return False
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
        cmd = self._tmux_command(
            "list-sessions", "-F", "#{session_name}|#{session_created}|#{session_windows}"
        )
        try:
            res = run_bounded_command(cmd, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired, CommandOutputLimitExceeded):
            return []
        if res.returncode != 0:
            return []

        out = []
        for line in res.stdout.strip().splitlines():
            parts = line.split("|")
            if not parts or not self.is_managed_session_name(parts[0]):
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
        if not self._project_allows_external_seats(project_id):
            return {
                "session_name": session_name,
                "seat_id": seat_id,
                "dispatched": False,
                "error": "Persistent external seats are disabled by project privacy policy.",
            }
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
        if not self._project_allows_external_seats(project_id):
            return {
                "session_name": self.build_session_name(seat_id, project_id),
                "seat_id": seat_id,
                "workspace_path": "",
                "dispatched": False,
                "error": "Persistent external seats are disabled by project privacy policy.",
            }
        session_name = self.build_session_name(seat_id, project_id)
        ws = getattr(mission, "workspace_path", "")
        self.ensure_session(session_name, cwd=ws if ws and os.path.isdir(ws) else None)
        task_id = getattr(mission, "task_id", "TSK")
        task_title = getattr(mission, "task_title", "")
        mod_name = getattr(mission, "module_name", "")
        role = AGENT_SEAT_ROLES.get(seat_id, {}).get("name", seat_id)

        self.send_status_line(session_name, "==========================================================")
        self.send_status_line(
            session_name,
            f"[Agent Seat {role}] DELEGATED AUTONOMOUS MISSION: {task_id} ({mod_name})",
        )
        self.send_status_line(session_name, f"[Workspace Path] {ws}")
        self.send_status_line(session_name, f"[Mission] {task_title}")
        self.send_status_line(
            session_name,
            "[Tool Execution] Autonomous Agent CLI operating directly on disk with self-healing...",
        )
        self.send_status_line(session_name, "==========================================================")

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
        if not self._project_allows_external_seats(project_id):
            return
        session_name = self.build_session_name(seat_id, project_id)
        if self.session_exists(session_name):
            status_text = "PASSED & VERIFIED 100%" if success else "ATTENTION NEEDED"
            icon = "✅" if success else "⚠️"
            self.send_status_line(
                session_name,
                f"{icon} [{seat_id}] Task {task_id}: {status_text} ({duration_ms}ms)",
            )


    def generate_openrig_spec(self, project_id: str, project_name: str = "", workspace_path: str = "") -> str:
        """Generates a declarative RigSpec (rig.yaml) compatible with OpenRig."""
        proj = project_id or "aisdo_project"
        p_name = project_name or proj
        ws = workspace_path or f"./workspaces/{proj}"
        yaml_proj = json.dumps(proj, ensure_ascii=False)
        yaml_workspace = json.dumps(ws, ensure_ascii=False)

        return f"""# =============================================================================
# OpenRig Declarative Topology Specification (RigSpec)
# Generated automatically by AISDO Enterprise Platform v3.0
# =============================================================================
version: "1.0"
name: {yaml_proj}
description: {json.dumps(f"Multi-agent collaborative SDLC team for {p_name}", ensure_ascii=False)}

workspace:
  root: {yaml_workspace}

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

    def snapshot_seats(self, active_sessions: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Captures a snapshot of all active sessions and their terminal buffers."""
        active = self.list_active_sessions() if active_sessions is None else active_sessions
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
        if not self._project_allows_external_seats(project_id) or not self.is_available():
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
            self.send_status_line(s_name, f"[{now_str}][Stage 0{stage_id}] {message}")
            notified.append(s_name)

        return notified


tmux_harness = TmuxAgentHarness()
