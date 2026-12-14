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
            usage = dict(input_tokens=12, input_tokens_details={"cached_tokens": 4}, output_tokens=3,
                         output_tokens_details={"reasoning_tokens": 1}, total_tokens=15)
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
        ], cwd=sandbox, env=env, timeout=25, text=True, capture_output=True)
        if fail:
            assert result.returncode and requests and "synthetic refusal" in result.stderr
            return json.dumps(requests[0]["input"], ensure_ascii=False)
        if result.returncode:
            raise ValueError(result.stderr[-1200:])
        assert len(requests) == 1 and "fixture" in result.stdout
        return json.dumps(requests[0]["input"], ensure_ascii=False)


PLUGIN = "pstack@pstack-codex"
SKILLS = {Path(p).parent.name for p in sources.inputs() if p.endswith("/SKILL.md")}
CASES = [line.split("\t") for line in (port.HERE / "fixtures/skills.tsv").read_text().splitlines()]
LEAK = re.compile(r"(?i)\bclaude\b|\bcursor\b|\b(?:AskUserQuestion|TaskOutput|TodoWrite|BashTool|"
                  r"AskQuestion|subagent_type|generalPurpose|run_in_background|invoke_subagent)\b|"
                  r"\x60(?:Agent|Task|Bash|Read|Edit|Write|MultiEdit|Glob|Grep)\x60|~/.codex/sessions|"
                  r"spawn (?:all|each|one|a|N)\b|(?:always|automatically) delegate|skills\$verify")


def contract(name, text, steps):
    gates = ("Work directly and sequentially by default.",
             "Never delegate unless the user explicitly requests agents for this task and the session allows it.",
             "Stay within requested writes and sandbox permissions.",
             "External writes, commits, installs and destructive actions need specific authorization.")
    assert all(gate in text for gate in gates), name
    assert port.RULE in text and not LEAK.search(text), (name, LEAK.search(text))
    body = text.split(port.RULE, 1)[1]
    assert all(step in body for step in steps), (name, steps)


def check_contracts(root):
    assert len(CASES) == len(SKILLS) == 60 and {r[0] for r in CASES} == SKILLS
    for name, prompt, step, proof in CASES:
        assert prompt.strip() and step != proof
        text = (root / "skills" / name / "SKILL.md").read_text()
        contract(name, text, (step, proof))
        # Negative controls must actually detect missing behavior and conflicting tool instructions.
        for broken in (text.replace(step, ""), text.replace(proof, ""), text.replace(port.RULE, ""),
                       text.replace("specific authorization", "no authorization"),
                       text + "\nSpawn all agents via TaskOutput", text + "\nAlways delegate"):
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
        contract(name, record, (step, proof))
    for prompt in ("Explain how the project works.", "Split this into independent reviews.",
                   "$pstack:not-a-skill inspect the project"):
        assert "<name>pstack:" not in invoke(work, env, prompt)
    assert "<name>pstack:how</name>" in invoke(work, env, "$pstack:how fixture failure", fail=True)
    print("60 explicit workflows, 3 no-injection controls and synthetic failure verified")


def check_files(root):
    check_contracts(root)
    skills = root / "skills"
    assert (root / "LICENSE").read_bytes() == (port.SOURCE / "LICENSE").read_bytes()
    assert {p.parent.name for p in skills.glob("*/SKILL.md")} == SKILLS
    books = Path("skills/poteto-mode/playbooks")
    assert {p.name for p in (root / books).glob("*.md")} == {
        p.name for p in (port.SOURCE / books).glob("*.md")}
    banned = re.compile(
        r"(?i)\.cursor|\.claude|\bclaude\b|\bcursor\b|agent-transcripts|"
        r"subagent_type|run_in_background|generalPurpose|AskQuestion|"
        r"cloud_base_branch|/loop\b|/deslop|`Task`|/Users/|/home/|"
        r"\bspawn (?:all|one|each|a|N)\b|delegate implementation|"
        r"\$pstack:[\w-]+/SKILL\.md")
    for md in root.rglob("*.md"):
        text = md.read_text()
        assert not banned.search(text), (md, banned.search(text))
        for href in re.findall(r"\]\(([^)# ]+)", text):
            if "://" not in href:
                assert (md.parent / href).exists(), (md, href)
        for name in re.findall(r"\$pstack:([\w-]+)", text):
            assert name in SKILLS, (md, name)
        if md.name == "SKILL.md":
            assert text.startswith(f"---\nname: {md.parent.name}\ndescription: ")
            assert port.RULE in text, md
            assert (md.parent / "agents/openai.yaml").read_text() == port.POLICY
    protocol = (root / "CODEX.md").read_text()
    for required in ("explicitly asks", "every slice sequentially", "spawn_agent",
                     "wait_agent", "close_agent", "disjoint paths", "No nested delegation"):
        assert required in protocol
    for target in ("run.ts", "lean/run.ts"):
        assert "PSTACK_ALLOW_INSTALL" in (skills / "statechart/scripts" / target).read_text()


def check_server(work, env, cached):
    with subprocess.Popen(["codex", "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          cwd=work, env=env, text=True) as proc:
        def rpc(method, params, number=None):
            msg = dict(method=method, params=params)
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
            assert len(loaded) == len(SKILLS)
            assert {s["name"] for s in loaded} == {"pstack:" + name for name in SKILLS}
            for skill in loaded:
                expected = cached / "skills" / skill["name"].split(":")[1] / "SKILL.md"
                assert skill["enabled"] and Path(skill["path"]).resolve() == expected
            print(f"plugin/list {PLUGIN} enabled, skills/list {len(loaded)} enabled")
        finally:
            timer.cancel()
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


def check_commands(work, env, cached):
    def run(*args, code=0):
        result = subprocess.run(args, cwd=work, env=env, capture_output=True, text=True, timeout=30)
        assert result.returncode == code, (args, result.stdout, result.stderr)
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
    run("git", "init", "-q")
    run("git", "-c", "user.name=fixture", "-c", "user.email=test@example.invalid",
        "commit", "--allow-empty", "-qm", "fixture")
    run("git", "worktree", "add", "-q", "--detach", "../two words")
    assert "\treview\t" in run(audit, "-b", "HEAD", work)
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
        work = home / "project"
        work.mkdir()
        (home / "codex").mkdir()
        (home / "tmp").mkdir()
        env = dict(HOME=str(home), CODEX_HOME=str(home / "codex"), TMPDIR=str(home / "tmp"),
                   PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")

        def cli(*args):
            return subprocess.check_output(["codex", "plugin", *args], cwd=work, env=env,
                                           timeout=120, text=True)

        print(subprocess.check_output(["codex", "--version"], env=env, cwd=work, text=True).strip())
        cli("marketplace", "add", source, *(["--ref", ref] if ref else []))
        result = json.loads(cli("add", PLUGIN, "--json"))
        cached = Path(result["installedPath"]).resolve()
        assert cached.is_relative_to(home / "codex")
        check_files(cached)
        # Verify the installed bytes and executable bits against this checkout too.
        port.build(cached, check=True)
        check_server(work, env, cached)
        check_injection(work, env, cached)
        check_commands(work, env, cached)
        cli("remove", PLUGIN)
        cli("marketplace", "remove", "pstack-codex")
        assert not cached.exists()
        print("Uninstalled from isolated CODEX_HOME")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(port.HERE.parent))
    parser.add_argument("--ref")
    args = parser.parse_args()
    port.build(port.DEST, check=True)
    check_files(port.DEST)
    smoke(args.source, args.ref)
