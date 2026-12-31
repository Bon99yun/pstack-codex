"""Compare only cursor/plugins main:pstack against the checkout's pinned inputs."""
import argparse
import io
import json
import os
import subprocess
import tempfile
from pathlib import Path

import sources
import sync


def read_pstack(repo, tree):
    # Unlike sync.read_tree(..., "pstack"), never read sibling plugin blobs.
    selected = {}
    names = []
    for entry in sync.git(repo, "ls-tree", "-rz", tree).split(b"\0")[:-1]:
        meta, name = entry.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError("unexpected pstack entry")
        names.append(name)
        if name in ("LICENSE", "plugin.json") or name.startswith(("skills/", "agents/")):
            selected[name] = (oid, mode == "100755")
    sources.validate(names)
    if "plugin.json" not in selected:
        raise ValueError("missing pstack manifest")

    # Fetch selected blobs together instead of one lazy fetch per file.
    batch = "".join(oid + "\n" for oid, _ in selected.values()).encode()
    sync.git(repo, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--stdin", sync.CURSOR, data=batch)
    sizes = sync.git(repo, "cat-file", "--batch-check=%(objectsize)", data=batch)
    sizes = [int(size) for size in sizes.splitlines()]
    if max(sizes) > 4_000_000 or sum(sizes) > 20_000_000:
        raise ValueError("oversized pstack source")
    data = io.BytesIO(sync.git(repo, "cat-file", "--batch", data=batch))
    files = {}
    for (name, (oid, executable)), size in zip(selected.items(), sizes, strict=True):
        if data.readline() != f"{oid} blob {size}\n".encode():
            raise ValueError("unexpected object metadata")
        text = data.read(size).decode()
        if data.read(1) != b"\n" or "\0" in text:
            raise ValueError("invalid pstack source")
        files[name] = (text, executable)
    return files


def official(base, pinned):
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "objects"
        repo.mkdir()
        sync.git(repo, "init", "--quiet", "--bare", "--template=")
        sync.git(repo, "fetch", "--quiet", "--no-tags", "--depth=1", "--filter=blob:none",
                 sync.CURSOR, "refs/heads/main")
        revision = sync.git(repo, "rev-parse", "FETCH_HEAD^{commit}").decode().strip()
        tree = sync.git(repo, "rev-parse", f"{revision}:pstack").decode().strip()
        if tree == pinned["tree"]:
            return dict(pinned, revision=revision)
        files = read_pstack(repo, tree)
    previous = sources.restore(base, pinned)
    files.update({name: previous[name] for name in sources.KIT})
    return sources.pin(base, files, revision, tree)


def review(out):
    if os.path.lexists(out) or out.parent.resolve() != out.parent:
        raise ValueError("choose a fresh output directory under a real parent")
    try:
        base = sources.vendor()
        old = json.loads(sources.LOCK.read_text())
        lock = dict(old, official=official(base, old["official"]))
        report = sync.candidate(out, old, lock, base)
    except (subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, IndexError, RecursionError) as exc:
        out.mkdir(mode=0o700, exist_ok=True)
        report = {"status": "failed", "review_only": True, "reason": type(exc).__name__, "conflicts": []}
    report["remote_scope"] = "cursor/plugins main:pstack"
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "conflicts": len(report["conflicts"]),
                      "remote_scope": report["remote_scope"]}))
    return {"unchanged": 0, "changed": 0, "conflict": 1, "failed": 2}[report["status"]]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    target = parser.parse_args().output
    raise SystemExit(review(target.parent.resolve() / target.name))
