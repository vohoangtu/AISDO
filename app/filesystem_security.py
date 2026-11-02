"""Filesystem mount inspection helpers for workspace security boundaries."""
import os
import re
import sys
from typing import List


_MOUNTINFO_ESCAPE = re.compile(r"\\([0-7]{3})")
_SENSITIVE_WORKSPACE_ROOT_COMPONENTS = frozenset({
    ".aws", ".ssh", ".gnupg", ".kube", ".secrets", ".credentials",
    "credentials", "secrets", ".docker", ".azure", ".terraform",
    ".pulumi", ".cargo", ".bundle", ".gem", ".password-store",
    ".config", ".cache", ".local", ".claude", ".codex", ".gemini",
})


def _path_overlaps(first: str, second: str) -> bool:
    """Return whether either absolute path is the other or one of its ancestors."""
    first = os.path.normcase(os.path.normpath(os.path.abspath(first)))
    second = os.path.normcase(os.path.normpath(os.path.abspath(second)))
    try:
        common = os.path.commonpath((first, second))
    except ValueError:
        return False
    return common in {first, second}


def _path_is_within(root: str, path: str) -> bool:
    root = os.path.normcase(os.path.normpath(os.path.abspath(root)))
    path = os.path.normcase(os.path.normpath(os.path.abspath(path)))
    try:
        return os.path.commonpath((root, path)) == root
    except ValueError:
        return False


def _path_equal(first: str, second: str) -> bool:
    return (
        os.path.normcase(os.path.normpath(os.path.abspath(first)))
        == os.path.normcase(os.path.normpath(os.path.abspath(second)))
    )


def _protected_workspace_trees() -> set[str]:
    if os.name == "nt":
        roots = {
            os.environ.get("SystemRoot", r"C:\Windows"),
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.environ.get("ProgramData", r"C:\ProgramData"),
            os.environ.get("APPDATA", ""),
            os.environ.get("LOCALAPPDATA", ""),
        }
    else:
        roots = {
            "/etc", "/usr", "/bin", "/sbin", "/lib", "/lib64", "/proc",
            "/sys", "/dev", "/run", "/boot", "/efi", "/mnt", "/media",
            "/srv", "/opt", "/var/lib", "/var/backups", "/var/www",
            "/var/opt", "/var/local", "/var/cache", "/var/log", "/var/mail",
            "/var/spool",
        }
        if sys.platform == "darwin":
            roots.update({
                "/System", "/Library", "/Applications", "/private/etc", "/private/var",
                os.path.join(os.path.expanduser("~"), "Library"),
            })

    home = os.path.realpath(os.path.expanduser("~"))
    roots.update(os.path.join(home, path) for path in (
        ".aws", ".ssh", ".gnupg", ".kube", ".azure", ".docker", ".terraform",
        ".terraform.d", ".pulumi", ".config", ".cache", ".local", ".claude",
        ".codex", ".gemini", ".npm", ".cargo", ".m2", ".gradle", ".bundle",
        ".gem", ".password-store", ".mozilla", ".pki", ".var/app",
    ))
    configured_claude_dir = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
    if configured_claude_dir:
        expanded = os.path.expanduser(configured_claude_dir)
        roots.add(os.path.realpath(os.path.abspath(expanded)))
    return {os.path.realpath(path) for path in roots if path}


def nested_mount_points(root: str) -> List[str]:
    """Return mount points below root, including same-device bind mounts.

    ``st_dev`` alone cannot detect bind mounts from the same filesystem. Linux
    mountinfo provides the mount topology needed for workspace boundaries.
    The workspace root itself is allowed to be a mount point.
    """
    root_path = os.path.normpath(os.path.abspath(root))
    if not sys.platform.startswith("linux"):
        return []

    mount_points = set()
    with open("/proc/self/mountinfo", "r", encoding="utf-8", errors="strict") as mountinfo:
        for line in mountinfo:
            fields = line.split()
            if len(fields) < 6:
                continue
            mount_path = _MOUNTINFO_ESCAPE.sub(
                lambda match: chr(int(match.group(1), 8)), fields[4]
            )
            mount_path = os.path.normpath(mount_path)
            try:
                inside_root = os.path.commonpath((root_path, mount_path)) == root_path
            except ValueError:
                continue
            if inside_root and mount_path != root_path:
                mount_points.add(mount_path)
    return sorted(mount_points)


def ensure_no_nested_mounts(root: str) -> None:
    """Fail closed when a workspace contains a mount below its root."""
    try:
        mounts = nested_mount_points(root)
    except OSError as exc:
        raise ValueError("Could not inspect workspace mount points") from exc
    if mounts:
        raise ValueError("Workspace contains a nested mount point")


def validate_agent_workspace_root(
    path: str,
    *,
    application_root: str,
    workspaces_root: str,
) -> str:
    """Reject broad host roots and AISDO internals as agent workspace roots."""
    if not isinstance(path, str) or not path:
        raise ValueError("Agent workspace must be a non-empty path")
    absolute_path = os.path.abspath(path)
    root = os.path.realpath(absolute_path)
    if root != absolute_path or not os.path.isdir(root):
        raise ValueError("Agent workspace must be an existing directory without symlink traversal")
    ensure_no_nested_mounts(root)
    drive, drive_relative = os.path.splitdrive(root)
    is_drive_root = bool(drive and drive_relative in {os.path.sep, "/", "\\"})

    home = os.path.realpath(os.path.expanduser("~"))
    app_root = os.path.realpath(application_root)
    managed_root = os.path.realpath(workspaces_root)
    protected_roots = {
        os.path.sep, home, "/home", "/root", "/tmp", "/var", "/usr",
        "/opt", "/etc", "/bin", "/lib", "/lib64", "/run", managed_root,
    }
    protected_trees = _protected_workspace_trees()
    managed_project = not _path_equal(root, managed_root) and _path_is_within(managed_root, root)
    overlaps_protected_tree = any(
        _path_overlaps(root, protected)
        and not (managed_project and _path_is_within(protected, managed_root))
        for protected in protected_trees
    )
    if any(_path_equal(root, protected) for protected in protected_roots) or is_drive_root or overlaps_protected_tree:
        raise ValueError("Refusing to use a host, home, or multi-project root as the agent workspace")

    path_components = {
        component.lower() for component in root.split(os.path.sep) if component
    }
    if not managed_project and path_components & _SENSITIVE_WORKSPACE_ROOT_COMPONENTS:
        raise ValueError("Refusing to use a credential or secret directory as the agent workspace")

    try:
        app_contains_root = _path_is_within(app_root, root)
        workspace_contains_root = _path_is_within(managed_root, root)
        root_contains_app = _path_is_within(root, app_root)
    except ValueError:
        app_contains_root = workspace_contains_root = root_contains_app = False
    if root_contains_app:
        raise ValueError("Refusing to expose the AISDO application or its parent as the agent workspace")
    if app_contains_root and not workspace_contains_root:
        raise ValueError("Refusing to use AISDO application internals as the agent workspace")
    return root
