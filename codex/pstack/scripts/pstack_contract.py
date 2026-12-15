"""Validated inputs, role templates and private, atomic local records."""

import hashlib
import json
import os
import re
import stat
import tempfile
import unicodedata
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.9 and 3.10
    import tomli as tomllib
from jsonschema import Draft202012Validator
from pstack_flow import redact, validate_graph
from pstack_protocol import Refusal, require
from pstack_usage import validate_prices

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = json.loads((ROOT / ".codex-plugin/plugin.json").read_text())
SCHEMA = json.loads((ROOT / "schemas/result.json").read_text())
Draft202012Validator.check_schema(SCHEMA)
VALIDATOR = Draft202012Validator(SCHEMA)
ROLES = ("explorer", "implementer", "reviewer", "verifier", "writer", "experimenter", "comment-sicko")
WRITERS = {"implementer", "writer", "experimenter"}


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def decode(raw):
    def invalid(_):
        raise Refusal("invalid JSON number")

    try:
        value = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid)
        encode(value)  # also reject invalid Unicode and overflow to infinity
        return value
    except (ValueError, RecursionError):
        raise Refusal("malformed JSON") from None


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identifier(value):
    require(isinstance(value, str) and re.fullmatch("[a-z][a-z0-9_-]{0,47}", value),
            "expected a lowercase id (1 to 48 letters, digits, _ or -)")
    return value


def private(path, directory=False):
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    require(kind(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077
            and (directory or info.st_nlink == 1), "unsafe owner, type, links or permissions")
    return path


def mkdir(path):
    path.mkdir(mode=0o700, exist_ok=True)
    return private(path, True)


def atomic(path, raw, replace=False):
    """Create without clobbering, or replace a previously checked private file."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".pstack-")
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            private(path)
            os.replace(temp, path)
        else:
            os.link(temp, path)
            temp.unlink()
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temp.unlink(missing_ok=True)


def read_json(path, limit=1024 * 1024):
    require(path.is_file() and path.stat().st_size <= limit, "missing or oversized JSON file")
    return decode(path.read_bytes())


def role_file(role):
    require(role in ROLES, "unknown pstack role")
    path = ROOT / "agents" / f"pstack-{role}.toml"
    data = tomllib.loads(path.read_text())
    require(set(data) == {"name", "description", "developer_instructions"}
            and data["name"] == path.stem and all(isinstance(v, str) and v.strip() for v in data.values()),
            "invalid or authority-changing role template")
    return path, data


def folded_path(name):
    return tuple(unicodedata.normalize("NFC", name).casefold().split("/"))


def path_key(name):
    require(isinstance(name, str) and 0 < len(name) <= 1024
            and all(c.isprintable() and c not in "\\:*?[]\"" for c in name),
            "expected a literal project-relative path")
    parts = folded_path(name)
    require(all(p.strip() == p and p and not p.endswith(".") and p not in
                {".git", ".codex", ".agents", ".gitmodules"} for p in parts),
            "unsafe, reserved or non-canonical path")
    return parts


def owns(paths, name):
    # Match actual Git names exactly. Case/Unicode folding is only for collision detection.
    path_key(name)
    return any(name == p or name.startswith(p + "/") for p in paths)


def bounded(value, low, high, field):
    require(type(value) is int and low <= value <= high, f"{field} must be an integer in {low}..{high}")
    return value


def routing(value):
    require(isinstance(value, dict) and value.keys() <= {"model", "effort"}, "invalid model route")
    for field, name in value.items():
        require(isinstance(name, str) and 1 <= len(name) <= 200 and name.isprintable()
                and name == name.strip(), f"invalid {field}")
    return value


def routes(value):
    require(isinstance(value, dict) and value.keys() <= set(ROLES), "unknown role in routes")
    for route in value.values():
        routing(route)
    return value


def plan_from(path):
    plan = read_json(path)
    require(isinstance(plan, dict) and {"id", "tasks"} <= plan.keys() <= {
        "id", "tasks", "max_parallel", "max_depth", "timeout_seconds", "routes", "integration",
        "prices", "budget"}, "invalid plan fields")
    identifier(plan["id"])
    bounded(plan.setdefault("max_parallel", 1), 1, 8, "max_parallel")
    bounded(plan.setdefault("max_depth", 1), 0, 1, "max_depth")
    bounded(plan.setdefault("timeout_seconds", 300), 1, 3600, "timeout_seconds")
    routes(plan.setdefault("routes", {}))
    tasks = plan["tasks"]
    require(isinstance(tasks, list) and 1 <= len(tasks) <= 32, "expected 1..32 tasks")
    ids, scopes = set(), []
    for task in tasks:
        require(isinstance(task, dict) and {"id", "role", "prompt"} <= task.keys() <= {
            "id", "role", "prompt", "write_paths", "idempotent", "retries", "model", "effort",
            "depends_on", "inputs", "priority", "reserve_tokens", "reserve_usd_micros"},
            "invalid task fields")
        bounded(task.get("priority", 0), -100, 100, "priority")  # do not change old plan fingerprints
        name = identifier(task["id"])
        require(name not in ids, "duplicate task id")
        ids.add(name)
        role_file(task["role"])
        require(isinstance(task["prompt"], str) and task["prompt"].strip()
                and len(task["prompt"]) <= 16000, "expected a bounded, nonempty task prompt")
        routing({k: task[k] for k in ("model", "effort") if k in task})
        paths = task.setdefault("write_paths", [])
        require(isinstance(paths, list) and len(paths) <= 64, "invalid write_paths")
        require(not paths or task["role"] in WRITERS, "read-only role cannot own writes")
        for item in paths:
            scope = path_key(item)
            require(not any(scope[:len(p)] == p or p[:len(scope)] == scope for p in scopes),
                    "overlapping write paths")
            scopes.append(scope)
        retry = bounded(task.setdefault("retries", 0), 0, 2, "retries")
        safe = task.setdefault("idempotent", False)
        require(type(safe) is bool and not (safe and paths) and (not retry or safe),
                "only explicitly idempotent read-only tasks can retry")
    validate_graph(plan)
    validate_prices(plan)
    return plan


def task_route(plan, task):
    base = plan["routes"].get(task["role"], {})
    return {**base, **{k: task[k] for k in ("model", "effort") if k in task}}


def result_from(text, name, changes):
    require(isinstance(text, str) and len(text.encode()) <= 32768, "missing or oversized final result")
    data = decode(text)
    if isinstance(data, dict):
        for field in ("findings", "decisions"):
            data.setdefault(field, [])  # accept legacy six-field results
    require(VALIDATOR.is_valid(data), "result does not match result.json")
    require(data["task_id"] == name and data["summary"].strip(), "wrong task id or empty summary")
    proof = data["evidence"]
    require(all(line.strip() for line in proof) and (proof or data["status"] != "PASS"),
            "missing result evidence")
    require(data["status"] == "PASS" or data["handoff"].strip(), "missing handoff")
    require(sorted(data["changed_paths"]) == sorted(changes), "reported paths differ from Git")
    for field in ("summary", "handoff"):
        data[field] = redact(data[field])
    for field in ("findings", "decisions", "evidence"):
        data[field] = [redact(s) for s in data[field]]
    return data
