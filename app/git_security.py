"""Safe defaults for Git commands run against user-controlled repositories."""
import os
import fnmatch
import re
import shlex
import stat
import subprocess
from typing import Iterable, List, Mapping
from app.command_runner import run_bounded_command
from app.system_binaries import trusted_system_binary
from app.privacy import PRIVATE_WORKSPACE_METADATA_DIRS


_SAFE_GIT_ENV_KEYS = {
    "PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE",
    "TMPDIR", "TMP", "TEMP", "SYSTEMROOT", "WINDIR", "PATHEXT",
}
_MAX_LOOSE_OBJECT_ENTRIES = 100_000


def _read_regular_metadata_file(path: str, *, max_bytes: int = 4096) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > max_bytes:
            raise RuntimeError("Git metadata pointer must be a bounded regular file")
        if info.st_nlink != 1:
            raise RuntimeError("Git metadata pointer must not be hard-linked")
        raw = os.read(fd, max_bytes + 1)
        if len(raw) > max_bytes:
            raise RuntimeError("Git metadata pointer exceeds its size limit")
        return raw
    finally:
        os.close(fd)


def _validate_git_object_storage(git_dir: str, *, required: bool) -> None:
    """Keep Git object lookup inside the selected repository's metadata."""
    objects_dir = os.path.join(git_dir, "objects")
    try:
        objects_stat = os.lstat(objects_dir)
    except FileNotFoundError:
        if required:
            raise RuntimeError("Git object storage is missing")
        return
    if (not stat.S_ISDIR(objects_stat.st_mode)
            or os.path.realpath(objects_dir) != objects_dir):
        raise RuntimeError("Git object storage must be a real directory")

    # Git's object directory may contain only its metadata directories and
    # two-hex loose-object fanout directories. In particular, reject a
    # repository-controlled symlink at objects/pack or any fanout directory.
    loose_object_entries = 0
    try:
        with os.scandir(objects_dir) as entries:
            for entry in entries:
                entry_stat = entry.stat(follow_symlinks=False)
                if (entry.name not in {"info", "pack"}
                        and not re.fullmatch(r"[0-9a-fA-F]{2}", entry.name)):
                    raise RuntimeError("Git object storage contains an unexpected entry")
                if (not stat.S_ISDIR(entry_stat.st_mode)
                        or os.path.realpath(entry.path) != entry.path):
                    raise RuntimeError("Git object storage contains an unsafe directory")
                if entry.name == "pack":
                    with os.scandir(entry.path) as pack_entries:
                        for pack_entry in pack_entries:
                            pack_stat = pack_entry.stat(follow_symlinks=False)
                            if (not stat.S_ISREG(pack_stat.st_mode)
                                    or pack_stat.st_nlink != 1):
                                raise RuntimeError("Git pack storage contains an unsafe file")
                elif re.fullmatch(r"[0-9a-fA-F]{2}", entry.name):
                    # Git follows loose-object paths while resolving refs and
                    # history. A symlink there could redirect a host Git
                    # command to an unrelated file even though objects/ itself
                    # contains no alternate-store pointer.
                    with os.scandir(entry.path) as object_entries:
                        for object_entry in object_entries:
                            loose_object_entries += 1
                            if loose_object_entries > _MAX_LOOSE_OBJECT_ENTRIES:
                                raise RuntimeError("Git loose-object storage exceeds the inspection limit")
                            object_stat = object_entry.stat(follow_symlinks=False)
                            if (not re.fullmatch(r"[0-9a-fA-F]{38}|[0-9a-fA-F]{62}", object_entry.name)
                                    or not stat.S_ISREG(object_stat.st_mode)
                                    or object_stat.st_nlink != 1):
                                raise RuntimeError("Git loose-object storage contains an unsafe entry")
    except OSError as exc:
        raise RuntimeError("Could not safely inspect Git object storage") from exc

    info_dir = os.path.join(objects_dir, "info")
    try:
        info_stat = os.lstat(info_dir)
    except FileNotFoundError:
        return
    if (not stat.S_ISDIR(info_stat.st_mode)
            or os.path.realpath(info_dir) != info_dir):
        raise RuntimeError("Git object metadata must be a real directory")

    # Git follows these files to search other local repositories or fetch
    # objects over HTTP. AISDO commands must only resolve objects from the
    # repository selected by the caller; do not let workspace metadata widen
    # that read or network boundary.
    try:
        with os.scandir(info_dir) as entries:
            for entry in entries:
                if entry.name in {"alternates", "http-alternates"}:
                    raise RuntimeError("External Git object alternates are not permitted")
                entry_stat = entry.stat(follow_symlinks=False)
                if (not stat.S_ISREG(entry_stat.st_mode)
                        or entry_stat.st_nlink != 1):
                    raise RuntimeError("Git object metadata contains an unsafe entry")
    except OSError as exc:
        raise RuntimeError("Could not safely inspect Git object metadata") from exc


