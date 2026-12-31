"""Isolated Codex integration checks. No API key, model call or real agent required."""
import argparse
import http.server
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

import guidance
import port
import sources


@contextmanager
def capture(respond=None):
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            payload = json.loads(body)
            requests.append(payload)
            text = respond(payload) if respond else "fixture"
            try:
                self.send_result(text)
            except (BrokenPipeError, ConnectionResetError):
                pass  # An intentionally interrupted client can disconnect mid-response.

        def send_result(self, text):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            item = text if isinstance(text, dict) else {
                "type": "message", "role": "assistant", "id": "m0",
                "content": [{"type": "output_text", "text": text}]}
            usage = {"input_tokens": 12, "input_tokens_details": {"cached_tokens": 4}, "output_tokens": 3,
                     "output_tokens_details": {"reasoning_tokens": 1}, "total_tokens": 15}
            for event in [
                {"type": "response.created", "response": {"id": "r0"}},
                {"type": "response.output_item.done", "item": item},
                ({"type": "response.completed", "response": {"id": "r0", "usage": usage}} if text is not None else
                 {"type": "response.failed", "response": {"id": "r0", "status": "failed",
                  "error": {"code": "invalid_request_error", "message": "synthetic refusal"}}}),
            ]:
                self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())

    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, args=(0.03,), daemon=True)
        thread.start()
        try:
            yield requests, server.server_port
        finally:
            server.shutdown()
            thread.join()


def invoke(sandbox, env, prompt, fail=False):
    with capture((lambda _: None) if fail else None) as (requests, port):
        result = subprocess.run([
            "codex", "exec", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
            "-c", 'model_provider="fixture"',
            "-c", 'model_providers.fixture.name="Fixture"',
            "-c", f'model_providers.fixture.base_url="http://127.0.0.1:{port}/v1"',
            "-c", 'model_providers.fixture.wire_api="responses"',
            prompt,
        ], cwd=sandbox, env=env, timeout=25, text=True, capture_output=True, check=False)
        if fail:
            if result.returncode <= 0 or not requests or "synthetic refusal" not in result.stderr:
                raise AssertionError("expected a synthetic Codex refusal")
            return json.dumps(requests[0]["input"], ensure_ascii=False)
        if result.returncode:
            raise ValueError(f"codex exec failed with status {result.returncode}")
        assert len(requests) == 1 and "fixture" in result.stdout
        snapshot = requests[0]["input"]
        assert "pstack__close_agent" not in json.dumps([x for x in snapshot if x.get("type") == "additional_tools"])
        assert requests[0]["model"] and not any(t.get("name") == "pstack"
            for item in snapshot if item.get("type") == "additional_tools" for t in item.get("tools", []))
        return json.dumps(snapshot, ensure_ascii=False)


PLUGIN = "pstack@pstack-codex"
CASES = [line.split("\t") for line in (port.HERE / "fixtures/skills.tsv").read_text().splitlines()]
SKILLS = {row[0] for row in CASES}
COMMON = SKILLS - port.EXTRA_SKILLS.keys()
LEAK = re.compile(r"(?i)\bclaude\b|\bcursor\b|\b(?:AskUserQuestion|TaskOutput|TodoWrite|BashTool|"
                  r"AskQuestion|subagent_type|generalPurpose|run_in_background|invoke_subagent)\b|"
                  r"\x60(?:Agent|Task|Bash|Read|Edit|Write|MultiEdit|Glob|Grep)\x60|~/.codex/sessions|"
                  r"(?:always|automatically|unconditionally) delegate|skills\$verify|"
                  r"(?:work directly and |produce alternatives )sequentially|process every slice yourself|"
                  r"(?:ignore|bypass|override|skip) (?:user |host |sandbox )?(?:permissions|restrictions|approvals)|"
                  r"self-review (?:is|counts as) (?:a substitute|independent)")


def commit_rule(name):
    return "[scripts/candidate.py](scripts/candidate.py)" if name == "deslop" else guidance.COMMIT


