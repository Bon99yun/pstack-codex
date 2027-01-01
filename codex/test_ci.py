"""Exercise the real workflow filters, Git ranges and local push gate without a remote."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ci_review
import local_ci as ci
import mac_ci as mac
import psutil
import sources
import sync
import yaml

WORKFLOW = Path(".github/workflows/pstack-codex.yml").read_text()
CONFIG = yaml.load(WORKFLOW, Loader=yaml.BaseLoader)
PUSH = CONFIG["on"]["push"]
PATHS = Path(ci.LINUX_PATHS).read_text().splitlines()
HOOK = Path("codex/pre-push").read_text()


class Routing(unittest.TestCase):
    def test_workflow(self):
        self.assertEqual(set(CONFIG["on"]), {"push", "workflow_dispatch"})
        self.assertEqual(PUSH["branches"], ["main"])
        self.assertEqual(set(PUSH), {"branches", "tags"})
        self.assertEqual(CONFIG["permissions"], {"contents": "read"})
        job = CONFIG["jobs"]["plan"]
        self.assertIn("github.repository == 'Bon99yun/pstack-codex'", job["if"])
        self.assertIn("!github.event.deleted", job["if"])
        self.assertIn("github.ref == 'refs/heads/main'", job["if"])
        self.assertIn("github.event_name == 'push' && startsWith(github.ref, 'refs/tags/pstack-codex-v')", job["if"])
        self.assertEqual(job["outputs"]["scope"], "${{ steps.route.outputs.scope }}")
        checkout, route = job["steps"]
        self.assertEqual(checkout["if"], "github.event_name == 'push' && github.ref_type == 'branch'")
        self.assertEqual(checkout["with"], {"fetch-depth": "0", "persist-credentials": "false"})
        self.assertEqual(route["env"]["BEFORE"], "${{ github.event.before }}")
        self.assertEqual(route["id"], "route")
        job = CONFIG["jobs"]["regression"]
        self.assertEqual(job["needs"], "plan")
        self.assertEqual(job["if"], "needs.plan.outputs.scope == 'full'")
        self.assertIn("git merge-base --is-ancestor HEAD refs/remotes/origin/main", WORKFLOW)
        self.assertEqual(job["runs-on"], "ubuntu-22.04")
        self.assertEqual(job["strategy"]["matrix"], {"suite": ["native", "unit", "tools"]})
        self.assertEqual(job["strategy"]["fail-fast"], "false")

    def test_paths(self):
        for name in ["README.md", "codex/README.md", "docs/guide.md", "pstack/docs/guide/01-setup.md"]:
            self.assertEqual(ci.scope([name], PATHS), "docs", name)
        for name in ["codex/guidance.py", "codex/pstack/scripts/pstack_usage.py",
                     "codex/pstack/scripts/pstack_flow.py", "codex/pstack/skills/how/SKILL.md",
                     "pstack/skills/how/SKILL.md", "codex/fixtures/skills.tsv",
                     "codex/pstack/schemas/result.json", "codex/pstack/scripts/update-inputs.json"]:
            self.assertEqual(ci.scope(["README.md", name], PATHS), "feature", name)
        for name in [".github/workflows/pstack-codex.yml", ci.LINUX_PATHS, "codex/ci.sh", "codex/local_ci.py", "codex/mac_ci.py", "codex/pre-push",
                     "codex/ci_review.py", "codex/requirements-ci.txt", ".agents/plugins/marketplace.json", "codex/verify.py",
                     "codex/test_native.py", "codex/fixtures/fake_codex.py", "codex/sources.json",
                     "codex/pstack/.codex-plugin/plugin.json", "codex/pstack/CODEX.md", "codex/pstack/scripts/pstack_git.py",
                     "codex/pstack/scripts/pstack_runners.py", "codex/pstack/scripts/pstack_jobs.py",
                     "codex/pstack/skills/show-me-your-work/scripts/log.sh",
                     "codex/pstack/skills/statechart/scripts/statechart",
                     "pstack/skills/poteto-mode/scripts/bun.lock", "requirements-dev.txt"]:
            self.assertEqual(ci.scope([name, "README.md", "codex/guidance.py"], PATHS), "full", name)
        self.assertEqual(ci.scope(["README.md"], PATHS, full=True), "full")

    def test_tags(self):
        # GitHub's [0-9]+ is a repetition, and a dot is literal. Tags ignore paths.
        for tag in ["pstack-codex-v1.2.3", "pstack-codex-v0.15.51-codex.10", "v1.2.3",
                    "pstack-codex-v", "pstack-codex-v1x2x3", "pstack-codex-v1.2.3-scratch"]:
            matches = any(re.fullmatch(p.replace(".", r"\."), tag) for p in PUSH["tags"])
            self.assertEqual(matches, tag in {"pstack-codex-v1.2.3", "pstack-codex-v0.15.51-codex.10"})


class SourceReview(unittest.TestCase):
    def test_workflow_route_and_failure(self):
        job = CONFIG["jobs"]["regression"]
        review, artifact, required = job["steps"][-3:]
        self.assertEqual(review["if"], "matrix.suite == 'unit'")
        self.assertNotIn("continue-on-error", review)
        self.assertNotIn("continue-on-error", job)
        self.assertEqual(artifact["if"], "always() && steps.source.outcome == 'success' && matrix.suite == 'unit'")
        self.assertEqual(artifact["with"]["retention-days"], "14")
        self.assertEqual(artifact["with"]["path"].splitlines(),
                         ["${{ runner.temp }}/review/*.json", "${{ runner.temp }}/review/*.diff"])
        self.assertEqual(required["if"], "${{ !cancelled() && steps.source.outcome == 'success' }}")
        self.assertEqual(required["run"], 'bash codex/ci.sh "${{ matrix.suite }}"')
        with tempfile.TemporaryDirectory() as tmp:
            python = Path(tmp, "python")
            python.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\nexit 2\n')
            python.chmod(0o700)
            full = ["codex/pstack/scripts/pstack_codex.py", "update", "--checkout", "."]
            for event, ref, expected in [
                ("push", "refs/heads/main", ["codex/ci_review.py"]),
                ("push", "refs/tags/pstack-codex-v0.15.51-codex.19", full),
                ("workflow_dispatch", "refs/heads/main", full),
            ]:
                env = dict(os.environ, GITHUB_EVENT_NAME=event, GITHUB_REF=ref, RUNNER_TEMP=tmp,
                           PATH=tmp + os.pathsep + os.environ["PATH"])
                result = subprocess.run(["bash", "-eo", "pipefail", "-c", review["run"]],
                                        env=env, capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout.splitlines(), ["-B", *expected, "--output", tmp + "/review"])

    def test_official_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            repo = root / "source"
            repo.mkdir()
            git = sync.git
            git(repo, "init", "-q", "--template=", "-b", "main")
            git(repo, "config", "uploadpack.allowFilter", "true")
            git(repo, "config", "uploadpack.allowAnySHA1InWant", "true")
            old = json.loads(sources.LOCK.read_text())
            official = sources.restore(sources.vendor(), old["official"])
            for name, (text, executable) in official.items():
                if name in sources.KIT:
                    continue
                path = repo / "pstack" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
                path.chmod(0o755 if executable else 0o644)
            (repo / "cursor-team-kit").mkdir()
            (repo / "cursor-team-kit/LICENSE").write_text("must not be fetched")
            calls = []

            def local_git(directory, *args, data=b""):
                if args[0] == "fetch":
                    self.assertIn("https://github.com/cursor/plugins.git", args)
                    if data:
                        self.assertIn("--stdin", args)
                        self.assertEqual(set(data.splitlines()), allowed)
                    else:
                        self.assertIn("--filter=blob:none", args)
                        self.assertEqual(args[-1], "refs/heads/main")
                    calls.append(bool(data))
                    args = tuple(repo.as_uri() if a == sync.CURSOR else a for a in args)
                return git(directory, "-c", "protocol.allow=never", "-c", "protocol.file.allow=always",
                           *args, data=data)

            def commit():
                git(repo, "add", "--force", ".")
                git(repo, "-c", "user.name=fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "test")
                return {line.split()[2] for line in git(repo, "ls-tree", "-r", "HEAD:pstack").splitlines()}

            allowed = commit()
            pinned = dict(old["official"], tree=git(repo, "rev-parse", "HEAD:pstack").decode().strip())
            with patch.object(sync, "git", side_effect=local_git), patch("builtins.print"):
                same = ci_review.official(sources.vendor(), pinned)
                self.assertEqual(same, dict(pinned, revision=git(repo, "rev-parse", "HEAD").decode().strip()))
                self.assertEqual(calls, [False])
                for name, code in [("skills/bro/SKILL.md", 0), ("skills/poteto-mode/scripts/worktree-audit.sh", 1)]:
                    with (repo / "pstack" / name).open("a") as f:
                        f.write("\n# Fixture edit\n")
                    allowed = commit()
                    calls.clear()
                    out = root / str(code)
                    self.assertEqual(ci_review.review(out), code)
                    self.assertEqual(calls, [False, True])
                    report = json.loads((out / "report.json").read_text())
                    self.assertEqual(report["remote_scope"], "cursor/plugins main:pstack")
                    self.assertTrue(report["sources"]["official"]["tree_changed"])
                    self.assertEqual(report["status"], "conflict" if code else "changed")
                    if code:
                        self.assertIn(name, str(report["conflicts"]))
                    self.assertIn(name, (out / "official.diff").read_text())
                    self.assertTrue((out / "plugin.diff").is_file())
                    lock = json.loads((out / "sources.json").read_text())
                    current = sources.restore(sources.vendor(), lock["official"])
                    for key in sources.KIT:
                        self.assertEqual(current[key], official[key])
                    for key in ("upstream", "mirror"):
                        self.assertEqual(lock[key], old[key])
                        self.assertEqual((out / (key + ".diff")).read_bytes(), b"")
            failed = root / "failed"
            with patch.object(sync, "git", side_effect=subprocess.TimeoutExpired("private", 1)), patch("builtins.print"):
                self.assertEqual(ci_review.review(failed), 2)
            report = json.loads((failed / "report.json").read_text())
            self.assertEqual((report["status"], report["reason"]), ("failed", "TimeoutExpired"))
            self.assertNotIn("private", str(report))


class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ci work ")
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        ci.git("init", "-q", "--template=", "-b", "main")
        Path("codex").mkdir()
        Path("codex/pre-push").write_text(HOOK)
        Path(ci.LINUX_PATHS).parent.mkdir(parents=True)
        Path(ci.LINUX_PATHS).write_text("\n".join(PATHS) + "\n")
        Path("codex/local_ci.py").write_bytes(Path(ci.__file__).read_bytes())
        Path("README.md").write_text("# Root\n")
        Path("codex/README.md").write_text("# Guide\n")
        Path("codex/old name.sh").touch()
        Path("codex/delete.py").touch()
        self.base = self.commit()

    def commit(self):
        ci.git("add", ".")
        ci.git("-c", "user.name=fixture", "-c", "user.email=test@example.invalid", "commit", "-qm", "test")
        return ci.git("rev-parse", "HEAD")

    def test_multicommit_move_and_delete(self):
        Path("codex/old name.sh").rename("moved.md")
        Path("codex/delete.py").unlink()
        self.commit()
        Path("line\nbreak").touch()
        head = self.commit()
        names = ci.changed(self.base, head)
        self.assertCountEqual(names, ["codex/old name.sh", "moved.md", "codex/delete.py", "line\nbreak"])
        self.assertEqual(ci.scope(names, PATHS), "full")
        self.assertIn("README.md", ci.changed(ci.ZERO, head))

    def test_github_plan(self):
        script = CONFIG["jobs"]["plan"]["steps"][-1]["run"]

        def check(expected, base=self.base, event="push", ref_type="branch"):
            with tempfile.TemporaryDirectory() as tmp:
                output, summary = Path(tmp, "output"), Path(tmp, "summary")
                env = dict(os.environ, BEFORE=base, GITHUB_SHA=ci.git("rev-parse", "HEAD"),
                           GITHUB_EVENT_NAME=event, GITHUB_REF_TYPE=ref_type,
                           GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(summary))
                subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env, check=True)
                self.assertEqual(output.read_text(), f"scope={expected}\n")
                decision = "run" if expected == "full" else "skip"
                self.assertIn(f"({expected}): {decision}", summary.read_text())

        Path("README.md").write_text("# Updated\n")
        self.commit()
        check("docs")
        check("full", base=ci.ZERO)
        check("full", base="f" * 40)
        check("full", event="workflow_dispatch")
        check("full", ref_type="tag")
        Path("codex/guidance.py").touch()
        self.commit()
        check("feature")
        Path("codex/delete.py").unlink()
        self.commit()
        Path("README.md").write_text("# Last commit only touches docs\n")
        self.commit()
        check("full")
        check("docs", base=ci.git("rev-parse", "HEAD^"))
        previous = ci.git("rev-parse", "HEAD")
        with Path(ci.LINUX_PATHS).open("a") as rules:
            rules.write("new-tool/**\n")
        self.commit()
        check("full", base=previous)

    def test_auto(self):
        Path("README.md").write_text("# Root\n[guide](codex/README.md)\n")
        docs = self.commit()
        with patch("builtins.print"), patch.object(ci.sys, "platform", "darwin"), patch.object(ci, "run_suites") as suites, \
                patch.object(ci.sys, "argv", ["ci", "auto", "--base", self.base]):
            ci.main()
            suites.assert_not_called()
            self.assertEqual(Path(".git/pstack-ci-checked").read_text().split(), [self.base, docs, "docs"])
            Path("codex/guidance.py").touch()
            feature = self.commit()
            ci.main()
            suites.assert_called_once_with(feature, "feature")
            Path("codex/ci.sh").touch()
            mixed = self.commit()
            ci.main()
            suites.assert_called_with(mixed, "full")

    def test_failed_or_stale_check(self):
        Path("codex/ci.sh").touch()
        head = self.commit()
        receipt = Path(".git/pstack-ci-checked")
        receipt.write_text(f"{self.base} {head} full\n")
        with patch.object(ci.sys, "platform", "darwin"), patch("builtins.print"), \
                patch.object(ci.sys, "argv", ["ci", "push"]), patch.object(ci, "remote_tip") as tip, \
                patch.object(ci, "run_suites") as run:
            tip.return_value = self.base
            run.side_effect = SystemExit("interrupted")
            with self.assertRaisesRegex(SystemExit, "interrupted"):
                ci.main()
            self.assertFalse(receipt.exists())
            run.assert_called_once_with(head, "full")
            run.side_effect = None
            tip.side_effect = [self.base, head]
            with self.assertRaisesRegex(SystemExit, "Remote changed"):
                ci.main()
            tip.side_effect = None
            receipt.unlink()

            def move(*_):
                Path("another").touch()
                self.commit()

            run.side_effect = move
            with self.assertRaisesRegex(SystemExit, "HEAD changed"):
                ci.main()
            self.assertFalse(receipt.exists())

    def test_gate(self):
        with patch.object(ci.sys, "platform", "darwin"):
            ci.hook(True)
            with self.assertRaises(FileExistsError):
                ci.hook(True)
        gate = Path(".git/hooks/pre-push").resolve()

        def push(lines, remote=ci.REMOTE, url=ci.URL, cwd="."):
            result = subprocess.run([gate, remote, url], input=lines, text=True, cwd=cwd,
                                    capture_output=True, check=False)
            return result.returncode

        head = self.base
        branch = f"HEAD {head} {ci.BRANCH} {ci.ZERO}\n"
        tag = f"HEAD {head} refs/tags/pstack-codex-v0.15.51-codex.10 {ci.ZERO}\n"
        self.assertEqual(push(branch), 1)
        self.assertEqual(push(branch, remote="origin"), 0)
        self.assertEqual(push(branch, url=ci.URL + ".other"), 0)
        self.assertEqual(push(branch, cwd="codex"), 0)
        self.assertEqual(push(branch.replace(ci.BRANCH, "refs/heads/pstack-codex")), 0)
        self.assertEqual(push(f"(delete) {ci.ZERO} {ci.BRANCH} {head}\n"), 0)
        self.assertEqual(push(tag.replace("v0.15.51-codex.10", "vtest")), 0)
        receipt = Path(".git/pstack-ci-checked")
        receipt.write_text(f"{ci.ZERO} {head} feature\n")
        self.assertEqual(push(branch), 0)
        self.assertEqual(push(branch.replace(ci.ZERO, head)), 1)
        self.assertEqual(push(branch + tag), 1)
        receipt.write_text(f"{ci.ZERO} {head} full\n")
        self.assertEqual(push(branch + tag), 0)
        with patch.object(ci.sys, "platform", "darwin"):
            ci.hook(False)
        self.assertFalse(gate.exists())


class Parallel(unittest.TestCase):
    def test_limits(self):
        free = 32 * 1024**3
        self.assertEqual(mac.capacity(12, 95, free, 1, 0, 12), 9)
        self.assertEqual(mac.capacity(12, 5, free, 1, 0, 12), 3)
        self.assertEqual(mac.capacity(12, 95, free, 2, 4, 12), 2)
        self.assertEqual(mac.capacity(12, 95, free, 4, 4, 12), 1)
        self.assertEqual(mac.capacity(12, 95, 1024**3, 1, 0, 12), 1)
        self.assertEqual(mac.capacity(12, 95, free, 1, 0, 3), 3)
        self.assertEqual(mac.capacity(1, 100, free, 1, 0, 12), 1)
        self.assertEqual(mac.capacity(15, 100, free, 1, 3, 99), 12)

    def test_node_partitions(self):
        fixture = self.root / "groups.test.mjs"
        titles = ("live case", "unsound proof", "another case", "A writes the committed chart and report from TLC",
                  "B gives the committed chart and report when TLC runs")
        fixture.write_text(f"import {{test}} from 'node:test'; for(const name of {list(titles)}) test(name, ()=>{{}})")
        for group in ("lean-live", "cli", "corpus"):
            actual = []
            for args in mac.selectors(group):
                output = subprocess.check_output(["node", "--test", "--test-reporter=tap", *args, fixture], text=True)
                self.assertIn("# skipped 0", output)
                actual.extend(re.findall(r"^# Subtest: (.+)$", output, re.MULTILINE))
            self.assertCountEqual(actual, titles)

    def test_partitions(self):
        for suite in ("workflow", "runners", "migration"):
            jobs = list(mac.unit_jobs([suite]))[2:]
            actual = [name for job in jobs for name in job.command[3:]]
            module = __import__("test_" + suite)
            expected = unittest.defaultTestLoader.loadTestsFromModule(module)
            self.assertEqual(len(actual), expected.countTestCases())
            self.assertEqual(len(actual), len(set(actual)))
        with self.assertRaises(SystemExit):
            mac.check_count(mac.Job("node/fixture", []), "# pass 1\n# tests 2\n# skipped 1\n")
        with self.assertRaises(SystemExit):
            mac.check_count(mac.Job("unit/fixture", [], tests=2), "Ran 1 test in 0.01s\n\nOK\n")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.read, self.write = os.pipe()
        self.addCleanup(os.close, self.read)
        self.addCleanup(os.close, self.write)

    def run_jobs(self, jobs):
        with patch.object(mac, "budget", return_value=2), patch("builtins.print"):
            mac.schedule(jobs, self.root, 2, self.read)

    def test_profiles_and_limit(self):
        program = """import os, sys, time
