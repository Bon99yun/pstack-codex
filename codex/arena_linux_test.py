"""Run with python3 -I -B. Requires the pinned Linux clients; never contacts a provider."""
import base64
import json
import os
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import termios
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent / "pstack/skills/arena/scripts"
sys.path.insert(0, str(SCRIPTS))
import judge
import linux_guard

MODELS = {"openai": "gpt-6.2-sol", "anthropic": "claude-opus-5-6"}


def fixture_login(home):
    def segment(data):
        return base64.urlsafe_b64encode(judge.encode(data)).decode().rstrip("=")
    jwt = segment({"alg": "none"}) + "." + segment({"sub": "fixture", "exp": 4000000000,
                  "https://api.openai.com/auth": {"chatgpt_account_id": "fixture"}}) + ".fixture"
    profiles = {
        ".codex": ("auth.json", {"auth_mode": "chatgpt", "tokens": {"id_token": jwt, "access_token": jwt,
                                 "refresh_token": "fixture", "account_id": "fixture"}}),
        ".claude": (".credentials.json", {"claudeAiOauth": {"accessToken": "fixture", "refreshToken": "fixture",
                   "expiresAt": 4000000000000, "scopes": ["user:inference", "user:profile"], "subscriptionType": "pro"}}),
    }
    for folder, (name, data) in profiles.items():
        (home / folder).mkdir()
        (home / folder / name).write_bytes(judge.encode(data))


def broker(vendor, failure, model):
    real_session = judge.session

    def offline_turn(cmd, options):
        assert cmd[0] == "/usr/bin/bwrap" and "--seccomp" in cmd and "--share-net" in cmd
        assert all(x in cmd for x in (["--stdio", "--disable"] if vendor == "openai" else ["--tools", "--safe-mode"]))
        cmd = cmd.copy()
        cmd.remove("--share-net")
        split = cmd.index("--")
        assert cmd[split - 2:split] == ["--remount-ro", "/"]
        fixture = Path(__file__).resolve().parent / "fixtures/arena_http.py"
        cmd[split - 2:split - 2] = ["--ro-bind", "/usr", "/usr", "--ro-bind", str(fixture), "/fixture.py"]
        split = cmd.index("--") + 1
        cmd[split:split] = ["/usr/bin/python3", "-I", "-B", "/fixture.py", vendor, model]
        return real_session(cmd, options)

    sys.argv = ["judge.py", "--send-to", vendor, "--model", model]
    # Even a direct invocation of this test helper uses freshly generated
    # fixture credentials; ambient HOME and CODEX_HOME are never consulted.
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        fixture_login(home)
        if failure == "login":
            (home / ".claude" / ".credentials.json").write_text("{}")
        env = {"HOME": tmp, "CODEX_HOME": str(home / ".codex")}
        with patch.dict(os.environ, env), patch.object(judge, "session", offline_turn):
            try:
                judge.main()
            except (ValueError, OSError, subprocess.SubprocessError):
                sys.exit(2)


