"""Process-level protections for the AISDO server and its child processes."""
import ctypes
import errno
import sys

# Linux RLIMIT_NPROC counts all processes/threads for the real UID, including
# desktop applications. 256 can prevent Rust/Node CLIs from starting at all.
# Keep a finite ceiling while allowing ordinary CLI worker pools to initialize.
MAX_ACCOUNT_PROCESSES = 4096


def protect_process_credentials_from_ptrace() -> None:
    """Block same-UID Linux child processes from reading this process via /proc."""
    if not sys.platform.startswith("linux"):
        return
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    prctl.restype = ctypes.c_int
    # PR_SET_DUMPABLE=4, 0. This also prevents /proc/<pid>/environ and
    # /proc/<pid>/mem reads by same-UID subprocesses.
    if prctl(4, 0, 0, 0, 0) != 0:
        error_number = ctypes.get_errno() or errno.EPERM
        raise OSError(error_number, "Could not protect AISDO credentials from process inspection")
