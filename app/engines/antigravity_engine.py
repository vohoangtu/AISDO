import asyncio
from app.async_work import run_blocking_operation
import fnmatch
import json
import os
import re
import stat
import sys
import tempfile
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, split_test_command
from app.process_env import agent_process_environment
from app.engines.process_runner import run_bounded_process
from app.engines.gemini_key_proxy import (
    GeminiKeyProxy,
    protect_process_credentials_from_ptrace,
)
from app.engines.antigravity_outer_sandbox import antigravity_outer_sandbox
from app.filesystem_security import validate_agent_workspace_root
from app.system_binaries import (
    find_trusted_agent_executable,
    is_trusted_agent_executable,
    trusted_system_binary,
)


_MIN_AGY_VERSION = (1, 4, 4)
_VERSION_PATTERN = re.compile(r"\b(\d+)\.(\d+)\.(\d+)\b")


def _version_tuple(version_text: str) -> Optional[tuple[int, int, int]]:
    match = _VERSION_PATTERN.search(version_text)
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def _windows_terminal_sandbox_supported() -> bool:
    """Require Windows 11 24H2 plus the August 2026 sandbox prerequisites."""
    try:
        build = sys.getwindowsversion().build
        if build > 26200:
            return True
        if build not in (26100, 26200):
            return False
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
        ) as key:
            ubr, _ = winreg.QueryValueEx(key, "UBR")
        return int(ubr) >= 9168
    except (AttributeError, ImportError, OSError, TypeError, ValueError):
        return False


def _is_sensitive_workspace_name(name: str) -> bool:
    from app.sandbox import SENSITIVE_WORKSPACE_PATTERNS

    lowered = name.lower()
    return any(fnmatch.fnmatchcase(lowered, pattern) for pattern in SENSITIVE_WORKSPACE_PATTERNS)


def _path_contains_workspace_secret(root: str, path: str) -> bool:
    from app.sandbox import SENSITIVE_WORKSPACE_DIRS

    try:
        relative = os.path.relpath(path, root)
    except ValueError:
        return True
    parts = relative.split(os.sep)
    return any(
        part.lower() in SENSITIVE_WORKSPACE_DIRS or _is_sensitive_workspace_name(part)
        for part in parts
    )