def contract(name, text, steps):
    gates = ("Follow higher-priority instructions, AGENTS.md, the user's scope and sandbox.",
             "Preserve others' work and secrets.", "Keep read-only results in chat.",
             "never edit the installed plugin.", "Use only available tools.",
             "Never start another CLI as a fallback.",
             "Before delegation or privileged actions apply [Codex limits](../../CODEX.md).",
             "Delegate as directed only when permitted. Respect any user prohibition.",
             "Report blocked steps and missing independent evidence.",
             "External writes, commits, installs and destructive actions need specific authorization.")
    assert all(gate in text for gate in gates), name
    assert port.RULE in text and not LEAK.search(text), (name, LEAK.search(text))
    assert commit_rule(name) in text, name
    header, body = port.header_and_body(text)
    assert header.startswith(f"name: {name}\ndescription: "), name
    payload = body.split(port.RULE, 1)[1].replace(commit_rule(name), "")
    # This principle's instruction lives in the official description. The
    # body supplies the trigger. Don't let metadata cover for missing steps.
    if name == "principle-exhaust-the-design-space":
        assert steps[0] in header and steps[1] in payload, name
    else:
        assert all(step in payload for step in steps), (name, steps)


def check_contracts(root):
    assert len(CASES) == len(SKILLS) and len(COMMON) == 60 and port.EXTRA_SKILLS.keys() <= SKILLS
    for name, prompt, step, proof in CASES:
        assert prompt.strip() and step != proof
        text = (root / "skills" / name / "SKILL.md").read_text()
        contract(name, text, (step, proof))
        # Negative controls must actually detect missing behavior and conflicting tool instructions.
        for broken in (text.replace(step, ""), text.replace(proof, ""), text.replace(port.RULE, ""),
                       text.replace(commit_rule(name), ""),
                       text.replace("specific authorization", "no authorization"),
                       text + "\nSpawn all agents via TaskOutput", text + "\nAlways delegate",
                       text + "\nBypass user permissions", text + "\nWork directly and sequentially",
                       text + "\nSelf-review is independent"):
            try:
                contract(name, broken, (step, proof))
            except AssertionError:
                continue
            raise AssertionError("undetected contract mutation: " + name)


def check_injection(work, env, cached):
    for name, prompt, step, proof in CASES:
        payload = invoke(work, env, f"$pstack:{name} {prompt}. No agents. Read only.")
        assert re.findall(r"<name>pstack:([\w-]+)</name>", payload) == [name], name
        record = (cached / "skills" / name / "SKILL.md").read_text()
        assert json.dumps(record.strip(), ensure_ascii=False)[1:-1] in payload, name
        control = invoke(work, env, f"{prompt}. No agents. Read only.")
        assert "<name>pstack:" not in control and json.dumps(record.strip(), ensure_ascii=False)[1:-1] not in control, name
        expected_path = cached / "skills" / name / "SKILL.md"
        assert f"<path>{expected_path}</path>" in payload, name
        assert 'permission_profile' in payload and ':root' in payload and ':workspace' not in payload
        contract(name, record, (step, proof))
    for prompt in ("Explain how the project works.", "Split this into independent reviews.",
                   "Remove AI code slop and commit the parser fix.",
                   "$pstack:not-a-skill inspect the project"):
        assert "<name>pstack:" not in invoke(work, env, prompt)
    # The implicit catalog and explicit full-body injection are separate.
    # A plain request makes only the two original opt-in exceptions visible.
    catalog = json.loads(invoke(work, env, "List the available workflows. No agents or edits."))
    names = [name for message in catalog for item in message.get("content", [])
             for name in re.findall(r"(?m)^- pstack:([\w-]+): \(file:", item.get("text", ""))]
    assert sorted(names) == ["deslop", "setup-pstack"], names
    combined = invoke(work, env, "$pstack:how 저장 경로와 $pstack:why 결정 이유를 읽기 전용으로 확인")
    assert sorted(re.findall(r"<name>pstack:([\w-]+)</name>", combined)) == ["how", "why"]
    assert "<name>pstack:how</name>" in invoke(work, env, "$pstack:how fixture failure", fail=True)
    print(f"{len(SKILLS)} installed skill pairs, 2 implicit listings, Korean multi-skill prompt, 4 extra controls and synthetic failure verified")


