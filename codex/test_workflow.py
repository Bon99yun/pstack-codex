# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema==4.25.1", "psutil==7.1.3", "tomli==2.2.1; python_version < '3.11'"]
# ///
"""Offline, end-to-end launcher tests using real Git and a local app-server double."""

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "pstack/scripts"
ENTRY = SCRIPTS / "pstack_codex.py"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))


def load_helpers():
    from pstack_contract import Refusal, plan_from, result_from
    from pstack_git import safe_path

    return Refusal, plan_from, result_from, safe_path


Refusal, plan_from, result_from, safe_path = load_helpers()


def task(name, prompt="pass", path=None, **kw):
    return dict(id=name, role="implementer" if path else "explorer", prompt=prompt,
                write_paths=[path] if path else [], **kw)


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="pstack test ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "project"
        self.root.mkdir()
        executable = self.home / "codex"
        shutil.copyfile(HERE / "fixtures/fake_codex.py", executable)
        executable.chmod(0o700)
        self.env = {"HOME": str(self.home), "CODEX_HOME": str(self.home / "codex-home"),
                    "PATH": str(self.home) + os.pathsep + os.environ["PATH"],
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "ENTRY": str(ENTRY),
                    "SKILL": str(HERE / "pstack/skills/swarm/SKILL.md")}
        self.plan = self.home / "plan"
        self.folder = self.home / ".local/state/pstack-codex/test"
        self.cli = [sys.executable, str(ENTRY)]
        self.git("init", "-q")
        for filename in ("left.txt", "right.txt", "other.txt"):
            (self.root / filename).write_text("original\n")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")

    def git(self, *args):
        return subprocess.check_output(["git", *args], env=self.env, cwd=self.root, text=True)

    def call(self, *args, code=0, env=None, cwd=None, entry=None):
        r = subprocess.run([sys.executable, str(entry or ENTRY), *map(str, args)], capture_output=True,
                           text=True, env=env or self.env, cwd=cwd or self.root, timeout=35, check=False)
        self.assertEqual(r.returncode, code, (args, r.stdout, r.stderr))
        if code == 2:
            return r.stderr
        if entry or args[0] == "diff":
            return r.stdout.strip()
        return json.loads(r.stdout)

    def define(self, *tasks, **fields):
        self.plan.write_text(json.dumps({"id": "test", "tasks": tasks, **fields}))

    def execute(self, *flags, action="run", **options):
        return self.call(action, self.plan, "--delegate", *flags, **options)

    def events(self, kind=None):
        log = self.home / "events"
        data = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return [ev for ev in data if not kind or ev["kind"] == kind]

    def wait_event(self, kind):
        end = time.monotonic() + 15
        while time.monotonic() < end:
            if self.events(kind):
                return self.events(kind)[-1]
            time.sleep(0.05)
        self.fail("no " + kind)

    def background(self, *flags):
        proc = subprocess.Popen([*self.cli, "run", str(self.plan), "--delegate", *flags],
                                cwd=self.root, env=self.env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE)
        self.addCleanup(self.stop_process, proc)
        return proc

    def stop_process(self, proc):
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=5)

    def gone(self, pid):
        end = time.monotonic() + 6
        while time.monotonic() < end:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.05)
        self.fail(f"surviving process {pid}")

    def add_module(self, name, source="# trusted fixture"):
        (self.root / "tests").mkdir(exist_ok=True)
        (self.root / "tests" / name).write_text(source)
        self.git("add", "tests")
        self.git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "tests")

    def pipeline(self, review="review", test=None, trigger="review", limit=1, **kw):
        config = {"repair": {"writer": "left", "on": trigger, "limit": limit}}
        if test:
            config["test"] = test
            if test == "test_safe.py":
                self.add_module(test, """import unittest
from pathlib import Path

class ProjectTest(unittest.TestCase):
    def test_repair(self):
        print("ordinary test output")
        self.assertTrue(Path("left.txt").read_text().startswith("corrected"))
""")
        self.define(dict(task("verify", "verify", depends_on=["review"]), role="verifier"),
                    dict(task("review", review, depends_on=["right", "left"]), role="reviewer"),
                    task("left", "write", "left.txt", depends_on=["design"], inputs={"design": ["decisions"]}),
                    task("right", "write", "right.txt", depends_on=["design"]),
                    task("design", "design"), integration=config, max_parallel=2, **kw)

    def test_graph_validation(self):
        cases = [[task("a", depends_on=["missing"])], [task("a", depends_on=["a"])],
                 [task("a", depends_on=["b"]), task("b", depends_on=["a"])],
                 [task("a", inputs={"b": ["evidence"]}), task("b")],
                 [task("a", depends_on=["b"], inputs={"b": ["prompt"]}), task("b")]]
        for tasks in cases:
            self.define(*tasks)
            with self.assertRaises(Refusal):
                plan_from(self.plan)
        for opts in [{"trigger": "design"}, {"limit": 3}, {"test": "../tests/test_ok.py"},
                     {"test": "test_a.py; rm"}, {"test": ["python", "file"]}, {"budget": {"tokens": True}}]:
            self.pipeline(**opts)
            with self.assertRaises(Refusal):
                plan_from(self.plan)
        self.assertFalse(self.events())

    def test_dag_failure_and_resume(self):
        self.define(task("third", depends_on=["next"]), task("next", depends_on=["fail"]),
                    task("fail", "issues"), task("free"))
        for action in ("run", "resume"):
            result = self.execute(action=action, code=1)
            self.assertEqual(result["tasks"]["third"]["blocked_by"], {"next": "blocked"})
            self.assertEqual(result["tasks"]["next"]["blocked_by"], {"fail": "issues"})
        self.assertEqual([e["task"] for e in self.events("start")], ["fail", "free"])

    def test_combined_repair_apply_and_cleanup(self):
        self.pipeline()
        result = self.execute("--allow-write", code=1)
        self.assertEqual(result["tasks"]["review"]["status"], "issues")
        self.assertIn("--allow-repair", result["bundle"]["handoff"])
        starts = self.events("start")
        self.assertEqual(starts[0]["task"], "design")
        self.assertEqual(starts[-1]["task"], "review")
        self.assertNotIn("password=fixture", (self.folder / "checkpoint.json").read_text())
        self.call("apply", "test", "left", "--confirm", code=2)
        old = result["bundle"]
        result = self.execute("--allow-write", "--allow-repair", action="resume")
        self.assertEqual(len(result["history"]), 1)
        starts = self.events("start")
        self.assertEqual([e["task"] for e in starts[-3:]], ["left", "review", "verify"])
        left = [e for e in starts if e["task"] == "left"]
        expected = [{"source": "design", "attempt": 1, "role": "explorer",
                     "records": {"decisions": ["keep public API", "[redacted]", "[redacted]"]}}]
        self.assertEqual([e["inputs"] for e in left], [expected, expected])
        self.assertEqual(left[-1]["feedback"]["records"]["findings"], ["fix left"])
        self.assertFalse(any(e["inputs"] for e in starts if e["task"] != "left"))
        self.assertEqual(result["usage"]["tokens"], 140)
        bundle = result["bundle"]
        self.assertNotEqual(bundle["digest"], old["digest"])
        self.assertFalse(self.git("status", "--porcelain"))
        self.call("apply", "test", bundle["id"], "--digest", old["digest"], "--confirm", code=2)
        self.assertIn("corrected left", self.call("diff", "test", bundle["id"]))
        self.call("apply", "test", bundle["id"], "--digest", bundle["digest"], "--confirm")
        self.assertEqual((self.root / "left.txt").read_text(), "corrected left\n")
        self.assertEqual((self.root / "right.txt").read_text(), "edited right\n")
        for item in (old, bundle):
            self.call("cleanup", "test", item["id"], "--digest", item["digest"], "--confirm")
        for key in ("left", "right"):
            self.call("cleanup", "test", key, "--confirm")
        self.assertFalse(list((self.folder / "trees").iterdir()))

    def test_repeated_issues_and_limit(self):
        self.pipeline("issues")
        for action in ("run", "resume"):
            report = self.execute("--allow-write", "--allow-repair", action=action, code=1)
            self.assertIn("limit", report["bundle"]["handoff"])
            self.assertEqual(len(report["tasks"]["left"]["attempts"]), 2)
            self.assertFalse(report["tasks"]["verify"]["attempts"])
        self.assertFalse(self.git("status", "--porcelain"))

    def test_test_gate_repair_and_reapproval(self):
        self.pipeline("check-both", test="test_safe.py", trigger="@test")
        first = self.execute("--allow-write", code=1)["bundle"]
        self.assertEqual(first["status"], "awaiting_approval")
        flags = ("--allow-write", "--allow-repair", "--trust-test")
        self.execute(*flags, "mismatch", action="resume", code=2)
        second = self.execute(*flags, first["digest"], action="resume", code=1)
        self.assertEqual(second["history"][0]["test_exit"], 10)
        self.assertEqual(second["bundle"]["status"], "awaiting_approval")
        self.execute(*flags, first["digest"], action="resume", code=2)
        latest = self.execute(*flags, second["bundle"]["digest"], action="resume")
        self.assertEqual(latest["bundle"]["passed_test"], second["bundle"]["digest"])
        (Path(latest["bundle"]["worktree"]) / "right.txt").write_text("changed")
        self.call("apply", "test", latest["bundle"]["id"], "--confirm", "--digest",
                  latest["bundle"]["digest"], code=2)
        self.assertFalse(self.git("status", "--porcelain"))

    def assert_runner_error(self, name, source):
        self.add_module(name, source)
        self.define(task("left", "write", "left.txt"), integration={
            "test": name, "repair": {"on": "@test", "writer": "left", "limit": 1}})
        first = self.execute("--allow-write", code=1)["bundle"]
        report = self.execute("--allow-write", "--allow-repair", "--trust-test", first["digest"],
                              action="resume", code=1)
        self.assertEqual(report["bundle"]["status"], "failed")
        self.assertIn("runner failed", report["bundle"]["handoff"])
        self.assertNotIn("test_exit", report["bundle"])
        self.assertNotIn("passed_test", report["bundle"])
        self.assertEqual(len(self.events("start")), 1)
        self.assertFalse(report["history"])
        self.call("apply", "test", "bundle-0", "--confirm", "--digest", first["digest"], code=2)
        self.assertFalse(self.git("status", "--porcelain"))

    def test_unittest_early_exit_is_not_success(self):
        self.assert_runner_error("test_exit.py", "raise SystemExit(0)")

    def test_unittest_exit_without_verdict_is_not_success(self):
        self.assert_runner_error("test_exit.py", "import os; os._exit(0)")

    def test_sandbox_exit_without_verdict_cannot_trigger_repair(self):
        self.assert_runner_error("test_runner_error.py", "# never reached")

    def test_skipped_suite_has_no_verdict(self):
        self.assert_runner_error("test_skip.py", """import unittest
class Example(unittest.TestCase):
    @unittest.skip("fixture")
    def test_skip(self):
        pass
""")

    def test_test_gate_refuses_tampering(self):
        self.pipeline(test="test_safe.py")
        first = self.execute("--allow-write", code=1)["bundle"]
        (self.folder / "right.patch").write_text("tamper")
        report = self.execute("--allow-write", "--trust-test", first["digest"], action="resume", code=1)
        self.assertEqual(report["bundle"]["status"], "failed")
        self.assertTrue(Path(first["worktree"]).exists())
        self.assertNotIn("test_exit", report["bundle"])

    def test_test_gate_cancellation(self):
        self.add_module("test_wait.py")
        self.define(task("left", "write", "left.txt"), integration={"test": "test_wait.py"})
        first = self.execute("--allow-write", code=1)["bundle"]
        proc = subprocess.Popen([*self.cli, "resume", str(self.plan), "--delegate", "--allow-write",
                                 "--trust-test", first["digest"]], env=self.env, cwd=self.root,
                                stdout=subprocess.PIPE, text=True)
        self.addCleanup(self.stop_process, proc)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.call("status", "test", code=1)["bundle"]["status"] == "testing":
                break
        self.call("cancel", "test")
        data = json.loads(proc.communicate(timeout=12)[0])
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(data["bundle"]["status"], "cancelled")
        self.assertTrue(Path(first["worktree"]).exists())
        self.assertFalse(self.git("status", "--porcelain"))

    def test_resume_interrupted_predecessor(self):
        self.define(task("after", depends_on=["before"]), task("before", "once-hang", retries=1, idempotent=True))
        proc = self.background()
        self.wait_event("child")
        self.call("cancel", "test")
        data = json.loads(proc.communicate(timeout=15)[0])
        self.assertEqual(data["tasks"]["after"]["blocked_by"], {"before": "cancelled"})
        self.execute(action="resume", code=1)
        self.assertEqual(len(self.events("start")), 1)
        self.execute("--retry-interrupted", action="resume")
        self.assertEqual([e["task"] for e in self.events("start")], ["before", "before", "after"])

    def test_failed_revision_is_not_replayed(self):
        self.pipeline()
        plan = json.loads(self.plan.read_text())
        next(t for t in plan["tasks"] if t["id"] == "left")["prompt"] = "write-break"
        self.plan.write_text(json.dumps(plan))
        for action in ("run", "resume"):
            result = self.execute("--allow-write", "--allow-repair", action=action, code=1)
            self.assertEqual(len(result["tasks"]["left"]["attempts"]), 2)
            self.assertEqual(result["tasks"]["left"]["status"], "failed")
            self.assertNotIn("result", result["tasks"]["review"])
            self.assertFalse(result["bundle"])
        self.assertTrue((self.folder / "left.patch").is_file())
        self.assertFalse(self.git("status", "--porcelain"))

    def test_patch_conflict_preserves_partial_bundle(self):
        self.pipeline()
        wrapper = self.home / "git"
        wrapper.write_text("""#!/usr/bin/env python3
import os, sys
from pathlib import Path
if "apply" in sys.argv and "--check" in sys.argv and Path.cwd().name == "bundle-0":
    if Path("left.txt").read_text().startswith("edited"):
        Path("right.txt").write_text("concurrent edit")
os.execv(os.environ["REAL_GIT"], [os.environ["REAL_GIT"], *sys.argv[1:]])
""")
        wrapper.chmod(0o700)
        result = self.execute("--allow-write", env=dict(self.env, REAL_GIT=shutil.which("git")), code=1)
        wrapper.unlink()
        self.assertEqual(result["bundle"]["status"], "failed")
        self.assertIn("git apply", result["bundle"]["handoff"])
        self.assertEqual((Path(result["bundle"]["worktree"]) / "right.txt").read_text(), "concurrent edit")
        self.assertFalse(result["tasks"]["review"]["attempts"])
        self.assertFalse(self.git("status", "--porcelain"))
        self.call("apply", "test", "bundle-0", "--confirm", code=2)

    def test_dirty_integration_destination(self):
        self.pipeline("check-both")
        bundle = self.execute("--allow-write")["bundle"]
        (self.root / "other.txt").write_text("changed verifier")
        self.assertIn("clean base", self.call("apply", "test", "bundle-0", "--digest", bundle["digest"],
                                              "--confirm", code=2))
        self.assertEqual((self.root / "left.txt").read_text(), "original\n")

    def test_local_project_roles_do_not_mask_other_changes(self):
        self.pipeline("check-both")
        self.call("agents", "install")
        folder = self.root / ".codex/agents"
        baseline = {f: f.read_bytes() for f in folder.iterdir()}
        nested = self.root / "하위 폴더"
        nested.mkdir()
        self.assertEqual(self.call("agents", "status", cwd=nested)["directory"], str(folder))
        self.assertIn("project root", self.call("agents", "remove", cwd=nested, code=2))
        self.assertEqual(self.call("check", self.plan, cwd=nested)["git_root"], str(self.root))
        self.assertEqual(self.call("doctor", cwd=nested)["git_root"], str(self.root))
        bundle = self.execute("--allow-write")["bundle"]
        args = ["apply", "test", "bundle-0", "--digest", bundle["digest"], "--confirm"]
        self.assertIn("clean base", self.call(*args, code=2))
        args.append("--with-project-agents")
        extra = folder / "my role.toml"
        extra.write_text("mine")
        self.assertIn("clean base", self.call(*args, code=2))
        (self.root / ".git/info/exclude").write_text("my role.toml\n")
        self.assertIn("clean base", self.call(*args, code=2))
        self.assertEqual(extra.read_text(), "mine")
        extra.unlink()
        role = folder / "pstack-explorer.toml"
        role.write_bytes(b"# local edits")
        self.assertIn("modified", self.call(*args, code=2))
        record = folder / ".pstack-agents.json"
        import hashlib
        data = json.loads(baseline[record])
        data["files"][role.name] = hashlib.sha256(role.read_bytes()).hexdigest()
        record.write_text(json.dumps(data))
        self.assertIn("unchanged current", self.call(*args, code=2))
        role.write_bytes(baseline[role])
        record.write_bytes(baseline[record])
        self.git("add", "--", str(role))
        self.assertIn("clean base", self.call(*args, code=2))
        self.git("restore", "--staged", "--", str(role))
        self.assertEqual((self.root / "left.txt").read_text(), "original\n")
        self.call(*args)
        self.assertEqual((self.root / "left.txt").read_text(), "edited left\n")
        self.assertEqual(baseline, {f: f.read_bytes() for f in folder.iterdir()})
        self.call("agents", "remove")

    def test_priority_dependencies_and_estimate_boundaries(self):
        self.define(task("low", priority=-5), task("high", priority=99, depends_on=["first"]),
                    task("first", priority=10), task("peer", priority=10))
        self.execute()
        self.assertEqual([e["task"] for e in self.events("start")], ["first", "high", "peer", "low"])
        for opts in ({"reserve_tokens": True}, {"reserve_tokens": 0}, {"reserve_tokens": 41},
                     {"reserve_usd_micros": 2}, {"priority": 101}, {"priority": False}):
            self.define(task("invalid", **opts), budget={"tokens": 40})
            with self.assertRaises(Refusal):
                plan_from(self.plan)
        self.define(task("invalid", reserve_tokens=1))
        with self.assertRaises(Refusal):
            plan_from(self.plan)

    def test_budget_exact_fit_and_smallest_fitting_job(self):
        # The fixture reports 20 tokens per request. Neither hold may be
        # underpriced in an exact-fit test, regardless of dispatch order.
        self.define(task("one", "slow", reserve_tokens=20), task("big", reserve_tokens=26),
                    task("fits", "slow", reserve_tokens=20), task("next", reserve_tokens=1),
                    budget={"tokens": 40}, max_parallel=2)
        data = self.execute(code=1)
        self.assertEqual(data["counts"], {"succeeded": 2, "blocked": 2})
        self.assertCountEqual([e["task"] for e in self.events("start")], ["one", "fits"])
        self.assertEqual(data["usage"]["tokens"], 40)
        self.assertEqual(data["usage"]["reserved"], {"tokens": 0})
        for key in ("one", "fits"):
            self.assertEqual(data["tasks"][key]["attempts"][0]["settlement"], "settled")
        self.execute(code=1, action="resume")
        self.assertEqual(len(self.events("start")), 2)

    def test_budget_overrun_retains_actual_and_stops(self):
        self.define(task("one", reserve_tokens=10), task("next", reserve_tokens=1), budget={"tokens": 15})
        for action in ("run", "resume"):
            data = self.execute(code=1, action=action)
            self.assertEqual(data["usage"]["tokens"], 20)
            self.assertEqual(data["usage"]["over_budget"], {"tokens": 5})
            self.assertFalse(data["tasks"]["next"]["attempts"])
        self.assertEqual(len(self.events("start")), 1)

    def test_final_usage_required_for_budget_success(self):
        for name, outcome, bound, code in (("exact", "pass", 20, 0), ("excess", "pass", 19, 1),
                                            ("missing", "unknown", 25, 1)):
            self.define(task(name, outcome), budget={"tokens": bound}, id=name)
            for action in ("run", "resume"):
                result = self.execute(action=action, code=code)
                self.assertEqual(result["ok"], not code)
                self.assertEqual(result["counts"], {"succeeded": 1})

    def test_budget_insufficient_for_retry(self):
        self.define(task("flaky", "flaky", retries=1, idempotent=True, reserve_tokens=22),
                    budget={"tokens": 41})
        for action in ("run", "resume"):
            data = self.execute(code=1, action=action)
            self.assertEqual(data["usage"]["tokens"], 20)
            self.assertEqual(data["usage"]["remaining"]["tokens"], 21)
            self.assertIn("insufficient", data["tasks"]["flaky"]["handoff"])
        self.assertEqual(len(self.events("start")), 1)

    def test_budget_crash_before_request(self):
        self.crash_budget(False)

    def test_budget_crash_after_request(self):
        self.crash_budget(True)

    def test_budget_cancel_before_request(self):
        self.crash_budget(False, cancel=True)

    def test_budget_cancel_partial_usage(self):
        self.crash_budget(True, cancel=True)

    def crash_budget(self, submitted, cancel=False):
        self.define(task("read", "pass", retries=1, idempotent=True, reserve_tokens=30),
                    task("next", reserve_tokens=20), budget={"tokens": 50})
        self.env["FAKE_MODE"] = ("partial-hold" if cancel else "dispatched-hold") if submitted else "reserved-hold"
        proc = self.background()
        event = self.wait_event("held")
        active = self.call("status", "test", code=1)
        attempt = active["tasks"]["read"]["attempts"][0]
        self.assertEqual(attempt["submitted"], submitted)
        self.assertEqual(attempt["reservation"]["tokens"], 30)
        self.assertEqual(active["usage"]["remaining"]["tokens"], 20)
        if cancel:
            self.call("cancel", "test")
        else:
            proc.kill()
        proc.communicate(timeout=12)
        self.gone(event["pid"])
        del self.env["FAKE_MODE"]
        data = self.call("status", "test", code=1)
        attempt = data["tasks"]["read"]["attempts"][0]
        self.assertEqual(attempt["settlement"], "unknown" if submitted else "released")
        self.assertEqual(data["usage"]["reserved"]["tokens"], (10 if cancel else 30) if submitted else 0)
        self.assertEqual(data["usage"]["remaining"]["tokens"], None if submitted else 50)
        for _ in range(2):
            result = self.execute("--retry-interrupted", action="resume", code=1 if submitted else 0)
            if submitted:
                self.assertEqual(result["usage"]["unknown_attempts"], 1)
                self.assertIsNone(result["usage"]["remaining"]["tokens"])
                self.assertEqual(result["tasks"]["read"]["status"], "cancelled" if cancel else "interrupted")
                self.assertFalse(result["tasks"]["next"]["attempts"])
                self.assertEqual(len(self.events("start")), 1)
            else:
                self.assertEqual(result["usage"]["tokens"], 40)
                self.assertEqual(len(self.events("start")), 2)

    def test_unknown_cost_route_and_parallel_budget(self):
        self.define(task("a"), prices={"other": {"input": 1, "cached": 1, "output": 1}},
                    budget={"usd_micros": 10})
        self.assertIn("exact model price", self.execute(code=2))
        self.define(task("a", "slow"), task("b", "slow"), task("c"), budget={"tokens": 20}, max_parallel=2)
        result = self.execute(code=1)
        self.assertFalse(result["tasks"]["c"]["attempts"])
        self.assertGreaterEqual(result["usage"]["observed_tokens"], 20)
        self.assertEqual(len(self.events("start")), 1)

    def test_budget_across_retries(self):
        prices = {"default": {"input": 2000000, "cached": 500000, "output": 3000000}}
        self.define(task("a", "fail", retries=2, idempotent=True), task("b"),
                    prices=prices, budget={"usd_micros": 70, "tokens": 41})
        for action in ("run", "resume"):
            report = self.execute(action=action, code=1)
            self.assertEqual(report["usage"]["tokens"], 40)
            self.assertEqual(report["usage"]["estimated_usd_micros"], 70)
            self.assertEqual(report["usage"]["remaining"], {"tokens": 1, "usd_micros": 0})
            self.assertEqual(len(report["tasks"]["a"]["attempts"]), 2)
            self.assertFalse(report["tasks"]["b"]["attempts"])
        self.assertEqual(len(self.events("start")), 2)

    def test_usage_unknown_blocks_resume(self):
        self.define(task("first", "unknown"), task("next"), budget={"tokens": 99})
        for action in ("run", "resume"):
            report = self.execute(action=action, code=1)
            self.assertIsNone(report["usage"]["tokens"])
            self.assertIsNone(report["usage"]["estimated_usd_micros"])
            self.assertIsNone(report["usage"]["remaining"]["tokens"])
            self.assertFalse(report["tasks"]["next"]["attempts"])

    def test_repair_respects_budget(self):
        self.pipeline(budget={"tokens": 80})
        result = self.execute("--allow-write", "--allow-repair", code=1)
        self.assertEqual(result["usage"]["tokens"], 80)
        self.assertEqual(result["history"], [])
        self.assertEqual(len(result["tasks"]["left"]["attempts"]), 1)

    def test_no_delegation_by_default_and_no_shell_expansion(self):
        self.define(task("one", "private $(touch bad)"))
        self.assertFalse(self.call("check", self.plan)["authorized"])
        self.assertIn("permission", self.call("run", self.plan, code=2))
        self.assertFalse(self.events())
        self.assertFalse(self.folder.exists())
        self.assertTrue(self.execute()["ok"])
        self.assertFalse((self.root / "bad").exists())
        self.assertNotIn("private $(touch bad)", (self.folder / "checkpoint.json").read_text())

    def test_reject_paths_limits_unknowns_before_execution(self):
        bad = ({"max_parallel": 0}, {"max_parallel": True}, {"max_parallel": 9}, {"max_depth": -1},
               {"max_depth": 2}, {"timeout_seconds": 0}, {"timeout_seconds": 2.5}, {"allow": True},
               {"routes": {"reviewer": {"sandbox": "full"}}}, {"routes": {"typo": {}}}, {"id": "../escape"})
        for row in bad:
            self.define(task("a"), **row)
            with self.subTest(row=row), self.assertRaises(Refusal):
                plan_from(self.plan)
        for path in ("../x", "/tmp/a", "a/../b", ".git/file", ".Codex/config.toml", ".agents/x",
                     "a/./b", "x/**", "ab//x", "a\\b", "nul\0", "trailing/", "a:b", " "):
            self.define(task("a", "write", path))
            with self.subTest(path=path), self.assertRaises(Refusal):
                plan_from(self.plan)
        for a, b in (("one", "one/two"), ("a/b", "a"), ("A", "a"), ("é", "e\u0301"),
                     ("한글", "\u1112\u1161\u11ab\u1100\u1173\u11af")):
            self.define(task("a", "write", a), task("b", "write", b))
            with self.assertRaises(Refusal):
                plan_from(self.plan)
        for tasks in ([task("a"), task("a")], [task("a", retries=1)], [task("a", retries=3, idempotent=True)],
                      [task("a", "write", "x", idempotent=True)], [dict(task("a"), role="unknown")],
                      [dict(task("a"), write_paths=["x"])], [dict(task("a"), delegate=True)]):
            self.define(*tasks)
            with self.assertRaises(Refusal):
                plan_from(self.plan)
        self.plan.write_text('{"tasks":[],"tasks":[]}')
        with self.assertRaises(Refusal):
            plan_from(self.plan)
        self.assertFalse(self.events())

    def test_depth_host_and_write_authorization(self):
        self.define(task("a"), max_depth=0)
        self.assertIn("depth", self.execute(code=2))
        self.define(task("a", "write", "x"), max_parallel=2)
        self.assertIn("--allow-write", self.execute(code=2))
        self.assertIn("nested", self.execute("--allow-write", env=dict(self.env, PSTACK_WORKER_DEPTH="1"), code=2))
        for mode in ("disabled", "cap", "negative-depth", "readonly", "extra-roots", "old",
                     "missing-tools", "few-slots", "unknown-slots"):
            with self.subTest(mode=mode):
                self.execute("--allow-write", code=2, env=dict(self.env, FAKE_MODE=mode))
        self.assertFalse(self.events("start"))
        self.assertFalse(self.folder.exists())

    def test_native_defaults_and_worker_permission_drift(self):
        info = self.call("doctor", env=dict(self.env, FAKE_MODE="subagent-default"))
        self.assertEqual(info["role_defaults"], {"model": "other", "reasoningEffort": "high"})
        for mode in ("extra-runtime", "reviewer", "config-drift", "policy-drift", "late-drift"):
            info = self.call("doctor", code=1, env=dict(self.env, FAKE_MODE=mode))
            self.assertIsNone(info["parallel_limit"])
            self.assertFalse(info["managed"])
            self.plan.write_text(json.dumps({"id": mode.replace("-", "_"), "tasks": [task("read")]}))
            result = self.execute(env=dict(self.env, FAKE_MODE=mode), code=1)
            self.assertEqual(result["counts"], {"failed": 1})
            self.assertEqual(result["tasks"]["read"]["handoff"], info["readonly_probe"])
            self.assertFalse(result["tasks"]["read"]["attempts"][0]["submitted"])
        self.assertFalse(self.events("start"))

    def test_readers_follow_effective_reviewer(self):
        for mode, reviewer in (("auto", "auto_review"), ("manual", "user"), ("managed-user", "user")):
            env = dict(self.env, FAKE_MODE=mode)
            info = self.call("doctor", env=env)
            self.assertEqual((info["approvals_reviewer"], info["readonly_probe"]), (reviewer, "ok"))
            self.plan.write_text(json.dumps({"id": mode.replace("-", "_"), "tasks": [task("read")]}))
            self.assertEqual(self.execute(env=env)["counts"], {"succeeded": 1})
            self.assertEqual(self.events("thread")[-1]["reviewer"], reviewer)

    def test_nested_tools_fail_closed(self):
        self.define(task("a"))
        result = self.execute(env=dict(self.env, FAKE_MODE="nested-enabled"), code=1)
        self.assertIn("nested", result["tasks"]["a"]["handoff"])
        self.assertFalse(self.events("start"))

    def test_peak_and_recursion(self):
        self.define(task("job0", "meet"), task("job1", "meet"), task("job2", "slow"), task("job3", "slow"),
                    task("nested", "nested"), max_parallel=2)
        data = self.execute()
        self.assertEqual(data["counts"], {"succeeded": 5})
        self.assertEqual({e["task"] for e in self.events("start")[:2]}, {"job0", "job1"})
        live = peak = 0
        for e in self.events():
            live += (e["kind"] == "start") - (e["kind"] == "finish")
            peak = max(live, peak)
        self.assertEqual((peak, live), (2, 0))
        self.assertTrue(all(e["sandbox"]["type"] == "readOnly" for e in self.events("thread") if e["worker"]))

    def test_model_inheritance_and_override(self):
        self.define(task("one"), task("two", effort="low"), dict(task("three"), role="reviewer"),
                    routes={"explorer": {"model": "other", "effort": "high"}})
        data = self.execute()
        rows = [data["tasks"][name]["attempts"][0] for name in ("one", "two", "three")]
        self.assertEqual([(x["model"], x["effort"]) for x in rows],
                         [("other", "high"), ("other", "low"), ("default", "low")])
        self.assertNotIn("model", self.events("thread")[-1]["fields"])
        self.assertNotIn("config", self.events("thread")[-1]["fields"])
        self.assertTrue(all(r["turn_id"] and r["thread_id"] for r in rows))

    def test_invalid_routes_preflight_even_for_later_tasks(self):
        for route in ({"model": "absent"}, {"effort": "ultra"}, {"model": "other", "effort": "bad"}):
            self.define(task("valid"), task("bad", **route))
            self.assertIn("model", self.execute(code=2))
        self.assertFalse(self.events("start"))
        self.define(task("one"))
        self.assertIn("mismatch", self.execute(code=1, env=dict(self.env, FAKE_MODE="mismatch"))
                      ["tasks"]["one"]["handoff"])

    def test_retries_are_finite(self):
        self.define(task("later", "flaky", idempotent=True, retries=2),
                    task("never", "fail", idempotent=True, retries=2), task("once", "abort"))
        data = self.execute(code=1)
        self.assertEqual(data["counts"], {"succeeded": 1, "failed": 2})
        self.assertEqual([len(data["tasks"][n]["attempts"]) for n in ("later", "never", "once")], [2, 3, 1])
        self.execute(action="resume", code=1)
        self.assertEqual(len(self.events("start")), 6)

    def test_bad_results_and_manual_requests_are_not_success(self):
        actions = ("extra", "bad-id", "duplicate", "malformed", "bad-proof", "partial", "approve", "reroute")
        self.define(*(task(s, s) for s in (*actions, "issues", "blocked", "ok")), max_parallel=3)
        result = self.execute(code=1)
        self.assertEqual(result["counts"], {"failed": len(actions), "blocked": 1, "issues": 1, "succeeded": 1})
        self.assertEqual(result["tasks"]["issues"]["handoff"], "manual check")
        for text in ("null", '{"a":NaN}', "x" * 32769):
            with self.assertRaises(Refusal):
                result_from(text, "a", [])

    def test_timeout_interrupt_kills_descendants_and_unblocks_queue(self):
        self.define(task("slow", "hang", retries=1, idempotent=True), task("quick", "leak"), timeout_seconds=2)
        result = self.execute(code=1)
        self.assertEqual(result["counts"], {"timed_out": 1, "succeeded": 1})
        self.assertEqual(len(self.events("interrupt")), 2)
        self.assertEqual(len(self.events("child")), 3)
        for e in self.events("child"):
            self.gone(e["child"])

    def test_cancel_separate_child_session(self):
        self.define(task("one", "separate"))
        proc = self.background()
        event = self.wait_event("child")
        self.call("cancel", "test")
        output, errors = proc.communicate(timeout=12)
        self.assertEqual(proc.returncode, 1, errors)
        self.assertEqual(json.loads(output)["counts"], {"cancelled": 1})
        self.gone(event["child"])

    def test_slow_checkout_does_not_block_sibling_timeout(self):
        # Let a checkout proceed only once its sibling has timed out and interrupted the turn.
        wrapper = self.home / "git"
        wrapper.write_text("""#!/usr/bin/env python3
import os, sys, time
from pathlib import Path
if "worktree" in sys.argv and "add" in sys.argv:
    log = Path.home() / "events"
    for _ in range(160):
        if log.exists() and '"kind": "interrupt"' in log.read_text():
            break
        time.sleep(0.05)
    else:
        sys.exit(9)
os.execv(os.environ["REAL_GIT"], sys.argv)
""")
        wrapper.chmod(0o700)
        self.define(task("sleepy", "hang"), task("writer", "write", "left.txt"),
                    timeout_seconds=2, max_parallel=2)
        result = self.execute("--allow-write", env=dict(self.env, REAL_GIT=shutil.which("git")), code=1)
        self.assertEqual(result["counts"], {"timed_out": 1, "succeeded": 1})
        self.gone(self.events("child")[0]["child"])

    def test_cancel_resume_preserves_success_and_write(self):
        self.define(task("ok"), task("inflight", "write-hang", "left.txt"), task("pending"))
        proc = self.background("--allow-write")
        event = self.wait_event("child")
        state = self.call("status", "test", code=1)
        self.assertTrue(state["active"])
        self.assertEqual(state["counts"], {"succeeded": 1, "running": 1, "pending": 1})
        self.assertIn("owns", self.execute("--allow-write", action="resume", code=2))
        self.assertIn("owns", self.execute("--allow-write", code=2))
        cancel = self.call("cancel", "test")
        self.assertFalse(cancel["confirmed"])
        output, errors = proc.communicate(timeout=12)
        self.assertEqual(proc.returncode, 1, errors)
        self.gone(event["child"])
        self.assertEqual(json.loads(output)["counts"], {"succeeded": 1, "pending": 1, "cancelled": 1})
        self.assertIn("not active", self.call("cancel", "test", code=2))
        resumed = self.execute("--allow-write", "--retry-interrupted", action="resume", code=1)
        self.assertEqual(resumed["counts"], {"succeeded": 2, "cancelled": 1})
        self.assertEqual([x["task"] for x in self.events("start")], ["ok", "inflight", "pending"])
        self.assertEqual((Path(event["cwd"]) / "left.txt").read_text(), "edited inflight\n")
        self.assertEqual((self.root / "left.txt").read_text(), "original\n")
        self.assertIn("retaining", self.call("cleanup", "test", "inflight", "--confirm", code=2))

    def test_sigkill_guard_and_no_write_replay(self):
        self.define(task("writer", "write-hang", "left.txt"), task("pending"))
        proc = self.background("--allow-write")
        event = self.wait_event("child")
        proc.kill()
        proc.communicate(timeout=6)
        self.gone(event["child"])
        self.gone(event["pid"])
        self.assertEqual(self.call("status", "test", code=1)["counts"], {"interrupted": 1, "pending": 1})
        self.assertEqual(self.execute("--allow-write", action="resume", code=1)["counts"],
                         {"interrupted": 1, "succeeded": 1})
        self.assertEqual((Path(event["cwd"]) / "left.txt").read_text(), "edited writer\n")
        self.assertEqual(len(self.events("wrote")), 1)

    def test_signal_and_opt_in_read_recovery(self):
        self.define(task("read", "hang", idempotent=True, retries=1), timeout_seconds=2)
        proc = self.background()
        event = self.wait_event("child")
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=10)
        self.gone(event["child"])
        self.assertEqual(self.execute(action="resume", code=1)["counts"], {"cancelled": 1})
        self.assertEqual(self.execute("--retry-interrupted", action="resume", code=1)["counts"], {"timed_out": 1})
        self.assertEqual(len(self.events("start")), 2)

    def test_private_atomic_checkpoint_and_mismatched_owner(self):
        self.define(task("ok"))
        self.execute()
        path = self.folder / "checkpoint.json"
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.folder.stat().st_mode & 0o777, 0o700)
        self.assertFalse(list(self.folder.glob(".pstack-*")))
        before = self.events("server")
        self.assertIn("id exists", self.execute(code=2))
        self.assertTrue(self.execute(action="resume")["ok"])
        self.assertEqual(self.events("server"), before)
        alt = self.home / "alt"
        self.git("worktree", "add", "--quiet", "--detach", str(alt))
        self.assertIn("owner", self.execute(action="resume", code=2, cwd=alt))
        self.define(task("ok", "different"))
        self.assertIn("plan differs", self.execute(action="resume", code=2))
        self.define(task("ok"))
        self.git("switch", "-qc", "changed")
        self.assertIn("branch", self.execute(action="resume", code=2))
        self.assertEqual(len(self.events("start")), 1)
        path.chmod(0o644)
        self.assertIn("permissions", self.call("status", "test", code=2))
        path.chmod(0o600)
        obj = json.loads(path.read_bytes())
        obj["state"]["tasks"]["ok"]["status"] = "pending"
        path.write_text(json.dumps(obj))
        self.assertIn("damaged", self.execute(action="resume", code=2))
        path.write_text("{")
        self.assertIn("malformed", self.call("status", "test", code=2))
        path.unlink()
        path.symlink_to(self.plan)
        self.assertIn("unsafe", self.call("status", "test", code=2))

    def test_parallel_worktrees_apply_and_cleanup(self):
        self.define(task("left", "write", "left.txt"), task("right", "write", "new dir/new.txt"),
                    task("remove", "write-delete", "right.txt"), max_parallel=3)
        (self.root / "other.txt").write_text("user edits")
        self.git("add", "other.txt")
        self.git("worktree", "add", "--quiet", "--detach", str(self.home / "existing"))
        before = self.git("status", "--porcelain")
        result = self.execute("--allow-write")
        self.assertEqual(result["counts"], {"succeeded": 3})
        self.assertEqual(len({e["cwd"] for e in self.events("wrote")}), 3)
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertIn("confirm", self.call("apply", "test", "left", code=2))
        self.assertIn("retaining", self.call("cleanup", "test", "left", "--confirm", code=2))
        for name in ("left", "right", "remove"):
            patch = self.call("diff", "test", name)
            self.assertIn("diff --git", patch)
            self.call("apply", "test", name, "--confirm")
            self.assertIn("unapplied", self.call("apply", "test", name, "--confirm", code=2))
            self.call("cleanup", "test", name, "--confirm")
            self.assertFalse(Path(result["tasks"][name]["worktree"]).exists())
            self.assertEqual(self.call("diff", "test", name), patch)
        self.assertEqual((self.root / "other.txt").read_text(), "user edits")
        self.assertEqual(self.git("diff", "--cached", "--name-only").strip(), "other.txt")
        self.assertEqual((self.root / "left.txt").read_text(), "edited left\n")
        self.assertFalse((self.root / "right.txt").exists())
        self.assertTrue((self.home / "existing" / ".git").is_file())
        self.assertTrue((self.root / "new dir/new.txt").is_file())

    def test_dirty_checkout_and_post_review_tampering(self):
        self.define(task("changed", "write", "left.txt"))
        original = self.root / "left.txt"
        original.write_text("unsaved")
        data = self.execute("--allow-write")
        self.assertIn("overlap", self.call("apply", "test", "changed", "--confirm", code=2))
        self.assertEqual(original.read_text(), "unsaved")
        original.write_text("original\n")
        tree = Path(data["tasks"]["changed"]["worktree"])
        (tree / "left.txt").write_text("edited after review")
        self.assertIn("worktree changed", self.call("apply", "test", "changed", "--confirm", code=2))
        (self.folder / "changed.patch").write_text("bad bytes")
        self.assertIn("patch changed", self.call("apply", "test", "changed", "--confirm", code=2))
        self.assertEqual(original.read_text(), "original\n")

    def test_locked_worktree_preserved_even_after_apply(self):
        self.define(task("write", "write", "left.txt"))
        data = self.execute("--allow-write")
        tree = Path(data["tasks"]["write"]["worktree"])
        self.call("apply", "test", "write", "--confirm")
        self.git("worktree", "lock", str(tree))
        self.assertIn("locked", self.call("cleanup", "test", "write", "--confirm", code=2))
        self.assertEqual((tree / "left.txt").read_text(), "edited write\n")
        self.git("worktree", "unlock", str(tree))
        self.call("cleanup", "test", "write", "--confirm")

    def test_hidden_index_edits_and_replaced_worktree(self):
        self.define(task("write", "write", "left.txt"))
        data = self.execute("--allow-write")
        tree = Path(data["tasks"]["write"]["worktree"])
        self.git("update-index", "--assume-unchanged", "left.txt")
        (self.root / "left.txt").write_text("invisible edits")
        self.assertIn("assume-unchanged", self.call("apply", "test", "write", "--confirm", code=2))
        self.assertEqual((self.root / "left.txt").read_text(), "invisible edits")
        tree.rename(tree.with_name("preserved"))
        tree.symlink_to(self.root)
        self.assertIn("redirected", self.call("cleanup", "test", "write", "--confirm", code=2))
        self.assertEqual((self.root / "left.txt").read_text(), "invisible edits")

    def test_untracked_overlap_and_preserve_dirty_cleanup(self):
        self.define(task("new", "write", "new.txt"))
        self.execute("--allow-write")
        (self.root / "new.txt").write_text("untracked user file")
        self.assertIn("overlap", self.call("apply", "test", "new", "--confirm", code=2))
        (self.root / "new.txt").unlink()
        self.call("apply", "test", "new", "--confirm")
        (self.root / "new.txt").write_text("further edits")
        self.assertIn("retaining", self.call("cleanup", "test", "new", "--confirm", code=2))
        self.assertTrue((self.folder / "trees/new/new.txt").exists())

    def test_failed_outside_symlink_or_unreported_edits_never_apply(self):
        actions = ("write-fail", "write-lie", "escape", "write-link", "write-malformed")
        self.define(*(task(name, name, name + ".txt") for name in actions), max_parallel=2)
        data = self.execute("--allow-write", code=1)
        self.assertEqual(data["counts"], {"failed": len(actions)})
        for name in actions:
            self.assertTrue(Path(data["tasks"][name]["worktree"]).exists())
            self.assertIn("unapplied", self.call("apply", "test", name, "--confirm", code=2))
        self.execute("--allow-write", action="resume", code=1)
        self.assertEqual(len(self.events("wrote")), len(actions))
        self.assertFalse(self.git("status", "--porcelain"))

    def assert_unsafe_scope(self, *tasks, error="symlink"):
        self.define(*tasks, max_parallel=2)
        self.assertIn(error, self.call("check", self.plan, code=2))
        self.assertIn(error, self.execute("--allow-write", code=2))
        self.assertFalse(self.events())
        self.assertFalse(self.folder.exists())
        self.assertEqual(self.git("worktree", "list", "--porcelain").count("worktree "), 1)

    def test_relative_link_alias_and_masked_committed_link(self):
        (self.root / "docs").mkdir()
        (self.root / "docs/index.md").write_text("fixture\n")
        link = self.root / "manual"
        link.symlink_to("docs")
        self.git("add", "--", "docs/index.md", "manual")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "link")
        pair = (task("setup", "write", "docs/index.md"), task("checks", "write", "manual/index.md"))
        self.assert_unsafe_scope(*pair)
        self.assert_unsafe_scope(pair[1])
        # The detached writer would still check out HEAD, even though the user removed the link.
        link.unlink()
        self.git("add", "-u", "--", "manual")
        self.assert_unsafe_scope(*pair)
        link.mkdir()
        (link / "index.md").write_text("user edits")
        self.assert_unsafe_scope(*pair)
        self.assertEqual((link / "index.md").read_text(), "user edits")

    def test_staged_link_missing_from_checkout_at_preflight_and_apply(self):
        writer = task("writer", "write", "manual/new.md")
        link = self.root / "manual"
        link.symlink_to(".")
        self.git("add", "--", "manual")
        link.unlink()
        staged = self.git("ls-files", "--stage", "--", "manual")
        self.assertTrue(staged.startswith("120000 "))
        self.assert_unsafe_scope(writer)
        self.assertEqual(self.git("ls-files", "--stage", "--", "manual"), staged)
        self.git("restore", "--staged", "--", "manual")
        result = self.execute("--allow-write")
        link.symlink_to(".")
        self.git("add", "--", "manual")
        link.unlink()
        self.assertIn("symlink", self.call("apply", "test", "writer", "--confirm", code=2))
        self.assertEqual(self.git("ls-files", "--stage", "--", "manual"), staged)
        self.assertFalse(link.exists())
        self.assertEqual((Path(result["tasks"]["writer"]["worktree"]) / "manual/new.md").read_text(),
                         "edited writer\n")

    def test_broken_loop_external_and_leaf_links(self):
        (self.root / "dir").mkdir()
        for name, target in (("dangling", "missing"), ("loop", "loop"), ("external", self.home)):
            (self.root / "dir" / name).symlink_to(target)
            with self.subTest(name=name):
                self.assert_unsafe_scope(task("one", "write", f"dir/{name}/file"))
        self.assert_unsafe_scope(task("one", "write", "dir/dangling"))
        os.link(self.root / "left.txt", self.root / "other-link")
        self.assert_unsafe_scope(task("one", "write", "other-link"), error="unsafe file")

    def test_never_probe_descendants_through_a_link(self):
        (self.root / "outside").symlink_to(self.home)
        with mock.patch("os.stat", wraps=os.stat) as probe, self.assertRaisesRegex(Refusal, "symlink"):
            safe_path(self.root, "outside/project/left.txt")
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(probe.call_args.args, ("outside",))
        self.assertFalse(probe.call_args.kwargs["follow_symlinks"])
        self.assertIsInstance(probe.call_args.kwargs["dir_fd"], int)

    def test_directory_replaced_between_stat_and_open(self):
        directory = self.root / "docs"
        directory.mkdir()
        original_open = os.open

        def replace(name, flags, **kwargs):
            if name == "docs":
                directory.rename(self.root / "saved")
                directory.symlink_to(self.home)
            return original_open(name, flags, **kwargs)

        with mock.patch("os.open", side_effect=replace), self.assertRaises(OSError):
            safe_path(self.root, "docs/new.md")
        self.assertTrue(directory.is_symlink())

    def test_pending_writer_is_rechecked_on_resume(self):
        self.define(task("pause", "hang"), task("writer", "write", "docs/new.md"))
        proc = self.background("--allow-write")
        child = self.wait_event("child")
        self.call("cancel", "test")
        proc.communicate(timeout=12)
        self.gone(child["child"])
        before = self.events()
        (self.root / "docs").symlink_to(self.home)
        self.assertIn("symlink", self.execute("--allow-write", action="resume", code=2))
        self.assertEqual(self.events(), before)
        self.assertEqual(self.call("status", "test", code=1)["counts"], {"cancelled": 1, "pending": 1})
        self.assertFalse((self.folder / "trees/writer").exists())

    def test_korean_paths_and_unrelated_link(self):
        filename = "문서/사용 안내.md"
        (self.root / "참조").symlink_to("문서")
        (self.root / "문서").mkdir()
        (self.root / filename).write_text("원본\n")
        self.git("add", "--", "문서", "참조")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "docs")
        self.assert_unsafe_scope(task("alias", "write", "참조/사용 안내.md"))
        self.define(task("docs", "write", filename))
        self.assertFalse(self.call("check", self.plan)["authorized"])
        self.assertFalse(self.events())
        result = self.execute("--allow-write")
        self.assertEqual(result["tasks"]["docs"]["changes"], [filename])
        self.assertEqual((self.root / filename).read_text(), "원본\n")
        self.call("apply", "test", "docs", "--confirm")
        self.assertEqual((self.root / filename).read_text(), "edited docs\n")
        self.call("cleanup", "test", "docs", "--confirm")

    def test_link_replaces_destination_after_review(self):
        self.define(task("docs", "write", "docs/new.md"))
        result = self.execute("--allow-write")
        tree = Path(result["tasks"]["docs"]["worktree"])
        (self.root / "docs").symlink_to(self.home)
        self.assertIn("symlink", self.call("apply", "test", "docs", "--confirm", code=2))
        self.assertFalse((self.home / "new.md").exists())
        self.assertEqual((tree / "docs/new.md").read_text(), "edited docs\n")
        self.assertTrue((self.folder / "docs.patch").exists())
        self.assertIn("symlink", self.call("cleanup", "test", "docs", "--confirm", code=2))
        self.assertTrue(tree.exists())

    def redirect_after_git(self, command, option):
        wrapper = self.home / "git"
        wrapper.write_text("""#!/usr/bin/env python3
import os, subprocess, sys
from pathlib import Path
git = os.environ["REAL_GIT"]
if os.environ["COMMAND"] in sys.argv and os.environ["OPTION"] in sys.argv:
    subprocess.run([git, *sys.argv[1:]], check=True)
    Path("docs").symlink_to(Path.home())
    sys.exit(0)
if "apply" in sys.argv:
    (Path.home() / "unexpected-apply").touch()
os.execv(git, [git, *sys.argv[1:]])
""")
        wrapper.chmod(0o700)
        return dict(self.env, REAL_GIT=shutil.which("git"), COMMAND=command, OPTION=option)

    def test_link_appearing_during_checkout_prevents_turn(self):
        self.define(task("docs", "write", "docs/new.md"))
        result = self.execute("--allow-write", code=1, env=self.redirect_after_git("worktree", "add"))
        row = result["tasks"]["docs"]
        self.assertIn("symlink", row["handoff"])
        self.assertTrue(Path(row["worktree"]).is_dir())
        self.assertFalse(self.events("start"))
        self.assertFalse((self.home / "new.md").exists())

    def test_link_replaces_destination_after_git_apply_check(self):
        self.define(task("docs", "write", "docs/new.md"))
        result = self.execute("--allow-write")
        tree = Path(result["tasks"]["docs"]["worktree"])
        error = self.call("apply", "test", "docs", "--confirm", code=2,
                          env=self.redirect_after_git("apply", "--check"))
        self.assertIn("symlink", error)
        self.assertFalse((self.home / "unexpected-apply").exists())
        self.assertFalse((self.home / "new.md").exists())
        self.assertEqual((tree / "docs/new.md").read_text(), "edited docs\n")
        (self.home / "git").unlink()
        self.assertEqual(self.call("status", "test", code=1)["tasks"]["docs"]["transfer"], "applying")

    def test_protected_location(self):
        self.define(task("one"))
        env = dict(self.env, XDG_STATE_HOME=str(self.root / "state"))
        self.assertIn("outside", self.execute(code=2, env=env))
        self.assertFalse(self.events("start"))

    def test_agent_ownership_activation_routes_and_removal(self):
        folder = self.root / ".codex" / "agents"
        folder.mkdir(parents=True)
        user = folder / "mine.toml"
        user.write_text('name = "pstack-reviewer"\n')
        self.assertIn("already exists", self.call("agents", "install", code=2))
        self.assertEqual(list(folder.iterdir()), [user])
        user.write_text('name = "mine"\n')
        roles = self.call("agents", "install")["installed"]
        self.assertEqual(len(roles), 7)
        self.assertEqual(self.call("agents", "status")["owned"], roles)
        for role in roles:
            content = (folder / role).read_text()
            for key in ("sandbox_mode =", "approval_policy =", "model =", "model_reasoning_effort ="):
                self.assertNotIn(key, content)
        target = folder / "pstack-reviewer.toml"
        self.plan.write_text('{"reviewer":{"model":"absent"}}')
        self.assertIn("unavailable", self.call("agents", "update", "--routes", self.plan, code=2))
        self.plan.write_text('{"reviewer":{"model":"other","effort":"low"}}')
        self.call("agents", "update", "--routes", self.plan)
        owned = target.read_text()
        self.assertIn('model = "other"', owned)
        self.call("agents", "update")
        self.assertEqual(owned, target.read_text())
        target.write_text("# user edits")
        for action in ("install", "update", "remove"):
            self.assertIn("modified", self.call("agents", action, code=2))
            self.assertEqual(target.read_text(), "# user edits")
        target.write_text(owned)
        self.call("agents", "remove")
        self.assertEqual(list(folder.iterdir()), [user])
        target.symlink_to(user)
        self.assertIn("symlink", self.call("agents", "install", code=2))
        self.assertEqual(user.read_text(), 'name = "mine"\n')

    def test_new_project_and_user_home_boundary(self):
        fresh = self.home / "fresh"
        fresh.mkdir()
        subprocess.check_call(["git", "init", "-q"], cwd=fresh, env=self.env)
        self.assertIn("user Codex home", self.call("agents", "install", code=2, cwd=fresh,
                                                   env=dict(self.env, CODEX_HOME=str(fresh / ".codex"))))
        self.assertFalse((fresh / ".codex/agents").exists())
        self.assertEqual(len(self.call("agents", "install", cwd=fresh)["installed"]), 7)
        self.assertEqual(len(self.call("agents", "remove", cwd=fresh)["removed"]), 7)

    def test_feature_contracts_and_unseen_versions(self):
        self.define(task("one"))
        for mode in ("future", "extra", "experimental-history", "missing-history-ref", "incomplete-history", "no-history"):
            env = dict(self.env, FAKE_MODE=mode)
            info = self.call("doctor", env=env)
            self.assertEqual(info["version_tested"], mode != "future")
            self.assertEqual(info["history"], mode not in ("missing-history-ref", "incomplete-history", "no-history"))
            self.assertTrue(info["native_trace"] and info["managed"])
        for mode, issue in (("bad-type", "ephemeral"), ("new-required", "new_required_input"),
                            ("old", "outputSchema"), ("no-reviewer", "approvalsReviewer")):
            env = dict(self.env, FAKE_MODE=mode)
            info = self.call("doctor", code=1, env=env)
            self.assertFalse(info["managed"])
            self.assertIn(issue, self.execute(code=2, env=env))
        env = dict(self.env, FAKE_MODE="bad-collab")
        info = self.call("doctor", code=1, env=env)
        self.assertTrue(info["managed"] and info["close_agent"])
        self.assertFalse(info["native_trace"])
        self.assertIn("agentsStates", self.call("--trace", "--exec", "fixture", code=2, env=env))
        self.define(task("one"), budget={"tokens": 100})
        self.assertIn("usage notifications", self.execute(code=2, env=dict(self.env, FAKE_MODE="no-usage")))
        self.assertFalse(self.events("start"))
        self.assertTrue(self.execute(env=dict(self.env, FAKE_MODE="future"))["ok"])

    def test_cli_errors_discard_valid_looking_output(self):
        self.define(task("first"))
        for mode in ("bad-version", "bad-help", "bad-schema"):
            with self.subTest(mode=mode):
                env = dict(self.env, FAKE_MODE=mode)
                self.assertIn("schema generation failed", self.call("doctor", env=env, code=2))
                self.assertIn("schema generation failed", self.execute(env=env, code=2))
        self.assertFalse(self.events("server"))
        self.assertFalse(self.folder.exists())

    def test_failed_tool_probe_is_distinct_from_missing_tools(self):
        self.define(task("first"))
        env = dict(self.env, FAKE_MODE="bad-probe")
        info = self.call("doctor", env=env, code=1)
        self.assertFalse(info["ok"])
        self.assertIn("prompt-input failed", info["native"]["error"])
        self.assertNotIn("fixture-private-diagnostic", json.dumps(info))
        self.assertFalse(info["native"]["available"])
        self.assertFalse(info["native"]["tools"])
        self.assertIsNone(info["parallel_limit"])
        refusal = self.execute(env=env, code=2)
        self.assertIn("prompt-input failed", refusal)
        self.assertNotIn("fixture-private-diagnostic", refusal)
        self.assertFalse(self.events("start"))
        self.assertFalse(self.folder.exists())
        missing = self.call("doctor", env=dict(self.env, FAKE_MODE="missing-tools"))
        self.assertTrue(missing["ok"])
        self.assertFalse(missing["native"]["available"])
        self.assertNotIn("error", missing["native"])
        self.assertIsNone(missing["parallel_limit"])

    def test_git_probe_failure_cannot_substitute_cwd(self):
        outside = self.call("doctor", cwd=self.home)
        self.assertIsNone(outside["git_root"])
        self.assertFalse(outside["project_agents"])
        nested = self.root / "sub"
        nested.mkdir()
        self.define(task("first"))
        wrapper = self.home / "git"
        wrapper.write_text("#!/bin/sh\npwd\nexit 128\n")
        wrapper.chmod(0o700)
        for args in (("doctor",), ("agents", "status"), ("check", self.plan)):
            with self.subTest(command=args[0]):
                self.assertIn("git rev-parse failed", self.call(*args, cwd=nested, code=2))
        self.assertIn("git rev-parse failed", self.call("agents", "install", code=2))
        self.assertFalse((self.root / ".codex").exists())
        wrapper.write_text("#!/bin/sh\npwd\nexit 17\n")
        self.assertIn("git rev-parse failed", self.call("doctor", cwd=self.home, code=2))

    def test_discovery_doctor_and_missing_capability(self):
        locate = SCRIPTS / "locate.py"
        self.assertEqual(self.call(entry=locate), str(ENTRY))
        for mode in ("disabled", "ambiguous", "bad-exit"):
            r = subprocess.run([sys.executable, str(locate)], env=dict(self.env, FAKE_MODE=mode),
                               capture_output=True, timeout=5, check=False)
            self.assertEqual(r.returncode, 1)
            self.assertFalse(r.stdout)
        self.assertTrue(self.call("doctor")["close_agent"])
        self.assertEqual(self.call("doctor")["parallel_limit"], 3)
        self.assertIn("invalid choice", self.call("doctro", code=2))
        env = dict(self.env, FAKE_MODE="old-close")
        self.assertFalse(self.call("doctor", env=env, code=1)["close_agent"])
        self.assertIn("lifecycle", self.call("--exec", "do not run", env=env, code=2))
        self.assertFalse(self.events("unexpected"))
        self.assertIn("unavailable", self.call("doctor", env=dict(self.env, PATH="/missing"), code=2))


if __name__ == "__main__":
    unittest.main()
