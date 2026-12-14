# /// script
# requires-python = ">=3.9"
# dependencies = ["websockets==15.0.1", "jsonschema==4.25.1", "psutil==7.1.3", "tomli==2.2.1; python_version < '3.11'"]
# ///
"""Launch a pstack workflow or opt into a Codex session with the pstack runtime release tool."""

import argparse
import asyncio
import json
import os
import sys
import tempfile
import uuid
from pathlib import Path

TOOL = {
    "type": "namespace",
    "name": "pstack",
    "description": "Local pstack agent lifecycle",
    "tools": [{
        "type": "function",
        "name": "close_agent",
        "description": (
            "After collecting a direct child's final result, release its idle runtime. "
            "Provide its canonical path from spawn_agent, e.g. /root/alpha, or its thread UUID. "
            "Never cancels active work or deletes history. Only use for this run's children."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"target": {"type": "string"}},
            "required": ["target"],
            "additionalProperties": False,
        },
    }],
}


class Refused(Exception):
    """The server did not establish that a close was safe or successful."""


class Lifecycle:
    def __init__(self, rpc, trace=False):
        self.rpc = rpc
        self.trace = trace
        self.parents = set()
        self.terminal = {}
        self.closed = set()
        self.lock = asyncio.Lock()

    def record(self, event, **fields):
        if self.trace:
            print(json.dumps({"event": event, **fields}), file=sys.stderr, flush=True)

    def observe(self, method, params):
        tid = params.get("threadId")
        if method == "turn/started":
            self.terminal.pop(tid, None)
            self.closed.discard(tid)
        elif method == "turn/completed":
            status = params["turn"]["status"]
            if status in {"completed", "interrupted", "failed"}:
                self.terminal[tid] = status
                self.record("turn", thread=tid, status=status)
        elif method == "thread/closed":
            self.terminal.pop(tid, None)
            self.closed.add(tid)
            self.record("thread/closed", thread=tid)

    async def loaded(self):
        # No limit requests the full list. Never infer absence from a partial page.
        page = await self.rpc("thread/loaded/list", {})
        if page.get("nextCursor") is not None:
            raise Refused("Incomplete runtime list")
        return set(page["data"])

    async def close_agent(self, parent, target):
        if parent not in self.parents or not isinstance(target, str) or not target:
            raise Refused("Expected a new parent session and a direct child target")
        async with self.lock:
            loaded = await self.loaded()
            if parent not in loaded:
                raise Refused("Parent is not loaded")
            candidates = []
            for tid in (loaded & self.terminal.keys()) - self.parents:
                snapshot = await self.rpc("thread/read", {"threadId": tid, "includeTurns": False})
                thread = snapshot["thread"]
                source = thread.get("source")
                sub = source.get("subAgent") if isinstance(source, dict) else None
                spawn = sub.get("thread_spawn") if isinstance(sub, dict) else None
                if (isinstance(spawn, dict) and thread["id"] == tid
                        and thread.get("parentThreadId") == parent
                        and spawn.get("parent_thread_id") == parent and spawn.get("depth") == 1
                        and target in (tid, spawn.get("agent_path"))):
                    candidates.append(thread)
            if len(candidates) != 1:
                raise Refused("No unique, completed direct child for that target")
            child = candidates[0]
            tid = child["id"]
            if child["status"]["type"] != "idle" or tid not in self.terminal:
                raise Refused("Child still active. Collect its result or confirm cancellation first")
            self.record("close_agent", parent=parent, thread=tid, status=self.terminal[tid],
                        parent_loaded=True, child_loaded=True)
            # Drop only our subscription. Codex checks for active work and other listeners.
            result = await self.rpc("thread/unsubscribe", {"threadId": tid})
            if result["status"] != "unsubscribed":
                raise Refused("Session did not release a subscription")
            for _ in range(100):
                if tid in self.closed:
                    current = await self.loaded()
                    if tid not in current and parent in current:
                        self.record("unloaded", thread=tid, parent_loaded=True, child_loaded=False)
                        return {"status": "unloaded", "threadId": tid, "historyDeleted": False}
                await asyncio.sleep(0.05)
            raise Refused("Unsubscribed but unload unconfirmed. Do not claim closure")


