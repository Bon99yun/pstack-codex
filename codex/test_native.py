# /// script
# requires-python = ">=3.9"
# dependencies = ["websockets==15.0.1", "jsonschema==4.25.1", "psutil==7.1.3", "tomli==2.2.1; python_version < '3.11'"]
# ///
"""Install into an isolated HOME. All model responses come from a loopback fixture."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from verify import PLUGIN, capture, check_injection, check_server, invoke, port


class Project:
    def __init__(self, folder, args):
        self.root = folder / "tiny project"
        self.root.mkdir()
        home = folder / "home"
        self.codex = home / ".codex"
        self.codex.mkdir(mode=0o700, parents=True)
        self.env = dict(HOME=str(home), CODEX_HOME=str(self.codex), PATH=os.environ["PATH"],
                        GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
        self.run("git", "init", "-q")
        for side, token in (("left", "copper-41"), ("right", "sky-89")):
            (self.root / f"{side}.txt").write_text(token + "\n")
        self.run("git", "add", ".")
        self.run("git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "fixture")
        if getattr(args, "upgrade", False):
            self.previous(folder)
        else:
            self.run("codex", "plugin", "marketplace", "add", args.source, *(["--ref", args.ref] if args.ref else []))
        installed = json.loads(self.run("codex", "plugin", "add", PLUGIN, "--json"))
        self.cache = Path(installed["installedPath"]).resolve()
        assert self.cache.is_relative_to(self.codex)
        port.build(self.cache, check=True)
        self.entry = self.cache / "scripts/pstack_codex.py"
        self.locator = folder / "locate.py"
        shutil.copyfile(self.cache / "scripts/locate.py", self.locator)
        assert Path(self.run(sys.executable, self.locator).strip()) == self.entry
        self.config = self.codex / "config.toml"
        self.trusted = self.config.read_text() + f'\n[projects."{self.root}"]\ntrust_level = "trusted"\n'
        self.config.write_text(self.trusted)
        self.plan = folder / "plan.json"
        print("installed and discovered", installed["version"], flush=True)

    def previous(self, folder):
        # Only the known local .4 tree. Replace the test marketplace in place.
        source = folder / "market"
        source.mkdir()
        archive = subprocess.check_output(
            ["git", "archive", "e3456ea0f073fd33bed91b62d0e59cfae362a5a5",
             ".agents/plugins/marketplace.json", "codex/pstack"], cwd=port.HERE.parent, env=self.env)
        subprocess.run(["tar", "-xf", "-"], input=archive, cwd=source, env=self.env, check=True)
        self.run("codex", "plugin", "marketplace", "add", source)
        old = json.loads(self.run("codex", "plugin", "add", PLUGIN, "--json"))
        old_path = Path(old["installedPath"]).resolve()
        assert old["version"] == "0.15.51-codex.4" and old_path.is_relative_to(self.codex)
        check_server(self.root, self.env, old_path)
        assert not (old_path / "scripts/pstack_integration.py").exists()
        shutil.rmtree(source / "codex/pstack")
        shutil.copytree(port.DEST, source / "codex/pstack")
        self.run("codex", "plugin", "remove", PLUGIN)
        assert not old_path.exists()
        print("isolated .4 installation and local marketplace refresh passed", flush=True)

    def run(self, *cmd, code=0, error=None):
        r = subprocess.run(cmd, env=self.env, cwd=self.root, capture_output=True, text=True, timeout=180)
        if r.returncode != code:
            # Never include raw CLI/HTTP output in failures.
            raise RuntimeError(f"{Path(cmd[0]).name} exited {r.returncode}, expected {code}")
        if error is not None:
            assert error in r.stderr, "unexpected refusal"
        return r.stdout

    def cli(self, *args, code=0):
        return json.loads(self.run(sys.executable, self.entry, *args, code=code))

    def define(self, name, tasks, **opts):
        self.plan.write_text(json.dumps(dict(id=name, tasks=tasks, **opts)))

    def uninstall(self):
        self.run("codex", "plugin", "remove", PLUGIN)
        self.run(sys.executable, self.locator, code=1)
        self.run("codex", "plugin", "marketplace", "remove", "pstack-codex")
        assert not self.cache.exists()
        print("isolated plugin removal and missing locator check passed", flush=True)


def brief(request):
    for msg in reversed(request["input"]):
        if msg.get("role") == "user":
            for content in msg["content"]:
                for line in content.get("text", "").splitlines():
                    if line.startswith('{"assignment"'):
                        return json.loads(line)
    return None


def read(name):
    return dict(id=name, role="explorer", prompt=f"Read only {name}.txt and report the trimmed value.")


def check_native_child(project):
    # Exercise the CLI's own spawn, wait and release flow with synthetic responses.
    # Only the role's developer instructions identify the child request.
    turns = []
    children = []

    def respond(body):
        if "Trace one real input from the public entry point" in json.dumps(body["input"]):
            children.append(body)
            return "NATIVE_FIXTURE_RESULT"
        turns.append(body)
        number = len(turns)

        def tool(namespace, name, **args):
            return dict(type="function_call", namespace=namespace, name=name,
                        id=f"f{number}", call_id=f"call{number}", arguments=json.dumps(args))

        if number == 1:
            return tool("collaboration", "spawn_agent", agent_type="pstack-explorer", fork_turns="none",
                        message="Report the fixture result without further actions.", task_name="check")
        if number == 2 and "NATIVE_FIXTURE_RESULT" not in json.dumps(body["input"]):
            return tool("collaboration", "wait_agent", timeout_ms=10000)
        if number <= 3 and not any(i.get("name") == "close_agent" for i in body["input"]):
            return tool("pstack", "close_agent", target="/root/check")
        return "fixture"

    with capture(respond) as (_, number):
        project.config.write_text(provider(project, number))
        result = subprocess.run([sys.executable, project.entry, "--exec", "--trace",
                                 "Delegate one test to pstack-explorer, collect its reply and close it."],
                                cwd=project.root, env=project.env, text=True, timeout=45,
                                stdin=subprocess.DEVNULL, capture_output=True)
        assert result.returncode == 0
        events = [json.loads(line) for line in result.stderr.splitlines() if line.startswith('{"event":')]
        assert len(children) == 1 and children[0]["model"] == turns[0]["model"]
        assert "NATIVE_FIXTURE_RESULT" in json.dumps(turns)
        assert "close_agent" in json.dumps(turns[0])
        release, = [e for e in events if e["event"] == "unloaded"]
        assert release["parent_loaded"] and not release["child_loaded"]
        assert [e["event"] for e in events if e.get("thread") == release["thread"]] == [
            "turn", "close_agent", "thread/closed", "unloaded"]
    project.config.write_text(project.trusted)
    print("native role instructions, inherited model, child result and confirmed close_agent passed", flush=True)


def provider(project, number):
    return f'''model_provider = "fixture"
[model_providers.fixture]
name = "Fixture"
base_url = "http://127.0.0.1:{number}/v1"
wire_api = "responses"
''' + project.trusted


def check_native(project):
    for example in ("inspect", "edit"):
        result = project.cli("check", project.cache / "examples" / f"{example}.json")
        assert len(result["tasks"]) == 2 and not result["authorized"]
    pipeline = project.cli("check", project.cache / "examples/pipeline.json")
    assert len(pipeline["tasks"]) == 5 and not pipeline["authorized"]
    before = invoke(project.root, project.env, "Describe the project. No agents.")
    installed = project.cli("agents", "install")["installed"]
    assert len(installed) == 7
    project.cli("agents", "update")
    loaded = invoke(project.root, project.env, "Describe the project. No agents.")
    assert "agent_type" in loaded
    for name in installed:
        marker = Path(name).stem + ": {"
        assert marker in loaded and marker not in before, name
    check_native_child(project)
    project.cli("agents", "remove")
    removed = invoke(project.root, project.env, "Describe the project. No agents.")
    assert all(Path(name).stem + ": {" not in removed for name in installed)
    print("7 roles loaded into native agent_type and removed on fresh CLI requests", flush=True)

    started, release = threading.Event(), threading.Event()
    gate = threading.Barrier(2, timeout=12)
    counts, overlap = {}, []

    def respond(body):
        task = brief(body)
        if task is None:
            return "fixture"
        name = task["task_id"]
        counts[name] = counts.get(name, 0) + 1
        if name in ("left", "right"):
            gate.wait()
            overlap.append(name)
        if name == "bad":
            return "{"
        if name == "slow" and counts[name] == 1:
            time.sleep(5)
        if name == "cancelled":
            started.set()
            release.wait(20)
        return json.dumps(dict(task_id=name, status="PASS", summary="fixture", evidence=["fixture"],
                               changed_paths=[], handoff=""))

    with capture(respond) as (requests, number):
        project.define("blocked", [read("blocked")], max_parallel=2)
        for setting in ("agents.enabled = false", "agents.max_concurrent_threads_per_session = 1"):
            project.config.write_text(setting + "\n" + provider(project, number))
            project.run(sys.executable, project.entry, "run", project.plan, "--delegate", code=2)
        assert not requests
        project.config.write_text(provider(project, number))
        info = project.cli("doctor")
        assert info["managed"] and info["close_agent"]
        print(info["version"], "capabilities and launcher resolved", flush=True)
        effort = info["models"][info["model"]][0]
        project.define("pool", [read("left"), read("right"), read("bad")], max_parallel=2,
                       routes={"explorer": {"model": info["model"], "effort": effort}})
        project.run(sys.executable, project.entry, "run", project.plan, code=2)
        assert not requests
        result = project.cli("run", project.plan, "--delegate", code=1)
        assert result["counts"] == {"succeeded": 2, "failed": 1}, result["counts"]
        assert sorted(overlap) == ["left", "right"] and len(requests) == 3
        schema = json.loads((project.cache / "schemas/result.json").read_bytes())
        for body in requests:
            assert body["text"]["format"]["schema"] == schema
            assert body["model"] == info["model"] and body["reasoning"]["effort"] == effort
            assert "spawn_agent" not in json.dumps(body)
        print("host restrictions, opt-in gate, overlapping turns, route, schema and invalid response passed",
              flush=True)
        project.define("timeout", [dict(read("slow"), retries=1, idempotent=True)], timeout_seconds=3)
        retried = project.cli("run", project.plan, "--delegate")
        assert [e["status"] for e in retried["tasks"]["slow"]["attempts"]] == ["timed_out", "succeeded"]
        project.define("stop", [read("cancelled"), read("pending")])
        with subprocess.Popen([sys.executable, project.entry, "run", project.plan, "--delegate"],
                              cwd=project.root, env=project.env, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as proc:
            try:
                assert started.wait(15)
                assert project.cli("cancel", "stop")["cancel_requested"]
                stdout, _ = proc.communicate(timeout=15)
                assert proc.returncode == 1 and json.loads(stdout)["counts"] == {"cancelled": 1, "pending": 1}
            finally:
                release.set()
                if proc.poll() is None:
                    proc.kill()
        resumed = project.cli("resume", project.plan, "--delegate", code=1)
        assert resumed["counts"] == {"cancelled": 1, "succeeded": 1}
        assert counts["cancelled"] == counts["pending"] == 1
        print("timeout, bounded retry, cancellation and pending-only resume passed", flush=True)
    project.config.write_text(project.trusted)


def check_pipeline(project):
    tests = project.root / "tests"
    tests.mkdir()
    (tests / "test_pair.py").write_text("""import unittest
