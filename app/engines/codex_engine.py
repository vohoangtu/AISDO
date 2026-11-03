import asyncio
from app.async_work import run_blocking_operation
import errno
import json
import os
import stat
import tempfile
import time
from typing import Optional

from app.engines.base import BaseComputeEngine, EngineInput, EngineOutput, EngineKind, WorkspaceAgentMission, WorkspaceAgentResult, split_test_command
from app.process_env import agent_process_environment
from app.engines.process_runner import run_bounded_process
from app.filesystem_security import validate_agent_workspace_root
from app.system_binaries import find_trusted_agent_executable, is_trusted_agent_executable


def resolve_codex_binary(override_path: Optional[str] = None) -> str:
    if override_path and override_path.strip() and is_trusted_agent_executable(override_path.strip()):
        return os.path.realpath(override_path.strip())
    env_bin = os.getenv("CODEX_BIN")
    if env_bin and is_trusted_agent_executable(env_bin.strip()):
        return os.path.realpath(env_bin.strip())
    cand = os.path.expanduser("~/.local/share/mise/installs/codex/latest/bin/codex")
    if is_trusted_agent_executable(cand):
        return os.path.realpath(cand)
    found = find_trusted_agent_executable("codex")
    if found:
        return found
    return "codex"


MAX_CODEX_AUTH_BYTES = 1_048_576


def _source_codex_auth_path() -> str:
    codex_home = os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")
    return os.path.join(os.path.abspath(os.path.expanduser(codex_home)), "auth.json")


def _read_codex_auth() -> Optional[bytes]:
    """Read only a private, regular Codex auth file; never follow user supplied links."""
    auth_path = _source_codex_auth_path()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(auth_path, flags)
    except FileNotFoundError:
        return None
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError("Codex auth.json must not be a symlink") from exc
        raise
    with os.fdopen(fd, "rb") as auth_file:
        info = os.fstat(auth_file.fileno())
        current_uid = os.geteuid() if hasattr(os, "geteuid") else info.st_uid
        insecure_permissions = os.name != "nt" and bool(info.st_mode & 0o077)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink != 1
            or info.st_uid != current_uid
            or insecure_permissions
        ):
            raise ValueError("Codex auth.json must be a private, user-owned regular file")
        if info.st_size > MAX_CODEX_AUTH_BYTES:
            raise ValueError("Codex auth.json exceeds the configured size limit")
        content = auth_file.read(MAX_CODEX_AUTH_BYTES + 1)
    if len(content) > MAX_CODEX_AUTH_BYTES:
        raise ValueError("Codex auth.json exceeds the configured size limit")
    return content


def codex_is_authenticated() -> bool:
    """Check credentials that can be supplied to an isolated Codex home."""
    if os.getenv("OPENAI_API_KEY") or os.getenv("CODEX_API_KEY"):
        return True
    try:
        return bool(_read_codex_auth())
    except (OSError, ValueError):
        return False


