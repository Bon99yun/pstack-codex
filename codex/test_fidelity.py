"""Compare the shipped behavior directly to the official Git objects, not the mirror."""
import json
import re
import tempfile
import unittest
from pathlib import Path

import guidance
import port
import sources
import sync
import verify


def body(path, text):
    if path.endswith("/SKILL.md"):
        _, text = port.header_and_body(text)
        # Strip only the two reviewed Codex boundaries, never an arbitrary preamble.
        prefix = port.RULE
        if path != "skills/deslop/SKILL.md":
            prefix += "\n\n" + guidance.COMMIT
        text = text.strip().removeprefix(prefix + "\n\n")
    return text.strip()


def structure(text):
    prose = re.sub(r"(?ms)^```.*?^```\s*$", "", text)
    return re.findall(r"(?m)^(?:#+ .+|\d+\. |\*\*Reply:\*\*)", prose)


class Fidelity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lock = json.loads(sources.LOCK.read_text())
        cls.original, revision, tree = sync.read_tree(port.HERE.parent, lock["official"]["revision"], "pstack")
        assert revision == lock["official"]["revision"] and tree == lock["official"]["tree"]
        cls.files = sources.inputs()
        cls.skills = {name.split("/")[1] for name in cls.original
                      if name.startswith("skills/") and name.endswith("/SKILL.md")}

    def test_only_reviewed_watcher_overlay(self):
        self.assertEqual(self.original.keys(), self.files.keys())
        self.assertEqual({p for p in self.original if self.original[p] != self.files[p]}, sources.WATCH)
        self.assertEqual(sources.checksum(self.original), json.loads(sources.LOCK.read_text())["official"]["sha256"])
        self.assertEqual(self.skills | {"deslop"}, verify.SKILLS)
        self.assertEqual(len(self.skills), 60)

    def test_plugin_identity_and_resources(self):
        source = json.loads(self.original["plugin.json"][0])
        manifest = json.loads((port.DEST / ".codex-plugin/plugin.json").read_text())
        for key in ("name", "license", "keywords"):
            self.assertEqual(manifest[key], source[key])
        self.assertTrue(manifest["description"].startswith(source["description"]))
        self.assertIn(source["author"]["name"], manifest["description"])
        self.assertTrue(manifest["version"].startswith(source["version"] + "-codex."))
        self.assertEqual(manifest["skills"], "./skills/")
        table = "skills/show-me-your-work/references/decision-log-template.tsv"
        self.assertEqual((port.DEST / table).read_bytes(), self.original[table][0].encode())
        self.assertEqual((port.DEST / "skills/deslop/LICENSE").read_bytes(),
                         self.original["cursor-team-kit/LICENSE"][0].encode())

    def test_skill_metadata_and_invocation(self):
        disabled = set()
        for name in verify.SKILLS:
            path = f"skills/{name}/SKILL.md"
            header, _ = port.header_and_body(self.original[port.DESLOP if name == "deslop" else path][0])
            installed, _ = port.header_and_body((port.DEST / path).read_text())
            with self.subTest(name=name):
                flag = "disable-model-invocation: true" in header
                if flag:
                    disabled.add(name)
                policy = (port.DEST / path).parent.joinpath("agents/openai.yaml").read_text()
                self.assertIn(f"allow_implicit_invocation: {str(not flag).lower()}\n", policy)
                self.assertNotIn("disable-model-invocation:", installed)
                expected = header.replace("\ndisable-model-invocation: true", "")
                if name == "setup-pstack":
                    expected = expected.replace("writes an always-applied rule", "offers a project rule")
                if name == "automate-me":
                    expected = expected.replace("via create-skill + unslop", "via skill-creator + unslop")
                self.assertEqual(installed.replace("$pstack:", "/"), expected)
        self.assertEqual(verify.SKILLS - disabled, {"setup-pstack", "deslop"})

    def test_all_sections_steps_and_output_contracts(self):
        counts = {"skills": 0, "playbooks": 0, "references": 0}
        reviewed = set()
        for source, (original, _) in self.original.items():
            if not source.endswith(".md") or "test" in Path(source).parts:
                continue
            path = port.BRIEFS.get(source, source)
            if source == port.DESLOP:
                path = "skills/deslop/SKILL.md"
            if source in port.BRIEFS:
                original = port.header_and_body(original)[1]
            original = body(path, original)
            actual = body(path, (port.DEST / path).read_text())
            counts["skills" if path.endswith("/SKILL.md") else
                   "playbooks" if "/playbooks/" in path else "references"] += 1
            with self.subTest(path=path):
                if source == port.DESLOP:
                    actual = actual.removesuffix((port.HERE / "deslop.md").read_text().strip()).rstrip()
                if path in {"skills/setup-pstack/SKILL.md", "skills/poteto-help/SKILL.md"}:
                    actual = actual.removesuffix(guidance.TOOLS).rstrip()
                actual = actual.replace("$pstack:", "/")
                self.assertEqual(structure(original), structure(actual))
                if path in guidance.EDITS:
                    reviewed.add(path)
                    for before, after in guidance.EDITS[path]:
                        self.assertEqual(original.count(before), 1)
                        original = original.replace(before, after)
                # Only documented mechanical changes can remain after the
                # file-specific literal edits and the call namespace.
                if "/feature-map-example/" in path:
                    actual = actual.removeprefix(guidance.EXAMPLE)
                if "/playbooks/" in path:
                    actual = actual.replace("\n\n" + guidance.BOOK_COMMIT + "\n", "\n", 1)
                    actual = re.sub(r"\[([\w-]+\.md)\]\(\1\)", r"`playbooks/\1`", actual)
                    original = original.replace(" (default `claude-opus-5-5-xhigh-fast`)",
                                                " (inherit unless configured and allowed)")
                if path == "skills/poteto-mode/SKILL.md":
                    actual = re.sub(r"\[([^\]\n]+)\]\((?:\.\./principle-[\w-]+/SKILL\.md|playbooks/[\w-]+\.md)\)",
                                    r"\1", actual)
                original = (original.replace(".cursor/skills/", ".agents/skills/")
                            .replace("a todolist", "a checklist (use `update_plan` when available)")
                            .replace("the todolist", "the checklist")
                            .replace("Prefer AskQuestion", "Prefer the host's structured question tool when available"))
                self.assertEqual(original, actual)
                if "**Reply:**" in original:
                    self.assertEqual(original.split("**Reply:**")[-1].strip(),
                                     actual.split("**Reply:**")[-1].strip())
        self.assertEqual(reviewed, guidance.EDITS.keys())
        self.assertEqual(counts, {"skills": 61, "playbooks": 22, "references": 11})

    def test_principles_and_teaching_are_verbatim(self):
        names = {name for name in self.skills if name.startswith("principle-")}
        self.assertEqual(len(names), 24)
        for name in names | {"teach", "technical-writing", "unslop", "blast-radius", "why"}:
            path = f"skills/{name}/SKILL.md"
            self.assertEqual(body(path, self.original[path][0]), body(path, (port.DEST / path).read_text()), name)

    def test_independent_lanes_and_exit_conditions(self):
        directory = port.DEST / "skills/poteto-mode"
        checks = {
            "feature": ("Delegate implementation", "Mandatory: no skip-with-reason escape", "cross-judge"),
            "bug-fix": ("Delegate investigation", "Binary-search", "failing repro lands before the fix"),
            "hillclimb": ("Delegate the attempts", "parallel subagents", "past noise", "One commit per accepted fix"),
            "eval": ("k >= 2", "blinded judge", "intention-to-treat", "swap A/B order", "Never a model name"),
            "autonomous-run": ("watcher subagent", "A plateau is not a stop", "each iteration"),
            "autopilot-full": ("one owner per PR", "independent verifiers", "countersign", "zero-writes"),
            "autopilot-stack": ("do not merge", "stop at verified", "patch-id"),
            "babysit": ("`drive`", "`threads-only`", "`check`", "Never rebase", "never authorizes merging"),
            "shipping": ("did not write the code", "contiguous verified run", "patch-id", "Stop at the ceiling"),
            "pause-safely": ("Start nothing new", "Confirm termination", "Never commit a failing candidate"),
            "worktree-cleanup": ("Unknown activity means hold", "Never force removal"),
        }
        for name, checks_for_book in checks.items():
            text = (directory / "playbooks" / (name + ".md")).read_text()
            for item in checks_for_book:
                self.assertIn(item.lower(), text.lower(), name)
        for name, required in {
            "swarm": ("before waiting", "first pass", "rank all", "best-of", "second miss", "gap does not count"),
            "arena": ("Candidates only see the task", "at least two runners", "another vendor",
                      "cross-vendor judge skipped", "Disagreement", "Fold each graft", "Phase F"),
            "interrogate": ("Do not apply fixes", "Skip arena Phases C, D, and E", "**Dropped**"),
            "no-comments": ("Comment Sicko", "MUST KILL", "Reject a second"),
            "show-me-your-work": ("Self-review is not a substitute", "Attention", "reviewed by"),
            "recall": ("one investigator subagent per source", "At most 5 bullets"),
        }.items():
            text = (port.DEST / "skills" / name / "SKILL.md").read_text()
            for item in required:
                self.assertIn(item, text, name)

    def test_rebuild_twice_and_detect_policy_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            one, two = Path(tmp) / "one", Path(tmp) / "two"
            port.build(one)
            port.build(two)
            self.assertEqual(sync.distribution(one), sync.distribution(two))
            self.assertEqual(sync.distribution(one), sync.distribution(port.DEST))
            (two / "skills/swarm/agents/openai.yaml").write_text(port.DISCOVERABLE)
            (two / "skills/deslop/agents/openai.yaml").write_text(port.POLICY)
            changes = list(verify.distribution_issues(two))
            self.assertEqual(len(changes), 2)
            self.assertTrue(all("invocation policy" in change for change in changes))

    def test_native_lifecycle_and_evidence(self):
        skills = port.DEST / "skills"
        books = skills / "poteto-mode/playbooks"
        expectations = {
            port.DEST / "CODEX.md": ("duration_ms", "does not schedule a prompt", "cannot restart an idle parent"),
            skills / "poteto-mode/SKILL.md": ("followup_task", "listed and idle", "Fresh subagents"),
            books / "autonomous-run.md": ("watcher subagent", "parent turn active", "wait_agent", "monitor directly"),
            books / "autopilot-full.md": ("task_name", "list_agents", "active writers", "verify the stop"),
            books / "autopilot-stack.md": ("every wake or handoff", "no-merge rule"),
            books / "feature.md": ("independent review", "hold the verdict"),
            books / "pause-safely.md": ("termination of their turns", "explicit pause", "no write access"),
            books / "worktree-cleanup.md": ("authorized activity records", "does not establish inactivity"),
            skills / "recall/SKILL.md": ("only on approved files", "stable source reference", "supplied ID"),
            skills / "show-me-your-work/SKILL.md": ("authorized, redacted trail", "missing coverage"),
        }
        for path, phrases in expectations.items():
            text = path.read_text()
            for phrase in phrases:
                self.assertIn(phrase, text, path)
        setup = (skills / "setup-pstack/SKILL.md").read_text()
        for name in ("create-verification-skill", "create-formal-verification-skill"):
            self.assertIn(f"[`$pstack:{name}`](../{name}/SKILL.md)", setup)

    def test_host_boundaries_in_refresh_and_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            port.build(root)
            mutations = {
                "agents/extra.toml": "developer_instructions = 'Task(subagent_type=helper)'",
                "scripts/entry.sh": 'exec claude --print "$1"',
                "scripts/prompt.py": 'prompt = "Use TeamCreate, SendMessage and TaskStop"',
                "skills/a/worker.md": "Run $CLAUDE_PLUGIN_ROOT/scripts/check",
                "skills/b/playbooks/resume.md": "Every loop tick prompt names this file.",
                "skills/c/references/agents.md": "A pinned chat spawns the workers.",
            }
            for name, text in mutations.items():
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_text(text)
            self.assertCountEqual(verify.distribution_issues(root),
                                  [f"unsupported instructions: {name}" for name in mutations])
        for fragment in ("Task(message)", "Agent(prompt)", "TeamDelete", "TaskOutput", "AskUserQuestion",
                         "TodoWrite", "run_in_background", "SendMessage", "TaskStop", "wait_agent(ids=[a])",
                         "can probe it if the parent dies", "resolves wherever pstack is installed"):
            self.assertRegex(fragment, verify.FOREIGN)
        for fragment in ("PreToolUse", "PostToolUse", "SubagentStart", "UserPromptSubmit", "cursor_automation_id",
                         "collaboration.send_message", "wait_agent({timeout_ms:10000})", "file.read()"):
            self.assertNotRegex(fragment, verify.FOREIGN)


if __name__ == "__main__":
    unittest.main()
