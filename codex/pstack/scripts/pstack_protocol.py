"""Standard-library checks shared with the original WebSocket launcher."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile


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
                               text=True, timeout=20)
        require(not reply.returncode, "Codex help or experimental schema generation failed")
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
    return dict(token_usage="thread/tokenUsage/updated" in events, executable=exe, version=version, managed=managed, close_agent=close,
                exec_output_schema="--output-schema" in execute)
