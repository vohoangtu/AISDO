import os
import re
import json
import sqlite3
import hashlib
import hmac
import secrets
import stat
import errno
import tempfile
import time
import threading
from contextlib import nullcontext
from datetime import datetime
from typing import Dict, Any, Optional, List
from app.command_runner import run_bounded_command
from app.filesystem_security import nested_mount_points
from app.system_binaries import trusted_system_binary

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
WORKSPACES_ROOT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "workspaces")
JSON_BACKUP_PATH = os.path.join(DATA_DIR, "projects.json")
SQLITE_DB_PATH = os.path.join(DATA_DIR, "aisdo_enterprise.db")
MAX_JSON_BACKUP_BYTES = 256_000_000
MAX_DATA_TREE_ENTRIES = 100_000
PROJECT_SCOPED_TABLES = (
    "wbs_tasks", "subsystems", "contracts", "audit_logs", "audit_chain_heads",
    "spec_items", "spec_links", "spec_references", "agent_memories",
)

DEFAULT_PROJECT_CONSTITUTION = """# HIẾN PHÁP DỰ ÁN (PROJECT CONSTITUTION)
## 1. Nguyên Tắc Cốt Lõi (Core Principles)
- **Specification as Truth:** Mọi dòng mã nguồn và test case phải bắt nguồn từ các mã yêu cầu (REQ/US/INV) đã được phê duyệt tại Gate. Tuyệt đối không tự suy diễn thêm tính năng ngoài phạm vi.
- **Strict Separation of Concerns:** Tách biệt rõ ràng tầng nghiệp vụ (Domain Logic) khỏi tầng hạ tầng (Database, Network, UI).
- **Determinism & Reproducibility:** Các quy trình build, test và migrate phải chạy được hoàn toàn độc lập, không phụ thuộc tài nguyên bên ngoài không kiểm soát.

## 2. Tiêu Chuẩn Bảo Mật & An Toàn (Security Baseline)
- **Zero Hardcoded Secrets:** Tuyệt đối không ghi cứng mật khẩu, token, API key, private key vào mã nguồn. Sử dụng biến môi trường hoặc Secret Manager.
- **Defense in Depth:** Xác thực và validate dữ liệu ở mọi tầng biên tiếp nhận (Input Validation, Sanitization, Parameterized SQL queries, No raw OS exec injection).
- **Tamper-Evident Integrity:** Mọi thay đổi tài liệu và mã nguồn phải được kiểm toán qua chuỗi băm bảo mật.

## 3. Quy Chuẩn Kiểm Thử & Chất Lượng (Quality & Testing Standards)
- **Test-Driven Development (TDD):** Mọi module phải có unit test bao phủ Happy path, Error cases, Boundary conditions (8 biên ECC).
- **Code Coverage Target:** Tối thiểu 80% coverage cho core domain logic.
- **Fail Fast, Self-Healing:** Khi phát hiện lỗi hoặc sai lệch so với Spec, hệ thống phải ngắt mạch hoặc tự động đề xuất bản vá có căn cứ.
"""


class _ClosingConnection(sqlite3.Connection):
    """Complete the transaction and release the per-operation connection."""

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


class MemoryConsolidationConflict(ValueError):
    """A consolidation source changed after it was selected."""


class ProjectRevisionConflict(ValueError):
    """A project snapshot was replaced by another writer."""


def _windows_current_user_sid() -> str:
    """Resolve the service account SID without parsing localized command output."""
    import ctypes
    from ctypes import wintypes

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    advapi32.OpenProcessToken.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)
    ]
    advapi32.OpenProcessToken.restype = wintypes.BOOL
    advapi32.GetTokenInformation.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
    ]
    advapi32.GetTokenInformation.restype = wintypes.BOOL
    advapi32.ConvertSidToStringSidW.argtypes = [
        wintypes.LPVOID, ctypes.POINTER(wintypes.LPWSTR)
    ]
    advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    token = wintypes.HANDLE()
    if not advapi32.OpenProcessToken(
        kernel32.GetCurrentProcess(), 0x0008, ctypes.byref(token)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        required = wintypes.DWORD()
        advapi32.GetTokenInformation(token, 1, None, 0, ctypes.byref(required))
        if not required.value:
            raise ctypes.WinError(ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(required.value)
        if not advapi32.GetTokenInformation(
            token, 1, buffer, required.value, ctypes.byref(required)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        user_sid = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_void_p))[0]
        sid_text = wintypes.LPWSTR()
        if not advapi32.ConvertSidToStringSidW(user_sid, ctypes.byref(sid_text)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return sid_text.value
        finally:
            kernel32.LocalFree(sid_text)
    finally:
        kernel32.CloseHandle(token)


def _restrict_windows_acl(path: str, *, is_directory: bool, user_sid: str) -> None:
    """Set and verify a protected DACL granting access only to the service SID."""
    import ctypes
    from ctypes import wintypes

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.DWORD),
    ]
    advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
    advapi32.GetSecurityDescriptorDacl.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.BOOL),
    ]
    advapi32.GetSecurityDescriptorDacl.restype = wintypes.BOOL
    advapi32.SetNamedSecurityInfoW.argtypes = [
        wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    ]
    advapi32.SetNamedSecurityInfoW.restype = wintypes.DWORD
    advapi32.GetNamedSecurityInfoW.argtypes = [
        wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    advapi32.GetNamedSecurityInfoW.restype = wintypes.DWORD
    advapi32.GetSecurityDescriptorControl.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(wintypes.WORD),
        ctypes.POINTER(wintypes.DWORD),
    ]
    advapi32.GetSecurityDescriptorControl.restype = wintypes.BOOL
    advapi32.GetAclInformation.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD
    ]
    advapi32.GetAclInformation.restype = wintypes.BOOL
    advapi32.GetAce.argtypes = [
        ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)
    ]
    advapi32.GetAce.restype = wintypes.BOOL
    advapi32.ConvertSidToStringSidW.argtypes = [
        wintypes.LPVOID, ctypes.POINTER(wintypes.LPWSTR)
    ]
    advapi32.ConvertSidToStringSidW.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL
    descriptor = ctypes.c_void_p()
    inheritance = "OICI" if is_directory else ""
    sddl = f"D:P(A;{inheritance};FA;;;{user_sid})(A;;RC;;;OW)"
    if not advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        sddl, 1, ctypes.byref(descriptor), None
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        dacl_present = wintypes.BOOL()
        dacl_defaulted = wintypes.BOOL()
        dacl = ctypes.c_void_p()
        if not advapi32.GetSecurityDescriptorDacl(
            descriptor, ctypes.byref(dacl_present), ctypes.byref(dacl),
            ctypes.byref(dacl_defaulted),
        ) or not dacl_present.value or not dacl.value:
            raise RuntimeError("Could not build a private Windows application-data ACL")
        result = advapi32.SetNamedSecurityInfoW(
            path, 1, 0x00000004 | 0x80000000, None, None, dacl, None
        )
        if result:
            raise ctypes.WinError(result)
    finally:
        kernel32.LocalFree(descriptor)

    owner_rights_sid = "S-1-3-4"
    expected = {
        (user_sid, 0x001F01FF, 0x03 if is_directory else 0),
        (owner_rights_sid, 0x00020000, 0),
    }
    owner = ctypes.c_void_p()
    group = ctypes.c_void_p()
    actual_dacl = ctypes.c_void_p()
    sacl = ctypes.c_void_p()
    security_descriptor = ctypes.c_void_p()
    result = advapi32.GetNamedSecurityInfoW(
        path, 1, 0x00000004 | 0x00000001,
        ctypes.byref(owner), ctypes.byref(group), ctypes.byref(actual_dacl),
        ctypes.byref(sacl), ctypes.byref(security_descriptor),
    )
    if result:
        raise ctypes.WinError(result)
    try:
        control = wintypes.WORD()
        revision = wintypes.DWORD()
        if (not advapi32.GetSecurityDescriptorControl(
                security_descriptor, ctypes.byref(control), ctypes.byref(revision))
                or not control.value & 0x1000 or not actual_dacl.value):
            raise RuntimeError("Windows application-data ACL is not protected")

        class AclSizeInformation(ctypes.Structure):
            _fields_ = [
                ("AceCount", wintypes.DWORD),
                ("AclBytesInUse", wintypes.DWORD),
                ("AclBytesFree", wintypes.DWORD),
            ]

        acl_info = AclSizeInformation()
        if not advapi32.GetAclInformation(
            actual_dacl, ctypes.byref(acl_info), ctypes.sizeof(acl_info), 2
        ) or acl_info.AceCount != len(expected):
            raise RuntimeError("Windows application-data ACL contains unexpected permissions")
        actual = set()
        for index in range(acl_info.AceCount):
            ace = ctypes.c_void_p()
            if not advapi32.GetAce(actual_dacl, index, ctypes.byref(ace)):
                raise ctypes.WinError(ctypes.get_last_error())
            address = ace.value
            header = ctypes.cast(address, ctypes.POINTER(ctypes.c_ubyte * 4)).contents
            ace_type, ace_flags = int(header[0]), int(header[1])
            mask = ctypes.cast(address + 4, ctypes.POINTER(wintypes.DWORD)).contents.value
            sid_text = wintypes.LPWSTR()
            sid_pointer = ctypes.c_void_p(address + 8)
            if ace_type != 0 or not advapi32.ConvertSidToStringSidW(
                sid_pointer, ctypes.byref(sid_text)
            ):
                raise RuntimeError("Windows application-data ACL contains an unsupported ACE")
            try:
                actual.add((sid_text.value, int(mask), ace_flags))
            finally:
                kernel32.LocalFree(sid_text)
        if actual != expected:
            raise RuntimeError("Windows application-data ACL does not match the private policy")
    finally:
        kernel32.LocalFree(security_descriptor)


