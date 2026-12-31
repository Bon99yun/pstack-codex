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
    """Small, independent wire shapes. Break one contract at a time."""
    def obj(**fields):
        return {"type": "object", "properties": {name: {"type": kind} if isinstance(kind, str) else kind
                                                for name, kind in fields.items()}, "required": list(fields)}

    def variant(label, **fields):
        return obj(type={"enum": [label], "type": "string"}, **fields)

    def save(name, value):
        path = out / (name + ".json")
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(value))

    def request(name, **fields):
        save("v2/" + name + "Params", dict(obj(**fields), required=[]))

    def typed(values):
        return {"enum": values.split(), "type": "string"}

    for name, methods in {
        "ClientRequest": "initialize config/read model/list thread/start thread/read thread/unsubscribe "
                         "thread/loaded/list turn/start turn/interrupt thread/turns/list",
        "ServerNotification": "turn/started turn/completed item/completed thread/closed thread/tokenUsage/updated",
        "ServerRequest": "item/tool/call",
    }.items():
        options = []
        for method in methods.split():
            binding = "".join(x[0].upper() + x[1:] for x in method.split("/"))
            binding += "Notification" if name == "ServerNotification" else "Params"
            if method == "item/tool/call":
                binding = "DynamicToolCallParams"
            options.append(obj(method=typed(method), params={"$ref": "#/definitions/" + binding}))
        if name == "ClientRequest":
            options.append(obj(method=typed("configRequirements/read"), params="null"))
        save(name, {"oneOf": options})
    s, o, a, b = "string", "object", "array", "boolean"
    save("v1/InitializeParams", obj(clientInfo=o, capabilities=o))
    request("ConfigRead", cwd=s)
    save("v2/ConfigReadResponse", obj(config=o))
    save("v2/ConfigRequirementsReadResponse", obj(requirements=obj(allowedApprovalsReviewers=a)))
    request("ModelList", includeHidden=b, cursor=s, limit="integer")
    save("v2/ModelListResponse", dict(obj(data=a, nextCursor=s),
                                     definitions={"Model": obj(model=s, supportedReasoningEfforts=a),
                                                  "ReasoningEffortOption": obj(reasoningEffort=s)}))
    start = dict(obj(cwd=s, model=s, ephemeral=b, allowProviderModelFallback=b, sandbox=typed("read-only"),
                     config=o, dynamicTools=a, approvalsReviewer=s), required=[])
    if MODE == "no-reviewer":
        del start["properties"]["approvalsReviewer"]
    if MODE == "old-close":
        del start["properties"]["dynamicTools"]
    if MODE == "extra":
        start["properties"]["newOptional"] = {"type": s}
    if MODE == "new-required":
        start["required"].append("unknown")
    if MODE == "bad-type":
        start["properties"]["ephemeral"]["type"] = s
    start["definitions"] = {"DynamicToolSpec": {"oneOf": [variant("namespace", name=s, tools=a)]},
                            "DynamicToolNamespaceTool": {"oneOf": [
                                variant("function", name=s, description=s, inputSchema={})]}}
    save("v2/ThreadStartParams", start)
    save("v2/ThreadStartResponse", dict(obj(cwd=s, model=s, modelProvider=s, thread=o, reasoningEffort=s,
                                          sandbox=o, approvalPolicy=s, approvalsReviewer=s), definitions={"Thread": obj(id=s)}))
    turn = dict(obj(threadId=s, input=a, outputSchema={}), definitions={
        "UserInput": {"oneOf": [variant("text", text=s, text_elements=a)]}})
    if MODE == "old":
        del turn["properties"]["outputSchema"]
    save("v2/TurnStartParams", turn)
    save("v2/TurnStartResponse", dict(obj(turn=o), definitions={"Turn": obj(id=s)}))
    request("TurnInterrupt", threadId=s, turnId=s)
    save("v2/TurnStartedNotification", obj(threadId=s, turn=o))
    save("v2/TurnCompletedNotification", dict(obj(threadId=s, turn=o), definitions={
        "Turn": obj(id=s, status=typed("completed failed interrupted"), items=a)}))
    states = obj(status=typed("completed errored interrupted"), message=s)
    item = variant("collabAgentToolCall", senderThreadId=s, receiverThreadIds={"type": a, "items": {"type": s}},
                   agentsStates={"type": o, "additionalProperties": states}, id=s, tool=typed("spawnAgent wait"),
                   status=typed("completed failed"))
    if MODE == "bad-collab":
        item["properties"].pop("agentsStates")
    save("v2/ItemCompletedNotification", dict(obj(threadId=s, turnId=s, item=o), definitions={
        "ThreadItem": {"oneOf": [variant("agentMessage", text=s, id=s), item]}}))
    save("DynamicToolCallParams", obj(threadId=s, turnId=s, namespace=s, tool=s, arguments={}))
    save("DynamicToolCallResponse", dict(obj(success=b, contentItems=a), definitions={
        "DynamicToolCallOutputContentItem": {"oneOf": [variant("inputText", text=s)]}}))
    request("ThreadRead", threadId=s, includeTurns=b)
    save("v2/ThreadReadResponse", dict(obj(thread=o), definitions={
        "Thread": obj(id=s, parentThreadId=s, source=o, agentRole=s, status=o),
        "SubAgentSource": {"oneOf": [obj(thread_spawn=obj(parent_thread_id=s, depth="integer", agent_path=s))]}}))
    request("ThreadLoadedList")
    save("v2/ThreadLoadedListResponse", obj(data={"type": a, "items": {"type": s}}, nextCursor=s))
    request("ThreadUnsubscribe", threadId=s)
    save("v2/ThreadUnsubscribeResponse", obj(status=typed("unsubscribed")))
    save("v2/ThreadClosedNotification", obj(threadId=s))
    if MODE != "no-history":
        request("ThreadTurnsList", threadId=s, cursor=s, limit="integer", itemsView=typed("full"))
        name = "ThreadListTurn" if MODE == "experimental-history" else "ThreadTurnsListTurn"
        element = {} if MODE == "missing-history-ref" else {"$ref": "#/definitions/" + name}
        turn = obj(id=s, items=a, status=s)
        if MODE == "incomplete-history":
            turn["required"].remove("status")
        save("v2/ThreadTurnsListResponse", dict(obj(data={"type": "array", "items": element}, nextCursor=s),
                                                definitions={name: turn}))
    if MODE != "no-usage":
        counters = dict.fromkeys(["totalTokens", "inputTokens", "cachedInputTokens", "outputTokens", "reasoningOutputTokens"],
                                 "integer")
        save("v2/ThreadTokenUsageUpdatedNotification", dict(obj(threadId=s, turnId=s, tokenUsage=o), definitions={
            "ThreadTokenUsage": obj(total=o), "TokenUsageBreakdown": obj(**counters)}))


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
    print("codex-cli 999.0.0" if MODE == "future" else "codex-cli 0.177.4")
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
    for flag in ["remote", "output-schema", "stdio", "strict-config", "json", "ephemeral", "ignore-user-config", "ignore-rules", "skip-git-repo-check", "sandbox", "model"]:
        print("  --" + flag)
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

    if MODE == "dispatched-hold":
        log("held")
        time.sleep(60)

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
    if MODE == "partial-hold":
        log("held")
        time.sleep(60)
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
    if action == "meet":
        # Keep both real processes alive until the other turn has started.
        # The admission loop may take several samples to recover a second slot.
        (HOME / ("arrived-" + name)).touch()
        deadline = time.monotonic() + 12
        while len(list(HOME.glob("arrived-*"))) < 2:
            if time.monotonic() >= deadline:
                raise AssertionError("no second worker")
            time.sleep(0.02)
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


