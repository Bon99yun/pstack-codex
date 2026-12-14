"""Detached worktrees. Only an explicit apply may edit the owning checkout."""

from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import stat
import subprocess

from pstack_contract import Refusal, atomic, digest, owns, path_key, private, require


def git_environment():
    return {k: v for k, v in os.environ.items() if k not in {
        "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_PREFIX",
        "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_EXTERNAL_DIFF"}}


def git(root, *args, data=None, codes=(0,)):
    cmd = ["git", "--no-optional-locks", "--literal-pathspecs",
           "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args]
    result = subprocess.run(cmd, cwd=root, input=data or b"", env=git_environment(),
                            capture_output=True, timeout=90, check=False)
    require(result.returncode in codes, f"git {args[0]} refused or failed")
    return result.stdout


def rev(root, arg):
    return git(root, "rev-parse", arg).decode().rstrip("\n")


def identity(root):
    require(Path(rev(root, "--show-toplevel")).resolve() == root, "run at the Git project root")
    info = root.stat()
    return dict(root=str(root), inode=[info.st_dev, info.st_ino], uid=os.getuid(),
                git_dir=rev(root, "--absolute-git-dir"), base=rev(root, "HEAD^{commit}"),
                branch=git(root, "branch", "--show-current").decode().strip())


@contextmanager
def exclusive(root):
    # Lock the same inode for all linked worktrees, independent of XDG_STATE_HOME.
    fd = os.open(root / rev(root, "--git-common-dir"), os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refusal("another pstack operation owns this repository") from None
        yield fd  # inherited by the process guard until its CLI is reaped
    finally:
        os.close(fd)


def safe_path(root, name):
    path_key(name)
    target = root / name
    for part in (target, *target.parents):
        if part == root:
            break
        require(not part.is_symlink(), "symlink in write scope")
        if part.exists():
            info = part.stat()
            require(stat.S_ISDIR(info.st_mode) or (part == target and stat.S_ISREG(info.st_mode)
                    and info.st_nlink == 1), "unsafe file in write scope")


def lines(raw):
    return [item.decode() for item in raw.split(b"\0") if item]


def check_tree(root, tree, owner, row):
    require(not tree.is_symlink() and tree.is_dir() and tree.resolve() == tree,
            "missing or redirected worktree")
    info = identity(tree)
    common = (root / rev(root, "--git-common-dir")).resolve()
    git_dir = Path(info["git_dir"]).resolve()
    require(not info["branch"] and info["base"] == owner["base"]
            and git_dir.parent == common / "worktrees"
            and info["git_dir"] == row["git_dir"] and info["inode"] == row["inode"]
            and (git_dir / "gitdir").read_text().rstrip("\n") == str(tree / ".git"),
            "worktree registration, ownership or HEAD changed")
    require(not os.path.lexists(git_dir / "locked"), "retaining locked worktree")


def create_tree(root, tree, owner, row):
    require(identity(root) == owner, "project or revision changed")
    require(not os.path.lexists(tree), "worktree path already exists")
    git(root, "worktree", "add", "--detach", "--quiet", str(tree), owner["base"])
    info = identity(tree)
    row.update(git_dir=info["git_dir"], inode=info["inode"])
    check_tree(root, tree, owner, row)
    for name in row["write_paths"]:
        safe_path(tree, name)
    require(not dirty(tree), "new worktree is not clean")


def dirty(root, *paths):
    flags = git(root, "ls-files", "-v", "-z", "--", *paths).split(b"\0")
    require(all(not line or line.startswith(b"H ") for line in flags),
            "index contains unmerged, skipped or assume-unchanged paths")
    return git(root, "status", "--porcelain=v1", "-z", "--ignored", "--untracked-files=all",
               "--ignore-submodules=none", "--", *paths)


DIFF = ("--binary", "--full-index", "--no-renames", "--no-ext-diff", "--no-textconv",
        "--src-prefix=a/", "--dst-prefix=b/")


def snapshot(tree, paths, selected=None):
    # Never stage anything, including new files. Include ignored files in the safety check.
    spec = selected or []
    require(not git(tree, "diff", "--cached", "--name-only", "-z", "HEAD", "--", *spec),
            "staged changes require manual review")
    tracked = lines(git(tree, "diff", "--name-only", "--no-renames", "-z", "HEAD", "--", *spec))
    added = lines(git(tree, "ls-files", "-z", "--others", "--", *spec))
    require(added == lines(git(tree, "ls-files", "-z", "--others", "--exclude-standard", "--", *spec)),
            "ignored artifacts require manual review")
    names = sorted(tracked + added)
    require(len(names) <= 256 and len({path_key(p) for p in names}) == len(names),
            "ambiguous or oversized change set")
    for name in names:
        require(owns(paths, name), "worktree contains out-of-scope edits")
        safe_path(tree, name)
        file = tree / name
        require(not file.exists() or file.is_file(), "directory or submodule change")
        mode = git(tree, "ls-files", "--stage", "-z", "--", name).split(b" ", 1)[0]
        require(mode in (b"", b"100644", b"100755"), "symlink or submodule change")
    patch = git(tree, "diff", *DIFF, "HEAD", "--", *spec)
    for name in added:
        patch += git(tree, "diff", "--no-index", *DIFF, "--", "/dev/null", name, codes=(1,))
    require(bool(patch) == bool(names) and len(patch) <= 16 * 1024 * 1024,
            "missing or oversized patch")
    if not selected:
        require(bool(dirty(tree)) == bool(names), "unaccounted changes")
    return names, patch


def collect(root, folder, state, row):
    tree = folder / "trees" / row["id"]
    check_tree(root, tree, state["owner"], row)
    names, patch = snapshot(tree, row["write_paths"])
    if patch:
        atomic(folder / (row["id"] + ".patch"), patch)
        row["patch_sha256"] = digest(patch)
    row["changes"] = names
    return names


def saved_patch(folder, row):
    require(row.get("patch_sha256"), "no reviewed patch available")
    raw = private(folder / (row["id"] + ".patch")).read_bytes()
    require(digest(raw) == row["patch_sha256"], "saved patch changed")
    return raw


def transfer(action, root, folder, state, row, save):
    """Keep a recoverable patch and refuse to overwrite even unstaged local changes."""
    tree = folder / "trees" / row["id"]
    check_tree(root, tree, state["owner"], row)
    require(identity(root) == state["owner"], "project or revision changed")
    if action == "apply":
        require(row["status"] == "succeeded" and not row.get("transfer"),
                "apply needs an unapplied PASS result")
        patch = saved_patch(folder, row)
        require(snapshot(tree, row["write_paths"]) == (row["changes"], patch),
                "worktree changed after review")
        for name in row["changes"]:
            safe_path(root, name)
        require(not dirty(root, *row["changes"]), "local changes overlap the patch")
        git(root, "apply", "--check", "-", data=patch)
        row["transfer"] = "applying"
        save()
        require(identity(root) == state["owner"] and not dirty(root, *row["changes"]),
                "checkout changed during apply")
        git(root, "apply", "-", data=patch)
        row["transfer"] = "applied"
    else:
        require(not row.get("removed") and row.get("transfer") != "applying",
                "cleanup needs manual reconciliation")
        if dirty(tree):
            require(row.get("transfer") == "applied", "retaining unintegrated worktree")
            patch = saved_patch(folder, row)
            require(snapshot(tree, row["write_paths"])[1] == patch
                    and snapshot(root, row["write_paths"], row["changes"])[1] == patch,
                    "applied files or worktree changed, retaining both")
            git(tree, "apply", "--reverse", "--check", "-", data=patch)
            git(tree, "apply", "--reverse", "-", data=patch)
        require(not dirty(tree), "retaining dirty worktree")
        git(root, "worktree", "remove", str(tree))
        row["removed"] = True
    save()