def _validated_repository_context(cwd: str, arguments: List[str]):
    """Pin Git to this workspace's own metadata, never a workspace-supplied gitdir."""
    root = os.path.abspath(cwd)
    if os.path.realpath(root) != root or not os.path.isdir(root):
        raise RuntimeError("Git working tree must be a real directory")
    marker = os.path.join(root, ".git")
    try:
        marker_stat = os.lstat(marker)
    except FileNotFoundError:
        if arguments and arguments[0] in {"init", "check-ref-format"}:
            return None
        raise RuntimeError("Git command requires workspace-local repository metadata")

    if stat.S_ISDIR(marker_stat.st_mode):
        git_dir = os.path.realpath(marker)
        if git_dir != marker or not stat.S_ISDIR(os.stat(git_dir, follow_symlinks=False).st_mode):
            raise RuntimeError("Workspace Git metadata directory is unsafe")
        _validate_git_object_storage(git_dir, required=True)
        return git_dir, root

    if not stat.S_ISREG(marker_stat.st_mode):
        raise RuntimeError("Workspace .git metadata must be a directory or regular gitfile")

    gitfile = _read_regular_metadata_file(marker)
    try:
        text = gitfile.decode("utf-8", errors="strict").strip()
    except UnicodeDecodeError as exc:
        raise RuntimeError("Workspace gitfile is invalid") from exc
    if not text.startswith("gitdir: ") or "\n" in text or "\r" in text:
        raise RuntimeError("Workspace gitfile has an invalid format")
    declared_git_dir = text[len("gitdir: "):]
    if not declared_git_dir or "\x00" in declared_git_dir:
        raise RuntimeError("Workspace gitfile target is invalid")
    candidate = os.path.realpath(
        declared_git_dir if os.path.isabs(declared_git_dir)
        else os.path.join(root, declared_git_dir)
    )

    # AISDO-created linked worktrees live under <repo>/.worktrees/<task> and
    # must point only at <repo>/.git/worktrees/<task>. Reject arbitrary external
    # gitdirs, even if the Git config happens to name the expected worktree.
    parent = os.path.dirname(root)
    common_git_dir = None
    while True:
        parent_marker = os.path.join(parent, ".git")
        try:
            parent_stat = os.lstat(parent_marker)
        except FileNotFoundError:
            parent_stat = None
        if parent_stat is not None:
            if not stat.S_ISDIR(parent_stat.st_mode) or os.path.realpath(parent_marker) != parent_marker:
                raise RuntimeError("Linked worktree parent Git metadata is unsafe")
            common_git_dir = parent_marker
            break
        next_parent = os.path.dirname(parent)
        if next_parent == parent:
            break
        parent = next_parent
    if common_git_dir is None:
        raise RuntimeError("External linked worktrees are not permitted for Git mutations")

    expected_git_dir = os.path.join(common_git_dir, "worktrees", os.path.basename(root))
    if candidate != expected_git_dir or os.path.realpath(expected_git_dir) != expected_git_dir:
        raise RuntimeError("Workspace gitfile points outside its registered AISDO worktree")
    candidate_stat = os.lstat(candidate)
    if not stat.S_ISDIR(candidate_stat.st_mode):
        raise RuntimeError("Registered worktree Git metadata is not a directory")
    common_file = os.path.join(candidate, "commondir")
    common_value = _read_regular_metadata_file(common_file).decode("utf-8", errors="strict").strip()
    resolved_common = os.path.realpath(os.path.join(candidate, common_value))
    if common_value != "../.." or resolved_common != common_git_dir:
        raise RuntimeError("Registered worktree metadata points at an unexpected common repository")
    backref_file = os.path.join(candidate, "gitdir")
    backref = _read_regular_metadata_file(backref_file).decode("utf-8", errors="strict").strip()
    expected_backref = os.path.join(root, ".git")
    resolved_backref = os.path.realpath(
        backref if os.path.isabs(backref) else os.path.join(candidate, backref)
    )
    if resolved_backref != expected_backref:
        raise RuntimeError("Registered worktree metadata does not match the workspace gitfile")
    _validate_git_object_storage(candidate, required=False)
    _validate_git_object_storage(common_git_dir, required=True)
    return candidate, root


