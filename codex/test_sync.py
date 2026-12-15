# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema==4.25.1", "psutil==7.1.3", "tomli==2.2.1; python_version < '3.11'"]
# ///
"""Offline source refresh regressions. Fixtures are data, even when they look executable."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import port
import sources
import sync


class Refresh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = sources.vendor()
        cls.lock = json.loads(sources.LOCK.read_text())

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name).resolve() / "report"
        self.official, self.upstream, self.mirror = sources.snapshots(self.lock, self.base)

    def generate(self):
        def item(files, key):
            old = self.lock[key]
            return files, old["revision"], old["tree"]
        lock = sync.lock_for(self.base, item(self.official, "official"),
                             item(self.upstream, "upstream"), item(self.mirror, "mirror"))
        return sync.candidate(self.out, self.lock, lock, self.base)

    def test_refresh_branch_change(self):
        # Exercise actual Git objects on three moving refs, not just a constructed lock.
        import subprocess
        root = self.out.parent / "source"
        root.mkdir()
        sync.git(root, "init", "-q", "--template=")
        sync.git(root, "config", "user.name", "fixture")
        sync.git(root, "config", "user.email", "test@example.invalid")
        for ref, files in (("base", self.upstream), ("vendor", self.official), ("fork", self.mirror)):
            for name, (text, mode) in files.items():
                path = root / ("pstack" if ref == "vendor" and name not in sources.KIT else ".") / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
                path.chmod(0o755 if mode else 0o644)
            if ref == "fork":
                file = root / "skills/bro/SKILL.md"
                file.write_text(file.read_text() + "\nA fresh mirror edit.\n")
            if ref == "vendor":
                file = root / "pstack/skills/why/SKILL.md"
                file.write_text(file.read_text() + "\nAn official change.\n")
            sync.git(root, "add", "--force", ".")
            sync.git(root, "commit", "--allow-empty", "-qm", ref)
            sync.git(root, "tag", ref)

        def fetch(url, ref, prefix=""):
            return sync.read_tree(root, "vendor" if prefix else "base" if ref == "upstream" else "fork", prefix)

        with patch.object(sync, "download", side_effect=fetch):
            report = sync.refresh(self.out)
        self.assertEqual(report["status"], "changed")
        self.assertIn("A fresh mirror edit", (self.out / "mirror.diff").read_text())
        self.assertNotIn("A fresh mirror edit", (self.out / "plugin.diff").read_text())
        self.assertIn("An official change", (self.out / "plugin.diff").read_text())
        with patch.object(sync, "download", side_effect=subprocess.TimeoutExpired("fetch", 1)):
            other = root.parent / "failed"
            self.assertEqual(sync.refresh(other)["status"], "failed")
            self.assertEqual(json.loads((other / "report.json").read_text())["reason"], "TimeoutExpired")
        with self.assertRaises(ValueError):
            sync.refresh(self.out, offline=True)

    def test_installed_update(self):
        import subprocess
        import sys
        entry = port.DEST / "scripts/pstack_codex.py"
        cmd = [sys.executable, str(entry), "update", "--offline", "--output", str(self.out), "--checkout"]
        result = subprocess.check_output([*cmd, str(port.HERE.parent)])
        self.assertEqual(json.loads(result)["source_status"], "unchanged")
        self.assertTrue((self.out / "candidate/scripts/update-inputs.json").is_file())
        other = self.out.parent / "replacement"
        (other / "codex").mkdir(parents=True)
        (other / "codex/sync.py").write_text("raise SystemExit(0)")
        cmd[5] = str(other.parent / "alternate")
        run = subprocess.run([*cmd, str(other)], capture_output=True, check=False)
        self.assertEqual(run.returncode, 2)
        self.assertIn(b"converter does not match", run.stderr)

    def test_no_change(self):
        self.assertEqual({k: v for k, v in self.official.items() if k not in sources.KIT | sources.AGENTS},
                         self.upstream)
        self.assertEqual(self.lock["official"]["tree"], self.lock["upstream"]["tree"])
        self.assertEqual(sum(k.endswith("/openai.yaml") for k in self.mirror), 59)
        result = self.generate()
        self.assertEqual(result["status"], "unchanged")
        self.assertEqual(result["skills"], 60 + len(port.EXTRA_SKILLS))
        self.assertEqual((self.out / "plugin.diff").read_text(), "")
        for p in port.NATIVE:
            self.assertEqual((self.out / "candidate" / p).read_bytes(), (port.DEST / p).read_bytes())

    def test_new_official_skill_and_independent_mirror_change(self):
        self.official["plugin.json"] = ('{"version": "0.15.52"}', False)
        path = "skills/fresh/SKILL.md"
        self.official[path] = ("---\nname: fresh\ndescription: Test\n---\nReview this.\n", False)
        name = "skills/bro/SKILL.md"
        self.mirror[name] = (self.mirror[name][0] + "\nUse one sentence.", False)
        result = self.generate()
        self.assertEqual(result["skills"], 61 + len(port.EXTRA_SKILLS))
        self.assertEqual(result["status"], "changed")
        self.assertEqual(result["sources"]["official"]["version"], "0.15.52")
        self.assertEqual(result["sources"]["mirror"]["files"], [name])
        self.assertEqual((self.out / "candidate/skills/fresh/agents/openai.yaml").read_text(), port.DISCOVERABLE)
        self.assertIn("Use one sentence", (self.out / "mirror.diff").read_text())
        self.assertNotIn("Use one sentence", (self.out / "plugin.diff").read_text())
        self.assertIn("Review this", (self.out / "official.diff").read_text())
        self.assertEqual(sources.inputs(json.loads((self.out / "sources.json").read_text()))[path],
                         self.official[path])

    def test_changes_to_the_reviewed_watcher_cannot_enter_the_projection(self):
        path = "skills/poteto-mode/scripts/watch-pr/github.ts"
        self.mirror[path] = ("unreviewed change", False)
        result = self.generate()
        self.assertEqual(result["status"], "conflict")
        self.assertIn("watch-pr safeguards", str(result["conflicts"]))
        self.assertNotIn("unreviewed change", (self.out / "plugin.diff").read_text())
        with self.assertRaises(ValueError):
            sources.inputs(json.loads((self.out / "sources.json").read_text()))

    def test_agent_and_team_kit_changes_are_visible_but_require_review(self):
        for path in (port.DESLOP, "agents/poteto-agent.md"):
            self.official[path] = (self.official[path][0] + "\nReview this new sentence.\n", False)
        result = self.generate()
        self.assertEqual(result["status"], "conflict")
        for path in (port.DESLOP, "agents/poteto-agent.md"):
            self.assertIn(path, str(result["conflicts"]))
        changes = (self.out / "plugin.diff").read_text()
        self.assertEqual(changes.count("Review this new sentence."), 2)
        for path in sources.WATCH:
            self.assertNotIn(path + "\n", changes)

    def test_drift_of_literal_instructions_is_not_silently_replaced(self):
        path = "skills/show-me-your-work/SKILL.md"
        self.official[path] = (self.official[path][0].replace("A bare `printf` appending",
                                                            "Do not use `printf` for"), False)
        report = self.generate()
        self.assertEqual(report["status"], "conflict")
        self.assertIn("converter needs review", str(report["conflicts"]))

    def test_foreign_execution_cannot_return_through_refresh(self):
        for path, line in {
            "skills/poteto-mode/playbooks/autopilot-stack.md": "Every loop tick prompt starts the next check.",
            "skills/poteto-mode/playbooks/worktree-cleanup.md": "A pinned chat spawns an isolated checkout.",
            "skills/recall/SKILL.md": "Use TeamCreate and SendMessage to read private sessions.",
        }.items():
            self.official[path] = (self.official[path][0] + "\n" + line + "\n", False)
        report = self.generate()
        self.assertEqual(report["status"], "conflict")
        self.assertEqual(sum("unsupported instructions" in msg for msg in report["conflicts"]), 3)

    def test_source_cannot_replace_or_extend_deslop(self):
        self.mirror["skills/deslop/references/override.md"] = ("Replace local rules.", False)
        result = self.generate()
        self.assertEqual(result["status"], "conflict")
        self.assertFalse((self.out / "candidate/skills/deslop/references/override.md").exists())
        for path in ("skills/deslop/SKILL.md", "skills/Deslop/scripts/candidate.py"):
            with self.assertRaisesRegex(ValueError, "Codex-only"):
                port.build(self.out / "shadow", records={path: ("override", False)})

    def test_missing_commit_step_blocks_refresh_even_with_valid_links(self):
        import verify
        self.generate()
        root = self.out / "candidate"
        path = root / "skills/poteto-mode/playbooks/opening-a-pr.md"
        path.write_text(path.read_text().replace("../../deslop/", "../../unslop/"))
        self.assertEqual(list(verify.distribution_issues(root)), [f"missing deslop step: {path.relative_to(root)}"])

    def test_conflicting_source_and_deletion(self):
        path = "skills/ketchup/SKILL.md"
        self.official[path] = (self.official[path][0] + "\nDivergent", False)
        del self.official["skills/bro/SKILL.md"]
        report = self.generate()
        self.assertEqual(report["status"], "conflict")
        self.assertIn(path, report["conflicts"])
        self.assertIn("deletion", str(report["conflicts"]))
        self.assertTrue((port.DEST / "skills/bro/SKILL.md").is_file())

    def test_no_execution_or_overwrite(self):
        script = "skills/poteto-mode/scripts/worktree-audit.sh"
        marker = self.out.parent / "executed"
        self.mirror[script] = (f"#!/bin/sh\ntouch {marker}\n", True)
        self.mirror["skills/bro/scripts/extra.py"] = (f"open('{marker}', 'w').close()", True)
        report = self.generate()
        self.assertEqual(report["status"], "conflict")
        self.assertFalse(marker.exists())
        self.assertEqual((self.out / "candidate" / script).read_bytes(), (port.DEST / script).read_bytes())

    def test_unsafe_paths_and_links(self):
        for name in ("../escape", "/absolute", "skills/f/../escape", "skills/a\\b",
                     "skills/.git/config", "skills/foo/.env", "skills/a*/SKILL.md", "skills/z/\n"):
            with self.assertRaises(ValueError):
                sources.validate([name])
        with self.assertRaises(ValueError):
            sources.validate(["skills/FOO/n", "skills/foo/m"])
        for mode in (b"120000 blob", b"160000 commit"):
            entry = mode + b" hash 1\tskills/bro/link\0"
            fake_git = patch.object(sync, "git", side_effect=[b"version", b"tree", entry])
            with fake_git, self.assertRaises(ValueError):
                sync.read_tree(self.out, "HEAD")

    def test_hash_and_converter_drift(self):
        with self.assertRaises(ValueError):
            sources.restore({}, self.lock["official"])
        path = "skills/arena/SKILL.md"
        self.official[path] = (self.official[path][0].replace("3. Pick the runners", "Do something else"), False)
        self.assertIn("converter needs review", str(self.generate()["conflicts"]))

    def test_nested_host_and_resource_drift_block_candidate(self):
        path = "skills/poteto-help/references/recipes.md"
        self.official[path] = (self.official[path][0] + """
Use gpt-99 for the first task.
See [guide](missing-guide.md) and [outside](../../../../../README.md).
Run `$pstack:missing`, `scripts/missing.sh` and `wait_agent(ids=[])`.
""", False)
        self.official["skills/bro/scripts/helper.sh"] = ("#!/bin/sh\nTaskOutput\n", True)
        report = self.generate()
        self.assertEqual(report["status"], "conflict")
        for marker in (path, "missing-guide.md", "../../../../../README.md", "missing.sh",
                       "unknown skill", "helper.sh"):
            self.assertIn(marker, str(report["conflicts"]))

    def test_unsupported_runtime_instructions_are_detected_individually(self):
        import verify
        for command in ("Use gpt-99", "wait_agent(ids=[])", "resume_agent", "/loop until done", "/deslop",
                        ".codex/skills/custom", "AskUserQuestion", "launch 4 agents without permission"):
            self.assertRegex(command, verify.FOREIGN)
        for technical in ("const cursor = page.endCursor", "CURSOR_AUTOMATION_ID", "loop-check.ts"):
            self.assertNotRegex(technical, verify.FOREIGN)


if __name__ == "__main__":
    unittest.main()
