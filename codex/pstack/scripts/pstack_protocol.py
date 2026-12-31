"""Standard-library checks shared with the original WebSocket launcher."""

import json
import re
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
    require(info["managed"], "incompatible Codex app-server: " + ", ".join(info["issues"]["managed"])
            + ". Stop affected runs and report missing independent evidence")
    return info


def contract(directory, flags):
    """Check the wire shapes actually consumed, independently for each feature."""
    issues = {key: [] for key in ("managed", "close_agent", "native_trace", "history", "token_usage", "live")}
    documents = {}

    def read(name):
        if name not in documents:
            file = directory / (name + ".json")
            documents[name] = json.loads(file.read_bytes()) if file.is_file() else {}
        return documents[name]

    def check(section, ok, label):
        if not ok:
            issues[section].append(label)

    def nodes(doc, spec, depth=0):
        if depth > 12 or not isinstance(spec, dict):
            return []
        ref = spec.get("$ref")
        if ref is not None:
            if not isinstance(ref, str) or not ref.startswith("#/definitions/"):
                return []
            return nodes(doc, doc.get("definitions", {}).get(ref[14:]), depth + 1)
        for key in ("anyOf", "allOf", "oneOf"):
            if key in spec:
                return [n for option in spec[key] for n in nodes(doc, option, depth + 1)]
        return [spec]

    def has_type(doc, spec, kind):
        for node in nodes(doc, spec):
            types = node.get("type", [])
            if kind in ([types] if isinstance(types, str) else types):
                return True
            if kind == "json" and not set(node) - {"description", "title", "default"}:
                return True
        return False

    def fields(section, name, expected, *, spec=None, send=None, required=()):
        doc = read(name)
        root = doc if spec is None else spec
        props = root.get("properties", {})
        for key, kind in expected.items():
            ok = key in props and (kind is None or has_type(doc, props[key], kind))
            check(section, ok, name + "." + key)
        need = set(root.get("required", []))
        if send is not None:
            check(section, need <= set(send), name + ".new_required_input")
        check(section, set(required) <= need, name + ".missing_required_output")
        return props

    def variants(doc, group):
        return {value: item for item in nodes(doc, doc.get("definitions", {}).get(group))
                for value in item.get("properties", {}).get("type", {}).get("enum", [])}

    def values(doc, spec):
        return {v for node in nodes(doc, spec) for v in node.get("enum", [])}

    def method(section, group, key, binding):
        matches = [o.get("properties", {}) for o in read(group).get("oneOf", [])
                   if key in o.get("properties", {}).get("method", {}).get("enum", [])]
        params = matches[0].get("params", {}) if len(matches) == 1 else {}
        valid = (params.get("type") == "null" if binding is None
                 else params.get("$ref") == "#/definitions/" + binding)
        check(section, valid, group + "." + key)

    for section, methods in {
        "managed": ["initialize", "config/read", "model/list", "thread/start", "turn/start", "turn/interrupt"],
        "close_agent": ["initialize", "thread/start", "thread/read", "thread/loaded/list", "thread/unsubscribe"],
        "history": ["thread/turns/list"],
    }.items():
        for key in methods:
            name = "".join(x.capitalize() for x in key.split("/"))
            method(section, "ClientRequest", key, name + "Params")
    for section, methods in {
        "managed": ["item/completed", "turn/completed"],
        "native_trace": ["item/completed"],
        "close_agent": ["thread/closed", "turn/started", "turn/completed"],
        "token_usage": ["thread/tokenUsage/updated"],
    }.items():
        for key in methods:
            name = "".join(x[0].upper() + x[1:] for x in key.split("/"))
            method(section, "ServerNotification", key, name + "Notification")
    method("close_agent", "ServerRequest", "item/tool/call", "DynamicToolCallParams")

    for section in ("managed", "close_agent"):
        check(section, {"--stdio", "--strict-config"} <= flags["app"], "app-server flags")
        fields(section, "v1/InitializeParams", {"clientInfo": "object", "capabilities": "object"},
               send=["clientInfo", "capabilities"])
        fields(section, "v2/TurnCompletedNotification", {"threadId": "string", "turn": "object"},
               required=["threadId", "turn"])
        doc = read("v2/TurnCompletedNotification")
        props = fields(section, "v2/TurnCompletedNotification",
                       {"id": "string", "status": "string", "items": "array"},
                       spec=doc.get("definitions", {}).get("Turn", {}), required=["id", "status", "items"])
        check(section, {"completed", "failed", "interrupted"} <= values(doc, props.get("status")), "Turn.status")

    fields("managed", "v2/ConfigReadParams", {"cwd": "string"}, send=["cwd"])
    fields("managed", "v2/ConfigReadResponse", {"config": "object"}, required=["config"])
    method("managed", "ClientRequest", "configRequirements/read", None)
    requirements = "v2/ConfigRequirementsReadResponse"
    props = fields("managed", requirements, {"requirements": "object"})
    rules = [node for node in nodes(read(requirements), props.get("requirements")) if "properties" in node]
    fields("managed", requirements, {"allowedApprovalsReviewers": "array"},
           spec=rules[0] if len(rules) == 1 else {})
    fields("managed", "v2/ModelListParams", {"includeHidden": "boolean", "cursor": "string", "limit": "integer"},
           send=["includeHidden", "limit"])
    fields("managed", "v2/ModelListResponse", {"data": "array", "nextCursor": "string"}, required=["data"])
    fields("managed", "v2/ModelListResponse", {"model": "string", "supportedReasoningEfforts": "array"},
           spec=read("v2/ModelListResponse").get("definitions", {}).get("Model", {}),
           required=["model", "supportedReasoningEfforts"])
    fields("managed", "v2/ModelListResponse", {"reasoningEffort": "string"},
           spec=read("v2/ModelListResponse").get("definitions", {}).get("ReasoningEffortOption", {}),
           required=["reasoningEffort"])
    start = fields("managed", "v2/ThreadStartParams",
                   {"model": "string", "config": "object", "sandbox": "string", "cwd": "string",
                    "allowProviderModelFallback": "boolean", "ephemeral": "boolean", "approvalsReviewer": "string"},
                   send=["cwd", "ephemeral", "allowProviderModelFallback"])
    check("managed", "read-only" in values(read("v2/ThreadStartParams"), start.get("sandbox")), "SandboxMode.read-only")
    fields("managed", "v2/ThreadStartResponse",
           {"thread": "object", "cwd": "string", "model": "string", "modelProvider": "string",
            "reasoningEffort": "string", "approvalPolicy": None, "approvalsReviewer": "string", "sandbox": "object"},
           required=["thread", "cwd", "model", "modelProvider", "approvalPolicy", "approvalsReviewer", "sandbox"])
    fields("managed", "v2/ThreadStartResponse", {"id": "string"},
           spec=read("v2/ThreadStartResponse").get("definitions", {}).get("Thread", {}), required=["id"])
    params = fields("managed", "v2/TurnStartParams", {"threadId": "string", "input": "array", "outputSchema": None},
                    send=["threadId", "input", "outputSchema"])
    doc = read("v2/TurnStartParams")
    check("managed", any(has_type(doc, params.get("outputSchema"), t) for t in ("json", "object")), "outputSchema")
    fields("managed", "v2/TurnStartParams", {"text": "string", "text_elements": "array"},
           spec=variants(doc, "UserInput").get("text", {}), send=["type", "text", "text_elements"])
    fields("managed", "v2/TurnStartResponse", {"turn": "object"}, required=["turn"])
    fields("managed", "v2/TurnStartResponse", {"id": "string"},
           spec=read("v2/TurnStartResponse").get("definitions", {}).get("Turn", {}), required=["id"])
    fields("managed", "v2/TurnInterruptParams", {"threadId": "string", "turnId": "string"},
           send=["threadId", "turnId"])
    doc = read("v2/ItemCompletedNotification")
    items = variants(doc, "ThreadItem")
    for section in ("managed", "native_trace"):
        fields(section, "v2/ItemCompletedNotification", {"threadId": "string", "turnId": "string", "item": "object"},
               required=["threadId", "turnId", "item"])
        fields(section, "v2/ItemCompletedNotification", {"id": "string", "text": "string"},
               spec=items.get("agentMessage", {}), required=["id", "text"])

    check("close_agent", "--remote" in flags["exec"] and "--remote" in flags["cli"], "CLI --remote")
    fields("close_agent", "v2/ThreadStartParams", {"dynamicTools": "array"})
    defs = read("v2/ThreadStartParams")
    dynamic = variants(defs, "DynamicToolSpec")
    fields("close_agent", "v2/ThreadStartParams", {"tools": "array", "name": "string"},
           spec=dynamic.get("namespace", {}), send=["name", "description", "tools", "type"])
    fields("close_agent", "v2/ThreadStartParams", {"name": "string", "description": "string", "inputSchema": None},
           spec=variants(defs, "DynamicToolNamespaceTool").get("function", {}),
           send=["name", "description", "inputSchema", "type"])
    fields("close_agent", "DynamicToolCallParams", {"threadId": "string", "turnId": "string",
           "namespace": "string", "tool": "string", "arguments": None}, required=["threadId", "turnId", "tool", "arguments"])
    reply = read("DynamicToolCallResponse")
    results = [s for s in nodes(reply, reply) if "contentItems" in s.get("properties", {})]
    fields("close_agent", "DynamicToolCallResponse", {"success": "boolean", "contentItems": "array"},
           spec=results[0] if len(results) == 1 else {}, send=["success", "contentItems"])
    fields("close_agent", "DynamicToolCallResponse", {"text": "string"},
           spec=variants(reply, "DynamicToolCallOutputContentItem").get("inputText", {}), send=["type", "text"])
    fields("close_agent", "v2/ThreadLoadedListParams", {}, send=[])
    check("close_agent", bool(read("v2/ThreadLoadedListParams")), "thread/loaded/list.params")
    fields("close_agent", "v2/ThreadReadParams", {"threadId": "string", "includeTurns": "boolean"},
           send=["threadId", "includeTurns"])
    fields("close_agent", "v2/ThreadReadResponse", {"thread": "object"}, required=["thread"])
    meta = read("v2/ThreadReadResponse")
    thread = meta.get("definitions", {}).get("Thread", {})
    fields("close_agent", "v2/ThreadReadResponse",
           {"id": "string", "parentThreadId": "string", "source": "object", "status": "object"}, spec=thread,
           required=["id", "source", "status"])
    sources = meta.get("definitions", {}).get("SubAgentSource", {})
    spawn = [s["properties"]["thread_spawn"] for s in nodes(meta, sources)
             if "thread_spawn" in s.get("properties", {})]
    fields("close_agent", "v2/ThreadReadResponse",
           {"parent_thread_id": "string", "agent_path": "string", "depth": "integer"},
           spec=spawn[0] if len(spawn) == 1 else {}, required=["depth", "parent_thread_id"])
    fields("native_trace", "v2/ThreadReadResponse", {"agentRole": "string"}, spec=thread)
    loaded = fields("close_agent", "v2/ThreadLoadedListResponse", {"data": "array", "nextCursor": "string"},
                    required=["data"])
    check("close_agent", has_type(read("v2/ThreadLoadedListResponse"), loaded.get("data", {}).get("items"), "string"),
          "thread/loaded/list.data.items")
    fields("close_agent", "v2/ThreadUnsubscribeParams", {"threadId": "string"}, send=["threadId"])
    doc = read("v2/ThreadUnsubscribeResponse")
    check("close_agent", "unsubscribed" in values(doc, doc.get("properties", {}).get("status")), "unsubscribe.status")
    fields("close_agent", "v2/ThreadClosedNotification", {"threadId": "string"}, required=["threadId"])
    fields("close_agent", "v2/TurnStartedNotification", {"threadId": "string", "turn": "object"},
           required=["threadId", "turn"])
    wire = "collabAgentToolCall" if "collabAgentToolCall" in items else "collabToolCall"
    call = items.get(wire, {})
    expected = {"id": "string", "senderThreadId": "string", "status": "string", "tool": "string"}
    if wire == "collabAgentToolCall":
        expected.update(receiverThreadIds="array", agentsStates="object")
    else:
        expected.update(receiverThreadId="string", newThreadId="string", agentStatus=None)
    call_props = fields("native_trace", "v2/ItemCompletedNotification", expected, spec=call,
                        required=expected if wire == "collabAgentToolCall" else ["id", "senderThreadId", "tool", "status"])
    doc = read("v2/ItemCompletedNotification")
    if wire == "collabAgentToolCall":
        ids = call_props.get("receiverThreadIds", {})
        check("native_trace", has_type(doc, ids.get("items"), "string"), "receiverThreadIds.items")
        state = nodes(doc, call_props.get("agentsStates", {}).get("additionalProperties"))
        st = fields("native_trace", "v2/ItemCompletedNotification", {"status": "string", "message": "string"},
                    spec=state[0] if len(state) == 1 else {}, required=["status"])
        check("native_trace", {"completed", "errored", "interrupted"} <= values(doc, st.get("status")),
              "agentsStates.status")
        check("native_trace", {"spawnAgent", "wait"} <= values(doc, call_props.get("tool")), "collab.tool")
    check("native_trace", "completed" in values(doc, call_props.get("status")), "collab.status")
    if "subAgentActivity" in items:
        activity = fields("native_trace", "v2/ItemCompletedNotification", {"id": "string", "kind": "string",
                          "agentThreadId": "string", "agentPath": "string"}, spec=items["subAgentActivity"],
                          required=["id", "kind", "agentThreadId", "agentPath"])
        check("native_trace", {"started", "completed", "interrupted"} <= values(doc, activity.get("kind")),
              "subAgentActivity.kind")
    fields("history", "v2/ThreadTurnsListParams", {"cursor": "string", "limit": "integer", "threadId": "string",
           "itemsView": "string"}, send=["threadId", "limit", "itemsView"])
    doc = read("v2/ThreadTurnsListParams")
    check("history", "full" in values(doc, doc.get("properties", {}).get("itemsView")), "itemsView.full")
    doc = read("v2/ThreadTurnsListResponse")
    data = doc.get("properties", {}).get("data")
    turn_item = data.get("items") if isinstance(data, dict) else None
    ref = turn_item.get("$ref") if isinstance(turn_item, dict) else None
    turns = nodes(doc, turn_item) if isinstance(ref, str) and ref.startswith("#/definitions/") else []
    fields("history", "v2/ThreadTurnsListResponse", {"id": "string", "status": "string", "items": "array"},
           spec=turns[0] if len(turns) == 1 else {},
           required=["id", "items", "status"])
    fields("history", "v2/ThreadTurnsListResponse", {"data": "array", "nextCursor": "string"}, required=["data"])
    name = "v2/ThreadTokenUsageUpdatedNotification"
    fields("token_usage", name, {"threadId": "string", "turnId": "string", "tokenUsage": "object"},
           required=["threadId", "turnId", "tokenUsage"])
    defs = read(name).get("definitions", {})
    fields("token_usage", name, {"total": "object"}, spec=defs.get("ThreadTokenUsage", {}), required=["total"])
    counters = ("totalTokens", "inputTokens", "cachedInputTokens", "outputTokens", "reasoningOutputTokens")
    stats = fields("token_usage", name, dict.fromkeys(counters, "integer"),
                   spec=defs.get("TokenUsageBreakdown", {}), required=counters)
    if "cacheWriteInputTokens" in stats:
        check("token_usage", has_type(read(name), stats["cacheWriteInputTokens"], "integer"), "cacheWriteInputTokens")
    for flag in ("--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                 "--skip-git-repo-check", "--sandbox", "--model"):
        check("live", flag in flags["exec"], "exec " + flag)
    if issues["close_agent"]:
        issues["native_trace"].append("missing lifecycle contract")
    return {**{key: not errors for key, errors in issues.items()}, "issues": issues,
            "collaboration_item": wire if call else None, "subagent_activity": "subAgentActivity" in items}


def capabilities():
    exe = shutil.which("codex")
    require(exe, "codex is unavailable on PATH")
    exe = str(Path(exe).absolute())

    def cli(*args):
        reply = subprocess.run([exe, *args], stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=20, check=False)
        require(not reply.returncode, "Codex version, help or experimental schema generation failed")
        return reply.stdout

    version = cli("--version").strip()
    require(re.fullmatch(r"codex-cli [0-9]+\.[0-9]+\.[0-9]+(?:[-+][a-zA-Z0-9.-]+)?", version),
            "unrecognized Codex version output")
    flags = {name: set(re.findall(r"(?m)^ *?(?:-[a-zA-Z], +)?(--[a-z0-9-]+)", cli(*command, "--help")))
             for name, command in (("app", ["app-server"]), ("exec", ["exec"]), ("cli", []))}
    with tempfile.TemporaryDirectory(prefix="pstack-protocol-") as tmp:
        cli("app-server", "generate-json-schema", "--experimental", "--out", tmp)
        try:
            info = contract(Path(tmp), flags)
        except (AttributeError, KeyError, IndexError, TypeError, ValueError, RecursionError):
            raise Refusal("invalid Codex protocol schema, do not dispatch affected work") from None
    return dict(info, executable=exe, version=version, schema="experimental-v2",
                version_tested=version in ("codex-cli 0.177.4", "codex-cli 0.179.0", "codex-cli 0.180.0"),
                exec_output_schema="--output-schema" in flags["exec"])


def preflight():
    """CI and opt-in live evaluation use the same executable contract as installed commands."""
    try:
        info = capabilities()
    except (OSError, subprocess.SubprocessError, Refusal) as exc:
        raise SystemExit(str(exc) if isinstance(exc, Refusal) else "Codex CLI probe failed") from None
    print(json.dumps(info, sort_keys=True))
    if not all(info[key] for key in ("managed", "close_agent", "native_trace", "token_usage", "live")):
        raise SystemExit("Incompatible Codex CLI. See issues by feature above.")


def native_tools(exe, cwd, roles):
    """Read only Codex's developer tool definitions and advertised capacity.
    Never emit or persist the prompt. This is a fresh CLI, not an open chat.
    """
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


if __name__ == "__main__":
    preflight()
