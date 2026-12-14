"""Exercise the real workflow filters, Git ranges and local push gate without a remote."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import local_ci as ci
import yaml

WORKFLOW = Path(ci.WORKFLOW).read_text()
CONFIG = yaml.load(WORKFLOW, Loader=yaml.BaseLoader)
PUSH = CONFIG["on"]["push"]
PATHS = ci.linux_paths(WORKFLOW)
HOOK = Path("codex/pre-push").read_text()


class Routing(unittest.TestCase):
    def test_workflow(self):
        self.assertEqual(set(CONFIG["on"]), {"push", "workflow_dispatch"})
        self.assertEqual(PUSH["branches"], ["pstack-codex"])
        self.assertEqual(PUSH["paths"], PATHS)
        self.assertEqual(CONFIG["permissions"], {"contents": "read"})
        job = CONFIG["jobs"]["regression"]
        self.assertIn("github.repository == 'Bon99yun/pstack-codex'", job["if"])
        self.assertIn("!github.event.deleted", job["if"])
        self.assertIn("refs/tags/pstack-codex-v", job["if"])
        self.assertEqual(job["runs-on"], "ubuntu-22.04")
        self.assertEqual(job["strategy"]["matrix"], {"suite": ["native", "unit", "tools"]})
        self.assertEqual(job["strategy"]["fail-fast"], "false")

    def test_paths(self):
        for name in ["README.md", "codex/README.md", "docs/guide.md", "pstack/docs/guide/01-setup.md"]:
            self.assertEqual(ci.scope([name], PATHS), "docs", name)
        for name in ["codex/guidance.py", "codex/pstack/scripts/pstack_usage.py",
                     "codex/pstack/scripts/pstack_flow.py", "codex/pstack/skills/how/SKILL.md",
                     "pstack/skills/how/SKILL.md", "codex/pstack/CODEX.md", "codex/fixtures/skills.tsv",
                     "codex/pstack/schemas/result.json", "codex/pstack/scripts/update-inputs.json"]:
            self.assertEqual(ci.scope(["README.md", name], PATHS), "feature", name)
        for name in [ci.WORKFLOW, "codex/ci.sh", "codex/local_ci.py", "codex/pre-push",
                     "codex/requirements-ci.txt", ".agents/plugins/marketplace.json", "codex/verify.py",
                     "codex/test_native.py", "codex/fixtures/fake_codex.py", "codex/sources.json",
                     "codex/pstack/.codex-plugin/plugin.json", "codex/pstack/scripts/pstack_git.py",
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


class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="ci work ")
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        ci.git("init", "-q", "--template=", "-b", "pstack-codex")
        Path("codex").mkdir()
        Path("codex/pre-push").write_text(HOOK)
        Path(ci.WORKFLOW).parent.mkdir(parents=True)
        Path(ci.WORKFLOW).write_text(WORKFLOW)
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
        self.assertEqual(push(branch.replace(ci.BRANCH, "refs/heads/main")), 0)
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


if __name__ == "__main__":
    unittest.main()