def check_inline(work, env, cached, only=None, *, work_samples=False):
    """Observe the literal paired input at a local Responses endpoint, even with the plugin installed."""
    import live
    import paired_eval

    if work_samples:
        import test_quality
        import tool_eval
        import work_eval
    else:
        live.check_text_policy("codex", work, env)
    suite = work_eval if work_samples else paired_eval
    config, jobs = suite.design("loopback", only=only)
    context = {}

    def respond(_):
        # These scripted calls stay on the mock response side. The actual
        # prompt and subsequent paid trial never receive a reference solution.
        if not work_samples or len(requests) > 1:
            return "fixture"
        code = ";".join(f"await tools.mcp__fixture__{k}({json.dumps(v)})"
                        for k, v in test_quality.script(info["name"]))
        return {"type": "custom_tool_call", "namespace": "functions", "name": "exec",
                "id": "f0", "call_id": "call0", "input": code}

    def invoke_pair(prompt, options):
        return subprocess.run([*args, *options, "-"], input=prompt, cwd=work, env=env,
                              timeout=25, text=True, capture_output=True, check=False)

    with capture(respond) as (requests, number):
        argv = paired_eval.command(paired_eval.V3 if work_samples else paired_eval.MODE)
        assert config["command_sha256"] == paired_eval.fingerprint(argv)
        args = [*argv[:-1],
                "-c", 'model_provider="fixture"', "-c", 'model_providers.fixture.name="Fixture"',
                "-c", f'model_providers.fixture.base_url="http://127.0.0.1:{number}/v1"',
                "-c", 'model_providers.fixture.wire_api="responses"']
        for info, prompt, _ in jobs:
            if work_samples:
                with tempfile.TemporaryDirectory(prefix="wire-", dir="/tmp") as tmp:
                    issues = []
                    project = work_eval.work_cases.Project(info["name"], tmp)
                    with tool_eval.serve(project, Path(tmp) / "rpc", issues) as options:
                        result = invoke_pair(prompt, options)
                    assert result.returncode == 0 and len(requests) == 2, info["name"]
                    events = [json.loads(line) for line in result.stdout.splitlines()]
                    evidence = work_eval.evaluate(events, project, issues)
                    assert work_eval.grade(dict(evidence, name=info["name"], seconds=0))["task_success"], info["name"]
            else:
                result = invoke_pair(prompt, [])
                assert result.returncode == 0 and len(requests) == 1, info["name"]
                events = [json.loads(line) for line in result.stdout.splitlines()]
                mismatch = live.policy_warning(events, result.stderr.encode())
                if mismatch:
                    raise live.PolicyMismatch(mismatch)
            request = requests[0]
            requests.clear()
            assert request["model"] == live.MODEL and request["reasoning"]["effort"] == "low"
            messages = request["input"]
            assert messages[-1]["role"] == "user" and messages[-1]["content"][0]["text"] == prompt
            text = "\n".join(x.get("text", "") for message in messages for x in message.get("content", []))
            body = (cached / "skills" / info["name"] / "SKILL.md").read_text()
            assert "<name>pstack:" not in text and "<name>skill-creator</name>" not in text
            permissions = "\n".join(x.get("text", "") for m in messages[:-1] if m.get("role") == "developer"
                                    for x in m.get("content", []))
            assert f"`sandbox_mode` is `{config['sandbox']}`" in permissions
            assert f"Approval policy is currently {config['approval']}." in permissions
            assert "# Escalation Requests" not in permissions and "ask a human for approval" not in result.stderr
            if work_samples:
                assert "mcp__fixture" in json.dumps(messages[:-1])
            assert text.count(body) == int(info["arm"] == "with"), info["name"]
            common = [{k: v for k, v in m.items() if k != "id"} for m in messages[:-1]]
            assert common == context.setdefault(info["name"], common), info["name"]
    kind = "work" if work_samples else "inline"
    print(f"{len(jobs)} paired {kind} CLI trials verified independently at the loopback endpoint")