def safe_git_command(args: Iterable[str], cwd: str = "") -> List[str]:
    """Disable repository-configured command hooks and helper executables."""
    arguments = list(args)
    git_binary = trusted_system_binary("git")
    repository_context = _validated_repository_context(cwd, arguments) if cwd else None
    try:
        ssh_binary = trusted_system_binary("ssh")
    except RuntimeError:
        # Local Git remains usable when OpenSSH is absent, but Git must not
        # fall back to resolving an SSH client through an untrusted PATH.
        ssh_binary = os.path.join(os.path.sep, "__aisdo_ssh_disabled__")
    command = [
        git_binary,
        "-c", f"core.hooksPath={os.devnull}",
        "-c", "core.fsmonitor=false",
        "-c", "core.alternateRefsCommand=",
        "-c", "core.askPass=",
        "-c", "diff.external=",
        "-c", "credential.helper=",
        "-c", "http.extraheader=",
        "-c", "http.cookiefile=",
        "-c", "http.savecookies=false",
        # Git's default redirect policy follows at least the initial HTTP
        # redirect. A permitted public remote could redirect Git to an
        # unapproved or private host, bypassing validate_git_remote_url.
        "-c", "http.followRedirects=false",
        "-c", "http.sslverify=true",
        "-c", "http.sslcert=",
        "-c", "http.sslkey=",
        "-c", "http.sslcainfo=",
        "-c", "http.sslcapath=",
        "-c", "commit.gpgsign=false",
        "-c", "tag.gpgsign=false",
        "-c", "protocol.ext.allow=never",
        # Ignore host SSH configuration, especially ProxyCommand and
        # Match exec hooks. Use the system ssh binary without user config.
        "-c", "core.sshCommand=" + " ".join((
            shlex.quote(ssh_binary),
            "-F", shlex.quote(os.devnull), "-o", "ProxyCommand=none",
        )),
    ]
    if repository_context:
        git_dir, worktree = repository_context
        command[1:1] = ["--git-dir", git_dir, "--work-tree", worktree]
    if cwd and repository_context:
        # A workspace controls its local .git/config. In particular,
        # core.worktree can redirect destructive commands such as `clean` and
        # `reset` to an unrelated directory. Pin Git's working tree to the
        # directory the application explicitly selected for this invocation.
        command.extend([
            "-c", "core.bare=false",
            "-c", f"core.worktree={os.path.realpath(cwd)}",
        ])
    # Attributes can select custom filters, diff text converters, and merge
    # drivers; credential helpers can execute commands during network access.
    # Repository remotes can also define a separate push destination. Discover
    # and neutralize executable helpers, and reject pushurl overrides for push,
    # without changing the repository's config file.
    if cwd and repository_context:
        probe = run_bounded_command(
            [
                git_binary, "--git-dir", repository_context[0],
                "--work-tree", repository_context[1],
                "-c", f"core.hooksPath={os.devnull}",
                "-c", "core.fsmonitor=false", "config", "--null", "--get-regexp",
                r"^(filter\..+\.(clean|smudge|process)|diff\..+\.(command|textconv)|merge\..+\.driver|url\..+\.(insteadof|pushinsteadof)|credential(\..+)?\.helper|http(\..+)?\.(extraheader|proxy|cookiefile|savecookies|followredirects|sslverify|sslcert|sslkey|sslcainfo|sslcapath)|remote\..+\.(proxy|uploadpack|receivepack|pushurl))$",
            ],
            cwd=cwd,
            env=safe_git_environment(),
            timeout=5,
        )
        if probe.returncode not in (0, 1):
            raise RuntimeError("Could not safely inspect executable Git configuration")
        for item in probe.stdout.split(b"\0"):
            key, separator, _value = item.partition(b"\n")
            if not separator:
                continue
            try:
                config_key = key.decode("ascii")
            except UnicodeDecodeError as exc:
                raise RuntimeError("Git executable configuration key is invalid") from exc
            normalized_key = config_key.lower()
            if (arguments and arguments[0] == "push"
                    and normalized_key.startswith("remote.")
                    and normalized_key.endswith(".pushurl")):
                raise RuntimeError(
                    "Repository-specific Git push URLs are not allowed; configure the validated origin URL instead"
                )
            override_value = ""
            if normalized_key.endswith(".followredirects"):
                override_value = "false"
            elif normalized_key.endswith(".sslverify"):
                override_value = "true"
            elif normalized_key.endswith(".savecookies"):
                override_value = "false"
            command.extend(["-c", f"{config_key}={override_value}"])
    command.extend(arguments)
    return command


