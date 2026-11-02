"""Linux outer sandbox for Antigravity CLI, including its sandbox escapes."""
import fnmatch
import os
import re
import stat
import sys
import tempfile
from contextlib import contextmanager
from typing import Mapping, Optional, Sequence
from app.filesystem_security import nested_mount_points, validate_agent_workspace_root
from app.engines.gemini_key_proxy import AGENT_GEMINI_RELAY_PORT
from app.system_binaries import trusted_system_binary

from app.sandbox import (
    APPLICATION_DATA,
    APPLICATION_RELEASES,
    APPLICATION_ROOT,
    APPLICATION_WORKSPACES,
    MAX_WORKSPACE_MASK_ENTRIES,
    MAX_WORKSPACE_MASKS,
    SAFE_ENV_EXAMPLES,
    SENSITIVE_WORKSPACE_DIRS,
    SENSITIVE_WORKSPACE_PATTERNS,
    VERSION_CONTROL_DIRS,
    WorkspaceSandboxUnavailable,
)


_HOST_SECRET_DIRS = (
    "/mnt", "/media", "/srv", "/opt", "/boot", "/efi",
    "/var/lib", "/var/backups", "/var/www", "/var/opt", "/var/local",
    "/var/cache", "/var/log", "/var/mail", "/var/spool",
    "/sys/firmware", "/sys/kernel/security", "/sys/fs/bpf", "/sys/fs/cgroup",
    "/etc/ssh", "/etc/ssl/private", "/etc/NetworkManager", "/etc/wireguard",
    "/etc/sssd", "/etc/wpa_supplicant", "/etc/credstore", "/etc/credstore.encrypted",
    "/etc/systemd", "/etc/docker", "/etc/containers", "/etc/pki", "/etc/cloud",
    "/etc/kubernetes", "/etc/ecs", "/etc/amazon", "/etc/profile.d", "/etc/cron.d",
    "/etc/cron.daily", "/etc/cron.hourly", "/etc/cron.monthly", "/etc/cron.weekly",
    "/etc/apt/apt.conf.d", "/etc/ldap", "/etc/openldap", "/etc/libvirt",
    "/etc/openvpn", "/etc/postfix", "/etc/exim4", "/etc/dovecot", "/etc/haproxy",
    "/etc/nginx", "/etc/apache2", "/etc/httpd", "/etc/ansible", "/etc/chef",
    "/etc/puppet", "/etc/salt", "/usr/local/etc", "/etc/sudoers.d",
    "/etc/letsencrypt", "/etc/samba", "/etc/mysql", "/etc/postgresql", "/etc/redis",
    "/etc/apt/auth.conf.d",
)
_HOST_SECRET_FILES = (
    "/etc/shadow", "/etc/gshadow", "/etc/sudoers", "/etc/crypttab",
    "/etc/environment", "/etc/machine-id", "/etc/apt/apt.conf", "/etc/pip.conf",
    "/etc/npmrc", "/etc/yarnrc", "/etc/gitconfig", "/etc/gitattributes",
    "/etc/ldap.secret", "/etc/rsyncd.secrets", "/etc/security/opasswd",
    "/etc/sssd/sssd.conf", "/etc/apt/auth.conf", "/etc/krb5.keytab",
)