class LinuxArena(unittest.TestCase):
    def test_native_preflight(self):
        for vendor in MODELS:
            judge.isolate.offline_check(vendor)
        with linux_guard.sandbox("codex", None) as (build, _):
            cmd, opts = build(False)
            with patch.object(judge, "codex_turn", return_value="ready") as turn:
                self.assertEqual(judge.openai(cmd, opts, "unsent", MODELS["openai"]), "ready")
                turn.assert_called_once()
        with linux_guard.sandbox("claude", None) as (build, version):
            cmd, opts = build(False)
            judge.isolate.claude_environment(opts["env"], "/tmp")
            events = []
            read = judge.event

            def observe(proc):
                msg = read(proc)
                events.append(msg)
                return msg

            with patch.object(judge, "event", observe), self.assertRaises(ValueError):
                judge.anthropic(cmd + judge.isolate.CLAUDE_FLAGS, opts, "Offline fixture", MODELS["anthropic"], version)
            init = next(m for m in events if m.get("subtype") == "init")
            self.assertEqual((init["tools"], init["mcp_servers"], init["permissionMode"]), ([], [], "dontAsk"))
            self.assertTrue(any(m["type"] == "assistant" and m.get("is_error") for m in events)
                            or any(m["type"] == "result" and m["is_error"] for m in events))

    def test_reject_substitution_and_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, releases in linux_guard.RELEASES.items():
                fake = Path(tmp) / name
                shutil.copy2("/usr/bin/true", fake)
                for size in releases:
                    os.truncate(fake, size)
                    with patch.dict(os.environ, {"PATH": tmp}), self.assertRaises(ValueError), linux_guard.sandbox(name, None):
                        self.fail(f"substituted {name} of size {size} ran")
            link = Path(tmp) / "auth.json"
            link.symlink_to(fake)
            with self.assertRaises(ValueError), linux_guard.sandbox("codex", link):
                self.fail("symlinked credential mounted")

    def test_readonly_mounts_and_cleanup_after_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            fixture_login(home)
            hidden = home / "private-history"
            hidden.write_text("synthetic")
            login = home / ".claude" / ".credentials.json"
            before = login.stat().st_mtime_ns
            with self.assertRaisesRegex(ValueError, "fixture end"), linux_guard.sandbox("claude", login) as (build, _):
                def probe(tool, *args):
                    cmd, opts = build(False)
                    split = cmd.index("--")
                    cmd[split - 2:split - 2] = ["--ro-bind", "/usr/bin/" + tool, "/probe"]
                    cmd[-1] = "/probe"
                    return subprocess.run([*cmd, *args], **opts, capture_output=True, stdin=subprocess.DEVNULL,
                                          timeout=5, check=False)

                cmd, opts = build(False)
                scratch = Path(cmd[cmd.index("--bind") + 1])
                work = opts["cwd"]
                self.assertEqual(probe("touch", "/tmp/writable").returncode, 0)
                self.assertTrue((scratch / "writable").exists())
                self.assertEqual(probe("cat", "/tmp/home/.claude/.credentials.json").stdout, login.read_bytes())
                for path in (str(hidden), "/proc/self/mountinfo", "/proc/1/environ"):
                    blocked = probe("cat", path)
                    self.assertNotEqual(blocked.returncode, 0)
                    self.assertFalse(blocked.stdout)
                for path in ("/tmp/home/.claude/.credentials.json", str(work / "write")):
                    self.assertNotEqual(probe("touch", path).returncode, 0)
                raise ValueError("fixture end")
            self.assertEqual(login.stat().st_mtime_ns, before)
            self.assertFalse(scratch.exists())
            self.assertFalse(work.parent.exists())

    def exercise(self, vendor, failure=None, file_input=False):
        model = MODELS[vendor]
        if vendor == "anthropic" and judge.isolate.offline_check(vendor) == "2.1.347 (Claude Code)":
            model = "claude-sonnet-5-5"
        parent = "openai" if vendor == "anthropic" else "anthropic"
        entries = [{"artifact": src, "private": {"vendor": parent, "session": f"PRIVATE-{i}"}}
                   for i, src in enumerate(("x + 1", "1 + x"))]
        frame = {"task": "Increment x.", "tokens": ["x", "1"], "rubric": ["Correct", "Exact", "Simple"],
                 "parent": parent, "judge": vendor, "entries": entries}
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            path = os.environ["PATH"]
            if failure == "binary":
                (home / "claude").symlink_to("/usr/bin/true")
                path = tmp + os.pathsep + path
            source = home / "frame"
            source.write_bytes(judge.encode(frame) + b"\n")
            pid, fd = pty.fork()
            if pid == 0:
                try:
                    if file_input:
                        with source.open("rb") as inp:
                            os.dup2(inp.fileno(), 0)
                    os.execve(sys.executable, [sys.executable, "-I", "-B", __file__, "broker", vendor, failure or "none", model],
                              {"HOME": tmp, "PATH": path})
                finally:
                    os._exit(125)
            with os.fdopen(fd, "r+b", buffering=0) as tty:
                flags = termios.tcgetattr(fd)
                flags[3] &= ~termios.ECHO
                termios.tcsetattr(fd, termios.TCSANOW, flags)

                def read():
                    self.assertTrue(select.select([tty], [], [], 20)[0], "terminal timed out")
                    line = tty.readline()
                    self.assertNotIn(b"PRIVATE", line)
                    return json.loads(line)

                def write(msg):
                    tty.write(judge.encode(msg) + b"\n")

                try:
                    if not file_input:
                        write(frame)
                    preview = read()
                    digest = preview.pop("approve_sha256")
                    self.assertEqual(digest, judge.digest(judge.encode(preview)))
                    write({"approve": "wrong" if failure == "approval" else digest})
                    if failure not in ("login", "approval", "binary"):
                        seal = read()
                        self.assertNotIn("indices", seal)
                        packet = preview["packet"]
                        public = judge.encode(packet)
                        self.assertEqual((seal["input_bytes"], seal["input_sha256"]), (len(public), judge.digest(public)))
                        self.assertEqual(seal["sha256"], judge.ballot.seal(
                            {"vendor": vendor, "verdict": seal["verdict"]}, vendor, packet)["sha256"])
                        write({"sha256": "wrong" if failure == "seal" else seal["sha256"]})
                        if not failure:
                            mapping = read()["indices"]
                            self.assertEqual(packet["entries"], {k: entries[i]["artifact"] for k, i in mapping.items()})
                    self.assertTrue(select.select([tty], [], [], 20)[0])
                    with self.assertRaises(OSError):
                        tty.read(1)  # Linux PTY returns EIO after the child closes, no extra output.
                finally:
                    waited, status = os.waitpid(pid, os.WNOHANG)
                    if not waited:
                        import signal
                        if not select.select([tty], [], [], 1)[0]:
                            os.kill(pid, signal.SIGKILL)
                        _, status = os.waitpid(pid, 0)
                self.assertEqual(os.waitstatus_to_exitcode(status), 2 if failure else 0)

    def test_terminal_protocol(self):
        for vendor in MODELS:
            for file_input in (False, True):
                with self.subTest(vendor=vendor, file_input=file_input):
                    self.exercise(vendor, file_input=file_input)
        for failure in ("approval", "login", "binary", "seal"):
            with self.subTest(failure=failure):
                self.exercise("anthropic", failure, file_input=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["broker"]:
        broker(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        unittest.main()
