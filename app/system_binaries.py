"""Resolve host utilities only from protected operating-system locations."""
import os
import stat
from functools import lru_cache
from typing import Dict, Tuple


_SYSTEM_DIRECTORIES = (
    "/usr/bin",
    "/bin",
    "/usr/sbin",
    "/sbin",
    "/usr/local/bin",
    "/usr/local/sbin",
    "/opt/homebrew/bin",
    "/opt/local/bin",
)
_SUPPORTED_BINARIES = frozenset({
    "bwrap", "git", "notify-send", "openssl", "prlimit", "sandbox-exec", "ssh", "taskkill", "tmux", "trash",
})


def _windows_candidates(name: str) -> Tuple[str, ...]:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    paths: Dict[str, Tuple[str, ...]] = {
        "git": (
            os.path.join(program_files, "Git", "cmd", "git.exe"),
            os.path.join(program_files, "Git", "bin", "git.exe"),
        ),
        "ssh": (
            os.path.join(system_root, "System32", "OpenSSH", "ssh.exe"),
            os.path.join(program_files, "OpenSSH-Win64", "ssh.exe"),
        ),
        "taskkill": (os.path.join(system_root, "System32", "taskkill.exe"),),
        "openssl": (
            os.path.join(program_files, "OpenSSL-Win64", "bin", "openssl.exe"),
            os.path.join(program_files, "Git", "usr", "bin", "openssl.exe"),
        ),
    }
    return paths.get(name, ())


def _is_secure_unix_executable(path: str, allowed_uids: frozenset[int]) -> bool:
    try:
        resolved = os.path.realpath(path)
        executable_stat = os.stat(resolved, follow_symlinks=False)
        if (
            not stat.S_ISREG(executable_stat.st_mode)
            or executable_stat.st_uid not in allowed_uids
            or executable_stat.st_mode & 0o022
            or not os.access(resolved, os.X_OK)
        ):
            return False
        parent = os.path.dirname(resolved)
        while True:
            directory_stat = os.stat(parent, follow_symlinks=False)
            if (
                not stat.S_ISDIR(directory_stat.st_mode)
                or directory_stat.st_uid not in allowed_uids
                or directory_stat.st_mode & 0o022
            ):
                return False
            next_parent = os.path.dirname(parent)
            if next_parent == parent:
                return True
            parent = next_parent
    except OSError:
        return False


def is_trusted_agent_executable(path: str) -> bool:
    """Validate an explicitly configured agent CLI without trusting PATH."""
    if not isinstance(path, str) or not path or not os.path.isabs(path):
        return False
    if os.name != "nt":
        return _is_secure_unix_executable(path, frozenset({0, os.geteuid()}))
    return os.path.isfile(path) and os.access(path, os.X_OK)


def find_trusted_agent_executable(name: str) -> str:
    """Find an agent CLI while skipping unsafe PATH entries such as /tmp."""
    if not isinstance(name, str) or not name or os.path.basename(name) != name:
        raise ValueError("Agent executable name is invalid")
    extensions = [""]
    if os.name == "nt":
        extensions = [ext.lower() for ext in os.environ.get("PATHEXT", ".EXE;.BAT;.CMD").split(";")]
    for directory in os.environ.get("PATH", os.defpath).split(os.pathsep):
        if not directory:
            continue
        for extension in extensions:
            candidate = os.path.join(directory, name + extension)
            if is_trusted_agent_executable(candidate):
                return os.path.realpath(candidate)
    return ""


@lru_cache(maxsize=len(_SUPPORTED_BINARIES))
def trusted_system_binary(name: str) -> str:
    """Return an absolute protected utility path, failing closed if unavailable.

    On Unix, the executable and every directory in its resolved path must be
    root-owned and not group/world writable. Windows uses fixed OS/vendor
    install locations instead of PATH lookup.
    """
    if name not in _SUPPORTED_BINARIES:
        raise ValueError("Unsupported system binary")
    if os.name == "nt":
        for candidate in _windows_candidates(name):
            if os.path.isabs(candidate) and os.path.isfile(candidate):
                return os.path.realpath(candidate)
        raise RuntimeError(f"Could not resolve a protected system {name} executable")

    for directory in _SYSTEM_DIRECTORIES:
        candidate = os.path.join(directory, name)
        if os.path.isfile(candidate) and _is_secure_unix_executable(candidate, frozenset({0})):
            return os.path.realpath(candidate)
    raise RuntimeError(f"Could not resolve a protected system {name} executable")
