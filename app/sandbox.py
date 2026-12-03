"""Fail-closed execution boundary for project-controlled test commands."""
import os
import fnmatch
import itertools
import math
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from typing import Mapping, Optional, Sequence
from app.filesystem_security import nested_mount_points, validate_agent_workspace_root
from app.process_security import protect_process_credentials_from_ptrace, MAX_ACCOUNT_PROCESSES
from app.system_binaries import trusted_system_binary


MAX_TEST_OUTPUT_BYTES = 8_000_000
MAX_TEST_TIMEOUT_SECONDS = 300
MAX_WORKSPACE_MASK_ENTRIES = 20_000
MAX_WORKSPACE_MASKS = 1_024
APPLICATION_ROOT = os.path.realpath(os.path.join(os.path.dirname(__file__), os.pardir))
APPLICATION_DATA = os.path.join(APPLICATION_ROOT, "data")
APPLICATION_WORKSPACES = os.path.join(APPLICATION_ROOT, "workspaces")
APPLICATION_RELEASES = os.path.join(APPLICATION_ROOT, "releases")
SENSITIVE_WORKSPACE_PATTERNS = (
    ".env", ".env.*", ".npmrc", ".pypirc", ".netrc", ".git-credentials",
    ".gitconfig", ".yarnrc", ".yarnrc.yml", "auth.json", "settings.xml",
    "settings-security.xml", "gradle.properties", "pip.conf", "pip.ini", "nuget.config",
    "credentials.toml", "_auth", "_authtoken",
    "credentials", "credentials.*", "*credentials.json", "id_rsa", "id_dsa",
    "id_ecdsa", "id_ed25519", "id_ed25519_sk",
    "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore",
    "*.tfstate", "*.tfstate.*", "*.tfvars", "*.auto.tfvars",
    "application_default_credentials.json", "credentials.tfrc.json",
    "credentials.db", "access_tokens.db", "hosts.yml", "hosts.yaml",
)
SAFE_ENV_EXAMPLES = {".env.example", ".env.sample", ".env.template"}
VERSION_CONTROL_DIRS = {".git", ".hg", ".svn", ".bzr"}


def case_variants(value: str) -> tuple[str, ...]:
    """Return every ASCII case spelling for a short security-sensitive name."""
    choices = [tuple(dict.fromkeys((char.lower(), char.upper()))) for char in value]
    return tuple("".join(parts) for parts in itertools.product(*choices))


def case_insensitive_glob_component(value: str) -> str:
    """Build a compact glob component matching ASCII letters in either case."""
    return "".join(
        f"[{char.lower()}{char.upper()}]" if char.isascii() and char.isalpha() else char
        for char in value
    )


SENSITIVE_WORKSPACE_DIRS = {
    ".aws", ".ssh", ".gnupg", ".kube", ".secrets", ".credentials", "credentials", "secrets",
    ".docker", ".azure", ".terraform", ".pulumi", ".cargo", ".bundle", ".gem",
    ".config", ".local", ".claude", ".codex", ".gemini", ".password-store",
}


class WorkspaceSandboxUnavailable(RuntimeError):
    """Raised when the host cannot provide the required test isolation."""


