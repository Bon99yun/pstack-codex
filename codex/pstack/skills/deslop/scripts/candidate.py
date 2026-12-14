"""Compare a reviewed Git index before and after explicit checks and a normal commit."""
import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path


def git(*args):
    result = subprocess.run(
        ["git", "--no-optional-locks", "--no-replace-objects", "-c", "core.fsmonitor=false", *args],
        stdin=subprocess.DEVNULL, capture_output=True, timeout=90, check=False,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    if result.returncode:
        raise ValueError(f"git {args[0]} failed")
    return result.stdout


def fingerprint(paths=None, committed=False):
    if any(key in os.environ for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE",
                                         "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES")):
        raise ValueError("redirected Git environment")
    root = git("rev-parse", "--show-toplevel")
    if root != os.getcwdb() + b"\n":
        raise ValueError("run at the physical Git root")
    branch = git("symbolic-ref", "--quiet", "HEAD")
    directory = Path(os.fsdecode(git("rev-parse", "--absolute-git-dir")[:-1]))
    if any(os.path.lexists(directory / name) for name in (
            "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer")):
        raise ValueError("Git operation in progress")
    head = git("rev-parse", "--verify", "HEAD^{commit}").strip()
    base = head
    options = ("--no-ext-diff", "--no-textconv", "--no-renames", "--ignore-submodules=none")
    if committed:
        parents = git("rev-list", "--parents", "-n1", head).split()
        if len(parents) != 2:
            raise ValueError("expected one parent")
        base = parents[1]
        git("diff", *options, "--cached", "--quiet", head, "--")

    # Compare blob IDs, paths and modes, independent of diff presentation or rename heuristics.
    revisions = (base, head) if committed else ("--cached", base)
    raw = git("diff", *options, "--raw", "--no-abbrev", "-z", *revisions, "--")
    entries = raw.split(b"\0")[:-1]
    if not entries or len(entries) % 2:
        raise ValueError("missing or malformed candidate")
    if paths is not None and sorted(map(os.fsencode, paths)) != sorted(entries[1::2]):
        raise ValueError("staged paths differ from approved files")
    for metadata in entries[::2]:
        old, new, _, _, status = metadata[1:].split()
        if status not in (b"A", b"M", b"D") or {old, new} - {b"100644", b"100755", b"000000"}:
            raise ValueError("unmerged, link, submodule or unsupported change")

    flags = git("ls-files", "-v", "-z").split(b"\0")
    if any(entry and not entry.startswith(b"H ") for entry in flags):
        raise ValueError("unmerged, skipped or assume-unchanged files")
    if git("ls-files", "--others", "--exclude-standard", "-z") or git("diff", *options, "--name-only", "-z", "--"):
        raise ValueError("unstaged or untracked changes could affect verification")
    if paths is not None:
        git("diff", *options, "--cached", "--check", base, "--")
    if git("rev-parse", "--verify", "HEAD^{commit}").strip() != head or git("symbolic-ref", "HEAD") != branch:
        raise ValueError("HEAD changed during comparison")
    return hashlib.sha256(b"\0".join((root, branch, base, raw))).hexdigest(), head.decode("ascii")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = cli.add_subparsers(dest="mode", required=True)
    modes.add_parser("snapshot").add_argument("paths", nargs="+")
    for name in ("verify", "match", "committed"):
        command = modes.add_parser(name)
        command.add_argument("digest")
        if name == "verify":
            command.add_argument("check", nargs=argparse.REMAINDER, help="-- PROGRAM [ARG ...]")
    args = cli.parse_args()
    try:
        if args.mode == "snapshot":
            print(fingerprint(args.paths)[0])
            return
        current, head = fingerprint(committed=args.mode == "committed")
        expected = current if args.mode == "verify" else "verified-" + current
        if expected != args.digest:
            raise ValueError("candidate changed since review")
        if args.mode == "verify":
            if not args.check:
                raise ValueError("provide an explicit check command")
            if subprocess.run(args.check, stdout=sys.stderr, check=False).returncode:
                raise ValueError("check failed")
            if fingerprint()[0] != args.digest:
                raise ValueError("candidate changed during verification")
            print("verified-" + current)
        else:
            print(args.mode, current, head)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        cli.error(str(error) if isinstance(error, ValueError) else "unable to complete check")


if __name__ == "__main__":
    main()
