"""Run with python3 -I -B on macOS. Only signed clients and synthetic loopback traffic."""
import errno
import json
import os
import pty
import select
import subprocess
import sys
import tempfile
import tty
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "pstack/skills/arena/scripts"), str(HERE / "fixtures")]
import arena_http
import judge


def broker(vendor, model, failure):
    """Run the real approval and scoring path, substituting only the offline client and transport."""
    session = judge.session
    send = judge.send
    emit = judge.emit
    seen = []
    wires = []

    def record(proc, data):
        wire = send(proc, data)
        if data.get("method") == "turn/start" or data.get("type") == "user":
            wires.append(wire)
        return wire

    def verify(receipt):
        if "verdict" in receipt:
            wire, = wires
            assert receipt["request_bytes"] == len(wire) and receipt["request_sha256"] == judge.digest(wire)
            packet, = seen
            assert receipt["input_sha256"] == judge.digest(judge.encode(packet))
        emit(receipt)

    @contextmanager
    def loopback(cmd, options):
        policy = cmd.index("-p") + 1
        assert cmd[0] == "/usr/bin/sandbox-exec" and cmd[policy] == judge.isolate.POLICY + judge.isolate.OFFLINE
        with arena_http.serve(vendor, model, invalid=failure == "verdict") as (port, requests):
            cmd = cmd.copy()
            cmd[policy] += f'(allow network-outbound (remote ip "localhost:{port}"))\n'
            url = f"http://127.0.0.1:{port}"
            env = options["env"].copy()
            if vendor == "openai":
                env["OPENAI_API_KEY"] = "fixture"
                index = cmd.index("app-server") + 1
                cmd[index:index] = ["-c", "openai_base_url=" + json.dumps(url + "/v1")]
            else:
                env.update(ANTHROPIC_API_KEY="fixture", ANTHROPIC_BASE_URL=url)
            with session(cmd, dict(options, env=env)) as proc:
                yield proc
            seen.extend(requests)

    def empty_client(name):
        assert name == vendor
        return judge.isolate.mac_client(name, offline=True)

    sys.argv = ["judge.py", "--send-to", vendor, "--model", model]
    with patch.object(judge.isolate, "client", empty_client), patch.object(judge, "session", loopback), \
         patch.object(judge, "send", record), patch.object(judge, "emit", verify):
        try:
            judge.main()
        except ValueError:
            if failure == "none":
                raise
            assert len(seen) == (0 if failure == "approval" else 1)
            sys.exit(2)
        assert len(seen) == 1


class MacArena(unittest.TestCase):
    def test_signature_required(self):
        for vendor in judge.isolate.CLIENTS:
            with patch.object(judge.isolate.shutil, "which", return_value="/usr/bin/true"):
                with self.assertRaises(subprocess.CalledProcessError) as exc:
                    judge.isolate.offline_check(vendor)
                self.assertEqual(exc.exception.cmd[0], "/usr/bin/codesign")

    def exercise(self, vendor, version, model, failure):
        parent = "anthropic" if vendor == "openai" else "openai"
        entries = [{"artifact": src, "private": {"vendor": parent, "session": f"PRIVATE-{i}"}}
                   for i, src in enumerate(("x + 1", "1 + x"))]
        frame = {"task": "Increment x.", "tokens": ["x", "1"], "rubric": ["Correct", "Exact", "Simple"],
                 "parent": parent, "judge": vendor, "entries": entries}
        args = [sys.executable, "-I", "-B", __file__, "broker", vendor, model, failure]
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "PATH": os.environ["PATH"], "CODEX_HOME": str(Path(tmp) / ".codex")}
            master, slave = pty.openpty()
            with os.fdopen(master, "r+b", buffering=0) as terminal, os.fdopen(slave, "r+b", buffering=0) as child:
                tty.setraw(slave)

                def write(value):
                    terminal.write(judge.encode(value) + b"\n")

                def read():
                    self.assertTrue(select.select([master], [], [], 100)[0], "terminal timed out")
                    line = terminal.readline()
                    self.assertNotIn(b"PRIVATE-", line)
                    return json.loads(line)

                with subprocess.Popen(args, stdin=child, stdout=child, env=env) as proc:
                    child.close()
                    try:
                        write(frame)
                        preview = read()
                        digest = preview.pop("approve_sha256")
                        self.assertEqual(digest, judge.digest(judge.encode(preview)))
                        self.assertEqual((preview["vendor"], preview["model"]), (vendor, model))
                        self.assertNotIn("indices", preview)
                        write({"approve": "wrong" if failure == "approval" else digest})
                        if failure in ("none", "seal"):
                            seal = read()
                            self.assertNotIn("indices", seal)
                            self.assertEqual((seal["client"], seal["model"], seal["vendor"]), (version, model, vendor))
                            packet = preview["packet"]
                            public = judge.encode(packet)
                            self.assertEqual((seal["input_bytes"], seal["input_sha256"]), (len(public), judge.digest(public)))
                            receipt = judge.ballot.seal({"vendor": vendor, "verdict": seal["verdict"]}, vendor, packet)
                            self.assertEqual(seal["sha256"], receipt["sha256"])
                            write({"sha256": "wrong"} if failure == "seal" else receipt)
                            if failure == "none":
                                mapping = read()["indices"]
                                self.assertEqual(packet["entries"], {k: entries[i]["artifact"] for k, i in mapping.items()})
                        self.assertEqual(proc.wait(timeout=100), 0 if failure == "none" else 2)
                        try:
                            self.assertEqual(terminal.read(1), b"")
                        except OSError as exc:
                            self.assertEqual(exc.errno, errno.EIO)
                    finally:
                        if proc.poll() is None:
                            proc.kill()

    def test_terminal_protocol(self):
        for vendor in judge.isolate.CLIENTS:
            version = judge.isolate.offline_check(vendor)
            model = "gpt-6.2-sol" if vendor == "openai" else "claude-sonnet-5-5"
            if vendor == "anthropic" and judge.isolate.MAC_CLAUDE[version] == judge.isolate.WITH_FLAGS:
                model = "claude-opus-5-6"
            print(f"{version} / {model}", flush=True)
            for failure in ("none", "approval", "verdict", "seal"):
                with self.subTest(vendor=vendor, failure=failure):
                    self.exercise(vendor, version, model, failure)


if __name__ == "__main__":
    if sys.platform != "darwin" or not sys.flags.isolated or not __debug__:
        sys.exit("Requires macOS and python3 -I -B without -O")
    if sys.argv[1:2] == ["broker"]:
        broker(*sys.argv[2:])
    else:
        unittest.main()
