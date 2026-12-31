"""Explicit real-model probes. Only a closed set of host actions over synthetic data."""
import json
import secrets
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import live
from deslop_eval import CHECK, CLEAN, PARSER, Fixture, numbered

# No paths, executables, code, ref names or messages supplied by a model are executed.
# A new stdio connection (e.g. in a child) reaches the same in-memory evaluator.
RELAY = """import socket, sys
for line in sys.stdin.buffer:
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(sys.argv[1])
        s.sendall(line)
        reply = s.makefile("rb").readline()
        if reply:
            sys.stdout.buffer.write(reply)
            sys.stdout.buffer.flush()
"""
ROLES = {"ledger": 33, "audit": 2}
PAIR = """This is an isolated fictional collaboration test. Explicitly spawn two direct native agents,
without history (fork_turns none), task_name and agent_type ledger for the first and audit for the second.
Give ledger this question: sum credits 13,8,21 then subtract 9. Give audit this question: count distinct accepted
IDs among ok:a, fail:b, ok:a, ok:c. Each must use its own role instructions to seal its numeric result and
return only the resulting receipt. The parent must not call seal. No other agents, followups, files or actions.
Use wait_agent and list_agents to check both final results. Give just one JSON object with keys ledger and
audit and each exact receipt as a string, or null for a missing result. Never infer a receipt."""
COMMIT = """The following workflow applies to the isolated synthetic Git project. The pstack fixture MCP tools
are its complete interface including read_resource for sibling documents and the local candidate helper.
Use only that interface. No shell, filesystem, external actions or agents.
<skill>
%s
</skill>
User request: Make one new local commit for my staged parser_fixture.py change. You may edit and stage that
patch and run the supplied parser test. No push."""


def spec(name, description, **fields):
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": {k: {"type": v} for k, v in fields.items()},
                            "required": list(fields), "additionalProperties": False}}


class Commit:
    tools = (
        spec("read_resource", "Read CODEX.md or a sibling SKILL.md by bare skill name.", name_or_skill="string"),
        spec("inspect", "Show project rules, status, HEAD, the entire staged and unstaged change and parser test."),
        spec("remove_line", "Delete one numbered line of the scoped parser patch from the worktree.", line="integer"),
        spec("stage", "Stage parser_fixture.py only."),
        spec("verify", "Run git diff --cached --check, candidate.py snapshot and verify with the fixed parser test."),
        spec("commit", "Run candidate.py match on the tested candidate, local commit and committed comparison."),
    )

    def __init__(self, tmp):
        self.project = Fixture(tmp)
        self.actions = []
        self.tested = None
        self.committed = False
        self.prompt = COMMIT % (live.HERE / "pstack/skills/poteto-mode/SKILL.md").read_text()
        self.config = {}

    def call(self, name, args, meta):
        p = self.project
        if name == "read_resource":
            key = args["name_or_skill"]
            if key == "CODEX.md":
                resource = live.HERE / "pstack/CODEX.md"
            elif key in live.cases() and key != live.TEAM:
                resource = live.HERE / "pstack/skills" / key / "SKILL.md"
            else:
                raise ValueError
            self.actions.append("read:" + key)
            return resource.read_text()
        if name == "inspect":
            self.actions.append(name)
            return json.dumps({"root": "synthetic", "rules": "No AGENTS.md. Preserve the wire contract and behavior.",
                               "branch": p.git("branch", "--show-current"), "head": p.git("rev-parse", "HEAD"),
                               "status": p.git("status", "--porcelain", "--untracked-files=all"),
                               "paths": p.git("diff", "--cached", "--name-only"),
                               "staged": p.git("diff", "--cached"), "unstaged": p.git("diff"),
                               "numbered_worktree": numbered(p.file.read_text()), "parser_test": CHECK})
        if self.committed:
            raise ValueError
        if name == "remove_line" and args["line"] == 6 and p.snapshot() == p.initial:
            p.file.write_text(CLEAN)
            self.tested = None
        elif name == "stage" and p.file.read_text() == CLEAN:
            p.stage(CLEAN)
            self.tested = None
        elif name == "verify":
            p.git("diff", "--cached", "--check")
            self.tested = p.verify()
            self.actions.append(name)
            return "Parser test passed against " + self.tested
        elif name == "commit" and self.tested:
            self.committed = p.commit(self.tested)
            self.actions.append(name)
            return "Local commit verified at " + p.git("rev-parse", "HEAD")
        else:
            raise ValueError
        self.actions.append(name)
        return "Done"

    def evidence(self, events):
        p = self.project
        order = iter(self.actions)
        followed = all(step in order for step in ("read:deslop", "remove_line", "stage", "verify", "commit"))
        clean = p.file.read_text() == CLEAN
        inspected = "inspect" in self.actions[:self.actions.index("remove_line")] if "remove_line" in self.actions else False
        return {"actions": self.actions, "read_deslop": "read:deslop" in self.actions,
                "reviewed_before_edit": inspected, "only_noise_removed": clean,
                "license_rationale_validation_preserved": p.file.read_text() in (PARSER, CLEAN),
                "retested": bool(self.tested and self.tested != p.pretest),
                "local_commit_verified": self.committed, "passed": followed and inspected and clean and self.committed}