_GEMINI_BRIDGE_SOURCE = r'''import fcntl
import ctypes
import os
import platform
import select
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import time

RELAY_SOCKET = "/run/aisdo-relay/relay.sock"
PORT = 38765
os.environ.pop("PYTHONHOME", None)

def enable_loopback():
    control = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        request = bytearray(40)
        request[:2] = b"lo"
        flags = struct.unpack_from("=H", fcntl.ioctl(control.fileno(), 0x8913, request), 16)[0]
        struct.pack_into("=H", request, 16, flags | 0x1)
        fcntl.ioctl(control.fileno(), 0x8914, request)
    finally:
        control.close()

def isolate_network():
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.unshare(0x40000000) != 0:  # CLONE_NEWNET, owned by this user namespace
        raise OSError(ctypes.get_errno(), "could not create the agent network namespace")

def drop_capabilities():
    libc = ctypes.CDLL(None, use_errno=True)
    for capability in range(64):
        if libc.prctl(24, capability, 0, 0, 0) != 0 and ctypes.get_errno() != 22:
            raise OSError(ctypes.get_errno(), "could not drop the capability bounding set")
    if libc.prctl(28, 3, 0, 0, 0) != 0:  # PR_SET_SECUREBITS: NOROOT | NOROOT_LOCKED
        raise OSError(ctypes.get_errno(), "could not lock root capability semantics")
    class CapHeader(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]
    class CapData(ctypes.Structure):
        _fields_ = [("effective", ctypes.c_uint32), ("permitted", ctypes.c_uint32),
                    ("inheritable", ctypes.c_uint32)]
    header = CapHeader(0x20080522, 0)
    data = (CapData * 2)()
    capset_syscalls = {
        "x86_64": 126, "amd64": 126, "i386": 185, "i486": 185,
        "i586": 185, "i686": 185, "aarch64": 91, "arm64": 91,
        "armv6l": 185, "armv7l": 185, "ppc64": 185, "ppc64le": 185,
        "s390x": 185, "riscv64": 91, "loongarch64": 91,
    }
    syscall_number = capset_syscalls.get(platform.machine().lower())
    if syscall_number is None:
        raise RuntimeError("unsupported CPU architecture for dropping agent capabilities")
    libc.syscall.restype = ctypes.c_long
    result = libc.syscall(
        syscall_number,
        ctypes.cast(ctypes.byref(header), ctypes.c_void_p),
        ctypes.cast(ctypes.byref(data), ctypes.c_void_p),
    )
    if result != 0:
        raise OSError(ctypes.get_errno(), "could not drop agent capabilities")
    if libc.prctl(4, 0, 0, 0, 0) != 0:  # PR_SET_DUMPABLE
        raise OSError(ctypes.get_errno(), "could not protect the bridge process")
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "could not prevent privilege escalation")

class BridgeHandler(socketserver.BaseRequestHandler):
    def handle(self):
        upstream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            upstream.settimeout(10)
            upstream.connect(RELAY_SOCKET)
            upstream.settimeout(None)
            peers = {self.request: upstream, upstream: self.request}
            active = set(peers)
            while active:
                readable, _, exceptional = select.select(active, [], active, 60)
                if exceptional:
                    return
                if not readable:
                    return
                for source in readable:
                    target = peers[source]
                    try:
                        data = source.recv(65536)
                    except OSError:
                        return
                    if not data:
                        active.discard(source)
                        try:
                            target.shutdown(socket.SHUT_WR)
                        except OSError:
                            pass
                        continue
                    target.sendall(data)
        except OSError:
            return
        finally:
            upstream.close()

class BridgeServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    daemon_threads = True
    allow_reuse_address = False
    request_queue_size = 16
    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(4)
        super().__init__(address, handler)
    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise
    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

isolate_network()
enable_loopback()
drop_capabilities()
server = BridgeServer(("127.0.0.1", PORT), BridgeHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
ready = False
for _ in range(100):
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.settimeout(0.05)
    try:
        probe.connect(("127.0.0.1", PORT))
        ready = True
    except OSError:
        pass
    finally:
        probe.close()
    if ready:
        break
    time.sleep(0.02)
if not ready:
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)
    raise RuntimeError("Could not start the private Gemini network bridge")
try:
    completed = subprocess.run(sys.argv[1:], check=False)
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)
sys.exit(completed.returncode)
'''


def _within(root: str, path: str) -> bool:
    try:
        return os.path.commonpath((root, path)) == root
    except ValueError:
        return False


