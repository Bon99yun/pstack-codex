"""Print the enabled pstack launcher's absolute path. Standalone, no cache layout assumptions."""

import argparse
import json
import subprocess
import sys
import threading
from pathlib import Path


def find(skill_name="swarm"):
    if not skill_name or not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in skill_name):
        raise ValueError
    with subprocess.Popen(["codex", "app-server", "--stdio"], text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        def call(method, params, number=None):
            msg = {"method": method, "params": params}
            if number:
                msg["id"] = number
            print(json.dumps(msg), file=proc.stdin, flush=True)
            if number:
                for line in proc.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == number and "method" not in reply:
                        return reply["result"]
                raise ValueError

        timer = threading.Timer(20, proc.kill)
        timer.start()
        try:
            call("initialize", {"clientInfo": {"name": "pstack-locate", "version": "1"}}, 1)
            call("initialized", {})
            data, = call("skills/list", {"cwds": [str(Path.cwd())], "forceReload": True}, 2)["data"]
            skill, = [s for s in data["skills"] if s.get("pluginId") == "pstack@pstack-codex"
                      and s.get("enabled") and s["name"] == "pstack:" + skill_name]
            # A complete JSON reply can precede a failed exit. Finish stdio first.
            proc.communicate(timeout=3)
            if proc.returncode:
                raise ValueError
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
    path = Path(skill["path"])
    if not path.is_absolute() or not path.is_file() or path.resolve(strict=True) != path:
        raise ValueError
    root = path.parents[2]
    launcher = root / "scripts/pstack_codex.py"
    if (path != root / "skills" / skill_name / "SKILL.md" or not launcher.is_file()
            or launcher.resolve() != launcher
            or json.loads((root / ".codex-plugin/plugin.json").read_bytes())["name"] != "pstack"):
        raise ValueError
    return launcher


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--root", action="store_true", help="print plugin directory for examples and tools")
    group.add_argument("--skill", metavar="NAME", help="print an enabled pstack skill directory, e.g. statechart")
    args = parser.parse_args()
    try:
        entry = find(args.skill or "swarm")
        root = entry.parents[1]
        print(root / "skills" / args.skill if args.skill else root if args.root else entry)
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.SubprocessError):
        sys.exit("No unique enabled pstack skill or launcher. Check codex plugin list --json and project policy.")
