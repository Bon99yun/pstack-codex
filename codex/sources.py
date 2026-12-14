"""Offline inputs. The untouched vendor tree plus independently pinned, sparse overlays."""
import hashlib
import json
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENDOR = HERE.parent / "pstack"
LOCK = HERE / "sources.json"


def validate(files):
    if len(files) > 3000:
        raise ValueError("source exceeds file limit")
    seen, prefixes = set(), {}
    for path in files:
        parts = path.split("/")
        if (len(path) > 240 or not all(re.fullmatch(r"[a-zA-Z0-9_.-]+", s)
                and s.lower() not in {".", "..", ".git", ".codex", ".agents", ".codex-plugin"}
                and not s.endswith(".") for s in parts) or path.lower() in seen):
            raise ValueError(f"unsafe or colliding source path {path!r}")
        if parts[0] == "skills" and any(s.startswith(".") for s in parts):
            raise ValueError("hidden skill path")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            if prefixes.setdefault(parent.lower(), parent) != parent:
                raise ValueError("case-ambiguous directory")
        seen.add(path.lower())
        if parts[0] == "skills" and parts[-1].lower() == "skill.md" and not re.fullmatch(r"skills/[a-z0-9][a-z0-9-]{0,63}/SKILL\.md", path):
            raise ValueError(f"unexpected skill path {path!r}")
    for name in seen:
        parent = Path(name).parent
        while parent != Path("."):
            if str(parent) in seen:
                raise ValueError("source file/directory collision")
            parent = parent.parent


VENDOR_NAMES = None  # installed update supplies the release file list, never the checkout's Git config


def vendor():
    names = VENDOR_NAMES
    if names is None:
        raw = subprocess.check_output(["git", "-c", "core.fsmonitor=false", "ls-files", "-z",
                                       "skills", "LICENSE", "plugin.json"], cwd=VENDOR)
        names = raw.decode().split("\0")[:-1]
    validate(names)
    result = {}
    for name in names:
        p = VENDOR / name
        if p.is_symlink() or p.resolve() != p:
            raise ValueError("redirected source")
        result[name] = (p.read_bytes().decode(), bool(p.stat().st_mode & 0o111))
    return result


def checksum(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def delta(base, current):
    changes = {}
    for name in sorted(set(current) | set(base)):
        if name not in current:
            changes[name] = None
        elif base.get(name) != current[name]:
            text, mode = current[name]
            old = base.get(name, ("",))[0].splitlines(True)
            new = text.splitlines(True)
            edits = [[i, j, "".join(new[x:y])] for op, i, j, x, y in
                     SequenceMatcher(None, old, new).get_opcodes() if op != "equal"]
            changes[name] = [mode, edits]
    return changes


def restore(base, source):
    result = base.copy()
    for name, change in source["delta"].items():
        if change is None:
            del result[name]
            continue
        mode, edits = change
        lines = base.get(name, ("",))[0].splitlines(True)
        for i, j, text in reversed(edits):
            lines[i:j] = [text]
        result[name] = ("".join(lines), mode)
    validate(result)
    if checksum(result) != source["sha256"]:
        raise ValueError("source snapshot mismatch, review the vendor tree and lock")
    return result


def pin(base, files, revision, tree):
    return {"revision": revision, "tree": tree, "version": json.loads(files["plugin.json"][0])["version"],
            "sha256": checksum(files), "delta": delta(base, files)}


def merge(official, ancestor, mirror):
    # The mirror can lag the official release. Never silently choose between competing edits.
    merged = official.copy()
    conflicts = []
    for name in sorted(set(ancestor) | set(mirror)):
        old, new = ancestor.get(name), mirror.get(name)
        if old == new:
            continue
        if official.get(name) not in (old, new):
            conflicts.append(name)
        elif new is None:
            merged.pop(name, None)
        else:
            merged[name] = new
    validate(merged)
    return merged, conflicts


def snapshots(lock, base):
    official = restore(base, lock["official"])
    ancestor = restore(base, lock["upstream"])
    mirror = restore(ancestor, lock["mirror"])
    return official, ancestor, mirror


def inputs(lock=None):
    lock = lock or json.loads(LOCK.read_text())
    result, conflicts = merge(*snapshots(lock, vendor()))
    if conflicts:
        raise ValueError(f"resolve overlapping sources first: {conflicts}")
    return result
