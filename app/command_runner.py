"""Bounded capture and process-tree cleanup for synchronous helper commands."""
import os
import math
import stat
import signal
import subprocess
import threading
import time
from typing import BinaryIO, Mapping, Optional, Sequence
from app.process_security import protect_process_credentials_from_ptrace
from app.system_binaries import trusted_system_binary


MAX_COMMAND_OUTPUT_BYTES = 2_000_000
MAX_COMMAND_TIMEOUT_SECONDS = 3600
MAX_COMMAND_FILE_OUTPUT_BYTES = 150_000_000
_READ_CHUNK_BYTES = 64 * 1024
_SAFE_INHERITED_ENV_KEYS = {
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE",
    "TMPDIR", "TMP", "TEMP", "SYSTEMROOT", "WINDIR", "PATHEXT",
    "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME",
}


class CommandOutputLimitExceeded(RuntimeError):
    """Raised after terminating a command that exceeded its capture budget."""


def run_bounded_command(
    command: Sequence[str],
    *,
    cwd: Optional[str] = None,
    env: Optional[Mapping[str, str]] = None,
    timeout: float = 15,
    max_output_bytes: int = MAX_COMMAND_OUTPUT_BYTES,
    text: bool = False,
    encoding: Optional[str] = None,
    errors: Optional[str] = None,
    check: bool = False,
    pass_fds: Sequence[int] = (),
    stdout_file: Optional[BinaryIO] = None,
    max_stdout_bytes: Optional[int] = None,
) -> subprocess.CompletedProcess:
    """Run with bounded output, a deadline, and process-group cleanup.

    stdout_file streams stdout to a regular file under max_stdout_bytes instead
    of buffering it in memory. Stderr keeps its independent capture limit.
    """
    if not command or any(not isinstance(arg, str) or "\x00" in arg for arg in command):
        raise ValueError("Command must be a non-empty argv list")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
        or timeout > MAX_COMMAND_TIMEOUT_SECONDS
    ):
        raise ValueError(
            f"Command timeout must be greater than 0 and at most {MAX_COMMAND_TIMEOUT_SECONDS} seconds"
        )
    if (
        isinstance(max_output_bytes, bool)
        or not isinstance(max_output_bytes, int)
        or max_output_bytes <= 0
        or max_output_bytes > MAX_COMMAND_OUTPUT_BYTES
    ):
        raise ValueError(
            f"Command output limit must be between 1 and {MAX_COMMAND_OUTPUT_BYTES} bytes"
        )
    if pass_fds and os.name != "posix":
        raise ValueError("Passing file descriptors is only supported on POSIX")
    if stdout_file is None:
        if max_stdout_bytes is not None:
            raise ValueError("A file output limit requires stdout_file")
        stdout_limit = max_output_bytes
    else:
        stdout_limit = max_stdout_bytes if max_stdout_bytes is not None else max_output_bytes
        if (isinstance(stdout_limit, bool) or not isinstance(stdout_limit, int)
                or not 1 <= stdout_limit <= MAX_COMMAND_FILE_OUTPUT_BYTES):
            raise ValueError("File output limit is outside the supported range")
        if not stdout_file.writable() or not stat.S_ISREG(os.fstat(stdout_file.fileno()).st_mode):
            raise ValueError("stdout_file must be a writable regular file")

    # Git and helper commands may inspect their same-UID parent via /proc.
    # Protect the server process before launching any bounded child command.
    protect_process_credentials_from_ptrace()
    child_env = (
        dict(env) if env is not None else {
            key: value for key, value in os.environ.items()
            if key.upper() in _SAFE_INHERITED_ENV_KEYS
        }
    )

    proc = subprocess.Popen(
        command,
        cwd=cwd,
        env=child_env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=False,
        close_fds=True,
        pass_fds=tuple(pass_fds),
        start_new_session=(os.name == "posix"),
        creationflags=(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0),
    )
    exceeded = threading.Event()
    terminate_lock = threading.Lock()
    reader_errors = []
    reader_error_lock = threading.Lock()
    terminated = False

    def terminate_group() -> None:
        nonlocal terminated
        with terminate_lock:
            if terminated:
                return
            terminated = True
        try:
            if os.name == "posix":
                os.killpg(proc.pid, signal.SIGKILL)
            else:
                try:
                    taskkill = trusted_system_binary("taskkill")
                except (OSError, RuntimeError, ValueError):
                    taskkill = None
                if taskkill:
                    try:
                        # This cleanup helper is a child of the server, not of
                        # the command being terminated. Never let it inherit
                        # application/provider credentials from the parent.
                        taskkill_env = {
                            key: value for key, value in os.environ.items()
                            if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
                        }
                        taskkill_env.setdefault("SYSTEMROOT", r"C:\Windows")
                        subprocess.run(
                            [taskkill, "/PID", str(proc.pid), "/T", "/F"],
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            env=taskkill_env,
                            timeout=3,
                            check=False,
                        )
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                if proc.poll() is None:
                    proc.kill()
        except OSError:
            if proc.poll() is None:
                try:
                    proc.kill()
                except OSError:
                    pass

    def drain(stream, output: bytearray, *, sink=None, limit=max_output_bytes) -> None:
        captured = 0
        try:
            while True:
                chunk = stream.read(_READ_CHUNK_BYTES)
                if not chunk:
                    return
                remaining = limit - captured
                if remaining > 0:
                    allowed = chunk[:remaining]
                    if sink is None:
                        output.extend(allowed)
                    elif sink.write(allowed) != len(allowed):
                        raise OSError("Incomplete command output file write")
                    captured += len(allowed)
                if len(chunk) > remaining:
                    exceeded.set()
                    terminate_group()
        except (OSError, ValueError) as exc:
            with reader_error_lock:
                reader_errors.append(exc)
            terminate_group()

    stdout = bytearray()
    stderr = bytearray()
    readers = [
        threading.Thread(target=drain, args=(proc.stdout, stdout),
                         kwargs={"sink": stdout_file, "limit": stdout_limit}, daemon=True),
        threading.Thread(target=drain, args=(proc.stderr, stderr), daemon=True),
    ]
    for reader in readers:
        reader.start()

    deadline = time.monotonic() + float(timeout)
    timed_out = False
    try:
        while proc.poll() is None or any(reader.is_alive() for reader in readers):
            if exceeded.is_set():
                terminate_group()
            if time.monotonic() >= deadline:
                timed_out = True
                terminate_group()
                break
            time.sleep(0.01)
    except BaseException:
        terminate_group()
        proc.wait()
        raise
    finally:
        if proc.poll() is None:
            terminate_group()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        for reader in readers:
            reader.join(timeout=2)
        for stream in (proc.stdout, proc.stderr):
            if stream is not None:
                stream.close()

    if timed_out:
        raise subprocess.TimeoutExpired(command, timeout)
    if any(reader.is_alive() for reader in readers):
        raise RuntimeError("Command output streams did not close after process termination")
    if reader_errors:
        raise RuntimeError("Could not safely capture command output") from reader_errors[0]
    if exceeded.is_set():
        raise CommandOutputLimitExceeded(
            f"Command exceeded its output limit (stdout: {stdout_limit} bytes, stderr: {max_output_bytes} bytes)"
        )

    stdout_value = bytes(stdout)
    stderr_value = bytes(stderr)
    if text:
        stdout_value = stdout_value.decode(encoding or "utf-8", errors=errors or "strict")
        stderr_value = stderr_value.decode(encoding or "utf-8", errors=errors or "strict")
    result = subprocess.CompletedProcess(command, proc.returncode, stdout_value, stderr_value)
    if check and result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode, command, output=result.stdout, stderr=result.stderr
        )
    return result