def _restrict_data_directory() -> None:
    """Keep databases, snapshots, backups, and signing material private to the app user."""
    service_uid = os.geteuid() if os.name == "posix" and hasattr(os, "geteuid") else None

    def require_service_owner(info: os.stat_result, label: str) -> None:
        if service_uid is not None and info.st_uid != service_uid:
            raise RuntimeError(f"Application data {label} must be owned by the service user")

    def restrict_directory(path: str) -> None:
        directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
        if hasattr(os, "fchmod") and getattr(os, "O_DIRECTORY", 0):
            fd = os.open(path, directory_flags)
            try:
                info = os.fstat(fd)
                if not stat.S_ISDIR(info.st_mode):
                    raise RuntimeError("Application data entries must be directories")
                require_service_owner(info, "directories")
                os.fchmod(fd, 0o700)
            finally:
                os.close(fd)
        else:
            if os.path.islink(path):
                raise RuntimeError("Application data directories must not be symlinks")
            os.chmod(path, 0o700)

    if os.path.islink(DATA_DIR):
        raise RuntimeError("Application data directory must not be a symlink")
    os.makedirs(DATA_DIR, mode=0o700, exist_ok=True)
    if os.name == "nt":
        root_info = os.lstat(DATA_DIR)
        if (not stat.S_ISDIR(root_info.st_mode)
                or getattr(root_info, "st_file_attributes", 0) & 0x400):
            raise RuntimeError("Application data directory must not be a Windows reparse point")
        user_sid = _windows_current_user_sid()
        _restrict_windows_acl(DATA_DIR, is_directory=True, user_sid=user_sid)
        entries_seen = 0
        pending_dirs = [DATA_DIR]
        while pending_dirs:
            root = pending_dirs.pop()
            with os.scandir(root) as entries:
                for entry in entries:
                    entries_seen += 1
                    if entries_seen > MAX_DATA_TREE_ENTRIES:
                        raise RuntimeError(
                            "Application data tree exceeds the secure startup scan limit"
                        )
                    try:
                        entry_stat = entry.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    if (stat.S_ISLNK(entry_stat.st_mode)
                            or getattr(entry_stat, "st_file_attributes", 0) & 0x400):
                        raise RuntimeError(
                            "Application data must not contain Windows reparse points"
                        )
                    if stat.S_ISDIR(entry_stat.st_mode):
                        _restrict_windows_acl(
                            entry.path, is_directory=True, user_sid=user_sid
                        )
                        pending_dirs.append(entry.path)
                    elif stat.S_ISREG(entry_stat.st_mode):
                        _restrict_windows_acl(
                            entry.path, is_directory=False, user_sid=user_sid
                        )
                    else:
                        raise RuntimeError(
                            "Application data must contain only regular files and directories"
                        )
        return
    restrict_directory(DATA_DIR)
    try:
        if nested_mount_points(DATA_DIR):
            raise RuntimeError("Application data tree must not contain nested mount points")
    except OSError as exc:
        raise RuntimeError("Could not inspect application data mount points") from exc
    if (os.open in getattr(os, "supports_dir_fd", set())
            and hasattr(os, "O_DIRECTORY") and hasattr(os, "O_NOFOLLOW")):
        directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        root_fd = os.open(DATA_DIR, directory_flags)
        entries_seen = 0
        pending = [()]
        try:
            os.fchmod(root_fd, 0o700)
            while pending:
                components = pending.pop()
                current_fd = os.dup(root_fd)
                try:
                    for component in components:
                        next_fd = os.open(component, directory_flags, dir_fd=current_fd)
                        os.close(current_fd)
                        current_fd = next_fd
                    with os.scandir(current_fd) as entries:
                        for entry in entries:
                            entries_seen += 1
                            if entries_seen > MAX_DATA_TREE_ENTRIES:
                                raise RuntimeError(
                                    "Application data tree exceeds the secure startup scan limit"
                                )
                            try:
                                entry_stat = entry.stat(follow_symlinks=False)
                            except FileNotFoundError:
                                continue
                            if stat.S_ISLNK(entry_stat.st_mode):
                                continue
                            if stat.S_ISDIR(entry_stat.st_mode):
                                require_service_owner(entry_stat, "directories")
                                child_fd = None
                                try:
                                    child_fd = os.open(
                                        entry.name, directory_flags, dir_fd=current_fd
                                    )
                                    require_service_owner(os.fstat(child_fd), "directories")
                                    os.fchmod(child_fd, 0o700)
                                    pending.append(components + (entry.name,))
                                except FileNotFoundError:
                                    continue
                                finally:
                                    if child_fd is not None:
                                        os.close(child_fd)
                            elif stat.S_ISREG(entry_stat.st_mode):
                                file_fd = None
                                try:
                                    flags = (os.O_RDONLY | os.O_NOFOLLOW
                                             | getattr(os, "O_NONBLOCK", 0))
                                    file_fd = os.open(entry.name, flags, dir_fd=current_fd)
                                    opened_stat = os.fstat(file_fd)
                                    if stat.S_ISREG(opened_stat.st_mode):
                                        require_service_owner(opened_stat, "files")
                                        if opened_stat.st_nlink > 1:
                                            raise RuntimeError(
                                                "Application data must not contain hard-linked files"
                                            )
                                        os.fchmod(file_fd, 0o600)
                                except FileNotFoundError:
                                    continue
                                except OSError as exc:
                                    if exc.errno in (errno.ELOOP, errno.ENXIO):
                                        continue
                                    raise
                                finally:
                                    if file_fd is not None:
                                        os.close(file_fd)
                finally:
                    os.close(current_fd)
        finally:
            os.close(root_fd)
    else:
        # Platforms without directory-relative open support still get a hard
        # entry budget; failure to finish leaves startup rejected rather than
        # quietly leaving an unbounded private-data tree partially restricted.
        entries_seen = 0
        pending_dirs = [DATA_DIR]
        while pending_dirs:
            root = pending_dirs.pop()
            with os.scandir(root) as entries:
                for entry in entries:
                    entries_seen += 1
                    if entries_seen > MAX_DATA_TREE_ENTRIES:
                        raise RuntimeError(
                            "Application data tree exceeds the secure startup scan limit"
                        )
                    try:
                        entry_stat = entry.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    if stat.S_ISLNK(entry_stat.st_mode):
                        continue
                    if stat.S_ISDIR(entry_stat.st_mode):
                        require_service_owner(entry_stat, "directories")
                        path = entry.path
                        restrict_directory(path)
                        pending_dirs.append(path)
                        continue
                    if not stat.S_ISREG(entry_stat.st_mode):
                        continue
                    file_fd = None
                    try:
                        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
                        file_fd = os.open(entry.path, flags)
                        opened_stat = os.fstat(file_fd)
                        if stat.S_ISREG(opened_stat.st_mode):
                            require_service_owner(opened_stat, "files")
                            if opened_stat.st_nlink > 1:
                                raise RuntimeError(
                                    "Application data must not contain hard-linked files"
                                )
                            os.fchmod(file_fd, 0o600)
                    except FileNotFoundError:
                        continue
                    except OSError as exc:
                        if exc.errno in (errno.ELOOP, errno.ENXIO):
                            continue
                        raise
                    finally:
                        if file_fd is not None:
                            os.close(file_fd)


_restrict_data_directory()


def _read_json_backup(path: str) -> Any:
    if os.path.islink(path):
        raise ValueError("Project JSON backup must not be a symlink")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError("Project JSON backup must not be a symlink") from exc
        raise
    with os.fdopen(fd, "rb") as backup_file:
        backup_stat = os.fstat(backup_file.fileno())
        if not stat.S_ISREG(backup_stat.st_mode):
            raise ValueError("Project JSON backup must be a regular file")
        if backup_stat.st_nlink > 1:
            raise ValueError("Project JSON backup must not be hard-linked")
        raw = backup_file.read(MAX_JSON_BACKUP_BYTES + 1)
    if len(raw) > MAX_JSON_BACKUP_BYTES:
        raise ValueError("Project JSON backup exceeds the configured size limit")
    return json.loads(raw.decode("utf-8"))
def _load_signing_secret() -> bytes:
    configured = os.getenv("AISDO_SIGNING_SECRET", "").strip()
    if configured:
        if len(configured.encode("utf-8")) < 32:
            raise RuntimeError("AISDO_SIGNING_SECRET must contain at least 32 bytes")
        return configured.encode("utf-8")

    os.makedirs(DATA_DIR, exist_ok=True)
    secret_path = os.path.join(DATA_DIR, ".aisdo_signing_secret")

    def read_existing_secret() -> bytes:
        if os.path.islink(secret_path):
            raise RuntimeError("Stored AISDO signing secret must not be a symlink")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        try:
            fd = os.open(secret_path, flags)
        except OSError as exc:
            if exc.errno == errno.ELOOP:
                raise RuntimeError("Stored AISDO signing secret must not be a symlink") from exc
            raise
        with os.fdopen(fd, "rb") as secret_file:
            file_stat = os.fstat(secret_file.fileno())
            if not stat.S_ISREG(file_stat.st_mode):
                raise RuntimeError("Stored AISDO signing secret must be a regular file")
            if os.name == "posix" and (
                file_stat.st_uid != os.geteuid() or file_stat.st_nlink != 1
            ):
                raise RuntimeError(
                    "Stored AISDO signing secret must be owned by the service user and have one link"
                )
            secret = secret_file.read(4097)
            if os.name == "posix":
                try:
                    os.fchmod(secret_file.fileno(), 0o600)
                except OSError as exc:
                    raise RuntimeError("Could not restrict stored AISDO signing secret permissions") from exc
                file_stat = os.fstat(secret_file.fileno())
                if file_stat.st_mode & 0o077:
                    raise RuntimeError("Stored AISDO signing secret permissions are not private")
        if len(secret) > 4096:
            raise RuntimeError("Stored AISDO signing secret is too large")
        if len(secret) < 32:
            raise RuntimeError("Stored AISDO signing secret is invalid; configure AISDO_SIGNING_SECRET")
        return secret

    try:
        return read_existing_secret()
    except FileNotFoundError:
        secret = secrets.token_bytes(32)
        try:
            fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as secret_file:
                secret_file.write(secret)
        except FileExistsError:
            return read_existing_secret()
        return secret


SIGNING_SECRET = _load_signing_secret()


