#!/usr/bin/env bash
# Preserve the six-argument TSV helper. Never follow a redirected log path.
set -euo pipefail
if [ "$#" -ne 6 ] && ! { [ "$#" -eq 2 ] && [ "$1" = --commit-default ]; }; then
    echo "usage: log.sh <logfile> <phase> <decision> <why> <evidence> <result>" >&2
    echo "       log.sh --commit-default decisions.tsv|.audit/<task-slug>.tsv" >&2
    exit 1
fi
exec python3 -I -B - "$@" <<'PY'
import datetime
import fcntl
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

header = b"ts\tphase\tdecision\twhy\tevidence\tresult\n"


def clean(value):
    value = value.translate(str.maketrans("\t\n\r", "   "))
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def has_git_metadata(parent):
    marker = parent / ".git"
    # Codex protects writable roots with an empty, read-only .git mount.
    return os.path.lexists(marker) and not (
        stat.S_ISDIR(marker.lstat().st_mode) and marker.is_mount()
        and os.statvfs(marker).f_flag & os.ST_RDONLY and not any(marker.iterdir()))


def temporary_log(root, name):
    base = Path(os.environ.get("TMPDIR") or "/tmp")
    sticky_root = Path("/tmp")
    if sys.platform == "darwin":
        sticky_root = Path("/private/tmp")
        # Only translate the OS-owned first component. Keep the rest literal
        # so the canonical-path check still rejects links below the alias.
        if base.parts[:2] in (("/", "var"), ("/", "tmp")):
            alias = Path("/", base.parts[1])
            target = Path("/private", alias.name)
            if alias.lstat().st_uid != 0 or alias.parent / alias.readlink() != target:
                sys.exit("Unexpected macOS temporary directory alias")
            base = target / base.relative_to(alias)
    if (not base.is_absolute() or base.resolve() != base or base.is_relative_to(root)
            or any(c in str(base) for c in "\r\n")):
        sys.exit("Use an unlinked temporary directory outside the repository")
    # A namespace may map the system root and sticky /tmp to an overflow
    # owner. Never extend that trust to arbitrary user-supplied directories.
    for parent in (base, *base.parents):
        info = parent.lstat()
        system_tmp = (parent == sticky_root and info.st_mode & stat.S_ISVTX
                      and info.st_uid == Path("/").stat().st_uid)
        if (not stat.S_ISDIR(info.st_mode) or has_git_metadata(parent)
                or (sys.platform == "darwin" and parent == sticky_root and not system_tmp)
                or (not system_tmp and (info.st_mode & 0o022
                    or parent != Path("/") and info.st_uid not in (0, os.getuid())))):
            sys.exit("Unsafe temporary directory for decision logs")
    folder = Path(tempfile.mkdtemp(prefix="pstack-log-", dir=base))
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        sys.exit("Expected a private temporary log directory")
    print("Temporary log: save the absolute path for resume. System cleanup may remove it.", file=sys.stderr)
    return folder / name


def commit_default(name):
    if not re.fullmatch(r"decisions\.tsv|\.audit/[A-Za-z0-9][A-Za-z0-9_-]*\.tsv", name):
        sys.exit("Expected a default decision log name")
    root = Path.cwd()
    if any(k in os.environ for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")):
        sys.exit("Redirected Git environment")
    git = ["git", "--no-optional-locks", "-c", "core.fsmonitor=false"]
    if subprocess.check_output([*git, "rev-parse", "--show-toplevel"]) != os.getcwdb() + b"\n":
        sys.exit("Resolve the default log at the physical Git root")
    path = root / name
    ignored = subprocess.run([*git, "check-ignore", "-q", "--", name]).returncode
    if ignored == 0:
        return path
    if ignored != 1 or os.path.lexists(path) or subprocess.check_output([*git, "ls-files", "-z", "--", name]):
        sys.exit("Preserve existing or tracked logs and reconcile the requested path")
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    area = base / "pstack-logs" / hashlib.sha256(os.getcwdb()).hexdigest()
    path = area / name
    if (not base.is_absolute() or ".." in base.parts or path.resolve() != path or path.is_relative_to(root)
            or any(c in str(path) for c in "\r\n")):
        sys.exit("Use a private state directory outside the repository without links")
    writable = None
    trusted = True
    for parent in path.parents:
        if os.path.lexists(parent):
            info = parent.lstat()
            if (not stat.S_ISDIR(info.st_mode) or has_git_metadata(parent)
                    or (parent.is_relative_to(area.parent) and (info.st_uid != os.getuid() or info.st_mode & 0o077))):
                sys.exit("Unsafe state directory for decision logs")
            if writable is None:
                writable = os.access(parent, os.W_OK | os.X_OK)
            if (info.st_uid not in (0, os.getuid())
                    or (info.st_mode & 0o022 and not (info.st_mode & stat.S_ISVTX and info.st_uid == 0))):
                trusted = False
    if not trusted or not writable:
        if os.path.lexists(path):
            sys.exit("Preserve the existing state log and reconcile its location")
        return temporary_log(root, name)
    return path


if len(sys.argv) == 3:
    try:
        print(commit_default(sys.argv[2]))
    except (OSError, subprocess.CalledProcessError, RuntimeError):
        sys.exit("Cannot select a safe writable log directory. Preserve the rows in chat.")
    sys.exit(0)

path = Path(sys.argv[1])
if ".." in path.parts or not path.name:
    sys.exit("Use a canonical log path")
flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
try:
    parent = os.open(path.anchor or ".", flags)
    for part in path.parent.parts[int(path.is_absolute()):]:
        try:
            child = os.open(part, flags, dir_fd=parent)
        except FileNotFoundError:
            os.mkdir(part, 0o700, dir_fd=parent)
            child = os.open(part, flags, dir_fd=parent)
        os.close(parent)
        parent = child
    fd = os.open(path.name, os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK,
                 0o600, dir_fd=parent)
    os.close(parent)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid():
        sys.exit("Expected an owned regular log without links")
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    size = os.fstat(fd).st_size
    if size and (os.read(fd, len(header)) != header or os.pread(fd, 1, size - 1) != b"\n"):
        sys.exit("Unexpected log format, preserving existing file")
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    row = "\t".join([ts, *(clean(v) for v in sys.argv[2:])]) + "\n"
    data = (header if not size else b"") + row.encode()
    if os.write(fd, data) != len(data):
        sys.exit("Incomplete row, inspect the log before retrying")
    os.close(fd)
except OSError:
    sys.exit("Cannot safely open or append to the requested log")
PY