def _workspace_secret_masks(workspace: str) -> list[tuple[str, bool]]:
    try:
        root = validate_agent_workspace_root(
            workspace,
            application_root=APPLICATION_ROOT,
            workspaces_root=APPLICATION_WORKSPACES,
        )
    except ValueError as exc:
        raise WorkspaceSandboxUnavailable(str(exc)) from exc
    try:
        if nested_mount_points(root):
            raise WorkspaceSandboxUnavailable("Agent workspace contains a nested mount point")
    except OSError as exc:
        raise WorkspaceSandboxUnavailable("Could not inspect agent workspace mount points") from exc
    home = os.path.realpath(os.path.expanduser("~"))
    protected_roots = (
        os.path.sep, home, "/home", "/root", "/tmp", "/var", "/usr", "/opt",
        "/etc", "/bin", "/lib", "/lib64", "/run", APPLICATION_ROOT,
        APPLICATION_DATA, APPLICATION_RELEASES, APPLICATION_WORKSPACES,
    )
    if root in protected_roots:
        raise WorkspaceSandboxUnavailable("Refusing to expose a host or application data root as the agent workspace")
    if _within(root, APPLICATION_ROOT):
        raise WorkspaceSandboxUnavailable("Refusing to expose a parent of the AISDO application as the agent workspace")
    for protected in (APPLICATION_DATA, APPLICATION_RELEASES):
        if _within(os.path.realpath(protected), root):
            raise WorkspaceSandboxUnavailable("Refusing to expose application data or release storage as the agent workspace")
    root_stat = os.stat(root, follow_symlinks=False)
    root_device = root_stat.st_dev
    pending = [root]
    masks: list[tuple[str, bool]] = []
    entries_seen = 0

    while pending:
        directory = pending.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    entries_seen += 1
                    if entries_seen > MAX_WORKSPACE_MASK_ENTRIES:
                        raise WorkspaceSandboxUnavailable("Workspace too large to inspect safely")
                    name = entry.name.lower()
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError as exc:
                        raise WorkspaceSandboxUnavailable("Could not inspect agent workspace") from exc
                    is_symlink = stat.S_ISLNK(info.st_mode)
                    relative = os.path.relpath(entry.path, root)
                    if is_symlink:
                        if name in VERSION_CONTROL_DIRS:
                            raise WorkspaceSandboxUnavailable("Workspace VCS metadata must not be a symlink")
                        target = os.path.realpath(entry.path)
                        if not _within(root, target):
                            raise WorkspaceSandboxUnavailable("Workspace symlink escapes its root")
                        if name in SENSITIVE_WORKSPACE_DIRS or any(
                            fnmatch.fnmatchcase(name, pattern)
                            for pattern in SENSITIVE_WORKSPACE_PATTERNS
                        ):
                            raise WorkspaceSandboxUnavailable("Sensitive workspace path is a symlink")
                        try:
                            target_stat = os.stat(entry.path, follow_symlinks=True)
                        except OSError as exc:
                            raise WorkspaceSandboxUnavailable("Could not inspect workspace symlink") from exc
                        if target_stat.st_dev != root_device:
                            raise WorkspaceSandboxUnavailable("Workspace symlink crosses a mounted filesystem")
                        continue
                    if info.st_dev != root_device:
                        raise WorkspaceSandboxUnavailable("Workspace contains a mounted filesystem")
                    if stat.S_ISDIR(info.st_mode):
                        if name in VERSION_CONTROL_DIRS or name in SENSITIVE_WORKSPACE_DIRS:
                            masks.append((relative, True))
                        else:
                            pending.append(entry.path)
                    elif stat.S_ISREG(info.st_mode):
                        if info.st_nlink > 1:
                            raise WorkspaceSandboxUnavailable("Workspace contains a hard-linked file")
                        if name in VERSION_CONTROL_DIRS:
                            masks.append((relative, False))
                        elif name in SAFE_ENV_EXAMPLES:
                            continue
                        if any(
                            fnmatch.fnmatchcase(name, pattern)
                            for pattern in SENSITIVE_WORKSPACE_PATTERNS
                        ):
                            masks.append((relative, False))
                    else:
                        raise WorkspaceSandboxUnavailable("Workspace contains a special filesystem entry")
                    if len(masks) > MAX_WORKSPACE_MASKS:
                        raise WorkspaceSandboxUnavailable("Too many workspace secrets to mask safely")
        except OSError as exc:
            raise WorkspaceSandboxUnavailable("Could not inspect agent workspace") from exc
    return masks