class Bridge:
    """Relay one local CLI connection, handling only our namespaced tool calls."""

    def __init__(self, server, client, trace):
        self.server = server
        self.client = client
        self.start_ids = set()
        self.prefix = "pstack-" + uuid.uuid4().hex + "-"
        self.sequence = 0
        self.pending = {}
        self.jobs = set()
        self.life = Lifecycle(self.rpc, trace)

    async def send(self, message):
        self.server.stdin.write((json.dumps(message, ensure_ascii=False) + "\n").encode())
        await self.server.stdin.drain()

    async def rpc(self, method, params):
        self.sequence += 1
        key = self.prefix + str(self.sequence)
        future = self.pending[key] = asyncio.get_running_loop().create_future()
        try:
            await self.send({"id": key, "method": method, "params": params})
            return await asyncio.wait_for(future, timeout=10)
        finally:
            self.pending.pop(key, None)

    async def from_client(self):
        async for raw in self.client:
            msg = json.loads(raw)
            if msg.get("method") == "thread/start":
                params = msg["params"]
                tools = params.get("dynamicTools") or []
                if not any(t.get("name") == TOOL["name"] for t in tools):
                    params["dynamicTools"] = [*tools, TOOL]
                    self.start_ids.add(msg["id"])
            await self.send(msg)

    async def answer(self, request):
        params = request["params"]
        success = False
        try:
            args = params["arguments"]
            if not isinstance(args, dict) or set(args) != {"target"}:
                raise Refused("Expected only target")
            result = await self.life.close_agent(params["threadId"], args["target"])
            success = True
        except Refused as error:
            result = {"error": str(error)}
        except (asyncio.exceptions.TimeoutError, KeyError, TypeError, ValueError):
            result = {"error": "Unconfirmed close. Check server state before retrying"}
        if not success:
            self.life.record("refused", **result)
        await self.send({"id": request["id"], "result": {
            "success": success, "contentItems": [{"type": "inputText", "text": json.dumps(result)}],
        }})

    async def from_server(self):
        while True:
            raw = await self.server.stdout.readline()
            if not raw:
                return
            msg = json.loads(raw)
            method, key = msg.get("method"), msg.get("id")
            params = msg.get("params") or {}
            if method is None and isinstance(key, str) and key.startswith(self.prefix):
                # Never forward late replies to internal requests to the CLI.
                future = self.pending.get(key)
                if future is not None and not future.done():
                    if "error" in msg:
                        future.set_exception(Refused("Server declined lifecycle request"))
                    else:
                        future.set_result(msg["result"])
                continue
            if method is None and key in self.start_ids:
                self.start_ids.remove(key)
                if "result" in msg:
                    result = msg["result"]
                    tid = result["thread"]["id"]
                    self.life.parents.add(tid)
                    self.life.record("parent", thread=tid, model=result["model"])
            if (method == "item/tool/call" and params.get("threadId") in self.life.parents
                    and params.get("namespace") == TOOL["name"]
                    and params.get("tool") == "close_agent"):
                # Keep reading the server while the tool waits for nested RPC responses.
                job = asyncio.create_task(self.answer(msg))
                self.jobs.add(job)
                job.add_done_callback(self.jobs.discard)
                continue
            self.life.observe(method, params)
            await self.client.send(raw.decode())

    async def relay(self):
        tasks = {asyncio.create_task(self.from_client()), asyncio.create_task(self.from_server())}
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            running = tasks | self.jobs
            for task in running:
                task.cancel()
            await asyncio.gather(*running, return_exceptions=True)


async def run(args):
    from websockets.asyncio.server import unix_serve

    used = False

    async def connect(client):
        nonlocal used
        if used:
            await client.close()
            return
        used = True
        server = await asyncio.create_subprocess_exec(
            "codex", "app-server", "--stdio", "-c", "thread_unload_delay_secs=0",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=64 * 1024 * 1024,
        )
        try:
            await Bridge(server, client, args.trace).relay()
        finally:
            server.stdin.close()
            await stop(server)

    # A private directory keeps the Unix socket local to this user. No daemon or TCP port.
    with tempfile.TemporaryDirectory(prefix="pstack-", dir="/tmp") as private:
        endpoint = str(Path(private) / "cli.sock")
        async with unix_serve(connect, endpoint, max_size=64 * 1024 * 1024, compression=None):
            command = ["codex"]
            if args.execute:
                command.append("exec")
            command.extend(["--remote", "unix://" + endpoint])
            if args.prompt:
                command.extend(["--", args.prompt])
            client = await asyncio.create_subprocess_exec(*command)
            try:
                return await client.wait()
            finally:
                if client.returncode is None:
                    client.terminate()
                    await stop(client)


async def stop(process):
    try:
        await asyncio.wait_for(process.wait(), timeout=8)
    except asyncio.exceptions.TimeoutError:
        process.kill()
        await process.wait()


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exec", dest="execute", action="store_true", help="run a single prompt")
    parser.add_argument("--trace", action="store_true", help="log lifecycle evidence to stderr")
    parser.add_argument("prompt", nargs="?")
    options = parser.parse_args()
    if os.name != "posix":
        parser.error("this launcher requires Unix sockets")
    if options.execute and not options.prompt:
        parser.error("--exec requires a prompt")
    return asyncio.run(run(options))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    try:
        from pstack_cli import main
    except ImportError as error:
        sys.exit(f"Missing {error.name}. Use uv run --no-project --script with this launcher.")
    sys.exit(main(launch))