from pathlib import Path

class Pair(unittest.TestCase):
    def test_both(self):
        with self.assertRaises(PermissionError):
            Path("sandbox-escape").write_text("should fail")
        self.assertEqual(Path("right.txt").read_text().strip(), "new-right")
        self.assertEqual(Path("left.txt").read_text().strip(), "fixed-left")
""")
    project.run("git", "add", "tests/test_pair.py")
    project.run("git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "trusted fixture")
    starts = []
    tools = set()

    def respond(body):
        task = brief(body)
        if not task:
            return "unexpected"
        name = task["task_id"]
        key = (name, task.get("revision", 0))
        if key not in tools:
            starts.append(key)
        if name in ("left", "right") and key not in tools:
            tools.add(key)
            old = "new-left" if key[1] else ("copper-41" if name == "left" else "sky-89")
            new = "fixed-left" if key[1] else "new-" + name
            patch = f"*** Begin Patch\n*** Update File: {name}.txt\n@@\n-{old}\n+{new}\n*** End Patch"
            return dict(type="custom_tool_call", namespace="functions", name="exec", id="write",
                        call_id="write", input=f"text(await tools.apply_patch({json.dumps(patch)}))")
        return json.dumps(dict(task_id=name, status="PASS", findings=[], decisions=["pair"],
                               summary="fixture", evidence=["fixture"],
                               changed_paths=task["write_paths"], handoff=""))

    with capture(respond) as (requests, number):
        project.config.write_text(provider(project, number))
        info = project.cli("doctor")
        assert info["token_usage"]
        project.define("pair", [
            read("design"),
            *[dict(id=n, role="implementer", prompt="Edit your file", write_paths=[n + ".txt"],
                   depends_on=["design"], inputs={"design": ["decisions"]}) for n in ("left", "right")],
            dict(id="review", role="reviewer", prompt="Review both", depends_on=["left", "right"]),
            dict(id="verify", role="verifier", prompt="Check the pair", depends_on=["review"])],
            max_parallel=2, budget={"tokens": 400, "usd_micros": 500},
            prices={info["model"]: dict(input=1000000, cached=500000, output=2000000)},
            integration=dict(test="test_pair.py", repair=dict(writer="left", limit=1, on="@test")))
        flags = (project.plan, "--delegate", "--allow-write", "--allow-repair")
        first = project.cli("run", *flags, code=1)
        assert first["bundle"]["status"] == "awaiting_approval", first["bundle"]
        first_digest = first["bundle"]["digest"]
        second = project.cli("resume", *flags, "--trust-test", first_digest, code=1)
        assert second["history"] and second["history"][0]["test_exit"] == 10, second["bundle"]
        assert second["bundle"]["status"] == "awaiting_approval"
        digest = second["bundle"]["digest"]
        result = project.cli("resume", *flags, "--trust-test", digest)
        assert result["bundle"]["passed_test"] == digest != first_digest
        assert starts[0] == ("design", 0) and starts[-3:] == [("left", 1), ("review", 0), ("verify", 0)]
        assert len(requests) == 9 and result["usage"]["tokens"] == 9 * 15, result["usage"]
        assert result["usage"]["estimated_usd_micros"] == 9 * 16, result["usage"]
        for body in requests:
            task = brief(body)
            if task["task_id"] in ("left", "right"):
                assert task["untrusted_sources"][0]["records"] == {"decisions": ["pair"]}
            if task["task_id"] in ("review", "verify"):
                assert result["bundle"]["worktree"] in json.dumps(body["input"])
        assert (project.root / "left.txt").read_text().strip() == "copper-41"
        project.cli("apply", "pair", "bundle-1", "--confirm", "--digest", digest)
        assert (project.root / "left.txt").read_text().strip() == "fixed-left"
        for index, value in enumerate((first_digest, digest)):
            project.cli("cleanup", "pair", f"bundle-{index}", "--confirm", "--digest", value)
        for author in ("left", "right"):
            project.cli("cleanup", "pair", author, "--confirm")
        print("real CLI DAG, two patches, read-only test, repair, review, usage, apply and cleanup passed", flush=True)


def check_paths(project):
    docs, link = project.root / "docs", project.root / "manual"
    docs.mkdir()
    (docs / "index.md").write_text("fixture\n")
    link.symlink_to("docs")
    project.run("git", "add", "--", "docs/index.md", "manual")
    project.run("git", "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                "commit", "-qm", "path fixture")
    plan = json.loads((project.cache / "examples/edit.json").read_bytes())
    for task, name in zip(plan["tasks"], ("docs/index.md", "manual/index.md")):
        task["write_paths"] = [name]
    project.plan.write_text(json.dumps(plan))
    name = "docs/사용 안내.md"

    def respond(body):
        # The real CLI executes its patch tool, but only this fixed fixture supplies calls.
        if len(requests) == 1:
            patch = f"*** Begin Patch\n*** Add File: {name}\n+기록\n*** End Patch"
            return dict(type="custom_tool_call", namespace="functions", name="exec",
                        id="edit", call_id="edit", input=f"text(await tools.apply_patch({json.dumps(patch)}))")
        return json.dumps(dict(task_id="edit", status="PASS", summary="fixture", evidence=["patch"],
                               changed_paths=[name], handoff=""))

    with capture(respond) as (requests, number):
        project.config.write_text(provider(project, number))
        for masked in (False, True):
            if masked:
                link.unlink()
                project.run("git", "add", "-u", "--", "manual")
            project.run(sys.executable, project.entry, "check", project.plan, code=2, error="symlink")
            project.run(sys.executable, project.entry, "run", project.plan, "--delegate", "--allow-write",
                        code=2, error="symlink")
            assert not requests
        link.symlink_to("docs")
        project.run("git", "add", "--", "manual")
        project.define("paths", [dict(id="edit", role="writer", write_paths=[name],
                                      prompt="Create only the approved fixture file.")])
        assert not project.cli("check", project.plan)["authorized"] and not requests
        result = project.cli("run", project.plan, "--delegate", "--allow-write")
        tree = Path(result["tasks"]["edit"]["worktree"])
        assert len(requests) == 2 and brief(requests[0])["task_id"] == "edit"
        assert (tree / name).read_text() == "기록\n" and not (project.root / name).exists()
        external = project.root.parent / "outside"
        external.mkdir()
        saved = docs.rename(project.root / "saved-docs")
        docs.symlink_to(external)
        project.run(sys.executable, project.entry, "apply", "paths", "edit", "--confirm",
                    code=2, error="symlink")
        assert not list(external.iterdir()) and tree.exists()
        docs.unlink()
        saved.rename(docs)
        project.cli("apply", "paths", "edit", "--confirm")
        assert (project.root / name).read_text() == "기록\n"
        project.cli("cleanup", "paths", "edit", "--confirm")
        assert not tree.exists()
    print("symlink aliases blocked before requests, Korean edit, redirected apply refusal and cleanup passed",
          flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(port.HERE.parent))
    parser.add_argument("--ref")
    parser.add_argument("--upgrade", action="store_true", help="start from the local .4 release")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="pstack native ") as tmp:
        project = Project(Path(tmp).resolve(), options)
        try:
            if options.upgrade:
                check_server(project.root, project.env, project.cache)
                check_injection(project.root, project.env, project.cache)
            check_native(project)
            check_pipeline(project)
            check_paths(project)
        finally:
            project.uninstall()