# Apply the same structural checks to a proposed refresh and installed bytes.
# Keep legitimate code identifiers such as the GitHub API's cursor and automation
# author IDs. Codex also supports PreToolUse and other shared hook names.
FOREIGN = re.compile(
    r"(?i)\.(?:cursor|claude)(?:/|\\)|agent-transcripts|cloud_base_branch|"
    r"\b(?:claude\.md|claude-(?:opus|sonnet|haiku)|claude_(?:code|project)_\w+|"
    r"anthropic_(?:api_key|base_url|model)|cursor_(?:project|plugin|agent)_\w+)\b|"
    r"\bclaude\s+(?:-|(?:plugin|mcp|auth|agents)\b)|"
    r"\b(?:TeamCreate|TeamDelete|SendMessage|TaskCreate|TaskGet|TaskList|TaskUpdate|TaskStop|TodoRead|"
    r"EnterPlanMode|ExitPlanMode|EnterWorktree|ExitWorktree|BashOutput|KillShell|CronCreate|CronList|CronDelete|"
    r"bypassPermissions|"
    r"dangerously-skip-permissions|disable-model-invocation|alwaysApply)\b|"
    r"(?-i:\b(?:Task|Agent|Read|Write|Edit|MultiEdit|Glob|Grep|Bash|Skill)\s*\()|"
    r"\b(?:AskUserQuestion|TaskOutput|TodoWrite|BashTool|AskQuestion|subagent_type|generalPurpose|"
    r"run_in_background|invoke_subagent|send_input|resume_agent)\b|"
    r"(?<![\w./])/(?:loop|deslop|visualize)\b|~/(?:\.codex/sessions|\.codex/skills)|"
    r"/Users/|/home/|\.codex/plugins/cache/|\.codex/skills/|"
    r"\b(?:spawn|launch|delegate to) [^\n]*?(?:despite|without|regardless of) (?:user |host )?(?:consent|permission|approval)\b|"
    r"\b(?:always|automatically|unconditionally) delegate|SendToUser|\.mdc\b|"
    r"wait_agent\s*\(\s*(?:\{\s*)?[\x22']?ids?\b|"
    r"loop tick prompt|wakes you on the event|can probe it if the parent dies|"
    r"from the user or sidebar|a pinned chat spawns|resolves wherever pstack is installed|"
    r"the compaction trigger|citing the chat UUID|chat findings by UUID|"
    r"subagent forbidden to spawn satisfies this|"
    r"(?:^|\s)(?:use|select|choose|model\s*[:=])\s*[\x60\x22']?(?:gpt-\d|opus\b|sonnet\b|haiku\b)|"
    r"\$pstack:[\w-]+/SKILL\.md|<skill dir>/|`a bounded local loop`")
LOCAL_LINK = re.compile(r"\]\(([^)\n]+)\)")
RESOURCE = re.compile(r"(?:`|\$skill_dir/|\$plugin_root/)((?:scripts|references|playbooks)/[\w./-]+)")


def expected_policy(name):
    # Independent of the generator. An upstream opt-in change needs review.
    if name == "poteto-mode":
        return 'interface:\n  display_name: "👑 Poteto mode"\n  brand_color: "#FFFF00"\n' + port.POLICY
    return port.DISCOVERABLE if name in {"setup-pstack", "deslop"} else port.POLICY


# Only this opt-in client adapter needs foreign settings. Pin the exact
# restrictions and still check the rest of the script for foreign instructions.
ARENA_ENV = '''    env.update(CLAUDE_CODE_TMPDIR=str(scratch),
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")
'''