class ProjectStorage:
    """Enterprise SQLite WAL storage with tamper-evident SHA-256 hash-chained Audit Trail."""

    def __init__(self, db_path: str = SQLITE_DB_PATH, json_path: str = JSON_BACKUP_PATH):
        self.db_path = db_path
        self.json_path = json_path
        self._audit_pending_lock = threading.Lock()
        self._audit_pending: Dict[str, List[Dict[str, Any]]] = {}
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._verify_and_repair_db()
        self._init_db()
        self._migrate_from_json_if_needed()

    @staticmethod
    def _validate_sqlite_files(db_path: str) -> None:
        """Reject symlinked, special, or shared SQLite database/sidecar files."""
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        for path in (db_path, db_path + "-wal", db_path + "-shm"):
            try:
                path_stat = os.lstat(path)
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(path_stat.st_mode):
                raise RuntimeError("SQLite files must not be symlinks")
            if not stat.S_ISREG(path_stat.st_mode):
                raise RuntimeError("SQLite database and sidecars must be regular files")
            if path_stat.st_nlink > 1:
                raise RuntimeError("SQLite database and sidecars must not be hard-linked")
            try:
                fd = os.open(path, flags)
            except FileNotFoundError:
                continue
            except OSError as exc:
                if exc.errno == errno.ELOOP:
                    raise RuntimeError("SQLite files must not be symlinks") from exc
                raise
            try:
                file_stat = os.fstat(fd)
                if not stat.S_ISREG(file_stat.st_mode):
                    raise RuntimeError("SQLite database and sidecars must be regular files")
                if file_stat.st_nlink > 1:
                    raise RuntimeError("SQLite database and sidecars must not be hard-linked")
            finally:
                os.close(fd)

    @staticmethod
    def _is_sqlite_corruption_error(exc: BaseException) -> bool:
        """Return true only for SQLite errors that establish file corruption.

        Operational errors such as SQLITE_BUSY, SQLITE_IOERR, or permission
        failures must never trigger quarantine: moving a healthy live database
        in response to a transient failure can discard committed WAL data.
        """
        code = getattr(exc, "sqlite_errorcode", None)
        if not isinstance(code, int):
            return False
        primary_code = code & 0xFF
        return primary_code in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB)

    def _verify_and_repair_db(self):
        """Self-healing SQLite engine: Validates database page integrity and restores from projects.json if corrupted."""
        self._validate_sqlite_files(self.db_path)
        if not os.path.exists(self.db_path):
            return
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=5.0)
            res = conn.execute("PRAGMA quick_check;").fetchone()
            if res and res[0] == "ok":
                return
        except sqlite3.DatabaseError as exc:
            if not self._is_sqlite_corruption_error(exc):
                raise
        finally:
            if conn is not None:
                conn.close()

        import shutil, time
        ts = int(time.time())
        corrupt_backup = f"{self.db_path}.corrupt.{ts}"
        try:
            shutil.move(self.db_path, corrupt_backup)
            for ext in ("-wal", "-shm"):
                wal_f = self.db_path + ext
                if os.path.exists(wal_f):
                    os.remove(wal_f)
            print(f"[Storage] Corrupted SQLite DB detected and quarantined to {corrupt_backup}. Rebuilt cleanly from JSON.")
        except Exception as e:
            print(f"[Storage] Repair warning ({type(e).__name__})")

    def _get_conn(self) -> sqlite3.Connection:
        conn = None
        try:
            self._validate_sqlite_files(self.db_path)
            conn = sqlite3.connect(self.db_path, timeout=30.0, factory=_ClosingConnection)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            return conn
        except (sqlite3.DatabaseError, sqlite3.OperationalError) as e:
            if conn is not None:
                conn.close()
            if not self._is_sqlite_corruption_error(e):
                raise
            print(f"[Storage] Runtime SQLite error ({type(e).__name__}); triggering self-healing repair")
            self._verify_and_repair_db()
            # Direct reconnect without recursing endlessly
            self._validate_sqlite_files(self.db_path)
            conn = sqlite3.connect(self.db_path, timeout=30.0, factory=_ClosingConnection)
            try:
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA journal_mode=WAL;")
                conn.execute("PRAGMA synchronous=NORMAL;")
                conn.execute("PRAGMA foreign_keys=ON;")
                return conn
            except BaseException:
                conn.close()
                raise

    def _init_db(self):
        with self._get_conn() as conn:
            audit_heads_table_existed = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'audit_chain_heads'"
            ).fetchone() is not None
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    idea TEXT NOT NULL,
                    project_type TEXT NOT NULL DEFAULT 'enterprise',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS project_id_reservations (
                    id TEXT PRIMARY KEY,
                    reserved_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS deleted_projects (
                    id TEXT PRIMARY KEY,
                    deleted_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS wbs_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    module_name TEXT NOT NULL,
                    assignee TEXT NOT NULL DEFAULT 'Alex (Dev)',
                    priority TEXT NOT NULL DEFAULT 'P0',
                    points INTEGER NOT NULL DEFAULT 5,
                    description TEXT NOT NULL,
                    acceptance_criteria TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PENDING',
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, task_id)
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    seq_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_chain_heads (
                    project_id TEXT PRIMARY KEY,
                    head_seq INTEGER NOT NULL,
                    head_hash TEXT NOT NULL,
                    head_mac TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS consumed_totp_counters (
                    secret_id BLOB PRIMARY KEY,
                    counter INTEGER NOT NULL,
                    consumed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS auth_rate_limits (
                    scope TEXT NOT NULL,
                    identity_hash TEXT NOT NULL,
                    failures INTEGER NOT NULL,
                    blocked_until REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    PRIMARY KEY (scope, identity_hash)
                );

                CREATE TABLE IF NOT EXISTS auth_sessions (
                    token_hash TEXT PRIMARY KEY,
                    expires_at REAL NOT NULL,
                    created_at REAL NOT NULL,
                    auth_epoch TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS idx_audit_project ON audit_logs(project_id, seq_id);
                CREATE INDEX IF NOT EXISTS idx_wbs_project ON wbs_tasks(project_id);

                CREATE TABLE IF NOT EXISTS subsystems (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    subsystem_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    prefix TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    lead_agent TEXT NOT NULL DEFAULT 'Bob (Architect)',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, subsystem_id)
                );

                CREATE TABLE IF NOT EXISTS contracts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    contract_id TEXT NOT NULL,
                    provider_subsystem TEXT NOT NULL,
                    consumer_subsystem TEXT NOT NULL,
                    contract_type TEXT NOT NULL DEFAULT 'REST_OPENAPI',
                    title TEXT NOT NULL,
                    schema_json TEXT NOT NULL DEFAULT '{}',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, contract_id)
                );

                CREATE INDEX IF NOT EXISTS idx_subsystems_proj ON subsystems(project_id);
                CREATE INDEX IF NOT EXISTS idx_contracts_proj ON contracts(project_id);

                CREATE TABLE IF NOT EXISTS spec_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL DEFAULT '',
                    attrs_json TEXT NOT NULL DEFAULT '{}',
                    source_stage INTEGER NOT NULL DEFAULT 2,
                    version INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'APPROVED',
                    content_hash TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, item_id, version)
                );

                CREATE INDEX IF NOT EXISTS idx_spec_items_proj ON spec_items(project_id, item_id);
                CREATE INDEX IF NOT EXISTS idx_spec_items_type ON spec_items(project_id, item_type);

                CREATE TABLE IF NOT EXISTS spec_links (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    from_id TEXT NOT NULL,
                    to_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    stage INTEGER NOT NULL DEFAULT 0,
                    line_no INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    UNIQUE(project_id, from_id, to_id, relation)
                );

                CREATE INDEX IF NOT EXISTS idx_spec_links_from ON spec_links(project_id, from_id);
                CREATE INDEX IF NOT EXISTS idx_spec_links_to ON spec_links(project_id, to_id);

                CREATE TABLE IF NOT EXISTS spec_references (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    stage INTEGER NOT NULL,
                    doc_path TEXT NOT NULL,
                    item_id TEXT NOT NULL,
                    line_no INTEGER NOT NULL DEFAULT 0,
                    valid INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_spec_refs_proj ON spec_references(project_id, stage);

                CREATE TABLE IF NOT EXISTS agent_memories (
                    id TEXT PRIMARY KEY,
                    bank_id TEXT NOT NULL DEFAULT 'global',
                    project_id TEXT NOT NULL DEFAULT '',
                    agent_role TEXT NOT NULL DEFAULT '',
                    memory_type TEXT NOT NULL DEFAULT 'WORLD_FACT',
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tags TEXT NOT NULL DEFAULT '[]',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    confidence REAL NOT NULL DEFAULT 1.0,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    invalidation_reason TEXT NOT NULL DEFAULT '',
                    consolidated_into TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_memories_bank ON agent_memories(bank_id, memory_type, is_active);
                CREATE INDEX IF NOT EXISTS idx_memories_proj ON agent_memories(project_id);

                CREATE VIRTUAL TABLE IF NOT EXISTS agent_memories_fts USING fts5(
                    id UNINDEXED,
                    bank_id,
                    title,
                    content,
                    tags
                );

                CREATE TRIGGER IF NOT EXISTS trg_agent_memories_ai AFTER INSERT ON agent_memories BEGIN
                    INSERT INTO agent_memories_fts(id, bank_id, title, content, tags)
                    VALUES (new.id, new.bank_id, new.title, new.content, new.tags);
                END;

                CREATE TRIGGER IF NOT EXISTS trg_agent_memories_ad AFTER DELETE ON agent_memories BEGIN
                    DELETE FROM agent_memories_fts WHERE id = old.id;
                END;

                CREATE TRIGGER IF NOT EXISTS trg_agent_memories_au AFTER UPDATE ON agent_memories BEGIN
                    DELETE FROM agent_memories_fts WHERE id = old.id;
                    INSERT INTO agent_memories_fts(id, bank_id, title, content, tags)
                    VALUES (new.id, new.bank_id, new.title, new.content, new.tags);
                END;
            """)
            # A worker may finish after deletion on another request/process.
            # Keep its late writes from recreating project data or changing the
            # scope of a row into a deleted project. Global memory remains valid.
            for table, column in [("projects", "id"), *(
                (table, "project_id") for table in PROJECT_SCOPED_TABLES
            )]:
                for operation in ("INSERT", "UPDATE"):
                    conn.execute(
                        f"CREATE TRIGGER IF NOT EXISTS reject_deleted_{table}_{operation.lower()} "
                        f"BEFORE {operation} ON {table} "
                        f"WHEN EXISTS (SELECT 1 FROM deleted_projects WHERE id = NEW.{column}) "
                        "BEGIN SELECT RAISE(ABORT, 'Project has been deleted'); END"
                    )
            # Backfill exactly once when upgrading a database that predates the
            # anchor table. Never recreate a missing anchor on later startups:
            # that would bless a truncated or rewritten audit history.
            if not audit_heads_table_existed:
                project_ids = [r[0] for r in conn.execute("SELECT id FROM projects").fetchall()]
                for project_id in project_ids:
                    legacy_rows = conn.execute(
                        "SELECT seq_id, timestamp, actor, action, details, prev_hash, entry_hash "
                        "FROM audit_logs WHERE project_id = ? ORDER BY seq_id ASC",
                        (project_id,),
                    ).fetchall()
                    previous_hash = "0" * 64
                    for row in legacy_rows:
                        expected_hash = self.compute_audit_hash(
                            previous_hash, project_id, row["timestamp"], row["actor"],
                            row["action"], row["details"],
                        )
                        if row["prev_hash"] != previous_hash or row["entry_hash"] != expected_hash:
                            raise RuntimeError(
                                f"Cannot establish an audit anchor for project {project_id}: legacy chain is invalid"
                            )
                        previous_hash = row["entry_hash"]
                    head_seq = int(legacy_rows[-1]["seq_id"]) if legacy_rows else 0
                    head_hash = previous_hash
                    conn.execute(
                        "INSERT INTO audit_chain_heads (project_id, head_seq, head_hash, head_mac) VALUES (?, ?, ?, ?)",
                        (project_id, head_seq, head_hash, self._audit_head_mac(project_id, head_seq, head_hash)),
                    )
            try:
                conn.execute("ALTER TABLE wbs_tasks ADD COLUMN sprint_version TEXT NOT NULL DEFAULT 'v1.0'")
            except sqlite3.OperationalError:
                pass
            try:
                conn.execute("ALTER TABLE wbs_tasks ADD COLUMN action_type TEXT NOT NULL DEFAULT 'CREATE'")
            except sqlite3.OperationalError:
                pass
            for col_ddl in (
                "ALTER TABLE auth_sessions ADD COLUMN auth_epoch TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN source_file TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN test_file TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN loc INTEGER NOT NULL DEFAULT 0",
                "ALTER TABLE wbs_tasks ADD COLUMN git_commit TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN depends_on TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN subsystem_id TEXT NOT NULL DEFAULT 'core'",
                "ALTER TABLE wbs_tasks ADD COLUMN epic_id TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE wbs_tasks ADD COLUMN tdd_workflow TEXT NOT NULL DEFAULT 'two_agent'",
                "ALTER TABLE subsystems ADD COLUMN repo_url TEXT NOT NULL DEFAULT ''",
                "ALTER TABLE agent_memories ADD COLUMN consolidated_into TEXT NOT NULL DEFAULT ''"
            ):
                try:
                    conn.execute(col_ddl)
                except sqlite3.OperationalError:
                    pass

    @staticmethod
    def compute_audit_hash(prev_hash: str, project_id: str, timestamp: str, actor: str, action: str, details: str) -> str:
        raw = f"{prev_hash}|{project_id}|{timestamp}|{actor}|{action}|{details}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @staticmethod
    def _audit_head_mac(project_id: str, head_seq: int, head_hash: str) -> str:
        message = f"{project_id}|{head_seq}|{head_hash}".encode("utf-8")
        return hmac.new(SIGNING_SECRET, message, hashlib.sha256).hexdigest()

    @staticmethod
    def generate_gate_hmac(
        project_id: str,
        gate_key: str,
        stage_content: str,
        approver: str,
        timestamp: str,
        decision: str,
        comment: str = ""
    ) -> str:
        content_hash = hashlib.sha256((stage_content or "").encode("utf-8")).hexdigest()[:16]
        msg = f"{project_id}:{gate_key}:{content_hash}:{approver}:{timestamp}:{decision}:{comment}".encode("utf-8")
        digest = hmac.new(SIGNING_SECRET, msg, hashlib.sha256).hexdigest().upper()
        return f"SIG-HMAC-{gate_key.upper()}-{digest}"

    def verify_gate_approval(self, project_id: str, project: Dict[str, Any], gate_key: str) -> bool:
        """Verify the current durable approval and audit proof from one read snapshot."""
        try:
            expected_stage = {"gate_1": "2", "gate_2": "3", "gate_3": "7"}.get(gate_key)
            if expected_stage is None or project.get("id") != project_id:
                return False
            with self._get_conn() as conn:
                conn.execute("BEGIN")
                stored = conn.execute(
                    "SELECT payload_json FROM projects WHERE id = ?", (project_id,),
                ).fetchone()
                if stored is None or project.get("_storage_revision") != hashlib.sha256(
                    stored["payload_json"].encode("utf-8")
                ).hexdigest():
                    return False
                durable = json.loads(stored["payload_json"])
                rows = conn.execute(
                    "SELECT seq_id, timestamp, actor, action, details, prev_hash, entry_hash "
                    "FROM audit_logs WHERE project_id = ? ORDER BY seq_id ASC", (project_id,),
                ).fetchall()
                anchor = conn.execute(
                    "SELECT head_seq, head_hash, head_mac FROM audit_chain_heads WHERE project_id = ?",
                    (project_id,),
                ).fetchone()

            workflow = durable.get("workflow", {})
            gates = workflow.get("gates", {})
            gate = gates.get(gate_key)
            if not isinstance(gate, dict) or gate.get("status") != "APPROVED":
                return False
            if project.get("workflow", {}).get("gates", {}).get(gate_key) != gate:
                return False
            signature = gate.get("signature_ref")
            approver = gate.get("approver_id")
            timestamp = gate.get("decided_at")
            if not all(isinstance(value, str) and value for value in (signature, approver, timestamp)):
                return False
            if not re.fullmatch(
                rf"SIG-HMAC-{re.escape(gate_key.upper())}-[0-9A-F]{{64}}", signature
            ):
                return False

            stage_id = str(gate.get("stage_id", ""))
            if stage_id != expected_stage:
                return False
            stages = durable.get("stages", {})
            stage = (stages.get(stage_id) or stages.get(stage_id.zfill(2))
                     or stages.get(stage_id.lstrip("0")) or {})
            supplied_stages = project.get("stages", {})
            supplied_stage = (supplied_stages.get(stage_id) or supplied_stages.get(stage_id.zfill(2))
                              or supplied_stages.get(stage_id.lstrip("0")) or {})
            if (stage.get("status") != "COMPLETED" or stage.get("needs_execution")
                    or any(supplied_stage.get(field) != stage.get(field)
                           for field in ("content", "status", "needs_execution"))):
                return False
            stage_content = stage.get("content", "")
            stored_comment = gate.get("comment", "")
            if not isinstance(stage_content, str) or not isinstance(stored_comment, str):
                return False

            # Empty approval comments are displayed as a generated sentence in
            # the project payload, while the signed value remains empty.
            comment_candidates = {stored_comment, ""}
            if not any(hmac.compare_digest(
                signature,
                self.generate_gate_hmac(
                    project_id, gate_key, stage_content, approver, timestamp,
                    "APPROVED", candidate,
                ),
            ) for candidate in comment_candidates):
                return False

            if not self._verify_audit_chain_state(rows, anchor, project_id).get("valid"):
                return False

            marker = f"[{signature}]"
            return any(row["action"] == "GATE_APPROVED" and marker in row["details"] for row in rows)
        except Exception:
            return False

    def _migrate_from_json_if_needed(self):
        with self._get_conn() as conn:
            count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
            if count > 0:
                return

        if not os.path.exists(self.json_path):
            try:
                from app.seed_data import get_enterprise_seed
                seed = get_enterprise_seed()
                self._write_json_snapshot(seed)
            except Exception:
                return

        try:
            raw_data = _read_json_backup(self.json_path)
            if not isinstance(raw_data, dict):
                raise ValueError("Project JSON backup must contain an object")
            for pid, proj in raw_data.items():
                self.save_project(proj, sync_json=False)
        except Exception as e:
            print(f"[Storage] Migration warning ({type(e).__name__})")

    def append_audit_event(self, project: Dict[str, Any], entry: Dict[str, Any]) -> None:
        """Register a trusted application event for the next project save."""
        project_id = project.get("id")
        if not isinstance(project_id, str) or not project_id or not isinstance(entry, dict):
            raise ValueError("Invalid audit event")
        with self._audit_pending_lock:
            self._audit_pending.setdefault(project_id, []).append(entry)
        project.setdefault("audit_log", []).append(entry)

    def _audit_pending_snapshot(self, project_id: str, entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        entry_ids = {id(entry) for entry in entries}
        with self._audit_pending_lock:
            return [entry for entry in self._audit_pending.get(project_id, []) if id(entry) in entry_ids]

    def _audit_pending_committed(self, project_id: str, committed: List[Dict[str, Any]]) -> None:
        if not committed:
            return
        with self._audit_pending_lock:
            pending = self._audit_pending.get(project_id, [])
            committed_ids = {id(entry) for entry in committed}
            remaining = [entry for entry in pending if id(entry) not in committed_ids]
            if remaining:
                self._audit_pending[project_id] = remaining
            else:
                self._audit_pending.pop(project_id, None)

    def _sync_audit_chain(self, conn: sqlite3.Connection, project_id: str, audit_entries: List[Dict[str, Any]], trusted_entries: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
        """Ensures all audit entries for a project are persisted in audit_logs with cryptographic hash chaining."""
        existing_rows = conn.execute(
            "SELECT seq_id, timestamp, actor, action, details, prev_hash, entry_hash FROM audit_logs WHERE project_id = ? ORDER BY seq_id ASC",
            (project_id,)
        ).fetchall()

        existing_count = len(existing_rows)
        anchor = conn.execute(
            "SELECT head_seq, head_hash, head_mac FROM audit_chain_heads WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        project_exists = conn.execute(
            "SELECT 1 FROM projects WHERE id = ?", (project_id,)
        ).fetchone() is not None
        if project_exists and anchor is None:
            raise ValueError("Refusing to modify a project with a missing audit head anchor")
        if existing_count:
            verification = self._verify_audit_chain_state(existing_rows, anchor, project_id)
            if not verification["valid"]:
                raise ValueError("Refusing to modify an invalid audit chain")
        elif anchor is not None:
            verification = self._verify_audit_chain_state(existing_rows, anchor, project_id)
            if not verification["valid"]:
                raise ValueError("Refusing to modify an invalid audit head anchor")

        # Persisted rows are authoritative. A caller cannot create signed audit
        # entries by editing the project's serialized audit_log payload.
        if project_exists or existing_count or anchor is not None:
            audit_entries = list(trusted_entries or [])
        elif trusted_entries:
            audit_entries = list(audit_entries) + list(trusted_entries)

        last_hash = existing_rows[-1]["entry_hash"] if existing_rows else "0" * 64

        enriched_entries: List[Dict[str, Any]] = [{
            "timestamp": row["timestamp"],
            "actor": row["actor"],
            "action": row["action"],
            "details": row["details"],
            "prev_hash": row["prev_hash"],
            "entry_hash": row["entry_hash"],
        } for row in existing_rows]
        for entry in audit_entries:
            ts = entry.get("timestamp") or datetime.now().isoformat()
            actor = entry.get("actor", "System")
            action = entry.get("action", "EVENT")
            details = entry.get("details", "")

            entry_hash = self.compute_audit_hash(last_hash, project_id, ts, actor, action, details)
            conn.execute(
                "INSERT INTO audit_logs (project_id, timestamp, actor, action, details, prev_hash, entry_hash) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (project_id, ts, actor, action, details, last_hash, entry_hash)
            )
            enriched_entries.append({
                "timestamp": ts,
                "actor": actor,
                "action": action,
                "details": details,
                "prev_hash": last_hash,
                "entry_hash": entry_hash
            })
            last_hash = entry_hash

        tail = conn.execute(
            "SELECT seq_id, entry_hash FROM audit_logs WHERE project_id = ? ORDER BY seq_id DESC LIMIT 1",
            (project_id,),
        ).fetchone()
        head_seq = int(tail["seq_id"]) if tail else 0
        head_hash = tail["entry_hash"] if tail else "0" * 64
        conn.execute(
            "INSERT INTO audit_chain_heads (project_id, head_seq, head_hash, head_mac) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(project_id) DO UPDATE SET head_seq=excluded.head_seq, head_hash=excluded.head_hash, head_mac=excluded.head_mac",
            (project_id, head_seq, head_hash, self._audit_head_mac(project_id, head_seq, head_hash)),
        )

        return enriched_entries

    def _verify_audit_chain_state(self, rows, anchor, project_id: str) -> Dict[str, Any]:
        """Verify an audit chain against its stored HMAC anchor inside the caller's transaction."""
        if anchor is None:
            return {"valid": False, "reason": "audit_head_anchor_missing"}

        previous_hash = "0" * 64
        for row in rows:
            expected = self.compute_audit_hash(
                previous_hash, project_id, row["timestamp"], row["actor"],
                row["action"], row["details"],
            )
            if row["prev_hash"] != previous_hash or row["entry_hash"] != expected:
                return {
                    "valid": False,
                    "entries_checked": len(rows),
                    "tampered_seq_id": row["seq_id"],
                    "reason": "audit_entry_hash_mismatch",
                }
            previous_hash = row["entry_hash"]

        head_seq = int(anchor["head_seq"])
        actual_seq = int(rows[-1]["seq_id"]) if rows else 0
        expected_mac = self._audit_head_mac(project_id, head_seq, anchor["head_hash"])
        if not hmac.compare_digest(anchor["head_mac"], expected_mac):
            return {"valid": False, "reason": "audit_head_anchor_invalid"}
        if actual_seq != head_seq or previous_hash != anchor["head_hash"]:
            return {"valid": False, "reason": "audit_log_truncated_or_head_mismatch"}
        return {"valid": True, "entries_checked": len(rows), "head_hash": previous_hash}

    def verify_audit_chain(self, project_id: str) -> Dict[str, Any]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT seq_id, timestamp, actor, action, details, prev_hash, entry_hash FROM audit_logs WHERE project_id = ? ORDER BY seq_id ASC",
                (project_id,)
            ).fetchall()
            anchor = conn.execute(
                "SELECT head_seq, head_hash, head_mac FROM audit_chain_heads WHERE project_id = ?",
                (project_id,),
            ).fetchone()

        result = self._verify_audit_chain_state(rows, anchor, project_id)
        if result["valid"]:
            result["storage_engine"] = "SQLite WAL + SHA-256 Hash Chain with HMAC-Anchored Head"
        return result

    def save_wbs_tasks(self, project_id: str, tasks: List[Dict[str, Any]], sprint_version: str = "v1.0"):
        now_iso = datetime.now().isoformat()
        with self._get_conn() as conn:
            for t in tasks:
                s_ver = t.get("sprint_version") or sprint_version or "v1.0"
                act_type = t.get("action_type") or "CREATE"
                dep_on = t.get("depends_on") or ""
                sub_id = t.get("subsystem_id") or "core"
                ep_id = t.get("epic_id") or ""
                tdd_wf = str(t.get("tdd_workflow") or "two_agent").lower()
                conn.execute("""
                    INSERT INTO wbs_tasks (project_id, task_id, title, module_name, assignee, priority, points, description, acceptance_criteria, status, sprint_version, action_type, depends_on, subsystem_id, epic_id, tdd_workflow, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, task_id) DO UPDATE SET
                        title=excluded.title,
                        module_name=excluded.module_name,
                        assignee=excluded.assignee,
                        priority=excluded.priority,
                        points=excluded.points,
                        description=excluded.description,
                        acceptance_criteria=excluded.acceptance_criteria,
                        status=CASE WHEN wbs_tasks.status = 'VERIFIED' AND excluded.status = 'PENDING' THEN 'VERIFIED' ELSE excluded.status END,
                        sprint_version=excluded.sprint_version,
                        action_type=excluded.action_type,
                        depends_on=CASE WHEN excluded.depends_on != '' THEN excluded.depends_on ELSE wbs_tasks.depends_on END,
                        subsystem_id=CASE WHEN excluded.subsystem_id != '' THEN excluded.subsystem_id ELSE wbs_tasks.subsystem_id END,
                        epic_id=CASE WHEN excluded.epic_id != '' THEN excluded.epic_id ELSE wbs_tasks.epic_id END,
                        tdd_workflow=excluded.tdd_workflow,
                        updated_at=excluded.updated_at
                """, (
                    project_id,
                    t.get("task_id", "TSK-01"),
                    t.get("title", "Core Module"),
                    t.get("module_name", "core_module"),
                    t.get("assignee", "Alex (Dev)"),
                    t.get("priority", "P0"),
                    int(t.get("points", 5)),
                    t.get("description", ""),
                    t.get("acceptance_criteria", ""),
                    t.get("status", "PENDING"),
                    s_ver,
                    act_type,
                    dep_on,
                    sub_id,
                    ep_id,
                    tdd_wf,
                    now_iso
                ))

    def upsert_single_wbs_task(self, project_id: str, task: Dict[str, Any], *, _conn=None) -> Dict[str, Any]:
        now_iso = datetime.now().isoformat()
        tdd_wf = str(task.get("tdd_workflow") or "two_agent").lower()
        with (nullcontext(_conn) if _conn is not None else self._get_conn()) as conn:
            if "_expected_updated_at" in task:
                if _conn is None:
                    conn.execute("BEGIN IMMEDIATE")
                current = conn.execute(
                    "SELECT updated_at FROM wbs_tasks WHERE project_id = ? AND task_id = ?",
                    (project_id, task["task_id"]),
                ).fetchone()
                if current is None or current["updated_at"] != task["_expected_updated_at"]:
                    raise ProjectRevisionConflict("Task changed during execution; reload before retrying")
            conn.execute("""
                INSERT INTO wbs_tasks (
                    project_id, task_id, title, module_name, assignee, priority, points,
                    description, acceptance_criteria, status, sprint_version, action_type,
                    depends_on, source_file, test_file, loc, git_commit, subsystem_id, epic_id, tdd_workflow, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id, task_id) DO UPDATE SET
                    title=excluded.title,
                    module_name=excluded.module_name,
                    assignee=excluded.assignee,
                    priority=excluded.priority,
                    points=excluded.points,
                    description=excluded.description,
                    acceptance_criteria=excluded.acceptance_criteria,
                    status=excluded.status,
                    sprint_version=excluded.sprint_version,
                    action_type=excluded.action_type,
                    depends_on=excluded.depends_on,
                    source_file=CASE WHEN excluded.source_file != '' THEN excluded.source_file ELSE wbs_tasks.source_file END,
                    test_file=CASE WHEN excluded.test_file != '' THEN excluded.test_file ELSE wbs_tasks.test_file END,
                    loc=CASE WHEN excluded.loc > 0 THEN excluded.loc ELSE wbs_tasks.loc END,
                    git_commit=CASE WHEN excluded.git_commit != '' THEN excluded.git_commit ELSE wbs_tasks.git_commit END,
                    subsystem_id=CASE WHEN excluded.subsystem_id != '' THEN excluded.subsystem_id ELSE wbs_tasks.subsystem_id END,
                    epic_id=CASE WHEN excluded.epic_id != '' THEN excluded.epic_id ELSE wbs_tasks.epic_id END,
                    tdd_workflow=excluded.tdd_workflow,
                    updated_at=excluded.updated_at
            """, (
                project_id,
                task["task_id"],
                task.get("title", "Custom Task"),
                task.get("module_name", "custom_module"),
                task.get("assignee", "Alex (Dev)"),
                task.get("priority", "P0"),
                int(task.get("points", 5)),
                task.get("description", ""),
                task.get("acceptance_criteria", ""),
                task.get("status", "PENDING"),
                task.get("sprint_version", "v1.0"),
                task.get("action_type", "CREATE"),
                task.get("depends_on", ""),
                task.get("source_file", ""),
                task.get("test_file", ""),
                int(task.get("loc", 0)),
                task.get("git_commit", ""),
                task.get("subsystem_id", "core"),
                task.get("epic_id", ""),
                tdd_wf,
                now_iso
            ))
            if task.get("_clear_verification"):
                conn.execute(
                    "UPDATE wbs_tasks SET source_file = '', test_file = '', loc = 0, git_commit = '' "
                    "WHERE project_id = ? AND task_id = ?", (project_id, task["task_id"]),
                )
            result = self.get_single_wbs_task(project_id, task["task_id"], _conn=conn)
        return result or task

    def get_single_wbs_task(self, project_id: str, task_id: str, *, _conn=None) -> Optional[Dict[str, Any]]:
        with (nullcontext(_conn) if _conn is not None else self._get_conn()) as conn:
            row = conn.execute(
                "SELECT task_id, title, module_name, assignee, priority, points, description, acceptance_criteria, status, sprint_version, action_type, depends_on, source_file, test_file, loc, git_commit, subsystem_id, epic_id, tdd_workflow, updated_at FROM wbs_tasks WHERE project_id = ? AND task_id = ?",
                (project_id, task_id)
            ).fetchone()
            return dict(row) if row else None

    def delete_single_wbs_task(self, project_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        existing = self.get_single_wbs_task(project_id, task_id)
        if not existing:
            return None
        with self._get_conn() as conn:
            conn.execute(
                "DELETE FROM wbs_tasks WHERE project_id = ? AND task_id = ?",
                (project_id, task_id)
            )
        return existing

    def get_wbs_tasks(self, project_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT task_id, title, module_name, assignee, priority, points, description, acceptance_criteria, status, sprint_version, action_type, depends_on, source_file, test_file, loc, git_commit, subsystem_id, epic_id, tdd_workflow, updated_at FROM wbs_tasks WHERE project_id = ? ORDER BY task_id ASC",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def save_subsystems(self, project_id: str, subsystems: List[Dict[str, Any]], *, _conn=None):
        now_iso = datetime.now().isoformat()
        with (nullcontext(_conn) if _conn is not None else self._get_conn()) as conn:
            for s in subsystems:
                conn.execute("""
                    INSERT INTO subsystems (project_id, subsystem_id, name, prefix, description, lead_agent, status, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, subsystem_id) DO UPDATE SET
                        name=excluded.name,
                        prefix=excluded.prefix,
                        description=excluded.description,
                        lead_agent=excluded.lead_agent,
                        status=excluded.status,
                        updated_at=excluded.updated_at
                """, (
                    project_id,
                    s.get("subsystem_id") or s.get("id", "core"),
                    s.get("name", "Core Subsystem"),
                    s.get("prefix", "CORE"),
                    s.get("description", ""),
                    s.get("lead_agent", "Bob (Architect)"),
                    s.get("status", "ACTIVE"),
                    now_iso
                ))

    def set_subsystem_repo_url(self, project_id: str, subsystem_id: str, repo_url: str) -> None:
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE subsystems SET repo_url = ?, updated_at = ? WHERE project_id = ? AND subsystem_id = ?",
                (repo_url.strip(), datetime.now().isoformat(), project_id, subsystem_id)
            )

    def get_subsystems(self, project_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT subsystem_id, name, prefix, description, lead_agent, status, repo_url, updated_at FROM subsystems WHERE project_id = ? ORDER BY id ASC",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def save_contracts(self, project_id: str, contracts: List[Dict[str, Any]], *, _conn=None):
        now_iso = datetime.now().isoformat()
        with (nullcontext(_conn) if _conn is not None else self._get_conn()) as conn:
            for c in contracts:
                schema_str = json.dumps(c.get("schema", {}), ensure_ascii=False) if isinstance(c.get("schema"), dict) else str(c.get("schema_json") or "{}")
                conn.execute("""
                    INSERT INTO contracts (project_id, contract_id, provider_subsystem, consumer_subsystem, contract_type, title, schema_json, status, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, contract_id) DO UPDATE SET
                        provider_subsystem=excluded.provider_subsystem,
                        consumer_subsystem=excluded.consumer_subsystem,
                        contract_type=excluded.contract_type,
                        title=excluded.title,
                        schema_json=excluded.schema_json,
                        status=excluded.status,
                        updated_at=excluded.updated_at
                """, (
                    project_id,
                    c.get("contract_id", "CTR-01"),
                    c.get("provider_subsystem", "core"),
                    c.get("consumer_subsystem", "*"),
                    c.get("contract_type", "REST_OPENAPI"),
                    c.get("title", "Interface Contract"),
                    schema_str,
                    c.get("status", "ACTIVE"),
                    now_iso
                ))

    def get_contracts(self, project_id: str) -> List[Dict[str, Any]]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT contract_id, provider_subsystem, consumer_subsystem, contract_type, title, schema_json, status, updated_at FROM contracts WHERE project_id = ? ORDER BY id ASC",
                (project_id,)
            ).fetchall()
            res = []
            for r in rows:
                item = dict(r)
                try:
                    item["schema"] = json.loads(item.get("schema_json", "{}"))
                except Exception:
                    item["schema"] = {}
                res.append(item)
            return res

    # =========================================================================
    # CANONICAL SPECIFICATION REGISTRY & TRACEABILITY
    # =========================================================================

    def save_spec_items(self, project_id: str, items: List[Dict[str, Any]], version: int = 1, *, snapshot: bool = False) -> int:
        """Persists canonical specification items extracted from Stage 02 PRD."""
        now_iso = datetime.now().isoformat()
        count = 0
        with self._get_conn() as conn:
            if snapshot:
                # A new revision contains tombstones for removed IDs, preserving history.
                conn.execute("BEGIN IMMEDIATE")
                rows = conn.execute(
                    """SELECT * FROM spec_items WHERE project_id = ? AND version = (
                        SELECT MAX(s.version) FROM spec_items s
                        WHERE s.project_id = spec_items.project_id AND s.item_id = spec_items.item_id
                    )""", (project_id,),
                ).fetchall()
                version = max((row["version"] for row in rows), default=0) + 1
                present = {it["item_id"] for it in items}
                removed = [dict(row) for row in rows if row["item_id"] not in present]
                for row in removed:
                    row["status"] = "REMOVED"
                    row["attrs"] = json.loads(row["attrs_json"] or "{}")
                items = list(items) + removed
            for it in items:
                attrs = it.get("attrs") or {}
                attrs_json = json.dumps(attrs, ensure_ascii=False)
                c_hash = it.get("content_hash") or ""
                if not c_hash:
                    from app.spec_registry import content_hash
                    c_hash = content_hash(it)

                conn.execute(
                    """
                    INSERT INTO spec_items (
                        project_id, item_id, item_type, title, body, attrs_json,
                        source_stage, version, status, content_hash, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, item_id, version) DO UPDATE SET
                        title = excluded.title,
                        body = excluded.body,
                        attrs_json = excluded.attrs_json,
                        source_stage = excluded.source_stage,
                        status = excluded.status,
                        content_hash = excluded.content_hash,
                        updated_at = excluded.updated_at
                    """,
                    (
                        project_id,
                        it["item_id"],
                        it["item_type"],
                        it.get("title", ""),
                        it.get("body", ""),
                        attrs_json,
                        it.get("source_stage", 2),
                        version,
                        it.get("status", "APPROVED"),
                        c_hash,
                        now_iso
                    )
                )
                count += 1
        return count

    def get_spec_items(
        self,
        project_id: str,
        version: Optional[int] = None,
        item_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves canonical specification items for a project."""
        query = "SELECT item_id, item_type, title, body, attrs_json, source_stage, version, status, content_hash, updated_at FROM spec_items WHERE project_id = ?"
        params: List[Any] = [project_id]

        if version is not None:
            query += " AND version = ?"
            params.append(version)
        else:
            # By default fetch latest version for each item_id
            query += " AND version = (SELECT MAX(version) FROM spec_items s2 WHERE s2.project_id = spec_items.project_id AND s2.item_id = spec_items.item_id)"

        query += " AND status != 'REMOVED'"

        if item_type:
            query += " AND item_type = ?"
            params.append(item_type)

        query += " ORDER BY id ASC"

        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            result: List[Dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                try:
                    item["attrs"] = json.loads(item.get("attrs_json", "{}"))
                except Exception:
                    item["attrs"] = {}
                result.append(item)
            return result

    def save_spec_links(self, project_id: str, links: List[Dict[str, Any]]) -> int:
        """Persists cross-specification traceability links."""
        now_iso = datetime.now().isoformat()
        count = 0
        with self._get_conn() as conn:
            for l in links:
                conn.execute(
                    """
                    INSERT INTO spec_links (
                        project_id, from_id, to_id, relation, stage, line_no, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id, from_id, to_id, relation) DO UPDATE SET
                        stage = excluded.stage,
                        line_no = excluded.line_no,
                        updated_at = excluded.updated_at
                    """,
                    (
                        project_id,
                        l["from_id"],
                        l["to_id"],
                        l.get("relation", "traces"),
                        l.get("stage", 0),
                        l.get("line_no", 0),
                        now_iso
                    )
                )
                count += 1
        return count

    def get_spec_links(
        self,
        project_id: str,
        from_id: Optional[str] = None,
        to_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieves specification links for a project."""
        query = "SELECT from_id, to_id, relation, stage, line_no, updated_at FROM spec_links WHERE project_id = ?"
        params: List[Any] = [project_id]

        if from_id:
            query += " AND from_id = ?"
            params.append(from_id)
        if to_id:
            query += " AND to_id = ?"
            params.append(to_id)

        query += " ORDER BY id ASC"

        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def save_spec_references(
        self,
        project_id: str,
        stage_id: int,
        doc_path: str,
        references: List[Dict[str, Any]]
    ) -> int:
        """Records specification references found during document parsing/audits."""
        now_iso = datetime.now().isoformat()
        count = 0
        with self._get_conn() as conn:
            conn.execute("DELETE FROM spec_references WHERE project_id = ? AND stage = ?", (project_id, stage_id))
            for ref in references:
                conn.execute(
                    """
                    INSERT INTO spec_references (
                        project_id, stage, doc_path, item_id, line_no, valid, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        project_id,
                        stage_id,
                        doc_path,
                        ref["item_id"],
                        ref.get("line_no", 0),
                        1 if ref.get("valid", True) else 0,
                        now_iso
                    )
                )
                count += 1
        return count

    def get_spec_traceability_matrix(self, project_id: str) -> Dict[str, Any]:
        """Calculates full bidirectional traceability matrix across REQ, INV, US, SCR, TSK, UAT."""
        items = self.get_spec_items(project_id)
        links = self.get_spec_links(project_id)
        wbs_tasks = self.get_wbs_tasks(project_id)

        forward_map: Dict[str, List[Dict[str, Any]]] = {}
        backward_map: Dict[str, List[Dict[str, Any]]] = {}
        for l in links:
            f_id = l["from_id"]
            t_id = l["to_id"]
            forward_map.setdefault(f_id, []).append(l)
            backward_map.setdefault(t_id, []).append(l)

        matrix: List[Dict[str, Any]] = []
        for it in items:
            if it["item_type"] not in ("REQ", "INV"):
                continue
            item_id = it["item_id"]
            f_links = forward_map.get(item_id, [])
            b_links = backward_map.get(item_id, [])

            connected_ids = set([l["to_id"] for l in f_links] + [l["from_id"] for l in b_links])
            
            stories = [cid for cid in connected_ids if cid.startswith("US")]
            screens = [cid for cid in connected_ids if cid.startswith("SCR")]
            tasks = [cid for cid in connected_ids if cid.startswith("TSK")]
            tests = [cid for cid in connected_ids if cid.startswith("UAT") or cid.startswith("TC")]

            for t in wbs_tasks:
                desc_blob = f"{t.get('title', '')} {t.get('description', '')} {t.get('acceptance_criteria', '')}"
                if item_id in desc_blob and t.get("task_id") not in tasks:
                    tasks.append(t["task_id"])

            covered = bool(stories or tasks or tests)

            matrix.append({
                "item_id": item_id,
                "item_type": it["item_type"],
                "title": it["title"],
                "stories": sorted(stories),
                "screens": sorted(screens),
                "tasks": sorted(tasks),
                "tests": sorted(tests),
                "covered": covered
            })

        total_reqs = len(matrix)
        covered_count = sum(1 for m in matrix if m["covered"])
        coverage_pct = round((covered_count / total_reqs * 100), 1) if total_reqs > 0 else 100.0

        return {
            "project_id": project_id,
            "total_items": len(items),
            "traceability_matrix": matrix,
            "coverage_percentage": coverage_pct,
            "total_requirements": total_reqs,
            "covered_requirements": covered_count
        }

    def load_all(self) -> Dict[str, Any]:
        with self._get_conn() as conn:
            rows = conn.execute("SELECT id, payload_json FROM projects ORDER BY updated_at DESC").fetchall()
            result = {}
            for r in rows:
                try:
                    result[r["id"]] = json.loads(r["payload_json"])
                    result[r["id"]]["_storage_revision"] = hashlib.sha256(r["payload_json"].encode("utf-8")).hexdigest()
                except Exception:
                    pass
            return result

    def save_all(self, data: Dict[str, Any]):
        for _, proj in data.items():
            self.save_project(proj, sync_json=False)
        self._write_json_snapshot(data)

    def _write_json_snapshot(self, data: Optional[Dict[str, Any]] = None):
        temp_path = ""
        try:
            all_data = data if data is not None else self.load_all()
            parent = os.path.dirname(os.path.abspath(self.json_path))
            os.makedirs(parent, exist_ok=True)
            fd, temp_path = tempfile.mkstemp(prefix=".projects-json.", dir=parent)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
                f.flush()
                if os.fstat(f.fileno()).st_size > MAX_JSON_BACKUP_BYTES:
                    raise ValueError("Project JSON snapshot exceeds the configured size limit")
                os.fsync(f.fileno())
            os.replace(temp_path, self.json_path)
            temp_path = ""
        except Exception:
            pass
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        import urllib.parse, unicodedata
        raw = urllib.parse.unquote(project_id) if project_id else ""
        nfc = unicodedata.normalize("NFC", raw)
        nfd = unicodedata.normalize("NFD", raw)
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT payload_json FROM projects WHERE id = ? OR id = ? OR id = ? OR id = ?",
                (project_id, raw, nfc, nfd)
            ).fetchone()
            if not row:
                return None
            proj = json.loads(row["payload_json"])
            canonical_id = proj.get("id", nfc)
            proj["_storage_revision"] = hashlib.sha256(row["payload_json"].encode("utf-8")).hexdigest()
            proj["wbs_tasks"] = self.get_wbs_tasks(canonical_id)
            proj["subsystems"] = self.get_subsystems(canonical_id)
            proj["contracts"] = self.get_contracts(canonical_id)
            proj["audit_verification"] = self.verify_audit_chain(canonical_id)
            if not proj.get("constitution"):
                proj["constitution"] = DEFAULT_PROJECT_CONSTITUTION
            if not isinstance(proj.get("clarifications"), list):
                proj["clarifications"] = []
            return proj

    def get_project_constitution(self, project_id: str) -> str:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Project '{project_id}' not found")
        return proj.get("constitution") or DEFAULT_PROJECT_CONSTITUTION

    def update_project_constitution(self, project_id: str, content: str) -> Dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Project '{project_id}' not found")
        proj["constitution"] = content
        self.append_audit_event(proj, {
            "action": "CONSTITUTION_UPDATE",
            "actor": "Human Architect / PO",
            "timestamp": datetime.now().isoformat(),
            "details": f"Cập nhật Hiến pháp dự án ({len(content)} bytes)"
        })
        self.save_project(proj)
        return proj

    def get_project_clarifications(self, project_id: str) -> List[Dict[str, Any]]:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Project '{project_id}' not found")
        return proj.get("clarifications", [])

    def save_project_clarifications(self, project_id: str, clarifications: List[Dict[str, Any]]) -> Dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Project '{project_id}' not found")
        proj["clarifications"] = clarifications
        self.save_project(proj)
        return proj

    def resolve_spec_clarification(self, project_id: str, item_id: str, resolution: str) -> Dict[str, Any]:
        proj = self.get_project(project_id)
        if not proj:
            raise ValueError(f"Project '{project_id}' not found")
        clarifications = proj.get("clarifications", [])
        found = False
        for c in clarifications:
            if c.get("id") == item_id:
                c["status"] = "RESOLVED"
                c["user_resolution"] = resolution
                c["resolved_at"] = datetime.now().isoformat()
                found = True
                break
        if not found:
            raise ValueError(f"Clarification item '{item_id}' not found")
        proj["clarifications"] = clarifications
        self.append_audit_event(proj, {
            "action": "SPEC_CLARIFICATION_RESOLVED",
            "actor": "Human PO (Fox)",
            "timestamp": datetime.now().isoformat(),
            "details": f"Đã làm rõ {item_id}: {resolution[:120]}"
        })
        self.save_project(proj)
        return proj

    def get_project_privacy_mode(self, project_id: str) -> Optional[bool]:
        """Read only the persisted privacy policy for request-scoped engine routing."""
        import urllib.parse, unicodedata
        raw = urllib.parse.unquote(project_id) if project_id else ""
        nfc = unicodedata.normalize("NFC", raw)
        nfd = unicodedata.normalize("NFD", raw)
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT payload_json FROM projects WHERE id = ? OR id = ? OR id = ? OR id = ?",
                (project_id, raw, nfc, nfd)
            ).fetchone()
        if row is None:
            return None
        try:
            project = json.loads(row["payload_json"])
        except (TypeError, json.JSONDecodeError):
            # Malformed project data must never downgrade privacy protections.
            return True
        if not isinstance(project, dict):
            return True
        return bool(project.get("privacy_mode", True))

    def reserve_project_id(self, base_id: str, workspace_root: str) -> str:
        """Atomically reserve a collision-free project ID and workspace directory name."""
        base = (base_id or "project").strip("_") or "project"
        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            suffix = 1
            while True:
                candidate = base if suffix == 1 else f"{base}_{suffix}"
                reservation_tables = [("projects", "id"), ("project_id_reservations", "id"),
                                      ("deleted_projects", "id")]
                reservation_tables.extend((table, "project_id") for table in PROJECT_SCOPED_TABLES)
                exists_in_db = conn.execute(
                    " UNION ALL ".join(
                        f"SELECT 1 FROM {table} WHERE {column} = ?"
                        for table, column in reservation_tables
                    ) + " LIMIT 1",
                    [candidate] * len(reservation_tables),
                ).fetchone()
                workspace_path = os.path.join(workspace_root, candidate)
                if not exists_in_db and not os.path.lexists(workspace_path):
                    conn.execute(
                        "INSERT INTO project_id_reservations (id, reserved_at) VALUES (?, ?)",
                        (candidate, datetime.now().isoformat()),
                    )
                    return candidate
                suffix += 1

    def release_project_id(self, project_id: str) -> None:
        with self._get_conn() as conn:
            conn.execute("DELETE FROM project_id_reservations WHERE id = ?", (project_id,))

    def consume_totp_counter(self, secret_id: bytes, counter: int) -> bool:
        """Atomically persist a TOTP counter so replay checks cover all workers."""
        if not isinstance(secret_id, bytes) or len(secret_id) != hashlib.sha256().digest_size:
            return False
        if not isinstance(counter, int) or counter < 0:
            return False
        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT counter FROM consumed_totp_counters WHERE secret_id = ?",
                (secret_id,),
            ).fetchone()
            if row is not None and counter <= row["counter"]:
                conn.rollback()
                return False
            conn.execute(
                "INSERT INTO consumed_totp_counters (secret_id, counter, consumed_at) VALUES (?, ?, ?) "
                "ON CONFLICT(secret_id) DO UPDATE SET counter = excluded.counter, consumed_at = excluded.consumed_at",
                (secret_id, counter, datetime.now().isoformat()),
            )
            return True

    @staticmethod
    def _auth_identity_hash(identity: str) -> str:
        return hashlib.sha256(identity.encode("utf-8", errors="replace")).hexdigest()

    def auth_rate_limit_blocked_until(self, scope: str, identity: str) -> float:
        """Return a shared auth lockout deadline without storing raw client identifiers."""
        if scope not in {"admin_login", "gate_approval"}:
            return 0.0
        identity_hash = self._auth_identity_hash(identity)
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT blocked_until FROM auth_rate_limits WHERE scope = ? AND identity_hash = ?",
                (scope, identity_hash),
            ).fetchone()
        return float(row["blocked_until"]) if row else 0.0

    def begin_auth_attempt(
        self, scope: str, identity: str, *, threshold: int = 5, block_seconds: int = 60
    ) -> tuple[bool, float]:
        """Atomically reserve an authentication attempt before checking a secret.

        The reservation and lockout check share one write transaction so parallel
        requests cannot all pass a stale pre-check before failures are recorded.
        The request that reaches the threshold is still allowed to authenticate;
        later requests are blocked until the deadline.
        """
        if scope not in {"admin_login", "gate_approval"}:
            raise ValueError("Unknown authentication rate-limit scope")
        if not isinstance(identity, str) or not identity:
            identity = "unknown"
        threshold = max(1, min(int(threshold), 100))
        block_seconds = max(1, min(int(block_seconds), 86_400))
        identity_hash = self._auth_identity_hash(identity)
        now = time.time()
        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT failures, blocked_until FROM auth_rate_limits "
                "WHERE scope = ? AND identity_hash = ?",
                (scope, identity_hash),
            ).fetchone()
            if row and float(row["blocked_until"]) > now:
                conn.rollback()
                return False, float(row["blocked_until"])

            failures = (int(row["failures"]) if row else 0) + 1
            blocked_until = now + block_seconds if failures >= threshold else 0.0
            conn.execute(
                "INSERT INTO auth_rate_limits (scope, identity_hash, failures, blocked_until, updated_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(scope, identity_hash) DO UPDATE SET "
                "failures = excluded.failures, blocked_until = excluded.blocked_until, updated_at = excluded.updated_at",
                (scope, identity_hash, failures, blocked_until, now),
            )
            conn.execute(
                "DELETE FROM auth_rate_limits WHERE rowid IN (SELECT rowid FROM auth_rate_limits "
                "ORDER BY updated_at DESC LIMIT -1 OFFSET 8192)"
            )
        return True, blocked_until

    def record_auth_failure(
        self, scope: str, identity: str, *, threshold: int = 5, block_seconds: int = 60
    ) -> float:
        """Atomically advance a per-identity lockout shared by all app workers."""
        if scope not in {"admin_login", "gate_approval"}:
            raise ValueError("Unknown authentication rate-limit scope")
        if not isinstance(identity, str) or not identity:
            identity = "unknown"
        threshold = max(1, min(int(threshold), 100))
        block_seconds = max(1, min(int(block_seconds), 86_400))
        identity_hash = self._auth_identity_hash(identity)
        now = time.time()
        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT failures FROM auth_rate_limits WHERE scope = ? AND identity_hash = ?",
                (scope, identity_hash),
            ).fetchone()
            failures = (int(row["failures"]) if row else 0) + 1
            blocked_until = now + block_seconds if failures >= threshold else 0.0
            conn.execute(
                "INSERT INTO auth_rate_limits (scope, identity_hash, failures, blocked_until, updated_at) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(scope, identity_hash) DO UPDATE SET "
                "failures = excluded.failures, blocked_until = excluded.blocked_until, updated_at = excluded.updated_at",
                (scope, identity_hash, failures, blocked_until, now),
            )
            conn.execute(
                "DELETE FROM auth_rate_limits WHERE rowid IN (SELECT rowid FROM auth_rate_limits "
                "ORDER BY updated_at DESC LIMIT -1 OFFSET 8192)"
            )
        return blocked_until

    def clear_auth_failures(self, scope: str, identity: str) -> None:
        if scope not in {"admin_login", "gate_approval"}:
            return
        identity_hash = self._auth_identity_hash(identity)
        with self._get_conn() as conn:
            conn.execute(
                "DELETE FROM auth_rate_limits WHERE scope = ? AND identity_hash = ?",
                (scope, identity_hash),
            )

    @staticmethod
    def _auth_session_hash(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8", errors="replace")).hexdigest()

    def create_auth_session(
        self, token: str, expires_at: float, *, auth_epoch: str = "", max_sessions: int = 4096
    ) -> None:
        if not isinstance(token, str) or not token or not isinstance(expires_at, (int, float)):
            raise ValueError("Invalid auth session")
        if not isinstance(auth_epoch, str):
            raise ValueError("Invalid auth session epoch")
        token_hash = self._auth_session_hash(token)
        now = time.time()
        max_sessions = max(1, min(int(max_sessions), 100_000))
        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (now,))
            conn.execute(
                "DELETE FROM auth_sessions WHERE token_hash IN (SELECT token_hash FROM auth_sessions "
                "ORDER BY created_at DESC LIMIT -1 OFFSET ?)",
                (max_sessions - 1,),
            )
            conn.execute(
                "INSERT INTO auth_sessions (token_hash, expires_at, created_at, auth_epoch) VALUES (?, ?, ?, ?)",
                (token_hash, float(expires_at), now, auth_epoch),
            )

    def auth_session_is_valid(
        self, token: str, now: Optional[float] = None, *, auth_epoch: str = ""
    ) -> bool:
        if not isinstance(token, str) or not token:
            return False
        if not isinstance(auth_epoch, str):
            return False
        now = time.time() if now is None else now
        token_hash = self._auth_session_hash(token)
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT expires_at, auth_epoch FROM auth_sessions WHERE token_hash = ?",
                (token_hash,),
            ).fetchone()
            if row is None:
                return False
            if float(row["expires_at"]) <= now:
                conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))
                return False
            if not hmac.compare_digest(row["auth_epoch"], auth_epoch):
                return False
            return True

    def revoke_auth_session(self, token: str) -> None:
        if not isinstance(token, str) or not token:
            return
        token_hash = self._auth_session_hash(token)
        with self._get_conn() as conn:
            conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_hash,))

    def save_project(
        self, project: Dict[str, Any], sync_json: bool = True, *, privacy_mode: Optional[bool] = None,
        task_updates: Optional[List[Dict[str, Any]]] = None,
        task_deletions: Optional[List[Dict[str, Any]]] = None,
    ):
        if privacy_mode is not None and not isinstance(privacy_mode, bool):
            raise ValueError("privacy_mode must be a boolean")
        project_id = project["id"]
        now_iso = datetime.now().isoformat()
        project["updated_at"] = project.get("updated_at") or now_iso

        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            stored = conn.execute(
                "SELECT payload_json FROM projects WHERE id = ?", (project_id,),
            ).fetchone()
            audit_list = project.get("audit_log", [])
            pending_audit = self._audit_pending_snapshot(project_id, audit_list)
            if stored is not None and project.get("_storage_revision") != hashlib.sha256(
                stored["payload_json"].encode("utf-8")
            ).hexdigest():
                self._audit_pending_committed(project_id, pending_audit)
                raise ProjectRevisionConflict("Project changed during execution; reload before retrying")
            for task in task_updates or []:
                self.upsert_single_wbs_task(project_id, task, _conn=conn)
            for task in task_deletions or []:
                deleted = conn.execute(
                    "DELETE FROM wbs_tasks WHERE project_id = ? AND task_id = ? AND updated_at = ?",
                    (project_id, task["task_id"], task["updated_at"]),
                )
                if deleted.rowcount != 1:
                    raise ProjectRevisionConflict("Task changed before deletion; reload before retrying")
            # Validate the snapshot before touching child tables, and commit
            # every part of this save through the same database transaction.
            if isinstance(project.get("subsystems"), list) and project["subsystems"]:
                self.save_subsystems(project_id, project["subsystems"], _conn=conn)
            if isinstance(project.get("contracts"), list) and project["contracts"]:
                self.save_contracts(project_id, project["contracts"], _conn=conn)
            if privacy_mode is not None:
                project["privacy_mode"] = privacy_mode
            elif stored is not None:
                try:
                    current = json.loads(stored["payload_json"])
                    project["privacy_mode"] = bool(current.get("privacy_mode", True)) if isinstance(current, dict) else True
                except (TypeError, ValueError):
                    project["privacy_mode"] = True
            else:
                project["privacy_mode"] = bool(project.get("privacy_mode", True))
            project["audit_log"] = self._sync_audit_chain(conn, project_id, audit_list, pending_audit)

            payload_str = json.dumps(
                {key: value for key, value in project.items() if key != "_storage_revision"}, ensure_ascii=False,
            )
            conn.execute("""
                INSERT INTO projects (id, name, idea, project_type, status, created_at, updated_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    idea=excluded.idea,
                    project_type=excluded.project_type,
                    status=excluded.status,
                    updated_at=excluded.updated_at,
                    payload_json=excluded.payload_json
            """, (
                project_id,
                project.get("name", project_id),
                project.get("idea", ""),
                project.get("project_type", "enterprise"),
                project.get("status", "ACTIVE"),
                project.get("created_at", now_iso),
                project["updated_at"],
                payload_str
            ))

        project["_storage_revision"] = hashlib.sha256(payload_str.encode("utf-8")).hexdigest()
        self._audit_pending_committed(project_id, pending_audit)

        if sync_json:
            self._write_json_snapshot()

    def list_projects(self) -> List[Dict[str, Any]]:
        return list(self.load_all().values())

    def delete_project(self, project_id: str, workspace_path: str = "") -> Dict[str, Any]:
        """Deletes project records from SQLite and safely moves its workspace directory to system trash (never rm -rf)."""
        if not isinstance(project_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", project_id):
            raise ValueError("Invalid project ID")

        safe_workspace = ""
        if workspace_path:
            expected_root = os.path.abspath(WORKSPACES_ROOT)
            expected_workspace = os.path.join(expected_root, project_id)
            supplied_workspace = os.path.abspath(workspace_path)
            if (os.path.islink(expected_root)
                    or os.path.realpath(expected_root) != expected_root
                    or supplied_workspace != expected_workspace):
                raise ValueError("Refusing to trash a workspace outside the managed project directory")
            try:
                workspace_stat = os.lstat(expected_workspace)
            except FileNotFoundError:
                workspace_stat = None
            if workspace_stat is not None:
                if not stat.S_ISDIR(workspace_stat.st_mode):
                    raise ValueError("Managed project workspace must be a real directory")
                safe_workspace = expected_workspace

        with self._get_conn() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM projects WHERE id = ?", (project_id,)).fetchone() is None:
                return {"deleted": False, "project_id": project_id, "workspace_trashed": False}
            conn.execute(
                "INSERT OR IGNORE INTO deleted_projects (id, deleted_at) VALUES (?, ?)",
                (project_id, datetime.now().isoformat()),
            )
            for table in PROJECT_SCOPED_TABLES:
                conn.execute(f"DELETE FROM {table} WHERE project_id = ?", (project_id,))
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            deleted = cur.rowcount > 0

        with self._audit_pending_lock:
            self._audit_pending.pop(project_id, None)

        trashed_ws = False
        if deleted and safe_workspace and os.path.lexists(safe_workspace):
            try:
                result = run_bounded_command(
                    [trusted_system_binary("trash"), safe_workspace], check=False, timeout=10
                )
                trashed_ws = result.returncode == 0 and not os.path.lexists(safe_workspace)
            except Exception:
                pass

        self._write_json_snapshot()
        return {"deleted": deleted, "project_id": project_id, "workspace_trashed": trashed_ws}

    # =========================================================================
    # COGNITIVE MEMORY (HINDSIGHT-INSPIRED 4-TIER ARCHITECTURE)
    # =========================================================================

    def upsert_memory(
        self, memory: Dict[str, Any], *, supersedes_id: Optional[str] = None,
        resolve_contradictions: bool = False,
        consolidation_sources: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Stores or updates a cognitive memory item in SQLite and syncs to FTS5."""
        now_iso = datetime.now().isoformat()
        mem_id = memory.get("id") or f"mem_{secrets.token_hex(16)}"
        bank_id = memory.get("bank_id", "global")
        project_id = memory.get("project_id", "")
        agent_role = memory.get("agent_role", "")
        memory_type = memory.get("memory_type", "WORLD_FACT")
        title = memory.get("title", "").strip()
        content = memory.get("content", "").strip()
        tags_raw = memory.get("tags", [])
        tags_str = json.dumps(tags_raw if isinstance(tags_raw, list) else [str(tags_raw)], ensure_ascii=False)
        metadata_raw = memory.get("metadata", {})
        metadata_str = json.dumps(metadata_raw if isinstance(metadata_raw, dict) else {}, ensure_ascii=False)
        confidence = float(memory.get("confidence", 1.0))
        is_active = 1 if memory.get("is_active", True) else 0
        invalidation_reason = memory.get("invalidation_reason", "")
        consolidated_into = memory.get("consolidated_into", "")
        created_at = memory.get("created_at", now_iso)
        updated_at = now_iso

        with self._get_conn() as conn:
            if supersedes_id or resolve_contradictions or consolidation_sources is not None:
                conn.execute("BEGIN IMMEDIATE")
            if consolidation_sources is not None:
                if not 2 <= len(consolidation_sources) <= 200:
                    raise ValueError("Consolidation requires 2–200 source memories")
                source_ids = [source["id"] for source in consolidation_sources]
                if len(set(source_ids)) != len(source_ids) or mem_id in source_ids:
                    raise ValueError("Consolidation source IDs must be distinct from the model")
                for source in consolidation_sources:
                    current = conn.execute(
                        "SELECT updated_at, is_active, consolidated_into, project_id, bank_id, "
                        "memory_type FROM agent_memories WHERE id = ?", (source["id"],),
                    ).fetchone()
                    if (current is None or not current["is_active"] or current["consolidated_into"]
                            or current["project_id"] != project_id or current["bank_id"] != bank_id
                            or current["updated_at"] != source.get("updated_at")
                            or current["memory_type"] not in {"EXPERIENCE", "OBSERVATION"}):
                        raise MemoryConsolidationConflict("Consolidation source is stale or outside scope")
            if supersedes_id:
                previous = conn.execute(
                    "SELECT project_id, bank_id FROM agent_memories WHERE id = ?",
                    (supersedes_id,),
                ).fetchone()
                if (previous is None or previous["project_id"] != project_id
                        or previous["bank_id"] != bank_id or supersedes_id == mem_id):
                    raise ValueError("Superseded memory must exist in the same project and bank")
            saved = conn.execute("""
                INSERT INTO agent_memories (
                    id, bank_id, project_id, agent_role, memory_type,
                    title, content, tags, metadata_json, confidence,
                    is_active, invalidation_reason, consolidated_into, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    bank_id = excluded.bank_id,
                    project_id = excluded.project_id,
                    agent_role = excluded.agent_role,
                    memory_type = excluded.memory_type,
                    title = excluded.title,
                    content = excluded.content,
                    tags = excluded.tags,
                    metadata_json = excluded.metadata_json,
                    confidence = excluded.confidence,
                    is_active = excluded.is_active,
                    invalidation_reason = excluded.invalidation_reason,
                    consolidated_into = excluded.consolidated_into,
                    updated_at = excluded.updated_at
                WHERE agent_memories.project_id = excluded.project_id
                    AND agent_memories.bank_id = excluded.bank_id
            """, (
                mem_id, bank_id, project_id, agent_role, memory_type,
                title, content, tags_str, metadata_str, confidence,
                is_active, invalidation_reason, consolidated_into, created_at, updated_at
            ))
            if saved.rowcount != 1:
                raise ValueError("Memory ID already belongs to another project or bank")
            # Save and invalidate in the same transaction. A rejected insertion
            # must leave every existing belief active, including its FTS row.
            if supersedes_id:
                conn.execute(
                    "UPDATE agent_memories SET is_active = 0, invalidation_reason = ?, "
                    "updated_at = ? WHERE id = ? AND project_id = ? AND bank_id = ?",
                    (f"Superseded by memory '{title}' ({mem_id})", now_iso,
                     supersedes_id, project_id, bank_id),
                )
            if resolve_contradictions:
                # SQLite lower()/NOCASE only handle ASCII. Preserve Unicode
                # title matching without collecting all scoped memories in RAM.
                conn.create_function(
                    "aisdo_memory_title_key", 1,
                    lambda value: str(value or "").strip().casefold(),
                    deterministic=True,
                )
                conn.execute(
                    "UPDATE agent_memories SET is_active = 0, invalidation_reason = ?, "
                    "updated_at = ? WHERE project_id = ? AND bank_id = ? "
                    "AND memory_type = ? AND is_active = 1 AND id != ? "
                    "AND aisdo_memory_title_key(title) = ?",
                    (f"Auto-resolved contradiction: updated belief registered in {mem_id}",
                     now_iso, project_id, bank_id, memory_type, mem_id, title.casefold()),
                )
            if consolidation_sources is not None:
                from app.memory_ledger import memory_config
                absorption = float(memory_config()["absorption"])
                ranked = sorted(
                    consolidation_sources,
                    key=lambda source: float((source.get("metadata") or {}).get("intensity", memory_config()["default_intensity"])),
                    reverse=True,
                )
                promoted = ranked[0]
                conn.execute(
                    "UPDATE agent_memories SET is_active = 0, invalidation_reason = ?, "
                    "consolidated_into = ?, updated_at = ? WHERE id = ?",
                    (f"Promoted into gist {mem_id}", mem_id, now_iso, promoted["id"]),
                )
                for source in ranked[1:]:
                    meta = dict(source.get("metadata") or {})
                    meta["intensity"] = round(float(meta.get("intensity", memory_config()["default_intensity"])) * absorption, 4)
                    meta["tier"] = "episode"
                    conn.execute(
                        "UPDATE agent_memories SET metadata_json = ?, is_active = 1, "
                        "consolidated_into = '', updated_at = ? WHERE id = ?",
                        (json.dumps(meta, ensure_ascii=False), now_iso, source["id"]),
                    )

        return {
            "id": mem_id,
            "bank_id": bank_id,
            "project_id": project_id,
            "agent_role": agent_role,
            "memory_type": memory_type,
            "title": title,
            "content": content,
            "tags": json.loads(tags_str),
            "metadata": json.loads(metadata_str),
            "confidence": confidence,
            "is_active": bool(is_active),
            "invalidation_reason": invalidation_reason,
            "consolidated_into": consolidated_into,
            "created_at": created_at,
            "updated_at": updated_at
        }

    def get_memory(self, memory_id: str) -> Optional[Dict[str, Any]]:
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM agent_memories WHERE id = ?", (memory_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["tags"] = json.loads(d["tags"])
            except Exception:
                d["tags"] = []
            try:
                d["metadata"] = json.loads(d["metadata_json"])
            except Exception:
                d["metadata"] = {}
            d["is_active"] = bool(d["is_active"])
            return d

    def search_memories(
        self,
        bank_id: Optional[str] = None,
        query: str = "",
        memory_type: Optional[str] = None,
        agent_role: Optional[str] = None,
        limit: int = 5,
        only_active: bool = True,
        project_id: Optional[str] = None,
        project_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Fast hybrid search: Uses SQLite FTS5 for lexical matching with fallback to LIKE query."""
        clean_q = (query or "").strip()
        try:
            limit = max(1, min(int(limit), 1000))
        except (TypeError, ValueError, OverflowError):
            limit = 5
        if project_ids is not None:
            if not isinstance(project_ids, list) or len(project_ids) > 32 or any(
                not isinstance(scope_id, str) or len(scope_id) > 128
                for scope_id in project_ids
            ):
                raise ValueError("project_ids must contain at most 32 project ID strings")
            project_ids = list(dict.fromkeys(project_ids))
        elif project_id is not None:
            project_ids = [project_id]
        results: List[Dict[str, Any]] = []

        with self._get_conn() as conn:
            if clean_q:
                # Sanitize query for FTS5 (strip punctuation/boolean operators)
                sanitized_terms = re.findall(r"\w+", clean_q, re.UNICODE)
                fts_expr = " OR ".join(sanitized_terms) if sanitized_terms else ""
                if fts_expr:
                    sql = """
                        SELECT m.*, fts.rank
                        FROM agent_memories m
                        JOIN agent_memories_fts fts ON m.id = fts.id
                        WHERE agent_memories_fts MATCH ?
                    """
                    params: List[Any] = [fts_expr]
                    if only_active:
                        sql += " AND m.is_active = 1"
                    if bank_id:
                        sql += " AND m.bank_id = ?"
                        params.append(bank_id)
                    if memory_type:
                        sql += " AND m.memory_type = ?"
                        params.append(memory_type)
                    if agent_role:
                        sql += " AND m.agent_role = ?"
                        params.append(agent_role)
                    if project_ids is not None:
                        if not project_ids:
                            return []
                        sql += " AND m.project_id IN (" + ",".join("?" for _ in project_ids) + ")"
                        params.extend(project_ids)
                    sql += " ORDER BY fts.rank ASC, m.confidence DESC, m.updated_at DESC LIMIT ?"
                    params.append(limit)

                    try:
                        rows = conn.execute(sql, params).fetchall()
                        for r in rows:
                            d = dict(r)
                            try:
                                d["tags"] = json.loads(d["tags"])
                            except Exception:
                                d["tags"] = []
                            try:
                                d["metadata"] = json.loads(d["metadata_json"])
                            except Exception:
                                d["metadata"] = {}
                            d["is_active"] = bool(d["is_active"])
                            results.append(d)
                    except sqlite3.OperationalError:
                        results = []

            # Fallback or empty query
            if not results:
                sql = "SELECT * FROM agent_memories WHERE 1=1"
                params = []
                if only_active:
                    sql += " AND is_active = 1"
                if bank_id:
                    sql += " AND bank_id = ?"
                    params.append(bank_id)
                if memory_type:
                    sql += " AND memory_type = ?"
                    params.append(memory_type)
                if agent_role:
                    sql += " AND agent_role = ?"
                    params.append(agent_role)
                if project_ids is not None:
                    if not project_ids:
                        return []
                    sql += " AND project_id IN (" + ",".join("?" for _ in project_ids) + ")"
                    params.extend(project_ids)
                if clean_q:
                    sql += " AND (title LIKE ? OR content LIKE ?)"
                    params.extend([f"%{clean_q}%", f"%{clean_q}%"])
                sql += " ORDER BY confidence DESC, updated_at DESC LIMIT ?"
                params.append(limit)
                rows = conn.execute(sql, params).fetchall()
                for r in rows:
                    d = dict(r)
                    try:
                        d["tags"] = json.loads(d["tags"])
                    except Exception:
                        d["tags"] = []
                    try:
                        d["metadata"] = json.loads(d["metadata_json"])
                    except Exception:
                        d["metadata"] = {}
                    d["is_active"] = bool(d["is_active"])
                    results.append(d)

        return results

    def list_memories(
        self,
        bank_id: Optional[str] = None,
        memory_type: Optional[str] = None,
        project_id: Optional[str] = None,
        limit: int = 50,
        only_active: bool = True
    ) -> List[Dict[str, Any]]:
        try:
            limit = max(1, min(int(limit), 1000))
        except (TypeError, ValueError, OverflowError):
            limit = 50
        with self._get_conn() as conn:
            sql = "SELECT * FROM agent_memories WHERE 1=1"
            params: List[Any] = []
            if only_active:
                sql += " AND is_active = 1"
            if bank_id:
                sql += " AND bank_id = ?"
                params.append(bank_id)
            if memory_type:
                sql += " AND memory_type = ?"
                params.append(memory_type)
            if project_id is not None:
                sql += " AND project_id = ?"
                params.append(project_id)
            sql += " ORDER BY updated_at DESC LIMIT ?"
            params.append(limit)
            rows = conn.execute(sql, params).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                try:
                    d["tags"] = json.loads(d["tags"])
                except Exception:
                    d["tags"] = []
                try:
                    d["metadata"] = json.loads(d["metadata_json"])
                except Exception:
                    d["metadata"] = {}
                d["is_active"] = bool(d["is_active"])
                out.append(d)
            return out

    def invalidate_memory(self, memory_id: str, reason: str = "") -> bool:
        """Belief update: Marks an older memory as superseded/invalidated due to contradiction."""
        now_iso = datetime.now().isoformat()
        with self._get_conn() as conn:
            cur = conn.execute("""
                UPDATE agent_memories
                SET is_active = 0, invalidation_reason = ?, updated_at = ?
                WHERE id = ?
            """, (reason, now_iso, memory_id))
            return cur.rowcount > 0

    def delete_memory(self, memory_id: str) -> bool:
        with self._get_conn() as conn:
            cur = conn.execute("DELETE FROM agent_memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0

    def list_memory_banks(self, project_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Summarizes distinct memory banks and their statistics."""
        with self._get_conn() as conn:
            sql = """
                SELECT
                    bank_id,
                    COUNT(*) as total_count,
                    SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END) as active_count,
                    SUM(CASE WHEN memory_type = 'WORLD_FACT' THEN 1 ELSE 0 END) as world_facts,
                    SUM(CASE WHEN memory_type = 'EXPERIENCE' THEN 1 ELSE 0 END) as experiences,
                    SUM(CASE WHEN memory_type = 'OBSERVATION' THEN 1 ELSE 0 END) as observations,
                    SUM(CASE WHEN memory_type = 'MENTAL_MODEL' THEN 1 ELSE 0 END) as mental_models,
                    MAX(updated_at) as last_updated
                FROM agent_memories
            """
            params = ()
            if project_id is not None:
                sql += " WHERE project_id = ?"
                params = (project_id,)
            sql += " GROUP BY bank_id ORDER BY total_count DESC"
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]


project_storage = ProjectStorage()
