#!/usr/bin/env python3
"""Protocol fixture. All files and subprocesses belong to test_workflow.py's temporary project."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ARGS = sys.argv[1:]
HOME = Path(os.environ["HOME"])
MODE = os.environ.get("FAKE_MODE", "")
WORKER = "agents.enabled=false" in ARGS
CWD = Path.cwd()


def log(kind, **data):
    with (HOME / "events").open("a") as f:
        print(json.dumps(dict(kind=kind, pid=os.getpid(), cwd=str(CWD), **data)), file=f)


def schema(out):
    def save(name, data):
        (out / (name + ".json")).write_text(json.dumps(data))

    (out / "v2").mkdir(exist_ok=True)
    for name, methods in {
        "ClientRequest": "initialize config/read model/list thread/start thread/read thread/unsubscribe "
                         "thread/loaded/list turn/start turn/interrupt",
        "ServerNotification": "turn/started turn/completed item/completed thread/closed",
        "ServerRequest": "item/tool/call",
    }.items():
        save(name, {"oneOf": [{"properties": {"method": {"enum": [m]}}} for m in methods.split()]})
    keys = "ephemeral allowProviderModelFallback sandbox config model dynamicTools"
    if MODE == "old-close":
        keys = keys.replace("dynamicTools", "")
    save("v2/ThreadStartParams", {"properties": dict.fromkeys(keys.split())})
    save("v2/TurnStartParams", {"properties": {} if MODE == "old" else {"outputSchema": {}}})


if ARGS == ["--version"]:
    print("codex-cli fixture")
    sys.exit()
if "--help" in ARGS:
    print("--remote --output-schema --stdio --strict-config")
    sys.exit()
if "generate-json-schema" in ARGS:
    schema(Path(ARGS[ARGS.index("--out") + 1]))
    sys.exit()
if "--stdio" not in ARGS:
    log("unexpected")
    sys.exit(55)

log("server", worker=WORKER)
thread_id = "thread-" + str(os.getpid())
turn_id = "turn-" + str(os.getpid())


def emit(**message):
    print(json.dumps(message), flush=True)


def reply(**data):
    emit(id=request["id"], result=data)


def turn(params):
    task = json.loads(params["input"][0]["text"].splitlines()[-1])
    name, action = task["task_id"], task["assignment"]
    assert WORKER and os.environ["PSTACK_WORKER_DEPTH"] == "1"
    assert params["threadId"] == thread_id and params["outputSchema"]["additionalProperties"] is False
    log("start", task=name)
    reply(turn={"id": turn_id})
    changed = []
    if action.startswith("write") or action == "escape":
        target = task["write_paths"][0] if action != "escape" else "outside.txt"
        if action == "write-delete":
            Path(target).unlink()
        elif action == "write-link":
            Path(target).symlink_to(HOME / "other")
        else:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            Path(target).write_text("edited " + name + "\n")
        changed = [target]
        log("wrote", task=name)
    if action in ("hang", "write-hang", "leak", "separate"):
        child = subprocess.Popen([sys.executable, "-c",
                                  "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);time.sleep(90)"],
                                 start_new_session=action == "separate")
        log("child", task=name, child=child.pid)
        if action != "leak":
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            return
    if action == "slow":
        time.sleep(0.45)
    if action == "abort":
        os._exit(7)
    if action == "approve":
        emit(method="item/commandExecution/requestApproval", id=220, params={})
        return
    if action == "reroute":
        emit(method="model/rerouted", params={"threadId": thread_id})
    if action == "nested":
        r = subprocess.run([sys.executable, os.environ["ENTRY"], "run", str(HOME / "plan"), "--delegate"],
                           capture_output=True, timeout=4)
        assert r.returncode == 2 and b"nested pstack" in r.stderr
    status = "completed"
    if action in ("fail", "write-fail"):
        status = "failed"
    if action == "flaky":
        marker = HOME / ("flaky-" + name)
        if not marker.exists():
            marker.touch()
            status = "failed"
    result = dict(task_id=name, status="PASS", summary="done", evidence=["observed test"],
                  changed_paths=changed, handoff="")
    if action in ("issues", "blocked"):
        result.update(status=action.upper(), handoff="manual check")
    if action == "bad-id":
        result.update(task_id="someone-else")
    if action == "extra":
        result.update(extra=True)
    if action == "bad-proof":
        result.update(evidence=[])
    if action == "write-lie":
        result.update(changed_paths=[])
    text = json.dumps(result)
    if action == "duplicate":
        text = '{"status":"ISSUES",' + text[1:]
    if action in ("malformed", "write-malformed"):
        text = "{"
    item = {"type": "agentMessage", "id": "final", "text": text,
            "phase": "commentary" if action == "partial" else "final_answer"}
    log("finish", task=name)
    emit(method="turn/completed", params={"threadId": thread_id, "turn": {
        "id": turn_id, "status": status, "items": [item]}})


for line in sys.stdin:
    request = json.loads(line)
    method = request.get("method")
    params = request.get("params")
    if method == "initialize":
        reply()
    elif method == "config/read":
        agents = {"enabled": not WORKER or MODE == "nested-enabled"}
        if MODE == "disabled":
            agents["enabled"] = False
        if MODE == "cap":
            agents["max_concurrent_threads_per_session"] = 1
        if MODE == "negative-depth":
            agents["max_depth"] = -1
        reply(config={"agents": agents})
    elif method == "model/list":
        second = params.get("cursor") == "next"
        entry = dict(model="other" if second else "default",
                     supportedReasoningEfforts=[{"reasoningEffort": "low"}, {"reasoningEffort": "high"}])
        reply(data=[entry], nextCursor=None if second else "next")
    elif method == "thread/start":
        assert params["ephemeral"] and params["allowProviderModelFallback"] is False
        assert "approvalPolicy" not in params
        readonly = params.get("sandbox") == "read-only" or MODE == "readonly"
        sandbox = {"type": "readOnly" if readonly else "workspaceWrite"}
        if MODE == "extra-roots":
            sandbox["writableRoots"] = ["/other"]
        model = params.get("model", "default")
        effort = params.get("config", {}).get("model_reasoning_effort", "low")
        log("thread", model=model, effort=effort, fields=sorted(params), worker=WORKER, sandbox=sandbox)
        reply(thread={"id": thread_id}, model="mismatch" if WORKER and MODE == "mismatch" else model,
              modelProvider="fixture", reasoningEffort=effort, approvalPolicy="on-request",
              sandbox=sandbox, cwd=str(CWD))
    elif method == "turn/start":
        turn(params)
    elif method == "turn/interrupt":
        assert params == {"threadId": thread_id, "turnId": turn_id}
        log("interrupt")
        reply()
    elif method == "skills/list":
        item = {"pluginId": "pstack@pstack-codex", "enabled": MODE != "disabled",
                "path": os.environ["SKILL"], "name": "pstack:swarm"}
        reply(data=[{"skills": [item] * (2 if MODE == "ambiguous" else 1)}])
