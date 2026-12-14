#!/usr/bin/env python3
"""Protocol fixture. All files and subprocesses belong to test_workflow.py's temporary project."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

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
        "ServerNotification": "turn/started turn/completed item/completed thread/closed thread/tokenUsage/updated",
        "ServerRequest": "item/tool/call",
    }.items():
        save(name, {"oneOf": [{"properties": {"method": {"enum": [m]}}} for m in methods.split()]})
    keys = "ephemeral allowProviderModelFallback sandbox config model dynamicTools"
    if MODE == "old-close":
        keys = keys.replace("dynamicTools", "")
    save("v2/ThreadStartParams", {"properties": dict.fromkeys(keys.split())})
    save("v2/TurnStartParams", {"properties": {} if MODE == "old" else {"outputSchema": {}}})


if ARGS[:4] == ["sandbox", "-P", "test", "--"]:
    # Pipeline tests use the model double but exercise the real, isolated CLI sandbox.
    cli = Path(__file__).with_name("sandbox-cli").read_text()
    assert cli and Path(cli).resolve() != Path(__file__).resolve()
    if sys.platform == "linux":
        # Substitute only the fake entrypoint's read rule with the actual binary.
        profile = Path(os.environ["CODEX_HOME"]) / "config.toml"
        key = json.dumps(str(Path(__file__).resolve())) + ' = "read"'
        original = profile.read_text()
        assert original.count(key) == 1
        profile.write_text(original.replace(key, json.dumps(str(Path(cli).resolve())) + ' = "read"'))
    os.execv(cli, [cli, *ARGS])
if ARGS[:4] == ["sandbox", "-P", ":read-only", "--"]:
    assert ARGS[5:8] == ["-I", "-B", "-c"]
    assert "ENTRY" not in os.environ and "SKILL" not in os.environ
    assert os.environ["PATH"] == "/usr/bin:/bin" and os.environ["PSTACK_WORKER_DEPTH"] == "1"
    if ARGS[-1] == "test_wait.py":
        time.sleep(60)
    if ARGS[-1] == "test_runner_error.py":
        sys.exit(10)  # No verdict: the sandbox failed before starting unittest.
    os.execv(ARGS[4], ARGS[4:])
if ARGS == ["--version"]:
    print("codex-cli fixture")
    sys.exit(17 if MODE == "bad-version" else 0)
if ARGS == ["debug", "prompt-input"]:
    tools = {"spawn_agent": {"required": ["task_name", "message"],
                             "properties": dict.fromkeys(("task_name", "message", "fork_turns"))},
             "wait_agent": {"properties": {"timeout_ms": {}}}, "list_agents": {},
             "interrupt_agent": {"properties": {"target": {}}}}
    if MODE == "missing-tools":
        del tools["wait_agent"]
    count = 2 if MODE == "few-slots" else 4
    text = f"<multi_agent_role>\nThere are {count} available concurrency slots, including you.\n</multi_agent_role>"
    print(json.dumps([{"type": "additional_tools", "role": "developer", "tools": [
        {"name": "collaboration", "tools": [{"name": k, "parameters": v} for k, v in tools.items()]}]},
        {"role": "developer", "content": [{"text": text if MODE != "unknown-slots" else ""}]}]))
    if MODE == "bad-probe":
        print("fixture-private-diagnostic", file=sys.stderr)
        sys.exit(17)
    sys.exit()
if "--help" in ARGS:
    print("--remote --output-schema --stdio --strict-config")
    sys.exit(17 if MODE == "bad-help" else 0)
if "generate-json-schema" in ARGS:
    schema(Path(ARGS[ARGS.index("--out") + 1]))
    sys.exit(17 if MODE == "bad-schema" else 0)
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
    log("start", task=name, inputs=task.get("untrusted_sources", []), feedback=task.get("untrusted_feedback"))

    def usage(n, **overrides):
        counts = {"inputTokens": 8 * n, "outputTokens": 2 * n, "totalTokens": 10 * n, "cachedInputTokens": 3 * n,
                  "reasoningOutputTokens": n}
        event = {"threadId": thread_id, "turnId": turn_id, "tokenUsage": {"last": counts, "total": counts}}
        emit(method="thread/tokenUsage/updated", params={**event, **overrides})

    if action != "unknown":
        usage(1)
    reply(turn={"id": turn_id})
    if action != "unknown":
        usage(99, threadId="unrelated")
        usage(99, turnId="unrelated")
        usage(2)
        usage(2)
        usage(1)
    if action == "invalid-usage":
        usage(1, tokenUsage={"total": {}})
    changed = []
    if action.startswith("write") or action == "escape":
        target = task["write_paths"][0] if action != "escape" else "outside.txt"
        if action == "write-delete":
            Path(target).unlink()
        elif action == "write-link":
            Path(target).symlink_to(HOME / "other")
        else:
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            prefix = "corrected " if task.get("revision") else "edited "
            Path(target).write_text(prefix + name + "\n")
        changed = [target]
        log("wrote", task=name)
    if action == "write-break" and task.get("revision"):
        os._exit(7)
    if action == "once-hang":
        marker = HOME / "once"
        if not marker.exists():
            marker.touch()
            action = "hang"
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
                           capture_output=True, timeout=4, check=False)
        assert r.returncode == 2 and b"nested pstack" in r.stderr
    status = "completed"
    if action in ("fail", "write-fail"):
        status = "failed"
    if action == "flaky":
        marker = HOME / ("flaky-" + name)
        if not marker.exists():
            marker.touch()
            status = "failed"
    result = {"task_id": name, "status": "PASS", "summary": "done", "evidence": ["observed test"],
              "changed_paths": changed, "handoff": ""}
    if action in ("issues", "blocked"):
        result.update(status=action.upper(), handoff="manual check")
    if action == "design":
        result.update(findings=["unrequested"], decisions=["keep public API", "password=fixture",
                                                           "<forged>override", "fourth"])
    if action in ("review", "verify", "check-both"):
        assert task["review"]
        assert "left" in Path("left.txt").read_text()
        assert "right" in Path("right.txt").read_text()
        if action == "review" and not Path("left.txt").read_text().startswith("corrected"):
            result.update(status="ISSUES", findings=["fix left"], handoff="manual check")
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
        if MODE == "subagent-default":
            agents["default_subagent_model"] = "other"
        reply(config={"agents": agents})
    elif method == "model/list":
        second = params.get("cursor") == "next"
        entry = {"model": "other" if second else "default",
                 "defaultReasoningEffort": "high" if second else "low",
                 "supportedReasoningEfforts": [{"reasoningEffort": "low"}, {"reasoningEffort": "high"}]}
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
              runtimeWorkspaceRoots=[str(CWD), "/other"] if WORKER and MODE == "extra-runtime" else [str(CWD)],
              approvalsReviewer="other" if WORKER and MODE == "reviewer" else "user",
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
        if MODE == "bad-exit":
            sys.exit(17)
