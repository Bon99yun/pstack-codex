"""Compare the shipped behavior directly to the official Git objects, not the mirror."""
import json
import re
import sys
import tempfile
import unittest
from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import guidance
import local_ci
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


# ASCII boundaries also catch a version followed directly by a Korean particle.
CLI_VERSION = re.compile(r"\b0\.\d{3}\.\d+\b", re.ASCII)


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

    def test_site_names_no_release(self):
        site = port.HERE.parent / "docs"
        for page in [p for p in site.rglob("*") if p.suffix in {".html", ".md", ".svg"} or p.name == "llms.txt"]:
            self.assertEqual(local_ci.site_versions(page.read_text()), [], page)
        for stale in ('"version": "0.15.51-codex.15",', "<span>v0.15.51</span>", "<dd>In .15, a judge", "since .15.",
                      "<dd>.15는 격리나", "원본과 .13의", "macOS의 CLI 0.177.4에서", "since (.15)", "**.19**",
                      '<meta name="description" content="pstack 0.15.51">'):
            self.assertTrue(local_ci.site_versions(stale), stale)
        for valid in ('<path opacity=".85"/>', "<style>a { opacity: .75 }</style>", "Python 3.9", "about .5 seconds", "http://127.0.0.1:8000"):
            self.assertEqual(local_ci.site_versions(valid), [], valid)

    def test_readmes_date_every_cli_version(self):
        for stale in ("Codex CLI 0.177.4, Node 26.13.1", "- 0.177.4에서 실제로 노출된 호출", "로컬 0.177.4 스키마는", "needs v0.177.4"):
            self.assertEqual(local_ci.undated_cli(stale), ["0.177.4"], stale)
        for valid in ("**0.15.51-codex.19**부터 Codex 0.180.0도 허용", "blob/rust-v0.177.4/codex-rs", "Bun 1.4.5"):
            self.assertEqual(local_ci.undated_cli(valid), [], valid)

    def test_shipped_instructions_name_no_cli_version(self):
        # CODEX.md kept describing only 0.177.4 after .18 and .19 added 0.180.0.
        for page in port.DEST.rglob("*.md"):
            found = CLI_VERSION.search(page.read_text())
            self.assertIsNone(found, f"{page.relative_to(port.DEST)} ties an instruction to a CLI version. Name the exposed tool or "
                                     "field instead and assert it in check_native_child in codex/test_native.py")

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

    def test_every_committing_playbook_is_classified(self):
        # The first deslop release listed seven playbooks by hand and missed these four.
        books = Path("skills/poteto-mode/playbooks")
        for key in ("bug-fix", "feature", "pause-safely", "refactoring"):
            text = (port.SOURCE / books / f"{key}.md").read_text()
            with (patch.object(guidance, "COMMIT_BOOKS", guidance.COMMIT_BOOKS - {key}),
                  self.assertRaisesRegex(ValueError, f"Add {key} to guidance.COMMIT_BOOKS")):
                guidance.adapt(books / f"{key}.md", text, set())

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

    def test_arena_refuses_shared_judge_context(self):
        skill = port.DEST / "skills/arena/SKILL.md"
        phase = skill.read_text().split("## Phase C:")[1].split("## Phase D:")[0]
        for rule in ("list_agents", "do not spawn a judge", "cross-vendor judge skipped",
                     "not a security boundary", "scripts/ballot.py", "scripts/judge.py", "before revealing"):
            self.assertIn(rule, phase)
        self.assertIn("Except for blind reviews", (port.DEST / "CODEX.md").read_text())
        self.assertTrue((skill.parent / "scripts/ballot.py").is_file())

    def test_arena_client_settings_are_mandatory_and_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            port.build(root)
            client = root / "skills/arena/scripts/isolate.py"
            source = client.read_text()
            self.assertEqual(list(verify.distribution_issues(root)), [])
            for change in (source.replace(verify.ARENA_ENV, ""), source + verify.ARENA_ENV,
                           source.replace('CLAUDE_CODE_DISABLE_AUTO_MEMORY="1"', 'CLAUDE_CODE_DISABLE_AUTO_MEMORY="0"'),
                           source + "print(CLAUDE_CODE_TASK_LIST_ID)", source + 'run("claude --print")'):
                client.write_text(change)
                self.assertTrue(list(verify.distribution_issues(root)))
            client.write_text(source)
            (root / "other.py").write_text(verify.ARENA_ENV)
            self.assertEqual(list(verify.distribution_issues(root)), ["unsupported instructions: other.py"])

    def test_macos_requires_signed_client_and_sandbox_checks(self):
        with patch.object(sys, "path", sys.path.copy()):
            sys.path.insert(0, str(port.DEST / "skills/arena/scripts"))
            import isolate

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "installation_id").write_text("a" * 36)
            expected = {"openai": ("codex-cli 0.177.4", "codex-cli 0.180.0"),
                        "anthropic": ("2.1.347 (Claude Code)", "2.1.358 (Claude Code)")}
            for vendor, (name, identifier, team, versions) in isolate.CLIENTS.items():
                self.assertEqual(versions, expected[vendor])
                binary = root / name
                binary.touch()
                login = (b"Logged in using ChatGPT" if vendor == "openai" else
                         b'{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty"}')
                wrong = (b"Logged in using ChatGPT via proxy" if vendor == "openai" else
                         login.replace(b"firstParty", b"thirdParty"))
                with patch.object(sys, "platform", "darwin"), patch.object(isolate, "clean_terminal"), \
                     patch.dict(isolate.os.environ, {"CODEX_HOME": tmp, "USER": "fixture", "LOGNAME": "fixture"}), \
                     patch.object(isolate.shutil, "which", return_value=str(binary)), \
                     patch.object(isolate, "probe") as probe, patch.object(isolate, "checked") as checked:
                    for version in versions:
                        checked.side_effect = [b"", (version + "\n").encode(), login]
                        with isolate.client(vendor) as (cmd, _, actual):
                            self.assertEqual(actual, version)
                            self.assertEqual(cmd[0], "/usr/bin/sandbox-exec")
                            self.assertIn(str(binary), cmd)
                            if vendor == "anthropic":
                                self.assertEqual(cmd[-len(isolate.CLAUDE_FLAGS):], isolate.CLAUDE_FLAGS)
                        signature = checked.call_args_list[-3].args[0]
                        self.assertEqual(signature[:2], ["/usr/bin/codesign", "--verify"])
                        self.assertIn(identifier, signature[2])
                        self.assertIn(team, signature[2])
                        self.assertEqual(checked.call_args_list[-2].args[0][-2:], [str(binary), "--version"])
                        probe.assert_called_once()
                        probe.reset_mock()
                    for unsupported in ("codex-cli 0.179.0", "2.1.354 (Claude Code)", version + "-dev",
                                        version + "\nextra", "999.0.0"):
                        checked.side_effect = [b"", unsupported.encode()]
                        with self.assertRaises(ValueError), isolate.client(vendor):
                            self.fail("unverified release")
                    checked.side_effect = [b"", version.encode(), wrong]
                    with self.assertRaises(ValueError), isolate.client(vendor):
                        self.fail("unverified provider")
                    checked.side_effect = [OSError("signature")]
                    with self.assertRaises(OSError), isolate.client(vendor):
                        self.fail("unsigned client")
                    checked.side_effect = [b"", version.encode()]
                    with patch.object(isolate, "check_empty") as empty, isolate.mac_client(vendor, offline=True) as verified:
                        cmd, options, actual = verified
                        self.assertEqual(actual, version)
                        empty.assert_called_once_with(vendor, cmd, options)
                        self.assertIn(isolate.POLICY + isolate.OFFLINE, cmd)
                        self.assertNotIn(str(root), options["env"].values())
                        self.assertEqual(options["env"]["HOME"], options["env"]["TMPDIR"])
                        self.assertFalse(list(Path(options["env"]["CODEX_HOME"]).iterdir()))
                    self.assertFalse(Path(options["env"]["HOME"]).exists())

    def test_arena_offline_rejects_login_and_status_errors(self):
        with patch.object(sys, "path", sys.path.copy()):
            sys.path.insert(0, str(port.DEST / "skills/arena/scripts"))
            import isolate

        for vendor in isolate.CLIENTS:
            empty = SimpleNamespace(returncode=1, stderr=b"Not logged in\n",
                                    stdout=b'{"loggedIn":false,"authMethod":"none","apiProvider":"firstParty"}')
            with patch.object(isolate.subprocess, "run", return_value=empty):
                isolate.check_empty(vendor, [], {})
                for field, value in (("returncode", 0), ("returncode", 2),
                                     ("stderr", b"Logged in using ChatGPT") if vendor == "openai" else
                                     ("stdout", empty.stdout.replace(b"firstParty", b"thirdParty"))):
                    with patch.object(empty, field, value), self.assertRaises(ValueError):
                        isolate.check_empty(vendor, [], {})

    def test_arena_client_rejects_misrouting_actions_and_shared_access(self):
        with patch.object(sys, "path", sys.path.copy()):
            sys.path.insert(0, str(port.DEST / "skills/arena/scripts"))
            import judge

        def stream(messages):
            return SimpleNamespace(stdin=BytesIO(), stdout=BytesIO(b"".join(judge.encode(m) + b"\n" for m in messages)))

        def item(kind, **data):
            return {"method": "item/completed", "params": {"item": {"type": kind, **data}}}

        first = [item("userMessage", content=[{"type": "text", "text": "public"}]),
                 item("agentMessage", text="checked"), {"method": "rawResponse/completed", "params": {}},
                 {"method": "turn/completed", "params": {"turn": {"status": "completed"}}},
                 {"id": 1, "result": {"thread": {"id": "t", "model": "m", "modelProvider": "openai", "ephemeral": True}}}]
        self.assertEqual(judge.codex_turn(stream(first), "t", "public", "m")[0], "checked")
        for events in (first[1:], [*first[:1], *first], [item("commandExecution"), *first],
                       [{"method": "model/rerouted", "params": {}}, *first],
                       [{"method": "rawResponseItem/completed", "params": {"item": {"type": "function_call"}}}, *first],
                       [*first[:-1], {"id": 1, "result": {"thread": {"id": "t", "model": "m", "modelProvider": "other"}}}]):
            with self.assertRaises(ValueError):
                judge.codex_turn(stream(events), "t", "public", "m")

        def config_event(item):
            return {"method": "rawResponseItem/completed", "params": {"item": item}}
        config = {"type": "configuration_update", "reasoning": {"effort": "low"}}
        with patch.object(sys, "platform", "linux"):
            self.assertEqual(judge.codex_turn(stream([config_event(config), *first]), "t", "public", "m")[0], "checked")
            for wrong in (dict(config, model="other"), dict(config, instructions="private"),
                          dict(config, reasoning={"effort": "medium"})):
                with self.assertRaises(ValueError):
                    judge.codex_turn(stream([config_event(wrong), *first]), "t", "public", "m")
        with patch.object(sys, "platform", "darwin"), self.assertRaises(ValueError):
            judge.codex_turn(stream([config_event(config), *first]), "t", "public", "m")

        model = "claude-opus-5-6"
        init = {"type": "system", "subtype": "init", "session_id": "s", "tools": [], "mcp_servers": [],
                "plugins": [], "permissionMode": "dontAsk", "cwd": str(port.DEST)}
        middle = [{"type": "user", "message": {"content": "public"}},
                  {"type": "assistant", "session_id": "s", "message": {"model": model, "content": [{"type": "text"}]}}]
        result = {"type": "result", "session_id": "s", "subtype": "success", "is_error": False, "num_turns": 1,
                  "modelUsage": {model: {}}, "result": "checked"}

        def run(start, end, version="2.1.358 (Claude Code)"):
            with patch.object(judge, "session", return_value=nullcontext(stream([start, *middle, end]))):
                return judge.anthropic([], {"cwd": port.DEST}, "public", model, version)[0]

        self.assertEqual(run(init, result), "checked")
        privacy, gate, flag = [{"name": name, "path": "builtin", "source": name + "@builtin"}
                               for name in ("cc-plugin-privacy", "cc-plugin-flag-gate", "cc-plugin-flag")]
        for platform in ("linux", "darwin"):
            with patch.object(sys, "platform", platform):
                for version in ("2.1.347 (Claude Code)", "2.1.354 (Claude Code)", "2.1.358 (Claude Code)"):
                    if version == "2.1.354 (Claude Code)" and platform == "darwin":
                        with self.assertRaises(ValueError):
                            run(init, result, version)
                        continue
                    plugins = [privacy] if version == "2.1.347 (Claude Code)" else [privacy, gate, flag]
                    self.assertEqual(run(dict(init, plugins=plugins), result, version), "checked")
                    for plugin in plugins:
                        for wrong in (dict(plugin, source="external"), dict(plugin, path="/other"),
                                      dict(plugin, name="other"), {"name": plugin["name"]}):
                            with self.assertRaises(ValueError):
                                run(dict(init, plugins=[wrong]), result, version)
                    with self.assertRaises(ValueError):
                        run(dict(init, plugins=[privacy, privacy]), result, version)
                with self.assertRaises(ValueError):
                    run(dict(init, plugins=[flag]), result, "2.1.347 (Claude Code)")
                with self.assertRaises(ValueError):
                    run(init, result, "2.1.359 (Claude Code)")
        with patch.object(judge, "session", return_value=nullcontext(stream([init, *middle]))), self.assertRaises(ValueError):
            judge.anthropic([], {"cwd": port.DEST}, "public", model, "2.1.358 (Claude Code)")
        with patch.dict(middle[1]["message"], content=[{"type": "tool_use"}]), self.assertRaises(ValueError):
            run(init, result)
        for change in ({"model": "other"}, {"permissionMode": "default"}, {"tools": ["Read"]}, {"mcp_servers": ["context"]}, {"plugins": [{"name": "other"}]}, {"cwd": "/"}):
            with self.assertRaises(ValueError):
                run({**init, **change}, result)
        for change in ({"is_error": True}, {"session_id": "other"}, {"modelUsage": {"other": {}}}, {"num_turns": 2}):
            with self.assertRaises(ValueError):
                run(init, {**result, **change})

        with tempfile.TemporaryDirectory() as tmp, patch.object(judge.isolate, "command", return_value=["/bin/cat"]):
            root = Path(tmp)
            (root / "tmp").mkdir()
            with self.assertRaises(ValueError):
                judge.isolate.probe([], {}, root)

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