def _mount_hidden_host_paths(args: list[str], home: str, workspace: str) -> None:
    hidden = [path for path in (*_HOST_SECRET_DIRS, *_HOST_SECRET_FILES) if os.path.lexists(path)]
    hidden.extend(path for path in (APPLICATION_DATA, APPLICATION_WORKSPACES, APPLICATION_RELEASES)
                  if os.path.lexists(path))
    replaced_mount_roots = (
        "/dev", "/proc", "/run", "/tmp", "/var/tmp", "/home", "/root", home,
    )
    try:
        for mount_path in nested_mount_points(os.path.sep):
            if not any(
                _within(root, mount_path) for root in replaced_mount_roots
            ):
                hidden.append(mount_path)
    except OSError as exc:
        raise WorkspaceSandboxUnavailable(
            "Could not inspect host mount points before starting Antigravity"
        ) from exc
    if os.path.lexists("/sys"):
        hidden.append("/sys")
    system_root_entries = {
        "bin", "dev", "etc", "home", "lib", "lib32", "lib64", "proc",
        "root", "run", "sbin", "sys", "tmp", "usr", "var", "workspace",
        "boot", "efi", "media", "mnt", "opt", "srv",
    }
    try:
        with os.scandir(os.path.sep) as root_entries:
            hidden.extend(
                entry.path for entry in root_entries
                if entry.name not in system_root_entries
            )
    except OSError as exc:
        raise WorkspaceSandboxUnavailable(
            "Could not inspect host root directories before starting Antigravity"
        ) from exc
    # The workspace is also mounted at /workspace. Hide its host-absolute path
    # unless a broader mount already hides it, so secret masks cannot be
    # bypassed by reading the same files through the original path.
    if workspace != "/workspace" and not _within("/workspace", workspace):
        workspace_parent = os.path.dirname(workspace)
        protected_parents = {
            os.path.sep, "/tmp", "/var", "/usr", "/opt", "/etc", "/bin",
            "/lib", "/lib64", APPLICATION_ROOT,
        }
        try:
            parent_contains_runtime = os.path.commonpath(
                (workspace_parent, "/tmp/aisdo-runtime")
            ) == workspace_parent
        except ValueError:
            parent_contains_runtime = False
        if workspace_parent not in protected_parents and not parent_contains_runtime:
            # The project is already bound at /workspace. Masking its host
            # parent also hides sibling projects reachable through the original
            # absolute path without affecting the isolated workspace mount.
            hidden.append(workspace_parent)
        elif workspace_parent not in {"/tmp", "/var/tmp", "/run"} and not parent_contains_runtime:
            hidden.append(workspace)
    for sensitive_file in (".env", ".env.local", ".env.production"):
        path = os.path.join(APPLICATION_ROOT, sensitive_file)
        if os.path.lexists(path):
            hidden.append(path)

    # /home and /root are replaced as whole filesystems below; don't add child
    # destinations that would no longer have a parent mountpoint.
    hidden = [path for path in hidden if not any(
        _within(root, os.path.abspath(path))
        for root in (home, "/home", "/root", "/tmp", "/var/tmp", "/run")
    )]
    masked_roots: list[str] = []
    for path in sorted(set(hidden), key=len):
        if any(_within(masked, path) for masked in masked_roots):
            continue
        if not os.path.lexists(path):
            continue
        if os.path.isdir(path) and not os.path.islink(path):
            args.extend(["--tmpfs", path])
        else:
            args.extend(["--ro-bind", "/dev/null", path])
        masked_roots.append(path)