def _isolated_codex_home() -> tempfile.TemporaryDirectory:
    """Create a private per-run Codex home, excluding user/project legacy config."""
    from app.sandbox import APPLICATION_DATA

    if os.path.islink(APPLICATION_DATA):
        raise ValueError("AISDO data directory must not be a symlink")
    os.makedirs(APPLICATION_DATA, mode=0o700, exist_ok=True)
    if hasattr(os, "O_DIRECTORY"):
        fd = os.open(
            APPLICATION_DATA,
            os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_NOFOLLOW", 0),
        )
        try:
            if not stat.S_ISDIR(os.fstat(fd).st_mode):
                raise ValueError("AISDO data path must be a directory")
            os.fchmod(fd, 0o700)
        finally:
            os.close(fd)
    else:
        os.chmod(APPLICATION_DATA, 0o700)

    temporary_home = tempfile.TemporaryDirectory(prefix=".codex-run-", dir=APPLICATION_DATA)
    try:
        os.chmod(temporary_home.name, 0o700)
        auth = None
        if not (os.getenv("OPENAI_API_KEY") or os.getenv("CODEX_API_KEY")):
            auth = _read_codex_auth()
        if auth:
            auth_path = os.path.join(temporary_home.name, "auth.json")
            fd = os.open(auth_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as auth_file:
                auth_file.write(auth)
        return temporary_home
    except Exception:
        temporary_home.cleanup()
        raise


class CodexEngine(BaseComputeEngine):
    """OpenAI Codex CLI Engine for autonomous code synthesis and terminal execution."""

    def __init__(self, binary_path: Optional[str] = None, default_model: Optional[str] = None):
        self.binary_path = resolve_codex_binary(binary_path)
        self.default_model = (default_model or "").strip()

    def engine_kind(self) -> EngineKind:
        return EngineKind.CODEX

    def is_available(self) -> bool:
        return is_trusted_agent_executable(self.binary_path)

    @staticmethod
    def _validate_workspace_root(path: str) -> str:
        from app.sandbox import APPLICATION_ROOT, APPLICATION_WORKSPACES
        return validate_agent_workspace_root(
            path,
            application_root=APPLICATION_ROOT,
            workspaces_root=APPLICATION_WORKSPACES,
        )

    @staticmethod
    def _workspace_permission_args() -> list[str]:
        """Keep workspace writes while denying secrets to tools and shell children."""
        args = [
            "--config", 'default_permissions="aisdo-workspace"',
            "--config", 'permissions.aisdo-workspace.extends=":workspace"',
            # :workspace grants its active workspace, but can otherwise read
            # host files. Deny the filesystem root and reopen only the runtime
            # paths Codex needs for common tools.
            "--config", 'permissions.aisdo-workspace.filesystem.\":root\"="deny"',
            "--config", 'permissions.aisdo-workspace.filesystem.\":minimal\"="read"',
            # The per-invocation TMPDIR is a private directory. Keep that
            # writable while denying the shared system /tmp tree.
            "--config", 'permissions.aisdo-workspace.filesystem.\":slash_tmp\"="deny"',
            # Cover the deepest path representable by the host OS so recursive
            # deny globs don't silently stop before nested workspace secrets.
            "--config", (
                "permissions.aisdo-workspace.filesystem.glob_scan_max_depth="
                f"{16384 if os.name == 'nt' else 2048}"
            ),
            # The CLI itself needs its provider credential, but project-controlled
            # shell commands must not inherit it. Keep a fixed runtime allowlist
            # after user config overrides so a global `set` cannot re-add secrets.
            "--config", 'shell_environment_policy.inherit="core"',
            "--config", "shell_environment_policy.ignore_default_excludes=false",
        ]
        shell_environment_keys = (
            "PATH", "HOME", "USER", "LOGNAME", "SHELL", "TMPDIR", "TMP", "TEMP",
            "LANG", "LC_ALL", "LC_CTYPE", "TERM", "NO_COLOR", "CI",
            "COMSPEC", "PATHEXT", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE",
            "USERNAME", "USERDOMAIN", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
            "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "PROGRAMDATA",
            "LOCALAPPDATA", "APPDATA", "POWERSHELL", "PWSH",
        )
        for key in shell_environment_keys:
            args.extend([
                "--config",
                f"shell_environment_policy.filters.{json.dumps(key)}=\"include\"",
            ])
        from app.sandbox import (
            SENSITIVE_WORKSPACE_DIRS,
            VERSION_CONTROL_DIRS,
            case_insensitive_glob_component,
            case_variants,
        )
        vcs_denied_globs = tuple(
            glob
            for directory in sorted(VERSION_CONTROL_DIRS)
            for spelling in case_variants(directory)
            for glob in (
                spelling, f"{spelling}/**", f"**/{spelling}", f"**/{spelling}/**",
            )
        )
        sensitive_dir_denied_globs = tuple(
            glob
            for directory in sorted(SENSITIVE_WORKSPACE_DIRS)
            for spelling in (case_insensitive_glob_component(directory),)
            for glob in (
                spelling, f"{spelling}/**", f"**/{spelling}", f"**/{spelling}/**",
            )
        )
        denied_globs = vcs_denied_globs + sensitive_dir_denied_globs + (
            "**/.env*", "**/.npmrc", "**/.pypirc", "**/.netrc",
            "**/.git-credentials", "**/credentials", "**/credentials.*",
            "**/*credentials.json", "**/id_rsa", "**/id_dsa", "**/id_ecdsa",
            "**/id_ed25519", "**/id_ed25519_sk", "**/*.pem", "**/*.key",
            "**/*.p12", "**/*.pfx", "**/*.jks", "**/*.keystore",
            "**/.gitconfig", "**/.yarnrc", "**/.yarnrc.yml", "**/auth.json",
            "**/settings.xml", "**/settings-security.xml", "**/gradle.properties",
            "**/credentials.toml", "**/_auth", "**/_authtoken",
            "**/pip.conf", "**/pip.ini", "**/nuget.config",
            "**/*.tfstate", "**/*.tfstate.*", "**/*.tfvars", "**/*.auto.tfvars",
            "**/application_default_credentials.json", "**/credentials.tfrc.json",
            "**/credentials.db", "**/access_tokens.db", "**/hosts.yml", "**/hosts.yaml",
        )
        for glob in denied_globs:
            key = f'permissions.aisdo-workspace.filesystem.":workspace_roots".{json.dumps(glob)}'
            args.extend(["--config", f'{key}="deny"'])
        return args

    async def execute(self, input_data: EngineInput) -> EngineOutput:
        start_time = time.time()
        if not self.is_available():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.CODEX.value,
                error="Codex CLI binary not found on system path"
            )

        if not codex_is_authenticated():
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=0,
                engine_used=EngineKind.CODEX.value,
                error="Codex CLI is unauthenticated (no auth.json in CODEX_HOME or provider API key)."
            )

        full_prompt = f"{input_data.system_context.strip()}\n\n{input_data.prompt_or_command.strip()}".strip()
        cmd = [
            self.binary_path,
            "exec",
            # Document generation is a prompt-only LLM call. Keep the CLI's
            # own configured execution mode and do not inject the workspace
            # agent permission profile into this path.
            "--strict-config",
            "--config", 'cli_auth_credentials_store="file"',
            "--approve-for-me",
            "--skip-git-repo-check",
            full_prompt,
        ]
        if input_data.model or self.default_model:
            cmd[2:2] = ["--model", input_data.model or self.default_model]
        cwd = input_data.working_dir if input_data.working_dir and os.path.isdir(input_data.working_dir) else None
        scratch_workspace = None
        scratch_tmp = None
        if cwd is None:
            # Generic LLM calls have no project workspace. Never inherit the
            # server's CWD, which may be the application tree containing tokens
            # and its database; give the CLI an empty, private workspace.
            scratch_workspace = tempfile.TemporaryDirectory(prefix="aisdo-codex-")
            cwd = scratch_workspace.name
            scratch_tmp = scratch_workspace
        else:
            try:
                cwd = self._validate_workspace_root(cwd)
            except ValueError as exc:
                return EngineOutput(
                    stdout_content="",
                    exit_code=-1,
                    execution_duration_ms=round((time.time() - start_time) * 1000, 1),
                    engine_used=EngineKind.CODEX.value,
                    error=f"Refusing unsafe Codex workspace: {exc}",
                )
            scratch_tmp = tempfile.TemporaryDirectory(prefix="aisdo-codex-tmp-")
        try:
            isolated_home = _isolated_codex_home()
        except (OSError, ValueError) as exc:
            if scratch_workspace is not None:
                scratch_workspace.cleanup()
            if scratch_tmp is not None and scratch_tmp is not scratch_workspace:
                scratch_tmp.cleanup()
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=round((time.time() - start_time) * 1000, 1),
                engine_used=EngineKind.CODEX.value,
                error=f"Could not prepare isolated Codex home: {exc}",
            )
        process_env = agent_process_environment("codex")
        process_env["CODEX_HOME"] = isolated_home.name
        process_env["TMPDIR"] = scratch_tmp.name
        process_env["TMP"] = scratch_tmp.name
        process_env["TEMP"] = scratch_tmp.name

        try:
            return_code, stdout_bytes, stderr_bytes = await run_bounded_process(
                cmd, cwd=cwd, env=process_env,
                timeout=float(input_data.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            out_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            err_text = stderr_bytes.decode("utf-8", errors="replace").strip()

            return EngineOutput(
                stdout_content=out_text,
                exit_code=return_code,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CODEX.value,
                model_used=self.default_model,
                error=err_text if return_code != 0 and not out_text else None
            )
        except asyncio.TimeoutError:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CODEX.value,
                error=f"Codex execution timed out after {input_data.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return EngineOutput(
                stdout_content="",
                exit_code=-1,
                execution_duration_ms=duration_ms,
                engine_used=EngineKind.CODEX.value,
                error=f"Codex execution error: {repr(e)}"
            )
        finally:
            isolated_home.cleanup()
            if scratch_workspace is not None:
                scratch_workspace.cleanup()
            if scratch_tmp is not None and scratch_tmp is not scratch_workspace:
                scratch_tmp.cleanup()

    async def execute_workspace_agent(self, mission: WorkspaceAgentMission) -> WorkspaceAgentResult:
        """Autonomous Agent CLI mission executed directly in workspace via Codex CLI."""
        start_time = time.time()
        if not self.is_available():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error=f"Codex CLI binary not found at '{self.binary_path}'"
            )

        if not codex_is_authenticated():
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error="Codex CLI is unauthenticated (no auth.json in CODEX_HOME or provider API key)."
            )

        leaf_name = mission.module_name.split("/")[-1]
        src_rel = mission.target_source_rel_path or f"src/{mission.module_name}.py"
        test_rel = mission.target_test_rel_path or f"tests/test_{leaf_name}.py"
        test_cmd = mission.test_runner_command or f"python -m unittest tests/test_{leaf_name}.py"

        prompt = f"""You are operating as an autonomous software engineer in `{mission.workspace_path}`.
Task: {mission.task_id} - {mission.task_title}
Module: {mission.module_name}
Requirements: {mission.description}
Acceptance Criteria: {mission.acceptance_criteria}

Instructions:
1. Implement `{src_rel}` and `{test_rel}`.
2. Run `{test_cmd}`.
3. Fix any failures until all tests pass 100%."""

        if not os.path.isdir(mission.workspace_path):
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error="Workspace is unavailable; refusing to run Codex without a project root.",
            )
        try:
            cwd = self._validate_workspace_root(mission.workspace_path)
        except ValueError as exc:
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error=f"Refusing unsafe Codex workspace: {exc}",
            )

        cmd = [
            self.binary_path,
            "exec",
            # Fail closed if this CLI version cannot enforce our permission
            # profile or environment policy.
            "--strict-config",
            *self._workspace_permission_args(),
            "--config", 'cli_auth_credentials_store="file"',
            "--approve-for-me",
            "--skip-git-repo-check",
            "-C", cwd,
            prompt
        ]
        if self.default_model:
            cmd[2:2] = ["--model", self.default_model]
        scratch_tmp = tempfile.TemporaryDirectory(prefix="aisdo-codex-tmp-")
        try:
            isolated_home = _isolated_codex_home()
        except (OSError, ValueError) as exc:
            scratch_tmp.cleanup()
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                error=f"Could not prepare isolated Codex home: {exc}",
            )
        process_env = agent_process_environment("codex")
        process_env["CODEX_HOME"] = isolated_home.name
        process_env["TMPDIR"] = scratch_tmp.name
        process_env["TMP"] = scratch_tmp.name
        process_env["TEMP"] = scratch_tmp.name

        try:
            return_code, stdout_bytes, stderr_bytes = await run_bounded_process(
                cmd, cwd=cwd, env=process_env,
                timeout=float(mission.timeout_seconds)
            )
            duration_ms = round((time.time() - start_time) * 1000, 1)
            out_text = stdout_bytes.decode("utf-8", errors="replace").strip()
            err_text = stderr_bytes.decode("utf-8", errors="replace").strip()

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
                    tp = await run_blocking_operation(run_workspace_command,
                        split_test_command(test_cmd), mission.workspace_path,
                        env=test_env, timeout=30
                    )
                    test_passed = (tp.returncode == 0)
                    test_log = tp.stdout + "\n" + tp.stderr
                except Exception as ex:
                    test_log = str(ex)

            if "401 unauthorized" in err_text.lower() or "401 unauthorized" in out_text.lower():
                return WorkspaceAgentResult(
                    success=False,
                    task_id=mission.task_id,
                    workspace_path=mission.workspace_path,
                    engine_used=EngineKind.CODEX.value,
                    seat_role=mission.seat_role,
                    duration_ms=duration_ms,
                    error="Codex CLI is unauthenticated (401 Unauthorized)."
                )

            return WorkspaceAgentResult(
                success=bool(has_files and test_passed),
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                source_file=src_file if os.path.exists(src_file) else "",
                test_file=test_file if os.path.exists(test_file) else "",
                test_passed=test_passed,
                test_output=test_log or out_text,
                exit_code=return_code,
                duration_ms=duration_ms,
                stdout_content=out_text,
                self_healed=("traceback" in out_text.lower() or "fix" in out_text.lower()),
                error=err_text if return_code != 0 and not has_files else None
            )
        except asyncio.TimeoutError:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Codex workspace agent timed out after {mission.timeout_seconds}s"
            )
        except Exception as e:
            duration_ms = round((time.time() - start_time) * 1000, 1)
            return WorkspaceAgentResult(
                success=False,
                task_id=mission.task_id,
                workspace_path=mission.workspace_path,
                engine_used=EngineKind.CODEX.value,
                seat_role=mission.seat_role,
                duration_ms=duration_ms,
                error=f"Codex workspace agent error: {repr(e)}"
            )
        finally:
            isolated_home.cleanup()
            scratch_tmp.cleanup()