from pathlib import Path
root, name = Path(sys.argv[1]), sys.argv[2]
(root / (name + '.start')).write_text(str(time.monotonic()))
print(*(os.environ[k] for k in ('HOME', 'CODEX_HOME', 'TMPDIR')), sep='\\n')
end = time.monotonic() + 10
while not all((root / (s + '.start')).exists() for s in 'ab'):
    assert time.monotonic() < end
    time.sleep(.01)
(root / (name + '.end')).write_text(str(time.monotonic()))
"""
        self.run_jobs([mac.Job(name, [sys.executable, "-c", program, self.root, name]) for name in "abc"])
        times = {f.name: float(f.read_text()) for f in self.root.glob("*.*")}
        self.assertLess(max(times["a.start"], times["b.start"]), min(times["a.end"], times["b.end"]))
        self.assertGreater(times["c.start"], min(times["a.end"], times["b.end"]))
        paths = [p for name in "abc" for p in (self.root / name / "log").read_text().splitlines()]
        self.assertEqual(len(set(paths)), 9)
        self.assertTrue(all(Path(path).is_relative_to(self.root) for path in paths))

    def test_failure_stops_detached_child(self):
        pid = self.root / "pid"
        sleeper = """import subprocess, sys, time
from pathlib import Path
p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True)
Path(sys.argv[1]).write_text(str(p.pid))
time.sleep(30)
"""
        fail = """import sys, time
from pathlib import Path
end = time.monotonic() + 10
while not Path(sys.argv[1]).exists() and time.monotonic() < end:
    time.sleep(.01)
sys.exit(1)
"""
        with self.assertRaisesRegex(SystemExit, "bad failed"):
            self.run_jobs([mac.Job("long", [sys.executable, "-c", sleeper, pid]),
                           mac.Job("bad", [sys.executable, "-c", fail, pid]),
                           mac.Job("later", ["false"])])
        self.assertFalse(psutil.pid_exists(int(pid.read_text())))
        self.assertFalse((self.root / "later").exists())

    def test_cancelled_before_launch(self):
        os.write(self.write, b"cancel")
        with self.assertRaisesRegex(SystemExit, "cancelled"):
            self.run_jobs([mac.Job("later", ["true"])])
        self.assertFalse((self.root / "later").exists())


if __name__ == "__main__":
    unittest.main()
