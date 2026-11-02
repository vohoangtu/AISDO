import asyncio
from app.async_work import run_blocking_operation
import json
import os
import re
import sys
import tempfile
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, split_test_command
from app.process_env import agent_process_environment
from app.engines.process_runner import run_bounded_process
from app.command_runner import run_bounded_command
from app.filesystem_security import validate_agent_workspace_root
from app.system_binaries import find_trusted_agent_executable, is_trusted_agent_executable


class ClaudeCodeEngine(BaseComputeEngine):
    """Claude Code CLI Engine (referencing AgentPersona ClaudeCodeEngine)."""

    MIN_SECURE_CLI_VERSION = (2, 1, 257)

    HOST_CREDENTIAL_PATHS = (
        "~/.ssh", "~/.aws", "~/.gnupg", "~/.kube", "~/.azure", "~/.docker",
        "~/.terraform.d", "~/.pulumi", "~/.config/gcloud", "~/.config/gh/hosts.yml",
        "~/.config/pip", "~/.m2/settings.xml", "~/.gradle/gradle.properties",
        "~/.cargo/credentials.toml", "~/.bundle/config", "~/.gem/credentials",
        "~/.git-credentials", "~/.netrc", "~/.npmrc", "~/.pypirc",
        "~/.claude/.credentials.json", "~/.claude.json",
    )
    HOST_CREDENTIAL_ENV_VARS = (
        "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "GITHUB_TOKEN", "GH_TOKEN",
        "NPM_TOKEN", "HF_TOKEN", "HUGGINGFACE_HUB_TOKEN", "AZURE_CLIENT_SECRET",
    )

    def __init__(self, binary_path: Optional[str] = None):
        configured = binary_path or ""
        self.binary_path = (
            os.path.realpath(configured) if is_trusted_agent_executable(configured)
            else find_trusted_agent_executable("claude")
        )
        self._secure_cli_version_checked = False

    def engine_kind(self) -> EngineKind:
        return EngineKind.CLAUDE_CODE

    def is_available(self) -> bool:
        return is_trusted_agent_executable(self.binary_path)

    def _ensure_secure_cli_version(self) -> None:
        """Fail fast if the CLI predates enforced reads outside workspaces."""
        if self._secure_cli_version_checked:
            return
        result = run_bounded_command(
            [self.binary_path, "--version"],
            env={"PATH": os.defpath, "HOME": os.path.expanduser("~"), "LANG": "C"},
            timeout=5,
            max_output_bytes=4096,
        )
        version_text = (result.stdout + b"\n" + result.stderr).decode("utf-8", errors="replace")
        match = re.search(r"\b(\d+)\.(\d+)\.(\d+)\b", version_text)
        if result.returncode != 0 or not match:
            raise RuntimeError("Could not verify Claude CLI version; secure automation is disabled")
        version = tuple(int(part) for part in match.groups())
        if version < self.MIN_SECURE_CLI_VERSION:
            required = ".".join(str(part) for part in self.MIN_SECURE_CLI_VERSION)
            raise RuntimeError(
                f"Claude CLI {required} or newer is required for enforced workspace read isolation"
            )
        self._secure_cli_version_checked = True

    @staticmethod
    def _workspace_secret_denials(workspace: Optional[str]) -> list[str]:
        """Build OS sandbox read-deny globs scoped to this workspace."""
        if not workspace:
            return []
        root = os.path.realpath(workspace).rstrip(os.sep)
        patterns = (
            ".env*", ".npmrc", ".pypirc", ".netrc", ".git-credentials",
            ".gitconfig", ".yarnrc", ".yarnrc.yml", "auth.json", "settings.xml",
            "settings-security.xml", "gradle.properties", "pip.conf", "pip.ini", "nuget.config",
            "credentials.toml", "_auth", "_authtoken",
            "credentials", "credentials.*", "*credentials.json", "id_rsa", "id_dsa",
            "id_ecdsa", "id_ed25519", "id_ed25519_sk", "*.pem", "*.key",
            "*.p12", "*.pfx", "*.jks", "*.keystore", "*.tfstate",
            "*.tfstate.*", "*.tfvars", "*.auto.tfvars",
            "application_default_credentials.json", "credentials.tfrc.json",
            "credentials.db", "access_tokens.db", "hosts.yml", "hosts.yaml",
        )
        denied = []
        from app.sandbox import (
            SENSITIVE_WORKSPACE_DIRS,
            VERSION_CONTROL_DIRS,
            case_insensitive_glob_component,
            case_variants,
        )
        for directory in sorted(VERSION_CONTROL_DIRS):
            # Git object history can contain credentials even when the
            # corresponding working-tree path is denied. Keep shell Git from
            # reading either root or nested VCS metadata.
            for spelling in case_variants(directory):
                denied.extend((
                    os.path.join(root, spelling),
                    os.path.join(root, spelling, "**"),
                    os.path.join(root, "**", spelling),
                    os.path.join(root, "**", spelling, "**"),
                ))
        for pattern in patterns:
            # Include the workspace root itself and descendants. On Linux Claude
            # only expands wildcards after the first directory component, so
            # anchor the glob to the resolved workspace path.
            denied.extend((os.path.join(root, pattern), os.path.join(root, "**", pattern)))
        for directory in sorted(SENSITIVE_WORKSPACE_DIRS):
            pattern = case_insensitive_glob_component(directory)
            denied.extend((
                os.path.join(root, pattern),
                os.path.join(root, pattern, "**"),
                os.path.join(root, "**", pattern),
                os.path.join(root, "**", pattern, "**"),
            ))
        return denied

    @classmethod
    def _host_secret_paths(cls, workspace: str) -> list[str]:
        """Resolve host credential paths and include Claude's configured home."""
        paths = [os.path.expanduser(path) for path in cls.HOST_CREDENTIAL_PATHS]
        configured_dir = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
        if configured_dir:
            # Claude stores settings, session state, and plugins in this
            # directory. Deny the entire tree to tools while leaving the CLI
            # itself free to load the user's authentication before sandboxed
            # commands start.
            expanded_dir = os.path.expanduser(configured_dir)
            if not os.path.isabs(expanded_dir):
                expanded_dir = os.path.join(workspace, expanded_dir)
            config_dir = os.path.realpath(os.path.abspath(expanded_dir))
            home_dir = os.path.realpath(os.path.expanduser("~"))
            if config_dir not in {os.path.sep, home_dir}:
                paths.append(config_dir)
        return list(dict.fromkeys(paths))

    @classmethod
    def _automation_permission_args(cls, workspace: Optional[str] = None) -> list[str]:
        """Use an unattended strict sandbox and hide host/workspace credentials."""
        if not sys.platform.startswith(("linux", "darwin")):
            raise RuntimeError("Secure Claude Code automation requires Linux/WSL2 or macOS sandbox support")
        if not workspace:
            raise RuntimeError("Secure Claude Code automation requires an explicit workspace")
        args = ["--permission-mode", "auto"]
        from app.sandbox import APPLICATION_ROOT, APPLICATION_WORKSPACES

        workspace = validate_agent_workspace_root(
            workspace,
            application_root=APPLICATION_ROOT,
            workspaces_root=APPLICATION_WORKSPACES,
        )
        host_secret_paths = cls._host_secret_paths(workspace)
        strict_settings = {
            "sandbox": {
                "enabled": True,
                "allowUnsandboxedCommands": False,
                "failIfUnavailable": True,
                "filesystem": {
                    # Bash can otherwise read most of the host by default.
                    # Hide HOME at the OS sandbox layer, then reopen only the
                    # selected project; narrower workspace secret denies win.
                    "denyRead": ["~/"] + host_secret_paths + cls._workspace_secret_denials(workspace),
                    "allowRead": [workspace],
                },
                "credentials": {
                    "files": [{"path": path, "mode": "deny"} for path in host_secret_paths],
                    "envVars": [
                        {"name": name, "mode": "deny"}
                        for name in cls.HOST_CREDENTIAL_ENV_VARS
                    ],
                },
            },
            "permissions": {
                "blockReadsOutsideWorkingDirectories": True,
                "deny": [
                    "Read(**/.git)", "Read(**/.git/**)",
                    "Read(**/.hg)", "Read(**/.hg/**)",
                    "Read(**/.svn)", "Read(**/.svn/**)",
                    "Read(**/.bzr)", "Read(**/.bzr/**)",
                    "Read(**/.env*)", "Read(**/.npmrc)", "Read(**/.pypirc)",
                    "Read(**/.netrc)", "Read(**/.git-credentials)",
                    "Read(**/credentials)", "Read(**/credentials.*)",
                    "Read(**/*credentials.json)", "Read(**/id_rsa)",
                    "Read(**/id_dsa)", "Read(**/id_ecdsa)",
                    "Read(**/id_ed25519)", "Read(**/id_ed25519_sk)",
                    "Read(**/*.pem)", "Read(**/*.key)", "Read(**/*.p12)",
                    "Read(**/*.pfx)", "Read(**/*.jks)", "Read(**/*.keystore)",
                    "Read(**/.aws/**)", "Read(**/.ssh/**)", "Read(**/.gnupg/**)",
                    "Read(**/.kube/**)", "Read(**/.secrets/**)",
                    "Read(**/.credentials/**)", "Read(**/credentials/**)",
                    "Read(**/secrets/**)",
                    "Read(**/.docker/**)", "Read(**/.azure/**)",
                    "Read(**/.terraform/**)", "Read(**/.pulumi/**)",
                    "Read(**/.cargo/**)", "Read(**/.bundle/**)", "Read(**/.gem/**)",
                    "Read(**/*.tfstate)", "Read(**/*.tfstate.*)",
                    "Read(**/*.tfvars)", "Read(**/*.auto.tfvars)",
                    "Read(**/auth.json)", "Read(**/application_default_credentials.json)",
                    "Read(**/credentials.tfrc.json)", "Read(**/credentials.db)",
                    "Read(**/access_tokens.db)", "Read(**/settings.xml)",
                    "Read(**/settings-security.xml)", "Read(**/gradle.properties)",
                    "Read(**/credentials.toml)", "Read(**/_auth)", "Read(**/_authtoken)",
                    "Read(**/pip.conf)", "Read(**/pip.ini)", "Read(**/nuget.config)",
                    "Read(**/hosts.yml)", "Read(**/hosts.yaml)",
                ],
            },
        }
        from app.sandbox import (
            SENSITIVE_WORKSPACE_DIRS,
            VERSION_CONTROL_DIRS,
            case_insensitive_glob_component,
            case_variants,
        )
        for directory in VERSION_CONTROL_DIRS:
            for spelling in case_variants(directory):
                strict_settings["permissions"]["deny"].extend((
                    f"Read(**/{spelling})",
                    f"Read(**/{spelling}/**)",
                ))
        for directory in sorted(SENSITIVE_WORKSPACE_DIRS):
            spelling = case_insensitive_glob_component(directory)
            strict_settings["permissions"]["deny"].extend((
                f"Read(**/{spelling})",
                f"Read(**/{spelling}/**)",
            ))
        args.extend(["--settings", json.dumps(strict_settings, separators=(",", ":"))])
        return args

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        if not self.is_available():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.CLAUDE_CODE.value,
                error="Claude CLI binary not found on system path"
            )

        if input_data.system_context.strip():
            full_prompt = f"{input_data.system_context.strip()}\n\n{input_data.prompt_or_command.strip()}"
        else:
            full_prompt = input_data.prompt_or_command.strip()

        cwd = input_data.working_dir if input_data.working_dir and os.path.isdir(input_data.working_dir) else None
        scratch_workspace = None
        if cwd is None:
            # Generic LLM calls must not use the server's application CWD as
            # Claude's working directory and filesystem permission root.
            scratch_workspace = tempfile.TemporaryDirectory(prefix="aisdo-claude-")
            cwd = scratch_workspace.name
        proc = None
        try:
            self._ensure_secure_cli_version()
            cmd = [self.binary_path, "--bare", "-p", full_prompt, *self._automation_permission_args(cwd)]
            return_code, stdout, stderr = await run_bounded_process(
                cmd, cwd=cwd, env=agent_process_environment("claude"),
                timeout=float(input_data.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)

            out_text = stdout.decode("utf-8", errors="replace").strip()
            return EngineOutput(
                stdout_content=out_text,
                exit_code=return_code,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CLAUDE_CODE.value
            )
        except asyncio.TimeoutError:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CLAUDE_CODE.value,
                error=f"Claude CLI execution timed out after {input_data.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CLAUDE_CODE.value,
                error=f"Claude CLI execution error: {repr(e)}"
            )
        finally:
            if scratch_workspace is not None:
                scratch_workspace.cleanup()

    async def execute_workspace_agent(self, mission: "WorkspaceAgentMission") -> "WorkspaceAgentResult":
        """Autonomous tool-using Agent CLI execution directly inside target workspace/worktree via Claude Code."""
        from app.engines.base import WorkspaceAgentResult
        start_time = time.time()

        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                error=f"Claude CLI binary not found at '{self.binary_path}'"
            )

        role_name = "Alex (Senior Polyglot Developer)" if "dev" in mission.seat_role else "Charlie (QA Lead)"
        symbols_text = "\n".join([f"- {s}" for s in mission.symbols_required]) if mission.symbols_required else "N/A"
        leaf_name = mission.module_name.split("/")[-1]
        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        prompt = f"""You are {role_name}, operating as an autonomous software engineer directly inside the repository at `{mission.workspace_path}`.

### MISSION OBJECTIVE
- Task ID: {mission.task_id}
- Title: {mission.task_title}
- Module: `{mission.module_name}`
- Action: {mission.action_type}
- Tech Stack: {mission.tech_stack}
- Bounded Context: {mission.bounded_context}

### REQUIREMENTS & ACCEPTANCE CRITERIA
{mission.description}
Acceptance Criteria: {mission.acceptance_criteria}

### REQUIRED INTERFACE CONTRACTS & SYMBOLS
{symbols_text}

### AUTONOMOUS EXECUTION INSTRUCTIONS:
1. Use your tools to inspect the repository at `{mission.workspace_path}`.
2. Implement or update the production source code file at `{src_rel}`.
3. Author or update comprehensive unit tests at `{test_rel}`.
4. Execute the unit tests directly in your terminal: `{test_cmd}`.
5. If tests fail, diagnose tracebacks, edit code/tests using your tools, and re-run until ALL tests pass 100%.
6. Ensure no dangerous functions (`eval`, `exec`, `os.system`, `shell=True`) and no credentials are leaked.
7. Finish and report your completed work."""

        cwd = mission.workspace_path if os.path.isdir(mission.workspace_path) else None
        if cwd is None:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                error="Workspace is unavailable; refusing to run Claude without a project root.",
            )
        try:
            self._ensure_secure_cli_version()
            cmd = [self.binary_path, "--bare", "-p", prompt, *self._automation_permission_args(cwd)]
            return_code, stdout_bytes, stderr_bytes = await run_bounded_process(
                cmd, cwd=cwd, env=agent_process_environment("claude"),
                timeout=float(mission.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            output_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            src_file = os.path.join(mission.workspace_path, src_rel)
            test_file = os.path.join(mission.workspace_path, test_rel)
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

            if "not logged in" in output_text.lower() or "not logged in" in stderr_text.lower():
                return WorkspaceAgentResult(
                    success=False,
                    task_id=mission.task_id,
                    workspace_path=mission.workspace_path,
                    engine_used=EngineKind.CLAUDE_CODE.value,
                    seat_role=mission.seat_role,
                    duration_ms=duration_ms,
                    error="Claude CLI is not logged in. Please run /login or switch to Antigravity CLI."
                )

            return WorkspaceAgentResult(
                success=bool(has_files and test_passed),
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                source_file=src_file if os.path.exists(src_file) else "",
                test_file=test_file if os.path.exists(test_file) else "",
                test_passed=test_passed,
                test_output=test_log or output_text,
                exit_code=return_code,
                duration_ms=duration_ms,
                stdout_content=output_text,
                self_healed=("traceback" in output_text.lower() or "fix" in output_text.lower()),
                error=stderr_text if return_code != 0 and not has_files else None
            )

        except asyncio.TimeoutError:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Claude CLI workspace agent timed out after {mission.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CLAUDE_CODE.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Claude CLI workspace agent error: {repr(e)}"
            )

