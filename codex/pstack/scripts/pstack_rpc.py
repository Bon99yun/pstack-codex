"""A private Codex app-server per managed turn."""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager
from importlib.util import find_spec
from pathlib import Path

from pstack_contract import SCHEMA, Refusal, encode, require
from pstack_git import git_environment


class Transient(Refusal):
    """Potentially retryable only when the caller has declared a safe read."""


class Unreaped(Refusal):
    """Do not admit more work until the owner reconciles the process group."""


@asynccontextmanager
async def server(exe, cwd, lock=None, worker=False):
    """A separate guard inherits the lock and watches for parent process death."""
    require(find_spec("psutil") is not None, "psutil missing, run with uv run --no-project --script")
    read, write = os.pipe()
    args = [exe, "app-server", "--stdio", "--strict-config"]
    env = {k: v for k, v in git_environment().items()
           if not k.startswith("ORCA_") and k not in {"CODEX_THREAD_ID", "CODEX_SESSION_ID", "CODEX_TOOL_CALL_ID"}}
    if worker:
        args += ["-c", "agents.enabled=false"]
        env["PSTACK_WORKER_DEPTH"] = "1"
    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-I", str(Path(__file__).with_name("pstack_guard.py")), str(read), *args,
            cwd=cwd, env=env, start_new_session=True, pass_fds=(read,) if lock is None else (read, lock),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, limit=16 * 1024 * 1024)
    except BaseException:
        os.close(write)
        raise
    finally:
        os.close(read)
    rpc = Session(process)
    try:
        await rpc.call("initialize", {"clientInfo": {"name": "pstack", "version": "1"},
                                      "capabilities": {"experimentalApi": True}})
        await rpc.send({"method": "initialized", "params": {}})
        yield rpc
    except (BrokenPipeError, ConnectionResetError):
        raise Transient("app-server connection closed") from None
    finally:
        cleanup = asyncio.create_task(stop_server(process, write, rpc))
        try:
            await asyncio.shield(cleanup)
        except asyncio.CancelledError:
            await cleanup  # never admit retries while the previous process can still write
            raise


async def stop_server(process, write, rpc):
    try:
        if rpc.active:
            await asyncio.wait_for(rpc.interrupt(), 1.5)
    except (Refusal, OSError, ValueError, asyncio.exceptions.TimeoutError):
        pass  # The guard still terminates and verifies the local process group.
    finally:
        os.close(write)

    async def drain():
        while await process.stdout.read(65536):
            pass
        return await process.wait()

    try:
        code = await asyncio.wait_for(drain(), 6)
    except asyncio.exceptions.TimeoutError:
        raise Unreaped("unconfirmed process exit, reconcile manually") from None
    finally:
        process.stdin.close()
    if code:
        raise Unreaped("process group cleanup unconfirmed, reconcile manually")


