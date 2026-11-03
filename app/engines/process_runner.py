"""Bounded subprocess execution for local agent CLI processes."""
import asyncio
import math
import os
import signal
import subprocess
import sys
from typing import Mapping, Optional, Sequence
from app.process_security import protect_process_credentials_from_ptrace, MAX_ACCOUNT_PROCESSES
from app.system_binaries import trusted_system_binary


MAX_CLI_OUTPUT_BYTES = 8_000_000
MAX_CLI_TIMEOUT_SECONDS = 3600
_READ_CHUNK_BYTES = 64 * 1024


class ProcessOutputLimitExceeded(RuntimeError):
    """Raised after terminating a CLI that exceeded its captured output budget."""


async def run_bounded_process(
    command: Sequence[str],
    *,
    cwd: Optional[str],
    env: Mapping[str, str],
    timeout: float,
    max_output_bytes: int = MAX_CLI_OUTPUT_BYTES,
    pass_fds: Sequence[int] = (),
) -> tuple[int, bytes, bytes]:
    """Run a CLI with bounded pipe capture and terminate its process group on failure."""
    if not command or any(not isinstance(arg, str) or "\x00" in arg for arg in command):
        raise ValueError("CLI command must be a non-empty argv list")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
        or timeout > MAX_CLI_TIMEOUT_SECONDS
    ):
        raise ValueError(
            f"CLI timeout must be greater than 0 and at most {MAX_CLI_TIMEOUT_SECONDS} seconds"
        )
    if (
        isinstance(max_output_bytes, bool)
        or not isinstance(max_output_bytes, int)
        or max_output_bytes <= 0
        or max_output_bytes > MAX_CLI_OUTPUT_BYTES
    ):
        raise ValueError(
            f"CLI output limit must be between 1 and {MAX_CLI_OUTPUT_BYTES} bytes"
        )
    if pass_fds and os.name != "posix":
        raise ValueError("Passing file descriptors is only supported on POSIX")

    # These children can execute repository-controlled tools. Prevent same-UID
    # children from reading the AISDO server's environment or memory through
    # /proc, including provider/admin credentials kept by the host process.
    protect_process_credentials_from_ptrace()

    child_command = list(command)
    if sys.platform.startswith("linux"):
        prlimit = trusted_system_binary("prlimit")
        # Apply limits before launching the CLI so all of its descendants inherit
        # them. The external asyncio timeout remains the wall-clock limit; CPU,
        # address space, file size, process count, open descriptors, and core
        # dumps are bounded independently by the kernel.
        cpu_seconds = max(1, min(int(timeout) + 30, 900))
        child_command = [
            os.path.realpath(prlimit),
            "--as=8589934592",
            f"--cpu={cpu_seconds}",
            "--fsize=100000000",
            f"--nproc={MAX_ACCOUNT_PROCESSES}",
            "--nofile=256",
            "--core=0",
            "--",
            *child_command,
        ]

    proc = await asyncio.create_subprocess_exec(
        *child_command,
        cwd=cwd,
        env=dict(env),
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        start_new_session=(os.name == "posix"),
        creationflags=(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0),
        pass_fds=tuple(pass_fds),
    )
    output_limit = max_output_bytes
    exceeded = False

    termination_started = False

    async def terminate_group() -> None:
        nonlocal termination_started
        if termination_started:
            return
        termination_started = True

        def kill_direct_child() -> None:
            if proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass

        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                try:
                    taskkill = trusted_system_binary("taskkill")
                except (OSError, RuntimeError, ValueError):
                    taskkill = None
                if taskkill:
                    # taskkill is launched by the server during cleanup. Keep
                    # provider/admin credentials out of this helper process.
                    taskkill_env = {
                        key: value for key, value in os.environ.items()
                        if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
                    }
                    taskkill_env.setdefault("SYSTEMROOT", r"C:\Windows")
                    killer = await asyncio.create_subprocess_exec(
                        taskkill, "/PID", str(proc.pid), "/T", "/F",
                        stdin=asyncio.subprocess.DEVNULL,
                        stdout=asyncio.subprocess.DEVNULL,
                        stderr=asyncio.subprocess.DEVNULL,
                        env=taskkill_env,
                    )
                    try:
                        await asyncio.wait_for(killer.wait(), timeout=3)
                    except asyncio.TimeoutError:
                        killer.kill()
                        await killer.wait()
                kill_direct_child()
        except (OSError, asyncio.SubprocessError):
            kill_direct_child()

    async def drain(stream: asyncio.StreamReader) -> bytes:
        nonlocal exceeded
        captured = bytearray()
        while True:
            chunk = await stream.read(_READ_CHUNK_BYTES)
            if not chunk:
                break
            remaining = output_limit - len(captured)
            if remaining > 0:
                captured.extend(chunk[:remaining])
            if len(chunk) > remaining:
                exceeded = True
                await terminate_group()
        return bytes(captured)

    stdout_task = asyncio.create_task(drain(proc.stdout))
    stderr_task = asyncio.create_task(drain(proc.stderr))
    try:
        await asyncio.wait_for(
            asyncio.gather(proc.wait(), stdout_task, stderr_task),
            timeout=float(timeout),
        )
    except BaseException:
        await terminate_group()
        await proc.wait()
        await asyncio.gather(stdout_task, stderr_task, return_exceptions=True)
        raise

    stdout, stderr = stdout_task.result(), stderr_task.result()
    if exceeded:
        raise ProcessOutputLimitExceeded(
            f"CLI process exceeded the {max_output_bytes}-byte per-stream output limit"
        )
    return proc.returncode if proc.returncode is not None else -1, stdout, stderr