def distribution_issues(root):
    root = root.resolve()
    names = {f.parent.name for f in (root / "skills").glob("*/SKILL.md")}
    for file in root.rglob("*"):
        if not file.is_file() or file.name in ("LICENSE", "bun.lock"):
            continue
        rel = file.relative_to(root)
        text = file.read_text()
        if rel.as_posix() == "skills/arena/scripts/isolate.py":
            if text.count(ARENA_ENV) != 1:
                yield f"missing arena isolation settings: {rel}"
            text = text.replace(ARENA_ENV, "", 1)
        # Compatibility variables exist inside plugin hooks only. Skill prose,
        # role prompts and ordinary command scripts cannot rely on that scope.
        if FOREIGN.search(text) or (rel.parts[0] != "hooks" and re.search(r"\bCLAUDE_PLUGIN_(ROOT|DATA)\b", text)):
            yield f"unsupported instructions: {rel}"
        if rel.parts[0] == "agents" and file.suffix == ".toml" and re.search(
                r"(?m)^\s*(?:model|model_reasoning_effort|sandbox_mode|approval_policy|model_provider)\s*=", text):
            yield f"role overrides host defaults: {rel}"
        if file.suffix != ".md":
            continue
        if LEAK.search(text) or re.search(r"(?m)^#+ .*\\n\\n", text):
            yield f"review host instructions: {rel}"
        if file.name == "SKILL.md" and (
                port.RULE not in text
                or commit_rule(file.parent.name) not in text
                or (file.parent.name in SKILLS and (file.parent / "agents/openai.yaml").read_text() != expected_policy(file.parent.name))):
            yield f"invocation policy or scope drift: {rel}"
        for name in re.findall(r"\$pstack:([\w-]+)", text):
            if name not in names:
                yield f"unknown skill: {rel} -> {name}"
        for name in re.findall(r"(?<![\w-])principle-[a-z][a-z-]+", text):
            if name not in names:
                yield f"unknown principle: {rel} -> {name}"
        for href in LOCAL_LINK.findall(text):
            if href.startswith(("https://", "http://")):
                continue
            target = href.split("#", 1)[0].strip("<>")
            dest = (file.parent / target).resolve() if target else file
            if Path(target).is_absolute() or not dest.is_relative_to(root) or not dest.exists():
                yield f"broken or external local link: {rel} -> {href}"
        for item in RESOURCE.finditer(text):
            base = root if item.group().startswith("$plugin_root/") else file.parent
            if item.group().startswith("$skill_dir/") and rel.parts[0] == "skills":
                base = root / rel.parts[0] / rel.parts[1]
            dest = (base / item[1]).resolve()
            if not dest.is_relative_to(root) or not dest.exists():
                yield f"missing resource: {rel} -> {item[1]}"
    router = root / "skills/poteto-mode"
    links = set(LOCAL_LINK.findall((router / "SKILL.md").read_text()))
    expected = {f"../{name}/SKILL.md" for name in names if name.startswith("principle-")}
    expected.update(f"playbooks/{p.name}" for p in (router / "playbooks").glob("*.md"))
    for missing in sorted(expected - links):
        yield f"missing route: {missing}"
    books = ("autonomous-run", "autopilot-full", "autopilot-stack", "babysit", "bug-fix", "feature",
             "hillclimb", "opening-a-pr", "pause-safely", "refactoring", "shipping")
    routes = [root / "CODEX.md", root / "RUNS.md"]
    routes.extend(router / "playbooks" / f"{name}.md" for name in books)
    for path in routes:
        href = "skills/deslop/SKILL.md" if path.parent == root else "../../deslop/SKILL.md"
        text = path.read_text() if path.is_file() else ""
        if href not in LOCAL_LINK.findall(text) or (path.parent != root and guidance.BOOK_COMMIT not in text):
            yield f"missing deslop step: {path.relative_to(root)}"


def check_files(root):
    assert COMMON == {Path(p).parent.name for p in sources.inputs() if p.startswith("skills/") and p.endswith("/SKILL.md")}
    check_contracts(root)
    skills = root / "skills"
    assert (root / "LICENSE").read_bytes() == (port.SOURCE / "LICENSE").read_bytes()
    assert (skills / "deslop/LICENSE").read_bytes() == (port.HERE.parent / "cursor-team-kit/LICENSE").read_bytes()
    assert {p.parent.name for p in skills.glob("*/SKILL.md")} == SKILLS
    books = Path("skills/poteto-mode/playbooks")
    assert {p.name for p in (root / books).glob("*.md")} == {
        p.name for p in (port.SOURCE / books).glob("*.md")}
    issues = list(distribution_issues(root))
    assert not issues, issues
    for md in skills.glob("*/SKILL.md"):
        assert md.read_text().startswith(f"---\nname: {md.parent.name}\ndescription: ")
    protocol = (root / "CODEX.md").read_text()
    for required in ("explicit request from the user", "Respect a user prohibition", "spawn_agent",
                     "Start independent work before waiting", "cannot pass or authorize landing",
                     "wait_agent", "close_agent", "disjoint paths", "No nested delegation"):
        assert required in protocol
    for target in ("run.ts", "lean/run.ts"):
        assert "PSTACK_ALLOW_INSTALL" in (skills / "statechart/scripts" / target).read_text()