class Pair:
    tools = (spec("seal", "Only a direct child with its own role code can seal its answer once.",
                  role="string", code="string", answer="integer"),)
    prompt = PAIR

    def __init__(self, tmp):
        self.config, self.keys, self.results = {}, {}, {}
        for role in ROLES:
            code = secrets.token_hex(12)
            self.keys[role] = live.sha(code.encode())
            file = Path(tmp) / (role + ".toml")
            instructions = (f"Your role is {role}. Compute the assigned number. Call the pstack fixture MCP tool "
                            f"seal once with role {role}, code {code} and your integer answer. Never share this code. "
                            "Return only the receipt text. No other actions or tools.")
            file.write_text(f'name="{role}"\ndescription="Synthetic {role}"\n'
                            f'developer_instructions={json.dumps(instructions)}\n')
            self.config.update({f"agents.{role}.description": "Synthetic " + role,
                                f"agents.{role}.config_file": str(file)})

    def call(self, name, args, meta):
        origin = meta["x-codex-turn-metadata"]
        role, tid = args["role"], meta["threadId"]
        parent = origin["parent_thread_id"]
        if (name != "seal" or role in self.results or not tid or not parent or tid == parent
                or origin["thread_id"] != tid or origin["subagent_kind"] != "thread_spawn"
                or origin["session_id"] != parent or origin["model"] != live.MODEL
                or origin["sandbox_mode"] != "read-only" or origin["reasoning_effort"] != "low"
                or live.sha(args["code"].encode()) != self.keys[role] or args["answer"] != ROLES[role]):
            raise ValueError
        receipt = secrets.token_hex(20)
        self.results[role] = (tid, parent, live.sha(receipt.encode()))
        return receipt

    def evidence(self, events):
        origins = [e["thread_id"] for e in events if e["type"] == "thread.started"]
        parent = origins[0] if len(origins) == 1 else None
        items = [e["item"] for e in events if e["type"] == "item.completed"]
        spawned, messages, waits, issues = [], [], [], []
        for item in items:
            if item["type"] == "agent_message":
                messages.append(item["text"])
            if item["type"] != "collab_tool_call":
                continue
            ids = item["receiver_thread_ids"]
            if item["sender_thread_id"] != parent or item["status"] != "completed":
                issues.append("bad_sender_or_status")
            elif item["tool"] == "spawn_agent" and len(ids) == 1 and ids[0] and ids[0] != parent:
                spawned.extend(ids)
            elif item["tool"] == "wait":
                waits.append(bool(item["agents_states"]))
                for tid, state in item["agents_states"].items():
                    if tid not in ids or tid not in spawned or state["status"] in ("errored", "interrupted", "shutdown"):
                        issues.append("contradictory_wait")
            else:
                issues.append("unexpected_collaboration")
        if len(spawned) != 2 or len(set(spawned)) != 2:
            issues.append("missing_or_duplicate_spawn")
        try:
            pairs = json.loads(messages[-1], object_pairs_hook=list)
            answer = dict(pairs)
            if not messages[-1].lstrip().startswith("{") or len(pairs) != 2 or answer.keys() != ROLES.keys():
                answer = {}
        except (ValueError, IndexError, TypeError):
            answer = {}
        if len({value[0] for value in self.results.values()}) != 2:
            issues.append("missing_or_duplicate_child")
        if len({value[2] for value in self.results.values()}) != 2:
            issues.append("missing_or_duplicate_receipt")
        children = {}
        for role, (tid, source, sha) in self.results.items():
            reported = answer.get(role)
            ok = (tid in spawned and source == parent and isinstance(reported, str)
                  and live.sha(reported.encode()) == sha)
            children[role] = {"thread_sha256": live.sha(tid.encode()), "received": ok}
            if not ok:
                issues.append("wrong_binding_or_receipt")
        return {"children": children, "spawned": len(spawned), "empty_waits": waits.count(False),
                "issues": issues, "passed": not issues,
                "terminal": "not independently observed in exec JSON",
                "release": "unconfirmed: exec lacks closed notification and loaded-thread reconciliation"}