class Session:
    def __init__(self, process):
        self.process = process
        self.sequence = 0
        self.active = None
        self.early = []

    async def send(self, obj):
        self.process.stdin.write(encode(obj) + b"\n")
        await self.process.stdin.drain()

    async def receive(self):
        line = await self.process.stdout.readline()
        if not line:
            raise Transient("app-server exited without a complete response")
        msg = json.loads(line)
        if "method" in msg and "id" in msg:
            # Never grant a server-initiated approval, tool call or credential request.
            await self.send({"id": msg["id"], "error": {"code": -32601, "message": "manual action required"}})
            raise Refusal("server requested interactive approval or input")
        if msg.get("method") == "model/rerouted":
            raise Refusal("provider rerouted the selected model")
        return msg

    async def call(self, method, params):
        self.sequence += 1
        await self.send({"id": self.sequence, "method": method, "params": params})
        while True:
            msg = await self.receive()
            if msg.get("id") == self.sequence:
                require("result" in msg and "error" not in msg, f"Codex rejected {method}")
                return msg["result"]
            if msg.get("method") in ("item/completed", "turn/completed", "thread/tokenUsage/updated"):
                self.early.append(msg)

    async def config(self, root):
        return (await self.call("config/read", {"cwd": str(root)}))["config"]

    async def catalog(self):
        models, cursor = {}, None
        self.default_efforts = {}
        for _ in range(32):
            params = {"includeHidden": False, "limit": 100}
            if cursor:
                params["cursor"] = cursor
            result = await self.call("model/list", params)
            for model in result["data"]:
                if not model.get("hidden"):
                    self.default_efforts[model["model"]] = model.get("defaultReasoningEffort")
                    models[model["model"]] = [x["reasoningEffort"] for x in model["supportedReasoningEfforts"]]
            cursor = result.get("nextCursor")
            if not cursor:
                return models
        raise Refusal("incomplete model catalog")

    async def review_policy(self, config, reviewer):
        require(reviewer in ("user", "auto_review", "guardian_subagent"), "unknown approval reviewer")
        requested = config.get("approvals_reviewer")
        require(requested is None or requested == reviewer, "configured approval reviewer differs from host")
        result = await self.call("configRequirements/read", None)
        rules = result.get("requirements")
        require("requirements" in result and (rules is None or isinstance(rules, dict)),
                "cannot verify managed approval requirements")
        allowed = (rules or {}).get("allowedApprovalsReviewers")
        require(allowed is None or isinstance(allowed, list) and reviewer in allowed,
                "managed policy forbids host approval reviewer")
        return (requested, allowed, config.get("approval_policy"), config.get("default_permissions"),
                config.get("sandbox_mode"), config.get("sandbox_workspace_write"))

    async def start(self, cwd, route, readonly=False, reviewer=None):
        params = {"cwd": str(cwd), "ephemeral": True, "allowProviderModelFallback": False}
        if readonly:
            params["sandbox"] = "read-only"
            if reviewer is not None:
                params["approvalsReviewer"] = reviewer
        if "model" in route:
            params["model"] = route["model"]
        if "effort" in route:
            params["config"] = {"model_reasoning_effort": route["effort"]}
        reply = await self.call("thread/start", params)
        require(Path(reply["cwd"]).resolve() == cwd, "Codex selected another working directory")
        return reply

    async def check_worker_config(self, cwd, parent):
        config = await self.config(cwd)
        require((config.get("agents") or {}).get("enabled") is False, "cannot disable nested agents")
        require(await self.review_policy(config, parent["approvalsReviewer"]) == parent["reviewPolicy"],
                "worker approval or sandbox configuration changed")

    async def start_worker(self, cwd, route, parent, writing):
        await self.check_worker_config(cwd, parent)
        reply = await self.start(cwd, route, readonly=not writing, reviewer=parent["approvalsReviewer"])
        check_worker(reply, parent, route, writing)
        # An explicit reviewer could mask a setting changed during thread/start.
        await self.check_worker_config(cwd, parent)
        return reply

    async def turn(self, tid, prompt, record, usage):
        reply = await self.call("turn/start", {
            "threadId": tid, "input": [{"type": "text", "text": prompt, "text_elements": []}],
            "outputSchema": SCHEMA,
        })
        turn_id = reply["turn"]["id"]
        self.active = {"threadId": tid, "turnId": turn_id}
        record(turn_id)
        messages = {}
        while True:
            event = self.early.pop(0) if self.early else await self.receive()
            params = event.get("params") or {}
            if params.get("threadId") != tid:
                continue
            if event.get("method") == "thread/tokenUsage/updated" and params.get("turnId") == turn_id:
                usage(params.get("tokenUsage"))
            if event.get("method") == "item/completed" and params.get("turnId") == turn_id:
                item = params["item"]
                if item["type"] == "agentMessage":
                    messages[item["id"]] = item
                if item["type"] in {"collabAgentToolCall", "collabToolCall", "subAgentActivity"}:
                    raise Refusal("unexpected nested agent call")
            if event.get("method") != "turn/completed" or params["turn"]["id"] != turn_id:
                continue
            self.active = None
            turn = params["turn"]
            if turn["status"] in ("completed", "failed"):
                usage(None, final=True)
            if turn["status"] == "failed":
                raise Transient("Codex turn failed")
            require(turn["status"] == "completed" and not turn.get("error"), "incomplete Codex turn")
            for item in turn.get("items", []):
                if item["type"] in {"collabAgentToolCall", "collabToolCall", "subAgentActivity"}:
                    raise Refusal("unexpected nested agent call")
                if item["type"] == "agentMessage":
                    messages[item["id"]] = item
            final = [m["text"] for m in messages.values() if m.get("phase") in (None, "final_answer")]
            require(len(final) == 1, "expected a single final agent message")
            return final[0]

    async def interrupt(self):
        await self.call("turn/interrupt", self.active)