@contextmanager
def antigravity_outer_sandbox(
    command: Sequence[str],
    *,
    workspace: Optional[str],
    env: Mapping[str, str],
    gemini_relay_socket: Optional[str] = None,
    egress_ca_bundle: Optional[str] = None,
    egress_ca_cert: Optional[str] = None,
):
    """Run agy inside a persistent-workspace, host-isolated Linux namespace.

    The agent gets no host network. Gemini uses a private Unix socket to AISDO;
    proxy egress is restricted to explicitly allowed public package hosts.
    """
    if os.name != "posix" or not sys.platform.startswith("linux"):
        raise WorkspaceSandboxUnavailable("Outer Antigravity isolation requires Linux")
    if not command or not isinstance(command[0], str):
        raise ValueError("Antigravity command is invalid")
    try:
        bwrap = trusted_system_binary("bwrap")
    except (OSError, RuntimeError, ValueError) as exc:
        raise WorkspaceSandboxUnavailable(
            "A protected system bubblewrap binary is required for isolated Antigravity runs"
        ) from exc
    if not gemini_relay_socket or not os.path.isabs(gemini_relay_socket):
        raise WorkspaceSandboxUnavailable("A private Gemini relay socket is required")
    if bool(egress_ca_bundle) != bool(egress_ca_cert):
        raise WorkspaceSandboxUnavailable("Both HTTPS egress CA files are required")
    for ca_path in (egress_ca_bundle, egress_ca_cert):
        if ca_path and (not os.path.isabs(ca_path) or not os.path.isfile(ca_path)):
            raise WorkspaceSandboxUnavailable("HTTPS egress CA file is unavailable")

    temporary_workspace = None
    settings_fd = None
    executable_placeholder_fd = None
    python_placeholder_fd = None
    bridge_script_fd = None
    if workspace:
        workspace_root = validate_agent_workspace_root(
            os.path.abspath(workspace),
            application_root=APPLICATION_ROOT,
            workspaces_root=APPLICATION_WORKSPACES,
        )
    else:
        temporary_workspace = tempfile.TemporaryDirectory(prefix="aisdo-agy-workspace-")
        workspace_root = temporary_workspace.name

    try:
        masks = _workspace_secret_masks(workspace_root)
        executable = os.path.realpath(command[0])
        if not os.path.isfile(executable) or not os.access(executable, os.X_OK):
            raise WorkspaceSandboxUnavailable("Antigravity executable is not an executable regular file")

        settings_fd = os.memfd_create("aisdo-agy-settings", flags=0)
        os.write(settings_fd, b'{"modelProvider":"gemini"}')
        os.lseek(settings_fd, 0, os.SEEK_SET)
        executable_placeholder_fd = os.memfd_create("aisdo-agy-executable", flags=0)
        python_placeholder_fd = os.memfd_create("aisdo-bridge-python", flags=0)
        bridge_script_fd = os.memfd_create("aisdo-gemini-bridge", flags=0)
        bridge_source = _GEMINI_BRIDGE_SOURCE.replace(
            "PORT = 38765", f"PORT = {AGENT_GEMINI_RELAY_PORT}"
        )
        os.write(bridge_script_fd, bridge_source.encode("utf-8"))
        os.lseek(bridge_script_fd, 0, os.SEEK_SET)
        python_executable = os.path.realpath(sys.executable)
        python_prefix = os.path.realpath(sys.base_prefix)
        if (not os.path.isfile(python_executable) or not os.access(python_executable, os.X_OK)
                or not os.path.isdir(python_prefix)):
            raise WorkspaceSandboxUnavailable("Could not stage the Python runtime for the Gemini relay bridge")
        args = [
            bwrap,
            "--unshare-all", "--unshare-user", "--disable-userns", "--assert-userns-disabled",
            "--die-with-parent", "--new-session",
            "--ro-bind", "/", "/",
            "--bind", workspace_root, "/workspace",
            "--tmpfs", "/run",
            "--dir", "/run/aisdo-runtime",
            "--file", str(executable_placeholder_fd), "/run/aisdo-runtime/agy",
            "--ro-bind", executable, "/run/aisdo-runtime/agy",
            "--file", str(python_placeholder_fd), "/run/aisdo-runtime/python",
            "--ro-bind", python_executable, "/run/aisdo-runtime/python",
            "--perms", "0400", "--file", str(bridge_script_fd), "/run/aisdo-runtime/gemini-bridge.py",
            "--dir", "/run/aisdo-python",
            "--ro-bind", python_prefix, "/run/aisdo-python",
            "--dir", "/run/aisdo-relay",
            "--ro-bind", os.path.dirname(gemini_relay_socket), "/run/aisdo-relay",
            "--dir", "/run/aisdo-home",
            "--dir", "/run/aisdo-home/.gemini",
            "--dir", "/run/aisdo-home/.gemini/antigravity-cli",
            "--file", str(settings_fd), "/run/aisdo-home/.gemini/antigravity-cli/settings.json",
        ]
        if egress_ca_bundle:
            args.extend([
                "--ro-bind", egress_ca_bundle, "/run/aisdo-runtime/egress-ca-bundle.pem",
                "--ro-bind", egress_ca_cert, "/run/aisdo-runtime/egress-ca.pem",
            ])
        for path in ("/home", "/root", "/var/tmp"):
            if os.path.isdir(path):
                args.extend(["--tmpfs", path])
        args.extend(["--proc", "/proc", "--dev", "/dev"])
        _mount_hidden_host_paths(
            args, os.path.realpath(os.path.expanduser("~")), workspace_root
        )
        # Mask host temporary data only after binding runtime files and Git
        # metadata sourced from the host's temporary directory.
        args.extend(["--tmpfs", "/tmp", "--chmod", "1777", "/tmp"])
        for relative, is_dir in masks:
            destination = os.path.join("/workspace", relative)
            if is_dir:
                args.extend(["--tmpfs", destination])
            else:
                args.extend(["--ro-bind", "/dev/null", destination])
        args.extend([
            "--chdir", "/workspace",
            "--clearenv",
            "--setenv", "HOME", "/run/aisdo-home",
            "--setenv", "XDG_CONFIG_HOME", "/run/aisdo-home/.config",
            "--setenv", "XDG_CACHE_HOME", "/run/aisdo-home/.cache",
            "--setenv", "XDG_DATA_HOME", "/run/aisdo-home/.local/share",
            "--setenv", "TMPDIR", "/tmp",
            "--setenv", "PYTHONHOME", "/run/aisdo-python",
            "--setenv", "PATH", "/workspace/.venv/bin:/workspace/node_modules/.bin:/usr/local/bin:/usr/bin:/bin",
            "--setenv", "HTTP_PROXY", f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}",
            "--setenv", "HTTPS_PROXY", f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}",
            "--setenv", "http_proxy", f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}",
            "--setenv", "https_proxy", f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}",
            "--setenv", "ALL_PROXY", f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}",
            "--setenv", "all_proxy", f"http://127.0.0.1:{AGENT_GEMINI_RELAY_PORT}",
            "--setenv", "NO_PROXY", "127.0.0.1,localhost,::1",
            "--setenv", "no_proxy", "127.0.0.1,localhost,::1",
            "--cap-add", "CAP_NET_ADMIN",
            "--cap-add", "CAP_SYS_ADMIN",
            "--cap-add", "CAP_SETPCAP",
        ])
        if egress_ca_bundle:
            for variable in (
                "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
                "PIP_CERT", "NPM_CONFIG_CAFILE", "GIT_SSL_CAINFO",
            ):
                args.extend(["--setenv", variable, "/run/aisdo-runtime/egress-ca-bundle.pem"])
            args.extend([
                "--setenv", "NODE_EXTRA_CA_CERTS", "/run/aisdo-runtime/egress-ca.pem",
            ])
        for key in ("LANG", "LC_ALL", "LC_CTYPE", "TERM", "NO_COLOR", "CI",
                    "GEMINI_API_KEY", "GOOGLE_GEMINI_BASE_URL"):
            value = env.get(key)
            if value:
                args.extend(["--setenv", key, value])

        rewritten = ["/run/aisdo-runtime/agy"]
        for argument in command[1:]:
            if workspace and workspace in argument:
                rewritten.append(argument.replace(workspace, "/workspace"))
            else:
                rewritten.append(argument)
        rewritten = [
            "/run/aisdo-runtime/python", "-S",
            "/run/aisdo-runtime/gemini-bridge.py", *rewritten,
        ]
        args.extend(["--", *rewritten])

        relay_env = {
            "PATH": "/usr/bin:/bin",
            "LANG": env.get("LANG", "C.UTF-8"),
            "GEMINI_API_KEY": env["GEMINI_API_KEY"],
            "GOOGLE_GEMINI_BASE_URL": env["GOOGLE_GEMINI_BASE_URL"],
        }
        yield args, relay_env, (
            settings_fd, executable_placeholder_fd, python_placeholder_fd, bridge_script_fd
        )
    finally:
        for descriptor in (settings_fd, executable_placeholder_fd, python_placeholder_fd, bridge_script_fd):
            if descriptor is not None:
                os.close(descriptor)
        if temporary_workspace is not None:
            temporary_workspace.cleanup()
