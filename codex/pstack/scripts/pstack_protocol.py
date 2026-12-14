"""Standard-library checks shared with the original WebSocket launcher."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path


class Refusal(Exception):
    """A public, non-sensitive diagnostic."""


def require(condition, message):
    if not condition:
        raise Refusal(message)


def supported():
    info = capabilities()
    require(info["managed"], "incompatible Codex app-server, perform slices directly in sequence")
    return info


def capabilities():
    exe = shutil.which("codex")
    require(exe, "codex is unavailable on PATH")

    def cli(*args):
        reply = subprocess.run([exe, *args], stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=20, check=False)
        require(not reply.returncode, "Codex version, help or experimental schema generation failed")
        return reply.stdout

    version = cli("--version").strip()
    app = cli("app-server", "--help")
    execute = cli("exec", "--help")
    require("--stdio" in app and "--strict-config" in app, "Codex needs strict app-server stdio")
    with tempfile.TemporaryDirectory(prefix="pstack-protocol-") as tmp:
        cli("app-server", "generate-json-schema", "--experimental", "--out", tmp)

        def schema(name):
            return json.loads((Path(tmp) / (name + ".json")).read_bytes())

        def methods(name):
            return {m for x in schema(name)["oneOf"] for m in x["properties"]["method"]["enum"]}

        rpc = methods("ClientRequest")
        events = methods("ServerNotification")
        fields = schema("v2/ThreadStartParams")["properties"]
        managed = ({"initialize", "config/read", "model/list", "thread/start", "turn/start",
                    "turn/interrupt"} <= rpc and {"turn/completed", "item/completed"} <= events
                   and {"ephemeral", "allowProviderModelFallback", "sandbox", "config", "model"}
                   <= fields.keys() and "outputSchema" in schema("v2/TurnStartParams")["properties"])
        close = ("--remote" in execute and "--remote" in cli("--help") and "dynamicTools" in fields
                 and {"thread/start", "thread/loaded/list", "thread/read", "thread/unsubscribe"} <= rpc
                 and {"thread/closed", "turn/started", "turn/completed"} <= events
                 and "item/tool/call" in methods("ServerRequest"))
    return {"token_usage": "thread/tokenUsage/updated" in events, "executable": exe, "version": version,
            "managed": managed, "close_agent": close, "exec_output_schema": "--output-schema" in execute}


def native_tools(exe, cwd, roles):
    """Read only Codex's developer tool definitions and advertised capacity.
    Never emit or persist the prompt. This is a fresh CLI, not an open chat.
    """
    import re

    result = {"available": False, "tools": [], "slots": None, "child_cap": None, "roles": [],
              "model_listing": False, "native_close": False}
    probe = subprocess.run([exe, "debug", "prompt-input"], cwd=cwd, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=20, check=False)
    if probe.returncode:
        # Never trust partial output or expose the prompt or stderr on failure.
        result["error"] = "Codex debug prompt-input failed"
        return result
    entries = json.loads(probe.stdout)
    namespaces = [ns for item in entries if item.get("type") == "additional_tools"
                  and item.get("role") == "developer" for ns in item["tools"]]
    result["model_listing"] = any(t.get("name") == "list_agent_models" for ns in namespaces
                                  if ns.get("name") == "functions" for t in ns["tools"])
    collab = [ns for ns in namespaces if ns.get("name") == "collaboration"]
    if len(collab) != 1:
        return result
    tools = {t["name"]: t.get("parameters", {}) for t in collab[0]["tools"]}
    result.update(tools=sorted(tools), native_close="close_agent" in tools)
    spawn = tools.get("spawn_agent", {})
    props = spawn.get("properties", {})
    descriptions = props.get("agent_type", {}).get("description", "").splitlines()
    result["roles"] = [f"pstack-{name}" for name in roles if f"pstack-{name}: {{" in descriptions]
    capacities = [int(match) for item in entries if item.get("role") == "developer"
                  for part in item.get("content", [])
                  if "<multi_agent_role>" in part.get("text", "")
                  for match in re.findall(r"(?m)^There are (\d+) available concurrency slots,"
                                          r".*including you\.$", part["text"])]
    if len(capacities) == 1:
        result["slots"] = capacities[0]
        result["child_cap"] = max(0, capacities[0] - 1)
    result["available"] = ({"spawn_agent", "wait_agent", "list_agents", "interrupt_agent"} <= tools.keys()
                           and set(spawn.get("required", [])) == {"task_name", "message"}
                           and {"task_name", "message", "fork_turns"} <= props.keys()
                           and "target" in tools["interrupt_agent"].get("properties", {})
                           and not tools["wait_agent"].get("required")
                           and "timeout_ms" in tools["wait_agent"].get("properties", {}))
    return result
