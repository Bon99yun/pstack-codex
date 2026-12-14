"""Opt-in agent activation. Never edit Codex configuration or adopt user files."""

import json
import os
from pathlib import Path

from pstack_contract import (
    PLUGIN,
    ROLES,
    atomic,
    digest,
    encode,
    private,
    read_json,
    require,
    role_file,
    tomllib,
)
from pstack_contract import routes as validate_routes


def render(routes):
    files = {}
    for role in ROLES:
        path, _ = role_file(role)
        text = path.read_text()
        for key, field in (("model", "model"), ("effort", "model_reasoning_effort")):
            if key in routes.get(role, {}):
                text += f"{field} = {json.dumps(routes[role][key], ensure_ascii=False)}\n"
        tomllib.loads(text)
        files[path.name] = text.encode()
    return files


MANIFEST = ".pstack-agents.json"


def manifest(files, routes):
    return {"version": PLUGIN["version"], "routes": routes,
            "files": {k: digest(v) for k, v in files.items()}}


def verified_installation(root):
    """Only current, byte-for-byte reproducible private role files qualify."""
    status = activate(root, "status", {})
    require(status["owned"], "no owned project agents")
    choices = validate_routes(status["routes"])
    folder = Path(status["directory"])
    expected = render(choices)
    expected[MANIFEST] = encode(manifest(expected, choices))
    for name, data in expected.items():
        require(private(folder / name).read_bytes() == data,
                "expected unchanged current project agents, review agents status and update")
    return {(folder / name).relative_to(root).as_posix() for name in expected}


def activate(root, action, routes):
    folder = root / ".codex" / "agents"
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    require(action == "status" or (folder.parent.resolve() != home.resolve() and root != Path.home().resolve()),
            "project agents cannot modify the user Codex home")
    record = folder / MANIFEST
    for directory in (folder.parent, folder):
        if os.path.lexists(directory):
            require(directory.is_dir() and not directory.is_symlink(), "redirected agent directory")
    files = render(routes)
    owned = {}
    if os.path.lexists(record):
        owned = read_json(private(record))
        require(isinstance(owned, dict) and owned.get("files", {}).keys() == files.keys(),
                "unknown agents manifest, preserve and reconcile manually")
        for name, checksum in owned["files"].items():
            require(digest(private(folder / name).read_bytes()) == checksum,
                    f"modified agent, preserving {name}")
    if action == "status":
        return {"directory": str(folder), "owned": sorted(owned.get("files", {})),
                "version": owned.get("version"), "routes": owned.get("routes", {})}
    if action == "remove":
        require(owned, "no owned agent installation")
        for name in files:
            (folder / name).unlink()
        record.unlink()
        return {"removed": sorted(files)}

    require((action == "update") == bool(owned),
            "use install for new roles or update for an owned installation")
    for directory in (folder, home / "agents"):
        for candidate in directory.glob("*.toml"):
            if candidate.parent == folder and candidate.name in owned.get("files", {}):
                continue
            require(not candidate.is_symlink(), "cannot verify symlinked agent")
            existing = tomllib.loads(candidate.read_text()).get("name")
            require(candidate.name not in files and f"{existing}.toml" not in files,
                    "user agent name or file already exists")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    new = manifest(files, routes)
    for name, raw in files.items():
        target = folder / name
        if owned:
            require(digest(private(target).read_bytes()) == owned["files"][name],
                    "agent changed during update")
        atomic(target, raw, replace=bool(owned))
    atomic(record, encode(new), replace=bool(owned))
    return {"directory": str(folder), "installed": sorted(files), "version": new["version"]}