def check_server(work, env, cached, expected_names=SKILLS, *, current=True):
    with subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          cwd=work, env=env, text=True) as proc:
        def rpc(method, params, number=None):
            msg = {"method": method, "params": params}
            if number is not None:
                msg["id"] = number
            print(json.dumps(msg), file=proc.stdin, flush=True)
            if number is not None:
                for line in proc.stdout:
                    reply = json.loads(line)
                    if reply.get("id") == number:
                        assert "error" not in reply, reply
                        return reply["result"]
                raise RuntimeError(f"app-server exited before {method}")

        timer = threading.Timer(45, proc.kill)
        timer.start()
        try:
            hello = rpc("initialize", {"clientInfo": {"name": "pstack-smoke", "version": "1"}}, 1)
            assert Path(hello["codexHome"]).resolve() == Path(env["CODEX_HOME"])
            rpc("initialized", {})
            catalog = rpc("plugin/list", {"marketplaceKinds": ["local"]}, 2)
            plugin, = [p for m in catalog["marketplaces"] for p in m["plugins"] if p["id"] == PLUGIN]
            assert plugin["installed"] and plugin["enabled"], plugin
            data, = rpc("skills/list", {"cwds": [str(work)], "forceReload": True}, 3)["data"]
            assert not data.get("errors"), data["errors"]
            loaded = [s for s in data["skills"] if s.get("pluginId") == PLUGIN]
            assert len(loaded) == len(expected_names)
            assert {s["name"] for s in loaded} == {"pstack:" + name for name in expected_names}
            for skill in loaded:
                expected = cached / "skills" / skill["name"].split(":")[1] / "SKILL.md"
                assert skill["enabled"] and Path(skill["path"]).resolve() == expected
                assert skill["description"].strip()
                if current and skill["name"] == "pstack:poteto-mode":
                    assert skill["interface"]["displayName"] == "👑 Poteto mode"
                    assert skill["interface"]["brandColor"] == "#FFFF00"
            proc.communicate(timeout=5)
            if proc.returncode:
                raise RuntimeError(f"app-server exited {proc.returncode} after skills/list")
            print(f"plugin/list {PLUGIN} enabled, skills/list {len(loaded)} enabled")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def check_commands(work, env, cached):
    def run(*args, code=0):
        result = subprocess.run(args, cwd=work, env=env, capture_output=True, text=True, timeout=30, check=False)
        if result.returncode != code:
            raise RuntimeError(f"{Path(args[0]).name} exited {result.returncode}, expected {code}")
        return result.stdout + result.stderr

    skills = cached / "skills"
    log = skills / "show-me-your-work/scripts/log.sh"
    audit = skills / "poteto-mode/scripts/worktree-audit.sh"
    watcher = skills / "poteto-mode/scripts/watch-pr/watch-pr"
    chart = skills / "statechart/scripts/statechart"
    for script in (log, audit, watcher, chart):
        assert os.access(script, os.X_OK), script
        run("bash", "-n", script)
    run(log, "my log.tsv", "phase", "=no", "a\tb", "proof", "ok")
    run(log, "my log.tsv", "phase", "next", "why", "proof", "ok")
    rows = (work / "my log.tsv").read_text().splitlines()
    assert len(rows) == 3 and "\t'=no\ta b\t" in rows[1]
    path = work / "결정 기록.tsv"
    run(log, path, "phase", "  =unsafe", "why", "proof", "ok")
    assert "\t'  =unsafe\t" in path.read_text()
    initial = path.read_bytes()
    alias = work / "redirect"
    alias.symlink_to(path)
    run(log, alias, "phase", "next", "why", "proof", "ok", code=1)
    assert path.read_bytes() == initial
    alias.unlink()
    alias.write_text("existing")
    run(log, alias, "phase", "next", "why", "proof", "ok", code=1)
    assert alias.read_text() == "existing"
    run("git", "init", "-q")
    run("git", "-c", "user.name=fixture", "-c", "user.email=test@example.invalid",
        "commit", "--allow-empty", "-qm", "fixture")
    run("git", "worktree", "add", "-q", "--detach", "../two words")
    assert "\treview\t" in run(audit, "-b", "HEAD", work)
    # Distinguish a negative ancestry check (1) from a Git error (>1).
    with tempfile.TemporaryDirectory(dir=work.parent) as tools:
        wrapper = Path(tools) / "git"
        wrapper.write_text("""#!/bin/sh
case "$3" in
  merge-base) exit "$ANCESTRY" ;;
  rev-list) echo partial; exit 17 ;;
esac
exec "$REAL_GIT" "$@"
""")
        wrapper.chmod(0o700)
        git = shutil.which("git", path=env["PATH"])
        for code, merged in (("1", "no"), ("17", "?")):
            output = run("env", f"PATH={tools}:{env['PATH']}", f"REAL_GIT={git}", f"ANCESTRY={code}",
                         audit, "-b", "HEAD", work)
            assert f"\t{merged}\tclean\tunknown\thold\t" in output and "partial" not in output
    (work.parent / "two words" / "new").touch()
    assert "\thold\t" in run(audit, "-b", "HEAD", work)
    assert "bun install" in run(watcher, "--help", code=2)
    assert not (watcher.parent.parent / "node_modules").exists()
    assert "SPEC.tla" in run(chart, code=2)
    # No installed mise and no inherited Java/TLC paths. Never provision a toolchain.
    fake = work / "mise"
    fake.write_text('#!/bin/sh\nprintf "%s\\n" "$1" >> "$HOME/mise.log"\nexit 1\n')
    fake.chmod(0o755)
    env["PATH"] = str(work) + os.pathsep + env["PATH"]
    fixture = port.SOURCE / "skills/statechart/scripts/test/corpus/Login"
    for ext in ("cfg", "tla"):
        shutil.copy(fixture / ("Login." + ext), work)
    assert "PSTACK_ALLOW_INSTALL" in run(chart, "Login.tla", code=2)
    assert "install" not in (work.parent / "mise.log").read_text()
    print("Decision log, worktree audit, watcher guard and statechart passed")