def validate_route(route, parent, models):
    if not route:
        return
    model = route.get("model", parent["model"])
    effort = route.get("effort", parent.get("reasoningEffort"))
    require(model in models, "requested model unavailable in model/list")
    require(effort is None or effort in models[model], "unsupported model and effort combination")


async def inspect_host(exe, root, lock=None):
    async with server(exe, root, lock) as rpc:
        config = await rpc.config(root)
        models = await rpc.catalog()
        parent = await rpc.start(root, {})
        parent["reviewPolicy"] = await rpc.review_policy(config, parent.get("approvalsReviewer"))
        # Standalone role files apply after Codex resolves its subagent defaults.
        defaults = config.get("agents") or {}
        submodel = defaults.get("default_subagent_model")
        parent["roleDefaults"] = {
            "model": submodel or parent["model"],
            "reasoningEffort": defaults.get("default_subagent_reasoning_effort") or (
                rpc.default_efforts.get(submodel) if submodel else parent.get("reasoningEffort")),
        }
    return config, parent, models


async def probe_reader(exe, root, parent):
    async with server(exe, root, worker=True) as rpc:
        await rpc.start_worker(root, {}, parent, writing=False)


def check_policy(config, parent, plan):
    profile = parent.get("activePermissionProfile") or {}
    require(profile.get("id") in (None, ":workspace", ":read-only", ":danger-full-access")
            and not profile.get("extends") and parent["sandbox"]["type"] in {
                "workspaceWrite", "readOnly", "dangerFullAccess"},
            "cannot safely reproduce a custom or external permission profile")
    roots = parent.get("runtimeWorkspaceRoots")
    require(roots is None or roots == [parent["cwd"]], "extra project workspace roots")
    agents = config.get("agents") or {}
    require(agents.get("enabled") is not False and (config.get("features") or {}).get("multi_agent") is not False,
            "agent tools disabled by the host")
    cap = agents.get("max_concurrent_threads_per_session")
    if cap is None:
        cap = agents.get("max_threads")
    require(cap is None or type(cap) is int and cap >= plan["max_parallel"], "host concurrency cap exceeded")
    depth = agents.get("max_depth")
    require(depth is None or type(depth) is int and depth >= 1, "host depth limit forbids delegation")
    if any(t["write_paths"] for t in plan["tasks"]):
        require(parent["sandbox"]["type"] == "workspaceWrite" and not parent["sandbox"].get("writableRoots"),
                "writers require an existing workspace-write sandbox without extra writable roots")


def check_worker(reply, parent, route, writing):
    roots = reply.get("runtimeWorkspaceRoots")
    require(roots is None or roots == [reply["cwd"]], "extra worker workspace roots")
    require(reply.get("approvalsReviewer") == parent.get("approvalsReviewer"),
            "worker approval reviewer changed")
    require(reply["modelProvider"] == parent["modelProvider"]
            and reply["approvalPolicy"] == parent["approvalPolicy"], "worker provider or approval policy changed")
    require(reply["model"] == route.get("model", parent["model"]), "worker model mismatch")
    require(reply.get("reasoningEffort") == route.get("effort", parent.get("reasoningEffort")),
            "worker effort mismatch")
    sandbox = reply["sandbox"]
    if writing:
        require(sandbox == parent["sandbox"] and sandbox["type"] == "workspaceWrite",
                "worker sandbox differs from the authorized project")
    else:
        require(sandbox["type"] == "readOnly" and
                (not sandbox.get("networkAccess") or parent["sandbox"].get("networkAccess")),
                "missing or broader read-only sandbox")