def resolve_agy_binary(override_path: Optional[str] = None) -> str:
    if override_path and is_trusted_agent_executable(override_path.strip()):
        return os.path.realpath(override_path.strip())

    env_bin = os.getenv("ANTIGRAVITY_BIN") or os.getenv("AGY_BIN")
    if env_bin and is_trusted_agent_executable(env_bin.strip()):
        return os.path.realpath(env_bin.strip())

    found = find_trusted_agent_executable("agy")
    if found:
        return found

    # Windows candidate
    local_app_data = os.getenv("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
    win_cand = os.path.join(local_app_data, "agy", "bin", "agy.EXE")
    if is_trusted_agent_executable(win_cand):
        return os.path.realpath(win_cand)

    # Linux/Mac candidate
    home = os.path.expanduser("~")
    unix_cand = os.path.join(home, ".local", "bin", "agy")
    if is_trusted_agent_executable(unix_cand):
        return os.path.realpath(unix_cand)

    return "agy"


class AntigravityEngine(BaseComputeEngine):
    """Native Antigravity Engine (referencing AgentPersona AntigravityEngine).
    Executes agy CLI with NDJSON stream parsing for zero-external-dependency local AI.
    """

    def __init__(self, binary_path: Optional[str] = None, default_model: Optional[str] = None):
        self.binary_path = resolve_agy_binary(binary_path)
        self.default_model = default_model

    async def _sandbox_preflight_error(self) -> Optional[str]:
        """Fail before a headless run if the CLI or native containment is unavailable."""
        if sys.platform == "win32" and not _windows_terminal_sandbox_supported():
            return (
                "Antigravity unattended execution requires Windows 11 24H2 or later "
                "with the August 2026 sandbox update (build 26100.9168 or later)."
            )
        if sys.platform == "darwin":
            try:
                trusted_system_binary("sandbox-exec")
            except (OSError, RuntimeError, ValueError):
                return "Antigravity unattended execution requires the protected macOS sandbox-exec utility."

        try:
            code, stdout, stderr = await run_bounded_process(
                [self.binary_path, "--version"],
                cwd=None,
                env=agent_process_environment("orca"),
                timeout=5,
                max_output_bytes=4096,
            )
        except Exception as exc:
            return f"Could not verify the Antigravity CLI sandbox version: {exc}"
        version = _version_tuple((stdout + b"\n" + stderr).decode("utf-8", errors="replace"))
        if code != 0 or version is None:
            return "Could not determine a valid Antigravity CLI version for sandboxed execution."
        if version < _MIN_AGY_VERSION:
            return (
                "Antigravity unattended sandboxing requires CLI version 1.4.4 or later; "
                f"found {'.'.join(map(str, version))}."
            )
        return None

    def engine_kind(self) -> EngineKind:
        return EngineKind.ANTIGRAVITY

    @staticmethod
    async def _run_agy_process(command: list[str], cwd: Optional[str], timeout: float):
        """Keep the provider key in AISDO and give agy a short-lived relay key."""
        if not sys.platform.startswith("linux"):
            return -1, b"", (
                b"Isolated Antigravity execution currently requires Linux; "
                b"refusing to run the CLI without the host sandbox."
            )
        env = agent_process_environment("antigravity")
        provider_key = env.pop("GEMINI_API_KEY", "")
        if not provider_key:
            return -1, b"", (
                b"Isolated Antigravity execution requires GEMINI_API_KEY; "
                b"refusing to run the CLI outside the host sandbox."
            )
        protect_process_credentials_from_ptrace()
        relay_proxy = GeminiKeyProxy(provider_key, upstream_timeout=timeout)
        provider_key = ""
        with relay_proxy as relay:
            env["GEMINI_API_KEY"] = relay.client_key
            env["GOOGLE_GEMINI_BASE_URL"] = relay.base_url
            if relay.egress_ca_bundle_path and relay.egress_ca_cert_path:
                for variable in (
                    "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
                    "PIP_CERT", "NPM_CONFIG_CAFILE", "GIT_SSL_CAINFO",
                ):
                    env[variable] = relay.egress_ca_bundle_path
                env["NODE_EXTRA_CA_CERTS"] = relay.egress_ca_cert_path
            try:
                with antigravity_outer_sandbox(
                    command, workspace=cwd, env=env,
                    gemini_relay_socket=relay.socket_path,
                    egress_ca_bundle=relay.egress_ca_bundle_path,
                    egress_ca_cert=relay.egress_ca_cert_path,
                ) as (
                    sandbox_command, sandbox_env, pass_fds
                ):
                    return await run_bounded_process(
                        sandbox_command,
                        cwd="/",
                        env=sandbox_env,
                        timeout=timeout,
                        pass_fds=pass_fds,
                    )
            finally:
                env["GEMINI_API_KEY"] = ""
                env["GOOGLE_GEMINI_BASE_URL"] = ""

    def is_available(self) -> bool:
        return is_trusted_agent_executable(self.binary_path)

    @staticmethod
    def _workspace_secret_denials(workspace: Optional[str]) -> list[str]:
        """Return exact sensitive workspace paths for Antigravity's OS sandbox."""
        if not workspace:
            return []
        from app.sandbox import (
            APPLICATION_ROOT,
            APPLICATION_WORKSPACES,
            MAX_WORKSPACE_MASK_ENTRIES,
            MAX_WORKSPACE_MASKS,
            SAFE_ENV_EXAMPLES,
            SENSITIVE_WORKSPACE_DIRS,
            VERSION_CONTROL_DIRS,
        )

        root = validate_agent_workspace_root(
            workspace,
            application_root=APPLICATION_ROOT,
            workspaces_root=APPLICATION_WORKSPACES,
        )
        root_device = os.stat(root, follow_symlinks=False).st_dev
        denied = []
        pending = [(root, root, frozenset({root}))]
        seen = 0
        while pending:
            visible_directory, physical_directory, ancestors = pending.pop()
            with os.scandir(physical_directory) as entries:
                for entry in entries:
                    seen += 1
                    if seen > MAX_WORKSPACE_MASK_ENTRIES:
                        raise ValueError("Workspace too large to inspect for credential paths")
                    name = entry.name.lower()
                    entry_stat = entry.stat(follow_symlinks=False)
                    visible_path = os.path.join(visible_directory, entry.name)
                    physical_path = entry.path
                    is_symlink = stat.S_ISLNK(entry_stat.st_mode)
                    if is_symlink:
                        if name in VERSION_CONTROL_DIRS:
                            raise ValueError("Workspace VCS metadata must not be a symlink")
                        target = os.path.realpath(physical_path)
                        try:
                            if os.path.commonpath((root, target)) != root:
                                raise ValueError("Workspace contains a symlink that escapes its root")
                            target_stat = os.stat(physical_path, follow_symlinks=True)
                        except (OSError, ValueError) as exc:
                            raise ValueError("Workspace contains an unsafe symlink") from exc
                        if target_stat.st_dev != root_device:
                            raise ValueError("Workspace symlink crosses a mounted filesystem")
                        if stat.S_ISDIR(target_stat.st_mode):
                            if (name in SENSITIVE_WORKSPACE_DIRS
                                    or _path_contains_workspace_secret(root, target)):
                                denied.append(visible_path)
                            elif target in ancestors:
                                raise ValueError("Workspace contains a symlink cycle")
                            else:
                                pending.append((visible_path, target, ancestors | {target}))
                        elif stat.S_ISREG(target_stat.st_mode):
                            if target_stat.st_nlink > 1:
                                raise ValueError("Workspace contains a hard-linked file")
                            if (name in SAFE_ENV_EXAMPLES
                                    and not _path_contains_workspace_secret(root, target)):
                                continue
                            if (_is_sensitive_workspace_name(name)
                                    or _path_contains_workspace_secret(root, target)):
                                denied.append(visible_path)
                        else:
                            raise ValueError("Workspace contains a special filesystem symlink")
                    elif entry_stat.st_dev != root_device:
                        raise ValueError("Workspace contains a mounted filesystem")
                    elif stat.S_ISDIR(entry_stat.st_mode):
                        if name in VERSION_CONTROL_DIRS or name in SENSITIVE_WORKSPACE_DIRS:
                            denied.append(visible_path)
                        else:
                            pending.append((visible_path, physical_path, ancestors | {physical_path}))
                    elif stat.S_ISREG(entry_stat.st_mode):
                        if entry_stat.st_nlink > 1:
                            raise ValueError("Workspace contains a hard-linked file")
                        if name in VERSION_CONTROL_DIRS:
                            denied.append(visible_path)
                        elif name in SAFE_ENV_EXAMPLES:
                            continue
                        elif _is_sensitive_workspace_name(name):
                            denied.append(visible_path)
                    else:
                        raise ValueError("Workspace contains a special filesystem entry")

                    if len(denied) > MAX_WORKSPACE_MASKS:
                        raise ValueError("Too many credential paths to deny safely")

        normalized = []
        for path in denied:
            # These strings are parsed as Antigravity's action(target) rules.
            # Refuse names that could alter the rule syntax or glob matching.
            if any(char in path for char in '()"\'\\\r\n,*?[]{}'):
                raise ValueError("Credential path cannot be represented safely in Antigravity permissions")
            normalized.append(path.replace("\\", "/"))
        return normalized

    @classmethod
    def _security_settings_args(
        cls, workspace: Optional[str], *, deny_unsandboxed: bool = True
    ) -> list[str]:
        paths = cls._workspace_secret_denials(workspace)
        denied_rules = [f"read_file({path})" for path in paths]
        if deny_unsandboxed:
            denied_rules.insert(0, "unsandboxed(*)")
        # Linux API-key runs have a stronger AISDO-owned outer boundary. Allow
        # terminal commands there so a missing nested namespace cannot leave a
        # headless CLI waiting for approval; the command still cannot leave bwrap.
        allowed_rules = [] if deny_unsandboxed else ["command(*)", "unsandboxed(*)"]
        return ["--settings", json.dumps({
            "allowNonWorkspaceAccess": False,
            "trustedWorkspaces": [os.path.realpath(workspace)] if workspace else [],
            "enableTerminalSandbox": True,
            "toolPermission": "proceed-in-sandbox",
            "permissions": {"allow": allowed_rules, "deny": denied_rules},
        }, separators=(",", ":"))]

    @staticmethod
    def _deny_unsandboxed_commands() -> bool:
        # Linux API-key runs have an additional AISDO-owned bubblewrap boundary
        # around the whole CLI. Other modes/platforms stay inside Antigravity's
        # own terminal sandbox and fail blocked commands immediately.
        return not (
            sys.platform.startswith("linux")
            and bool(agent_process_environment("antigravity").get("GEMINI_API_KEY"))
        )

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        resolved_bin = self.binary_path
        if not self.is_available():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Antigravity CLI (agy) not found at '{resolved_bin}'"
            )

        preflight_error = await self._sandbox_preflight_error()
        if preflight_error:
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=round((time.time() - start_time) * 1000, 1),
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=preflight_error,
            )

        # Merge system_context and prompt_or_command following AgentPersona
        if input_data.system_context.strip():
            full_prompt = f"[INSTRUCTION]\n{input_data.system_context.strip()}\n\n[USER INPUT]\n{input_data.prompt_or_command.strip()}"
        else:
            full_prompt = input_data.prompt_or_command.strip()

        cwd = input_data.working_dir if input_data.working_dir and os.path.isdir(input_data.working_dir) else None
        scratch_workspace = None
        if cwd is None:
            # Generic prompts must not inherit the AISDO server's application
            # directory as Antigravity's active workspace.
            scratch_workspace = tempfile.TemporaryDirectory(prefix="aisdo-agy-")
            cwd = scratch_workspace.name
        try:
            security_args = self._security_settings_args(
                cwd, deny_unsandboxed=self._deny_unsandboxed_commands()
            )
        except Exception as exc:
            if scratch_workspace is not None:
                scratch_workspace.cleanup()
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Unable to enforce workspace credential read restrictions: {exc}",
            )
        cmd = [
            resolved_bin,
            "-p", full_prompt,
            "--output-format", "text",
            "--sandbox",
            *security_args,
            "--disable-slash-commands"
        ]
        target_model = (input_data.model or self.default_model or "").strip()
        if not target_model or target_model == "auto":
            target_model = "gemini-3.8-flash-low"
        cmd.extend(["--model", target_model])

        try:
            return_code, stdout_bytes, stderr_bytes = await self._run_agy_process(
                cmd, cwd=cwd, timeout=float(input_data.timeout_seconds)
            )

            duration_ms = round((time.time() - start_time) * 1000, 1)
            output_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()
            err_msg = stderr_text if return_code != 0 and not output_text else None

            return EngineOutput(
                stdout_content=output_text,
                exit_code=return_code,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ANTIGRAVITY.value,
                model_used=target_model or "agy-default",
                error=err_msg
            )

        except asyncio.TimeoutError:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Antigravity CLI execution timed out after {input_data.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.ANTIGRAVITY.value,
                error=f"Antigravity CLI error: {repr(e)}"
            )
        finally:
            if scratch_workspace is not None:
                scratch_workspace.cleanup()

    async def execute_workspace_agent(self, mission: "WorkspaceAgentMission") -> "WorkspaceAgentResult":
        """Autonomous tool-using Agent CLI execution directly inside target workspace/worktree."""
        from app.engines.base import WorkspaceAgentResult
        start_time = time.time()
        resolved_bin = self.binary_path

        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                error=f"Antigravity CLI (agy) not found at '{resolved_bin}'"
            )

        preflight_error = await self._sandbox_preflight_error()
        if preflight_error:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                error=preflight_error,
            )

        role_name = "Alex (Senior Polyglot Developer)" if "dev" in mission.seat_role else "Charlie (QA Lead)"
        symbols_text = "\n".join([f"- {s}" for s in mission.symbols_required]) if mission.symbols_required else "N/A"
        leaf_name = mission.module_name.split("/")[-1]
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"

        autonomous_prompt = f"""You are {role_name}, operating as an autonomous tool-using software engineer directly inside the repository at `{mission.workspace_path}`.

### MISSION OBJECTIVE
- Task ID: {mission.task_id}
- Title: {mission.task_title}
- Module: `{mission.module_name}`
- Action: {mission.action_type}
- Tech Stack: {mission.tech_stack}
- Bounded Context: {mission.bounded_context}
- Dependencies: {mission.depends_on or 'None'}

### REQUIREMENTS & ACCEPTANCE CRITERIA
{mission.description}
Acceptance Criteria: {mission.acceptance_criteria}

### REQUIRED INTERFACE CONTRACTS & SYMBOLS
{symbols_text}

{f"### EXTRA CONTEXT & REUSABLE MEMORY\n{mission.extra_context}" if mission.extra_context else ""}

### AUTONOMOUS WORKSPACE INSTRUCTIONS:
1. Examine the repository files, structure, and dependencies in `{mission.workspace_path}` using your tools.
2. Implement or update the production source code file for `{mission.module_name}` at `{src_rel}`.
3. Author or update comprehensive unit tests at `{test_rel}` covering happy path, validation boundaries, and edge cases.
4. Execute the unit tests directly in your terminal using: `{test_cmd}`.
5. If tests fail, analyze the error traceback, inspect the code, make the necessary edits using your file tools, and re-run until ALL tests pass 100%.
6. Verify no dangerous functions (`eval`, `exec`, `os.system`, `shell=True`) and no hardcoded secret keys are present.
7. Finish and report your completed implementation."""

        cwd = mission.workspace_path if os.path.isdir(mission.workspace_path) else None
        if cwd is None:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                error="Workspace is unavailable; refusing to run Antigravity without a project root.",
            )
        try:
            security_args = self._security_settings_args(
                cwd, deny_unsandboxed=self._deny_unsandboxed_commands()
            )
        except Exception as exc:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                error=f"Unable to enforce workspace credential read restrictions: {exc}",
            )
        cmd = [
            resolved_bin,
            "-p", autonomous_prompt,
            "--sandbox",
            *security_args,
        ]
        target_model = (mission.model or self.default_model or "").strip()
        if not target_model or target_model == "auto":
            target_model = "gemini-3.8-flash-low"
        cmd.extend(["--model", target_model])

        try:
            return_code, stdout_bytes, stderr_bytes = await self._run_agy_process(
                cmd, cwd=cwd, timeout=float(mission.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            output_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            # Determine expected files on disk
            src_file = os.path.join(mission.workspace_path, src_rel)
            test_file = os.path.join(mission.workspace_path, test_rel)

            # Check if files exist and run independent test verification
            has_files = os.path.exists(src_file) or os.path.exists(test_file)
            test_passed = False
            test_log = ""
            if os.path.exists(test_file):
                try:
                    test_env = os.environ.copy()
                    test_env["PYTHONPATH"] = mission.workspace_path
                    from app.sandbox import run_workspace_command
                    test_proc = await run_blocking_operation(run_workspace_command,
                        split_test_command(test_cmd),
                        mission.workspace_path,
                        env=test_env,
                        timeout=30
                    )
                    test_passed = (test_proc.returncode == 0)
                    test_log = test_proc.stdout + "\n" + test_proc.stderr
                except Exception as te:
                    test_log = str(te)

            self_healed = ("self-heal" in output_text.lower() or "traceback" in output_text.lower() or "fix" in output_text.lower())

            return WorkspaceAgentResult(
                success=bool(has_files and test_passed),
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                source_file=src_file if os.path.exists(src_file) else "",
                test_file=test_file if os.path.exists(test_file) else "",
                test_passed=test_passed,
                test_output=test_log or output_text,
                exit_code=return_code,
                duration_ms=duration_ms,
                stdout_content=output_text,
                self_healed=self_healed,
                error=stderr_text if return_code != 0 and not has_files else None
            )

        except asyncio.TimeoutError:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Antigravity workspace agent timed out after {mission.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.ANTIGRAVITY.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Antigravity workspace agent error: {repr(e)}"
            )