def run_workspace_command(
    command: Sequence[str],
    workspace_path: str,
    *,
    env: Optional[Mapping[str, str]] = None,
    timeout: float = 30,
    max_output_bytes: int = MAX_TEST_OUTPUT_BYTES,
) -> subprocess.CompletedProcess:
    """Run repository-controlled code in a Linux namespace with no host network.

    The project is mounted through a temporary overlay: test writes disappear when
    the command exits, and hard links in the repo cannot modify their host targets.
    """
    if not command or any(not isinstance(arg, str) or "\x00" in arg for arg in command):
        raise ValueError("Test command must be a non-empty argv list")
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
        or timeout > MAX_TEST_TIMEOUT_SECONDS
    ):
        raise ValueError(f"Test timeout must be greater than 0 and at most {MAX_TEST_TIMEOUT_SECONDS} seconds")
    if (
        isinstance(max_output_bytes, bool)
        or not isinstance(max_output_bytes, int)
        or max_output_bytes < 0
        or max_output_bytes > MAX_TEST_OUTPUT_BYTES
    ):
        raise ValueError(f"Test output limit must be between 0 and {MAX_TEST_OUTPUT_BYTES} bytes")
    protect_process_credentials_from_ptrace()
    if os.name != "posix" or not sys.platform.startswith("linux"):
        raise WorkspaceSandboxUnavailable("Secure test execution currently requires Linux namespaces")

    try:
        bwrap = trusted_system_binary("bwrap")
        prlimit = trusted_system_binary("prlimit")
    except (OSError, RuntimeError, ValueError) as exc:
        raise WorkspaceSandboxUnavailable(
            "Protected system bubblewrap (bwrap) and prlimit binaries are required"
        ) from exc
    workspace = validate_agent_workspace_root(
        os.path.abspath(workspace_path),
        application_root=APPLICATION_ROOT,
        workspaces_root=APPLICATION_WORKSPACES,
    )
    try:
        if nested_mount_points(workspace):
            raise WorkspaceSandboxUnavailable("Workspace contains a nested mount point")
    except OSError as exc:
        raise WorkspaceSandboxUnavailable("Could not inspect workspace mount points") from exc
    home = os.path.realpath(os.path.expanduser("~"))
    if workspace in {
        os.path.sep, home, "/home", "/root", "/tmp", "/var", "/usr", "/opt",
        "/etc", "/bin", "/lib", "/lib64", "/run",
    }:
        raise WorkspaceSandboxUnavailable("Refusing to run tests against a filesystem or home root")
    if workspace == "/home":
        raise WorkspaceSandboxUnavailable("Refusing to run tests against a filesystem or home root")
    if workspace == APPLICATION_WORKSPACES:
        raise WorkspaceSandboxUnavailable("Refusing to expose application data or multiple projects as a test workspace")
    for protected_root in (APPLICATION_DATA, APPLICATION_RELEASES):
        try:
            if os.path.commonpath((protected_root, workspace)) == protected_root:
                raise WorkspaceSandboxUnavailable("Refusing to run tests from application data or release storage")
        except ValueError:
            continue
    try:
        if os.path.commonpath((workspace, APPLICATION_ROOT)) == workspace:
            raise WorkspaceSandboxUnavailable("Refusing to run tests against the AISDO application root")
    except ValueError:
        pass

    overlay_ok = False
    overlay_src_ok = False
    try:
        help_proc = subprocess.run([bwrap, "--help"], capture_output=True, text=True, timeout=5)
        help_text = help_proc.stdout + help_proc.stderr
        # Newer bubblewrap requires --overlay-src and resolves it on the host.
        # A private writable copy is compatible with both generations.
        overlay_ok = "--tmp-overlay" in help_text and "--overlay-src" not in help_text
        overlay_src_ok = False
    except (OSError, subprocess.TimeoutExpired):
        overlay_ok = False
    private_copy = ""
    inside = "/tmp/aisdo-workspace"
    if overlay_ok:
        workspace_mount = ["--ro-bind", workspace, inside]
    else:
        # Bubblewrap before 0.11 has no --tmp-overlay. A private copy keeps test
        # writes off the project tree and still runs inside the namespace.
        # The mount point lives under /tmp because the read-only root may not
        # contain /workspace.
        private_copy = tempfile.mkdtemp(prefix="aisdo-sandbox-")
        mounted_workspace = os.path.join(private_copy, "tree")
        shutil.copytree(workspace, mounted_workspace, symlinks=False)
        workspace_mount = ["--bind", mounted_workspace, inside]

    args = [
        prlimit,
        "--as=4294967296",
        "--cpu=120",
        "--fsize=100000000",
        f"--nproc={MAX_ACCOUNT_PROCESSES}",
        "--nofile=256",
        "--core=0",
        "--",
        bwrap,
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--assert-userns-disabled",
        "--die-with-parent",
        "--new-session",
        "--ro-bind", "/", "/",
        "--tmpfs", "/tmp",
        "--chmod", "1777", "/tmp",
        "--dir", "/tmp/aisdo-runtime",
        "--dir", inside,
        *workspace_mount,
    ]

    workspace_masks = []
    metadata_masks = []
    entries_seen = 0
    version_control_dirs = VERSION_CONTROL_DIRS
    try:
        workspace_device = os.stat(workspace, follow_symlinks=False).st_dev
    except OSError as exc:
        raise WorkspaceSandboxUnavailable("Could not safely inspect test workspace") from exc

    def ensure_symlink_stays_in_workspace(path: str) -> None:
        try:
            target = os.path.realpath(path)
            if os.path.commonpath((workspace, target)) != workspace:
                raise WorkspaceSandboxUnavailable("Workspace contains a symlink that escapes its root")
        except ValueError as exc:
            raise WorkspaceSandboxUnavailable("Workspace contains an unsafe symlink") from exc

    pending_dirs = [workspace]
    while pending_dirs:
        root = pending_dirs.pop()
        try:
            entries = os.scandir(root)
            with entries:
                for entry in entries:
                    entries_seen += 1
                    if entries_seen > MAX_WORKSPACE_MASK_ENTRIES:
                        raise WorkspaceSandboxUnavailable(
                            "Workspace too large to inspect safely before test execution"
                        )
                    name = entry.name
                    path = entry.path
                    lowered = name.lower()
                    try:
                        entry_stat = entry.stat(follow_symlinks=False)
                    except OSError as exc:
                        raise WorkspaceSandboxUnavailable(
                            "Could not safely inspect workspace files"
                        ) from exc

                    is_symlink = stat.S_ISLNK(entry_stat.st_mode)
                    if is_symlink:
                        ensure_symlink_stays_in_workspace(path)
                        try:
                            target_stat = os.stat(path, follow_symlinks=True)
                        except OSError as exc:
                            raise WorkspaceSandboxUnavailable(
                                "Could not safely inspect workspace symlink target"
                            ) from exc
                        if target_stat.st_dev != workspace_device:
                            raise WorkspaceSandboxUnavailable(
                                "Workspace symlink crosses a mounted filesystem"
                            )
                    elif entry_stat.st_dev != workspace_device:
                        raise WorkspaceSandboxUnavailable(
                            "Workspace contains a mounted filesystem"
                        )
                    elif stat.S_ISDIR(entry_stat.st_mode):
                        if lowered in version_control_dirs:
                            metadata_masks.append((path, True))
                            if len(metadata_masks) > MAX_WORKSPACE_MASKS:
                                raise WorkspaceSandboxUnavailable(
                                    "Too many version-control metadata paths to mask safely"
                                )
                            continue
                        if lowered in SENSITIVE_WORKSPACE_DIRS:
                            workspace_masks.append((path, True))
                            if len(workspace_masks) > MAX_WORKSPACE_MASKS:
                                raise WorkspaceSandboxUnavailable(
                                    "Too many credential paths to mask safely"
                                )
                            continue
                        pending_dirs.append(path)
                        continue
                    elif not stat.S_ISREG(entry_stat.st_mode):
                        raise WorkspaceSandboxUnavailable(
                            "Workspace contains a special filesystem entry"
                        )

                    if lowered in version_control_dirs:
                        if is_symlink:
                            raise WorkspaceSandboxUnavailable(
                                "Symlinked version-control metadata is not allowed"
                            )
                        metadata_masks.append((path, False))
                        if len(metadata_masks) > MAX_WORKSPACE_MASKS:
                            raise WorkspaceSandboxUnavailable(
                                "Too many version-control metadata paths to mask safely"
                            )
                        continue
                    if lowered in SENSITIVE_WORKSPACE_DIRS:
                        if is_symlink:
                            raise WorkspaceSandboxUnavailable(
                                f"Refusing a symlinked credential directory: {name}"
                            )
                        workspace_masks.append((path, False))
                        if len(workspace_masks) > MAX_WORKSPACE_MASKS:
                            raise WorkspaceSandboxUnavailable("Too many credential paths to mask safely")
                        continue
                    if not is_symlink and entry_stat.st_nlink > 1:
                        raise WorkspaceSandboxUnavailable("Workspace contains a hard-linked file")
                    if lowered in SAFE_ENV_EXAMPLES and not is_symlink:
                        continue
                    if any(fnmatch.fnmatchcase(lowered, pattern) for pattern in SENSITIVE_WORKSPACE_PATTERNS):
                        if is_symlink:
                            raise WorkspaceSandboxUnavailable(f"Refusing a symlinked credential file: {name}")
                        workspace_masks.append((path, False))
                        if len(workspace_masks) > MAX_WORKSPACE_MASKS:
                            raise WorkspaceSandboxUnavailable("Too many credential paths to mask safely")
        except OSError as exc:
            raise WorkspaceSandboxUnavailable("Could not safely inspect workspace directories") from exc

    source_env = dict(env or {})
    host_path = source_env.get("PATH", os.defpath)
    runtime_roots = (
        ".local/bin", ".local/lib", ".local/share/mise", ".bun/bin",
        ".cargo/bin", ".rustup",
    )
    mounted_runtime_paths = []
    for index, relative_path in enumerate(runtime_roots):
        source_path = os.path.realpath(os.path.join(home, relative_path))
        if not os.path.isdir(source_path) or not (source_path == home or source_path.startswith(home + os.sep)):
            continue
        staged_path = f"/tmp/aisdo-runtime/{index}"
        mounted_runtime_paths.append((source_path, os.path.join(home, relative_path), staged_path))

    # Replace the host home with a clean mount, then expose only read-only
    # runtime binaries/libraries needed by the selected test command.
    args.extend(["--tmpfs", home])
    created_dirs = {home}
    for source_path, alias_path, staged_path in mounted_runtime_paths:
        rel_parent = os.path.relpath(os.path.dirname(alias_path), home)
        current = home
        if rel_parent != ".":
            for part in rel_parent.split(os.sep):
                current = os.path.join(current, part)
                if current not in created_dirs:
                    args.extend(["--dir", current])
                    created_dirs.add(current)
        args.extend(["--dir", alias_path, "--ro-bind", source_path, alias_path])

    hidden_paths = []
    # The root filesystem is available read-only for system libraries, but that
    # must not make unrelated user data, mounted volumes, or machine credentials
    # readable to project-controlled test code.
    protected_host_dirs = (
        "/mnt", "/media", "/srv", "/opt", "/boot", "/efi",
        "/var/lib", "/var/backups", "/var/www", "/var/opt", "/var/local",
        "/var/cache", "/var/log", "/var/mail", "/var/spool",
        "/sys/firmware", "/sys/kernel/security", "/sys/fs/bpf", "/sys/fs/cgroup",
        "/etc/ssh", "/etc/ssl/private", "/etc/NetworkManager",
        "/etc/wireguard", "/etc/sssd", "/etc/wpa_supplicant",
        "/etc/credstore", "/etc/credstore.encrypted",
        "/etc/systemd", "/etc/docker", "/etc/containers", "/etc/pki",
        "/etc/cloud", "/etc/kubernetes", "/etc/ecs", "/etc/amazon",
        "/etc/profile.d", "/etc/cron.d", "/etc/cron.daily", "/etc/cron.hourly",
        "/etc/cron.monthly", "/etc/cron.weekly", "/etc/apt/apt.conf.d",
        "/etc/ldap", "/etc/openldap", "/etc/libvirt", "/etc/openvpn",
        "/etc/postfix", "/etc/exim4", "/etc/dovecot", "/etc/haproxy",
        "/etc/nginx", "/etc/apache2", "/etc/httpd",
        "/etc/ansible", "/etc/chef", "/etc/puppet", "/etc/salt",
        "/usr/local/etc",
        "/etc/sudoers.d", "/etc/letsencrypt", "/etc/samba", "/etc/mysql",
        "/etc/postgresql", "/etc/redis", "/etc/apt/auth.conf",
        "/etc/apt/auth.conf.d", "/etc/krb5.keytab",
    )
    hidden_paths.extend(path for path in protected_host_dirs if os.path.lexists(path))
    # The root bind also exposes arbitrary host mountpoints that do not have a
    # well-known name (for example /data or an operator-mounted secret volume).
    # Mask every such mount unless the sandbox replaces that virtual tree below.
    replaced_mount_roots = (
        "/dev", "/proc", "/run", "/tmp", "/var/tmp", "/home", "/root", home,
    )
    try:
        host_mounts = nested_mount_points(os.path.sep)
    except OSError as exc:
        raise WorkspaceSandboxUnavailable(
            "Could not inspect host mount points before test execution"
        ) from exc
    for mount_path in host_mounts:
        if any(
            mount_path == root or mount_path.startswith(root.rstrip(os.path.sep) + os.path.sep)
            for root in replaced_mount_roots
        ):
            continue
        hidden_paths.append(mount_path)
    if os.path.lexists("/sys"):
        hidden_paths.append("/sys")
    # Also hide non-standard directories directly below /. A private data
    # directory can live on the root filesystem without being a mountpoint.
    system_root_entries = {
        "bin", "dev", "etc", "home", "lib", "lib32", "lib64", "proc",
        "root", "run", "sbin", "sys", "tmp", "usr", "var", "workspace",
        "boot", "efi", "media", "mnt", "opt", "srv",
    }
    try:
        with os.scandir(os.path.sep) as root_entries:
            for entry in root_entries:
                if entry.name not in system_root_entries:
                    hidden_paths.append(entry.path)
    except OSError as exc:
        raise WorkspaceSandboxUnavailable(
            "Could not inspect host root directories before test execution"
        ) from exc
    # The service may itself run as root. Namespace isolation does not make
    # root-readable host files safe to expose, so mask account/auth material
    # explicitly instead of relying on the caller's host UID permissions.
    protected_host_files = (
        "/etc/shadow", "/etc/gshadow", "/etc/sudoers", "/etc/crypttab",
        "/etc/environment", "/etc/machine-id", "/etc/apt/apt.conf",
        "/etc/pip.conf", "/etc/npmrc", "/etc/yarnrc", "/etc/gitconfig",
        "/etc/gitattributes",
        "/etc/ldap.secret", "/etc/rsyncd.secrets",
        "/etc/security/opasswd", "/etc/sssd/sssd.conf",
    )
    hidden_paths.extend(path for path in protected_host_files if os.path.lexists(path))
    if os.path.isdir("/home"):
        # Preserve the current user's isolated HOME/runtime aliases while hiding
        # peer accounts. The project is mounted separately at /workspace.
        for name in os.listdir("/home"):
            peer_home = os.path.join("/home", name)
            try:
                is_current_home = os.path.realpath(peer_home) == home
            except OSError:
                is_current_home = False
            if not is_current_home and os.path.lexists(peer_home):
                hidden_paths.append(peer_home)
    if os.path.isdir("/root") and home != "/root":
        hidden_paths.append("/root")
    try:
        home_contains_application = os.path.commonpath((home, APPLICATION_ROOT)) == home
    except ValueError:
        home_contains_application = False
    if not home_contains_application:
        hidden_paths.extend((APPLICATION_DATA, APPLICATION_WORKSPACES, APPLICATION_RELEASES))
        for sensitive_file in (".env", ".env.local", ".env.production"):
            hidden_paths.append(os.path.join(APPLICATION_ROOT, sensitive_file))
    try:
        workspace_is_in_home = os.path.commonpath((home, workspace)) == home
    except ValueError:
        workspace_is_in_home = False
    if not workspace_is_in_home:
        workspace_parent = os.path.dirname(workspace)
        try:
            parent_contains_runtime = os.path.commonpath((workspace_parent, "/tmp/aisdo-runtime")) == workspace_parent
        except ValueError:
            parent_contains_runtime = False
        if workspace_parent not in {
            os.path.sep, "/tmp", "/var", "/usr", "/opt", "/etc", "/bin", "/lib", "/lib64",
            APPLICATION_ROOT,
        } and not parent_contains_runtime:
            hidden_paths.append(workspace_parent)
        elif workspace_parent not in {"/tmp", "/var/tmp", "/run"} and not parent_contains_runtime:
            # The workspace is separately exposed at /workspace. Mask its
            # original host path too whenever its parent is intentionally left
            # visible; otherwise credential masks on /workspace can be bypassed
            # by reading the same files through the host-absolute path.
            hidden_paths.append(workspace)

    masked_roots = []
    for hidden_path in sorted(set(hidden_paths), key=len):
        if any(os.path.commonpath((masked, hidden_path)) == masked for masked in masked_roots):
            continue
        if not os.path.lexists(hidden_path):
            continue
        if os.path.isdir(hidden_path) and not os.path.islink(hidden_path):
            args.extend(["--tmpfs", hidden_path])
        else:
            args.extend(["--ro-bind", "/dev/null", hidden_path])
        masked_roots.append(hidden_path)

    runtime_alias_roots = [alias for _, alias, _ in mounted_runtime_paths]

    args.extend([
        "--tmpfs", "/run",
        "--tmpfs", "/var/tmp",
        "--proc", "/proc",
        "--dev", "/dev",
        *(["--overlay-src", workspace, "--tmp-overlay", inside] if overlay_ok and overlay_src_ok
          else ["--tmp-overlay", inside] if overlay_ok else []),
        "--chmod", "1777", "/tmp",
    ])
    for host_path, is_dir in workspace_masks:
        rel_path = os.path.relpath(host_path, workspace)
        sandbox_path = os.path.join(inside, rel_path)
        if is_dir:
            args.extend(["--tmpfs", sandbox_path])
        else:
            args.extend(["--ro-bind", "/dev/null", sandbox_path])
    for host_path, is_dir in metadata_masks:
        rel_path = os.path.relpath(host_path, workspace)
        sandbox_path = os.path.join(inside, rel_path)
        if is_dir:
            args.extend(["--tmpfs", sandbox_path])
        else:
            args.extend(["--ro-bind", "/dev/null", sandbox_path])
    args.extend([
        "--chdir", inside,
        "--clearenv",
    ])

    sandbox_paths = []
    for entry in host_path.split(os.pathsep):
        if not entry:
            continue
        real_entry = os.path.realpath(entry)
        if not os.path.isdir(real_entry):
            continue
        if real_entry == workspace or real_entry.startswith(workspace + os.sep):
            mapped = inside + real_entry[len(workspace):]
        elif real_entry == home or real_entry.startswith(home + os.sep):
            if not any(real_entry == root or real_entry.startswith(root + os.sep) for root in runtime_alias_roots):
                continue
            mapped = real_entry
        else:
            mapped = real_entry
        if mapped not in sandbox_paths:
            sandbox_paths.append(mapped)

    safe_env = {
        "HOME": "/tmp",
        "TMPDIR": "/tmp",
        "PATH": os.pathsep.join(sandbox_paths) or "/usr/local/bin:/usr/bin:/bin",
        "LANG": source_env.get("LANG", "C.UTF-8"),
        "PYTHONPATH": inside,
        "PYTHONUSERBASE": os.path.join(home, ".local"),
        "PYTHONUTF8": "1",
    }
    for key in ("LC_ALL", "TZ", "NODE_ENV", "CI"):
        value = source_env.get(key)
        if value:
            safe_env[key] = value
    args.extend(item for key, value in safe_env.items() for item in ("--setenv", key, value))

    visible_command = list(command)
    executable = visible_command[0]
    interpreter = os.path.realpath(executable)
    if os.path.isfile(interpreter) and not interpreter.startswith(("/usr/", "/bin/")):
        prefix = os.path.dirname(os.path.dirname(interpreter))
        lib_dir = os.path.join(prefix, "lib")
        if os.path.isdir(lib_dir) and os.path.basename(os.path.dirname(interpreter)) == "bin":
            args.extend(["--ro-bind", prefix, "/tmp/aisdo-python-prefix"])
            visible_command[0] = "/tmp/aisdo-python-prefix/bin/" + os.path.basename(interpreter)
            args.extend(["--setenv", "LD_LIBRARY_PATH", "/tmp/aisdo-python-prefix/lib"])
        else:
            args.extend(["--ro-bind", interpreter, "/tmp/aisdo-python"])
            visible_command[0] = "/tmp/aisdo-python"
    rewritten_command = []
    for arg in visible_command:
        if arg == workspace:
            arg = inside
        elif arg.startswith(workspace + os.sep):
            arg = inside + arg[len(workspace):]
        rewritten_command.append(arg)
    args.extend(["--", *rewritten_command])

    started = time.monotonic()
    try:
        proc = subprocess.Popen(
            args,
            # The launcher runs before bwrap's --clearenv takes effect.
            # Never give it the AISDO server's provider/admin credentials.
            env={"PATH": os.defpath, "LANG": "C"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            close_fds=True,
        )
    except OSError as exc:
        if private_copy:
            shutil.rmtree(private_copy, ignore_errors=True)
        raise WorkspaceSandboxUnavailable(f"Could not start the test sandbox: {exc}") from exc

    exceeded = threading.Event()
    outputs = [bytearray(), bytearray()]

    def terminate_group() -> None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except OSError:
            if proc.poll() is None:
                proc.kill()

    def drain(stream, output: bytearray) -> None:
        while True:
            chunk = stream.read(64 * 1024)
            if not chunk:
                return
            remaining = max_output_bytes - len(output)
            if remaining > 0:
                output.extend(chunk[:remaining])
            if len(chunk) > remaining:
                exceeded.set()
                terminate_group()

    readers = [
        threading.Thread(target=drain, args=(proc.stdout, outputs[0]), daemon=True),
        threading.Thread(target=drain, args=(proc.stderr, outputs[1]), daemon=True),
    ]
    for reader in readers:
        reader.start()

    timed_out = False
    try:
        while proc.poll() is None or any(reader.is_alive() for reader in readers):
            if exceeded.is_set():
                terminate_group()
            if time.monotonic() - started >= timeout:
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
        if private_copy:
            shutil.rmtree(private_copy, ignore_errors=True)

    if timed_out:
        raise subprocess.TimeoutExpired(command, timeout)
    if any(reader.is_alive() for reader in readers):
        raise RuntimeError("Test command output streams did not close after process termination")
    if exceeded.is_set():
        raise RuntimeError(f"Test command exceeded the {max_output_bytes}-byte output limit")
    stdout = bytes(outputs[0]).decode("utf-8", errors="replace")
    stderr = bytes(outputs[1]).decode("utf-8", errors="replace")
    return subprocess.CompletedProcess(command, proc.returncode, stdout, stderr)