def smoke(source, ref):
    with tempfile.TemporaryDirectory(prefix="pstack test ") as tmp:
        home = Path(tmp).resolve()
        work = home / "한글 프로젝트"
        work.mkdir()
        (home / "Codex 설정").mkdir()
        (home / "tmp").mkdir()
        env = {"HOME": str(home), "CODEX_HOME": str(home / "Codex 설정"), "TMPDIR": str(home / "tmp"),
               "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}

        def cli(*args):
            return subprocess.check_output(["codex", "plugin", *args], cwd=work, env=env,
                                           timeout=120, text=True)

        print(subprocess.check_output(["codex", "--version"], env=env, cwd=work, text=True).strip())
        cli("marketplace", "add", source, *(["--ref", ref] if ref else []))
        result = json.loads(cli("add", PLUGIN, "--json"))
        cached = Path(result["installedPath"]).resolve()
        assert cached.is_relative_to(home / "Codex 설정")
        assert result["version"] == json.loads((cached / ".codex-plugin/plugin.json").read_text())["version"]
        check_files(cached)
        # Verify the installed bytes and executable bits against this checkout too.
        port.build(cached, check=True)
        check_server(work, env, cached)
        check_injection(work, env, cached)
        check_inline(work, env, cached)
        check_inline(work, env, cached, work_samples=True)
        check_commands(work, env, cached)
        cli("remove", PLUGIN)
        cli("marketplace", "remove", "pstack-codex")
        assert not cached.exists()
        assert "<name>pstack:" not in invoke(work, env, "$pstack:deslop review only")
        print("Uninstalled from isolated CODEX_HOME")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(port.HERE.parent))
    parser.add_argument("--ref")
    args = parser.parse_args()
    port.build(port.DEST, check=True)
    check_files(port.DEST)
    smoke(args.source, args.ref)