def safe_git_environment(source: Mapping[str, str] = os.environ) -> dict:
    """Pass only non-secret runtime settings to Git and its transport children."""
    result = {key: value for key, value in source.items() if key.upper() in _SAFE_GIT_ENV_KEYS}
    result["GIT_CONFIG_NOSYSTEM"] = "1"
    result["GIT_CONFIG_GLOBAL"] = os.devnull
    result["GIT_TERMINAL_PROMPT"] = "0"
    # Repository-controlled partial-clone settings must not make an ordinary
    # status/show/diff command fetch missing objects from a configured remote.
    result["GIT_NO_LAZY_FETCH"] = "1"
    # Keep replacement refs from changing the object an AISDO operation sees.
    result["GIT_NO_REPLACE_OBJECTS"] = "1"
    # Git's protocol.* config can enable arbitrary git-remote-* helpers, and
    # URL rewrite rules can change the transport after URL validation. Restrict
    # the transport layer itself so repository/global config cannot enable
    # ext, file, or custom helper protocols.
    result["GIT_ALLOW_PROTOCOL"] = "https:ssh"
    return result


def stage_workspace_changes_excluding_secrets(cwd: str) -> bool:
    """Stage workspace changes while keeping masked credentials out of commits.

    `git add -A` can expose files that the agent sandbox masks from the agent,
    because host-side Git still sees them. Enumerate Git paths first and stage
    only non-sensitive paths using literal pathspecs. Tracked paths are included
    even when deleted, so ordinary deletions still get committed.
    """
    from app.sandbox import SAFE_ENV_EXAMPLES, SENSITIVE_WORKSPACE_DIRS, SENSITIVE_WORKSPACE_PATTERNS

    try:
        listing = run_bounded_command(
            safe_git_command(["ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd),
            cwd=cwd,
            env=safe_git_environment(),
            timeout=30,
            max_output_bytes=2_000_000,
        )
        if listing.returncode != 0:
            return False
        raw_paths = listing.stdout.split(b"\0")
        if raw_paths and raw_paths[-1] == b"":
            raw_paths.pop()
        if len(raw_paths) > 50_000:
            return False

        safe_paths = []
        sensitive_paths = []
        seen = set()
        sensitive_dirs = {name.lower() for name in SENSITIVE_WORKSPACE_DIRS}
        safe_examples = {name.lower() for name in SAFE_ENV_EXAMPLES}
        sensitive_patterns = tuple(pattern.lower() for pattern in SENSITIVE_WORKSPACE_PATTERNS)
        for raw_path in raw_paths:
            path = os.fsdecode(raw_path)
            if (not path or path.startswith("/") or "\x00" in path
                    or (os.name == "nt" and "\\" in path)):
                return False
            if path in seen:
                continue
            seen.add(path)
            # Git reports repository paths with '/' separators. On POSIX a
            # backslash is a valid filename character and must not be treated
            # as a separator here; on Windows it is rejected above because it
            # could otherwise change the filesystem path being inspected.
            parts = path.split("/")
            if any(part in {"", ".", ".."} for part in parts):
                return False
            lowered_parts = [part.lower() for part in parts]
            if lowered_parts[0] in PRIVATE_WORKSPACE_METADATA_DIRS:
                sensitive_paths.append(path)
                continue
            if any(part in sensitive_dirs for part in lowered_parts):
                sensitive_paths.append(path)
                continue
            basename = lowered_parts[-1]
            if basename not in safe_examples and any(
                fnmatch.fnmatchcase(basename, pattern) for pattern in sensitive_patterns
            ):
                sensitive_paths.append(path)
                continue
            # Names alone do not identify secret material: a benign-looking
            # workspace path can be a hard link to a credential elsewhere on
            # the same filesystem. Git reads the inode contents when staging
            # that path, so remove it from the index exactly like a named
            # credential. Use lstat so a symbolic link remains a link and is
            # never mistaken for a hard-linked file target.
            try:
                entry_stat = os.lstat(os.path.join(cwd, *parts))
            except FileNotFoundError:
                entry_stat = None  # A tracked deletion is safe to stage.
            except OSError:
                return False
            if (entry_stat is not None and stat.S_ISREG(entry_stat.st_mode)
                    and entry_stat.st_nlink > 1):
                sensitive_paths.append(path)
                continue
            safe_paths.append(path)

        # An agent or earlier operation may already have staged a sensitive
        # path. Remove it from the index before a caller can commit. For an
        # unborn repository there is no HEAD to reset to, so remove only the
        # index entry; the working file remains untouched.
        head = run_bounded_command(
            safe_git_command(["rev-parse", "--verify", "HEAD"], cwd),
            cwd=cwd,
            env=safe_git_environment(),
            timeout=15,
        )
        for path in sensitive_paths:
            if head.returncode == 0:
                unstage = ["reset", "-q", "HEAD", "--", f":(literal){path}"]
            else:
                unstage = ["rm", "--cached", "--ignore-unmatch", "-f", "--", f":(literal){path}"]
            result = run_bounded_command(
                safe_git_command(unstage, cwd),
                cwd=cwd,
                env=safe_git_environment(),
                timeout=30,
            )
            if result.returncode != 0:
                return False

        # Keep argument sizes bounded. Prefix every path with literal pathspec
        # magic so filenames containing wildcard or pathspec syntax stay exact.
        for offset in range(0, len(safe_paths), 128):
            batch = safe_paths[offset:offset + 128]
            result = run_bounded_command(
                safe_git_command(["add", "-A", "--", *[f":(literal){path}" for path in batch]], cwd),
                cwd=cwd,
                env=safe_git_environment(),
                timeout=30,
            )
            if result.returncode != 0:
                return False
        return True
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        return False