started = False
for line in sys.stdin:
    request = json.loads(line)
    method = request.get("method")
    params = request.get("params")
    if method == "initialize":
        reply()
    elif method == "config/read":
        if WORKER and MODE == "reserved-hold":
            log("held")
            time.sleep(60)
        agents = {"enabled": not WORKER or MODE == "nested-enabled"}
        if MODE == "disabled":
            agents["enabled"] = False
        if MODE == "cap":
            agents["max_concurrent_threads_per_session"] = 1
        if MODE == "negative-depth":
            agents["max_depth"] = -1
        if MODE == "subagent-default":
            agents["default_subagent_model"] = "other"
        manual = MODE == "manual" or (WORKER and (MODE == "config-drift" or MODE == "late-drift" and started))
        reply(config={"agents": agents, "approvals_reviewer": "user" if manual else None})
    elif method == "configRequirements/read":
        limited = MODE == "managed-user" or (MODE == "policy-drift" and WORKER)
        reply(requirements={"allowedApprovalsReviewers": ["user"]} if limited else None)
    elif method == "model/list":
        second = params.get("cursor") == "next"
        entry = {"model": "other" if second else "default",
                 "defaultReasoningEffort": "high" if second else "low",
                 "supportedReasoningEfforts": [{"reasoningEffort": "low"}, {"reasoningEffort": "high"}]}
        reply(data=[entry], nextCursor=None if second else "next")
    elif method == "thread/start":
        started = True
        assert params["ephemeral"] and params["allowProviderModelFallback"] is False
        assert "approvalPolicy" not in params
        readonly = params.get("sandbox") == "read-only" or MODE == "readonly"
        sandbox = {"type": "readOnly" if readonly else "workspaceWrite"}
        if MODE == "extra-roots":
            sandbox["writableRoots"] = ["/other"]
        model = params.get("model", "default")
        effort = params.get("config", {}).get("model_reasoning_effort", "low")
        default = "auto_review" if MODE in ("auto", "policy-drift", "config-drift", "late-drift") and not readonly else "user"
        log("thread", model=model, effort=effort, fields=sorted(params), worker=WORKER, sandbox=sandbox,
            reviewer=params.get("approvalsReviewer"))
        reply(thread={"id": thread_id}, model="mismatch" if WORKER and MODE == "mismatch" else model,
              modelProvider="fixture", reasoningEffort=effort, approvalPolicy="on-request",
              runtimeWorkspaceRoots=[str(CWD), "/other"] if WORKER and MODE == "extra-runtime" else [str(CWD)],
              approvalsReviewer="other" if WORKER and MODE == "reviewer" else params.get("approvalsReviewer", default),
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