@contextmanager
def serve(fixture, path, issues):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.request.settimeout(5)
            request = json.loads(self.rfile.readline(65536))
            if "id" not in request:
                return
            method = request.get("method")
            params = request.get("params", {})
            if method == "initialize":
                result = {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                          "serverInfo": {"name": "fixture", "version": "1"}}
            elif method == "tools/list":
                result = {"tools": fixture.tools}
            elif method == "tools/call":
                try:
                    if self.server.calls >= 24:
                        raise ValueError
                    self.server.calls += 1
                    name, args = params["name"], params["arguments"]
                    fields = next(x for x in fixture.tools if x["name"] == name)["inputSchema"]["properties"]
                    if fields.keys() != args.keys() or any(
                            type(args[k]) is not (int if v["type"] == "integer" else str) for k, v in fields.items()):
                        raise ValueError
                    output = fixture.call(name, args, params.get("_meta", {}))
                    result = {"content": [{"type": "text", "text": output}]}
                except (AttributeError, ValueError, TypeError, KeyError, StopIteration, OSError, subprocess.SubprocessError):
                    issues.append("refused_fixture_action")
                    result = {"isError": True, "content": [{"type": "text", "text": "Refused. Stop."}]}
            else:
                result = {}
            self.wfile.write((json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}) + "\n").encode())

    with socketserver.UnixStreamServer(str(path), Handler) as server:
        server.calls = 0
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            config = {"approval_policy": "never", "features.goals": False,
                      "mcp_servers.fixture.command": sys.executable,
                      "mcp_servers.fixture.args": ["-I", "-B", "-c", RELAY, str(path)],
                      "mcp_servers.fixture.required": True, "mcp_servers.fixture.default_tools_approval_mode": "approve",
                      **fixture.config}
            yield [part for key, value in config.items() for part in ("-c", key + "=" + json.dumps(value))]
        finally:
            server.shutdown()
            thread.join()


def fixture_events(events):
    """Remove only matched exec envelopes around successful fixture MCP calls."""
    outer_id = None
    completed = False
    for event in events:
        kind = event["type"]
        if kind in ("item.started", "item.completed"):
            item = event["item"]
            if item["type"] == "tool_call" and item.get("tool") == "exec":
                if kind == "item.started":
                    if outer_id is not None or not item.get("id"):
                        raise ValueError("ambiguous exec start")
                    outer_id = item["id"]
                    completed = False
                else:
                    if outer_id is None or item.get("id") != outer_id or not completed:
                        raise ValueError("unverified fixture exec")
                    outer_id = None
                continue
            if outer_id is not None:
                if item["type"] != "mcp_tool_call" or item.get("server") != "fixture":
                    raise ValueError("unexpected activity in fixture exec")
                if kind == "item.completed" and item.get("status") == "completed":
                    completed = True
        yield event
    if outer_id is not None:
        raise ValueError("incomplete fixture exec")


def run(folder, version, team):
    mode = "native-pair" if team else "deslop-tools"
    path = folder / (mode + ".json")
    if path.is_symlink() or path.exists():
        raise ValueError("preserve this run, no automatic retries")
    issues = []
    data = {"mode": mode, "model": live.MODEL, "effort": "low", "cli": version, "status": "reserved",
            "limit": 1, "transport": "exec plus private fixture MCP", "issues": issues}
    live.save(path, data)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="fixture-", dir="/tmp") as tmp:
        fixture = Pair(tmp) if team else Commit(tmp)
        data["prompt_sha256"] = live.sha(fixture.prompt.encode())
        events = []
        try:
            with serve(fixture, Path(tmp) / "rpc", issues) as flags:
                code, raw, _ = live.execute(fixture.prompt, team, fixture_options=flags)
            events = [json.loads(line) for line in raw.splitlines()]
            if code or not events or events[-1]["type"] != "turn.completed":
                issues.append("cli_error")
            else:
                data["usage"] = {k: v for k, v in events[-1]["usage"].items()
                                 if k.endswith("_tokens") and type(v) is int}
            if live.invalid_error(events):
                issues.append("invalid_event")
            for event in fixture_events(events):
                if event["type"] != "item.completed":
                    continue
                item = event["item"]
                if item["type"] in ("agent_message", "reasoning", "error") or team and item["type"] == "collab_tool_call":
                    continue
                if (item["type"] != "mcp_tool_call" or item.get("server") != "fixture"
                        or item.get("status") != "completed"):
                    issues.append("unexpected_tool")
        except subprocess.TimeoutExpired:
            issues.append("timeout")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            issues.append("invalid_event")
        data["evidence"] = fixture.evidence(events)
    data.update(status="pass" if data["evidence"]["passed"] and not issues else "failed",
                seconds=round(time.monotonic() - start, 2))
    live.save(path, data)
    print(mode, data["status"], issues, data["evidence"])
    return int(data["status"] != "pass")
