#!/usr/bin/env bash
# Preserve the six-argument TSV helper. Never follow a redirected log path.
set -euo pipefail
if [ "$#" -ne 6 ]; then
    echo "usage: log.sh <logfile> <phase> <decision> <why> <evidence> <result>" >&2
    exit 1
fi
exec python3 -I -B - "$@" <<'PY'
import datetime
import fcntl
import os
from pathlib import Path
import stat
import sys

header = b"ts\tphase\tdecision\twhy\tevidence\tresult\n"


def clean(value):
    value = value.translate(str.maketrans("\t\n\r", "   "))
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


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
