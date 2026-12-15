"""Build a review candidate from bare Git objects. Never import or run downloaded code."""
import argparse
import difflib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import port
import sources
import verify

CURSOR = "https://github.com/cursor/plugins.git"
MIRROR = "https://github.com/backnotprop/pstack.git"


def git(repo, *args, data=b""):
    env = {"PATH": os.environ["PATH"], "HOME": str(repo.parent), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0", "GIT_NO_REPLACE_OBJECTS": "1"}
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=repo, env=env,
                          input=data, capture_output=True, timeout=180, check=True).stdout


def read_tree(repo, ref, prefix=""):
    revision = git(repo, "rev-parse", ref + "^{commit}").decode().strip()
    tree = git(repo, "rev-parse", revision + ":" + prefix).decode().strip()
    entries = git(repo, "ls-tree", "-rlz", tree).decode().split("\0")[:-1]
    if prefix == "pstack":
        # Resolve the bundled skill and license from the same commit as pstack.
        entries += git(repo, "ls-tree", "-rlz", revision, "--", "cursor-team-kit/skills/deslop",
                       "cursor-team-kit/LICENSE").decode().split("\0")[:-1]
    selected, names, total = {}, [], 0
    for entry in entries:
        meta, name = entry.split("\t", 1)
        names.append(name)
        mode, kind, oid, size = meta.split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError(f"symlink, submodule or special file: {name!r}")
        if (name in ("plugin.json", "LICENSE") or name.startswith("skills/")
                or prefix == "pstack" and name.startswith(("agents/", "cursor-team-kit/"))):
            total += int(size)
            if int(size) > 4_000_000 or total > 20_000_000:
                raise ValueError("oversized source")
            selected[name] = (mode, oid, int(size))
    sources.validate(names)
    result = {}
    batch = "".join(oid + "\n" for _, oid, _ in selected.values())
    raw = git(repo, "cat-file", "--batch", data=batch.encode())
    offset = 0
    for name, (mode, oid, size) in selected.items():
        end = raw.index(b"\n", offset)
        if raw[offset:end] != f"{oid} blob {size}".encode():
            raise ValueError("unexpected object metadata")
        text = raw[end + 1:end + 1 + size].decode()
        if "\0" in text:
            raise ValueError("binary input requires manual review")
        result[name] = (text, mode == "100755")
        offset = end + size + 2
    return result, revision, tree


def download(url, ref, prefix=""):
    if not re.fullmatch(r"[a-f0-9]{40}|main|upstream", ref):
        raise ValueError("expected a full commit ID or a named source branch")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "objects"
        repo.mkdir()
        git(repo, "init", "--quiet", "--bare", "--template=")
        git(repo, "fetch", "--quiet", "--no-tags", "--depth=1", url, ref)
        return read_tree(repo, "FETCH_HEAD", prefix)


def lock_for(base, official, upstream, mirror):
    return {"official": sources.pin(base, *official), "upstream": sources.pin(base, *upstream),
            "mirror": sources.pin(upstream[0], *mirror)}


def diff(before, after):
    for name in sorted(before.keys() | after.keys()):
        if before.get(name) == after.get(name):
            continue
        old, old_mode = before.get(name, ("", False))
        new, new_mode = after.get(name, ("", False))
        if old_mode != new_mode:
            yield f"mode {name} executable {old_mode} -> {new_mode}\n"
        yield from difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                        "a/" + name, "b/" + name)


def distribution(folder):
    files = {}
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise ValueError("redirected distribution")
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = (path.read_text(), bool(path.stat().st_mode & 0o111))
    return files


def candidate(out, old_lock, lock, base):
    out.mkdir(mode=0o700, exist_ok=False)
    old = sources.snapshots(old_lock, base)
    current = sources.snapshots(lock, base)
    merged, conflicts = sources.project(*current)
    report = {"conflicts": conflicts, "sources": {}, "review": [], "review_only": True}
    for key, before, after in zip(("official", "upstream", "mirror"), old, current):
        changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        report["sources"][key] = {"version": lock[key]["version"], "previous": old_lock[key]["version"],
                                  "revision": lock[key]["revision"], "files": changed,
                                  "previous_revision": old_lock[key]["revision"],
                                  "tree_changed": old_lock[key]["tree"] != lock[key]["tree"]}
        (out / f"{key}.diff").write_text("".join(diff(before, after)))
        for name in changed:
            if (name in port.NATIVE or name not in after or name.endswith("LICENSE")
                    or name in sources.KIT | sources.AGENTS or name.lower().startswith("skills/deslop/")):
                conflicts.append(f"{key}: retained native edit, deletion or license change: {name}")
            if name not in before or not name.endswith(".md"):
                report["review"].append(f"{key}: {name}")
            if name in after and (after[name][1] or name.endswith((".sh", ".py", ".ts", ".js"))):
                report["review"].append(f"{key}: inspect code before use: {name}")
    (out / "sources.json").write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n")
    dest = out / "candidate"
    local = distribution(port.DEST)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            port.build(Path(tmp), records=sources.project(*old)[0], lock=old_lock)
            baseline = distribution(Path(tmp))
        port.build(dest, records=merged, lock=lock)
        generated = distribution(dest)
        for path in sorted(local.keys() | baseline.keys()):
            if local.get(path) != baseline.get(path):
                conflicts.append(f"untracked Codex override: {path}")
        conflicts.extend(verify.distribution_issues(dest))
        cases = {name: steps for name, _, *steps in verify.CASES}
        for path, (text, _) in generated.items():
            if not path.endswith("/SKILL.md"):
                continue
            name = Path(path).parent.name
            if name not in cases:
                report["review"].append(f"add behavior cases for {name}")
            elif verify.LEAK.search(text) or any(step not in text for step in cases[name]):
                conflicts.append(f"skill contract drift: {path}")
        (out / "plugin.diff").write_text("".join(diff(local, generated)))
        port.build(dest, check=True, records=merged, lock=lock)
        report["candidate_sha256"] = sources.checksum(generated)
        report["skills"] = sum(p.endswith("/SKILL.md") for p in generated)
    except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        conflicts.append(f"converter needs review ({type(exc).__name__})")
    report["status"] = ("conflict" if conflicts else "changed" if report["review"] or
                        any(x["tree_changed"] or x["files"] or x["revision"] != x["previous_revision"]
                            for x in report["sources"].values()) else "unchanged")
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def refresh(out, *, offline=False, official="main", upstream="upstream", mirror="main"):
    if os.path.lexists(out) or out.parent.resolve() != out.parent:
        raise ValueError("choose a fresh output directory under a real parent")
    try:
        base = sources.vendor()
        old = json.loads(sources.LOCK.read_text())
        lock = old if offline else lock_for(base, download(CURSOR, official, "pstack"),
                                           download(MIRROR, upstream), download(MIRROR, mirror))
        return candidate(out, old, lock, base)
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, IndexError, RecursionError) as exc:
        # Do not publish raw stderr, remote messages or local paths in the artifact.
        out.mkdir(mode=0o700, exist_ok=True)
        report = {"status": "failed", "review_only": True, "reason": type(exc).__name__, "conflicts": []}
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--official", default="main")
    cli.add_argument("--upstream", default="upstream")
    cli.add_argument("--mirror", default="main")
    cli.add_argument("--offline", action="store_true", help="rebuild pinned inputs without fetching")
    cli.add_argument("--output", type=Path, help="new directory for review report, diffs and candidate")
    args = cli.parse_args()
    out = args.output or Path(tempfile.mkdtemp(prefix="pstack-review-")) / "review"
    out = out.parent.resolve() / out.name
    try:
        report = refresh(out, offline=args.offline, official=args.official, upstream=args.upstream, mirror=args.mirror)
    except (ValueError, OSError):
        cli.error("use a new, writable report destination")
    print(json.dumps({"output": str(out), "status": report["status"], "conflicts": len(report["conflicts"])}))
    return {"unchanged": 0, "changed": 0, "conflict": 1, "failed": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
