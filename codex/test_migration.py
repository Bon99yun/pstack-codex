# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema==4.25.1", "psutil==7.1.3", "tomli==2.2.1; python_version < '3.11'"]
# ///
"""Use the actual historical launchers. Only the model and its app-server are synthetic."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import test_workflow as workflow
from pstack_contract import digest, encode

RELEASES = {
    18: "9f2bde6edf1312498764206442f57d903f1ebf77",
    16: "bf874d1f6a0e3cf94fb79856de5fc7ce9166086c",
    15: "8bebf1fef76c0b042a36908965474eeb46012c8c",
    14: "e698918eb5efd84235248ac459ef952e14278ccf",
    13: "f3c1f7981b4502644268f01b329c200b77b77bf4",
    12: "38d8123a861ac64ba4772dbefa5eb7c19a3f1123",
    11: "66379cc0ea32e6ea7a5115e74da4ba59351e5947",
    10: "1fca0a34c9d84c60d8255e54cf8e6c07bfcb34d3",
    9: "fe1c8aff9bea0d50d756db719969361dfaae8f1c",
    8: "aa9fb6852c67d03bb01403ca2b2484c62b3a8e8a",
    4: "e3456ea0f073fd33bed91b62d0e59cfae362a5a5",
    5: "a944c6ab3cd006eac74c8516ca226e33f109ce30",
    6: "7e71fa4128bb81cb116bd39a417ae0392dc39dcf",
    7: "75507798e71046d609abfc3b1e026edbcfbdc2ac",
}


class Import(unittest.TestCase):
    def setUp(self):
        self.w = workflow.Workflow()
        self.w.setUp()
        self.addCleanup(self.w.doCleanups)
        self.path = self.w.folder / "checkpoint.json"
        self.backup = self.w.folder / "checkpoint.v1.json"

    def old(self, version=7):
        w = self.w
        archive = subprocess.check_output(["git", "archive", RELEASES[version], "codex/pstack",
                                           "codex/fixtures/fake_codex.py"], cwd=workflow.HERE.parent, env=w.env)
        folder = w.home / "release"
        folder.mkdir()
        subprocess.run(["tar", "-xf", "-"], cwd=folder, input=archive, check=True)
        self.entry = folder / "codex/pstack/scripts/pstack_codex.py"
        self.assertTrue(self.entry.is_file())
        self.original = (w.home / "codex").read_bytes()
        (w.home / "codex").write_bytes((folder / "codex/fixtures/fake_codex.py").read_bytes())
        w.cli = [sys.executable, str(self.entry)]

    def run_old(self, *flags, code=0, action="run"):
        response = self.w.call(action, self.w.plan, "--delegate", *flags, code=code, entry=self.entry)
        return json.loads(response)

    def upgrade(self):
        (self.w.home / "codex").write_bytes(self.original)
        self.w.cli = [sys.executable, str(workflow.ENTRY)]
        self.raw = self.path.read_bytes()

    def migrate(self, code=0):
        return self.w.call("migrate", self.w.plan, code=code)

    def test_cancelled_writer_and_success(self):
        self.cancelled_writer(7)

    def test_v8_cancelled_writer(self):
        self.cancelled_writer(8)

    def cancelled_writer(self, version):
        w = self.w
        self.old(version)
        w.define(workflow.task("done"), workflow.task("writer", "write-hang", "left.txt"), workflow.task("next"))
        proc = w.background("--allow-write")
        child = w.wait_event("child")
        self.assertIn("owns", self.migrate(code=2))
        w.call("cancel", "test", entry=self.entry)
        proc.communicate(timeout=12)
        self.assertEqual(proc.returncode, 1)
        w.gone(child["child"])
        self.upgrade()
        if version == 7:
            self.assertIn("migrate", w.execute("--allow-write", action="resume", code=2))
            self.assertTrue(self.migrate()["migrated"])
            self.assertEqual(self.backup.read_bytes(), self.raw)
        else:
            self.assertFalse(self.migrate()["migrated"])
            self.assertEqual(self.raw, self.path.read_bytes())
            self.assertFalse(self.backup.exists())
        self.assertFalse(self.migrate()["migrated"])
        self.assertEqual(w.call("status", "test", code=1)["counts"],
                         {"succeeded": 1, "cancelled": 1, "pending": 1})
        w.execute(action="resume", code=2)
        w.call("resume", w.plan, "--allow-write", code=2)
        report = w.execute("--retry-interrupted", "--allow-write", action="resume", code=1)
        self.assertEqual(report["counts"], {"succeeded": 2, "cancelled": 1})
        self.assertEqual([e["task"] for e in w.events("start")], ["done", "writer", "next"])
        self.assertEqual((Path(child["cwd"]) / "left.txt").read_text(), "edited writer\n")
        self.assertEqual((w.root / "left.txt").read_text(), "original\n")

    def test_sigkill(self):
        self.old()
        w = self.w
        w.define(workflow.task("lost", "hang"), workflow.task("next"))
        proc = w.background()
        child = w.wait_event("child")
        proc.kill()
        proc.communicate(timeout=10)
        w.gone(child["child"])
        self.upgrade()
        self.migrate()
        self.assertEqual(w.execute(action="resume", code=1)["counts"], {"interrupted": 1, "succeeded": 1})
        self.assertEqual(len(w.events("start")), 2)

    def test_v7_sigkill_writer(self):
        self.kill_writer(7)

    def test_v8_sigkill(self):
        self.kill_writer(8)

    def kill_writer(self, version):
        self.old(version)
        w = self.w
        w.define(workflow.task("lost", "write-hang", "left.txt"), workflow.task("next"))
        proc = w.background("--allow-write")
        child = w.wait_event("child")
        proc.kill()
        proc.communicate(timeout=10)
        w.gone(child["child"])
        self.upgrade()
        self.assertEqual(self.migrate()["migrated"], version == 7)
        report = w.execute("--allow-write", "--retry-interrupted", action="resume", code=1)
        self.assertEqual(report["counts"], {"interrupted": 1, "succeeded": 1})
        self.assertEqual((w.root / "left.txt").read_text(), "original\n")
        self.assertEqual([e["task"] for e in w.events("start")], ["lost", "next"])

    def test_repair_and_digest(self):
        self.old()
        w = self.w
        w.pipeline("check-both", test="test_safe.py", trigger="@test")
        first = self.run_old("--allow-write", code=1)["bundle"]
        second = self.run_old("--allow-write", "--allow-repair", "--trust-test", first["digest"],
                              action="resume", code=1)["bundle"]
        final = self.run_old("--allow-write", "--trust-test", second["digest"], action="resume")
        self.upgrade()
        self.migrate()
        report = w.call("status", "test", code=1)
        self.assertEqual(report["history"], final["history"])
        self.assertEqual(report["usage"], final["usage"])
        self.assertEqual(report["bundle"]["status"], "awaiting_approval")
        w.call("apply", "test", second["id"], "--digest", second["digest"], "--confirm", code=2)
        w.execute("--allow-write", "--trust-test", first["digest"], action="resume", code=2)
        count = len(w.events("start"))
        w.execute("--allow-write", "--trust-test", second["digest"], action="resume")
        self.assertEqual(len(w.events("start")), count)
        w.call("apply", "test", second["id"], "--digest", second["digest"], "--confirm")
        w.call("apply", "test", second["id"], "--digest", second["digest"], "--confirm", code=2)

    def test_applied_and_budget_preserved(self):
        self.old()
        w = self.w
        w.define(workflow.task("one", "write", "left.txt"), workflow.task("more"), budget={"tokens": 20})
        prior = self.run_old("--allow-write", code=1)
        w.call("apply", "test", "one", "--confirm", entry=self.entry)
        self.upgrade()
        self.migrate()
        current = w.execute("--allow-write", action="resume", code=1)
        self.assertEqual(current["tasks"]["one"]["transfer"], "applied")
        self.assertEqual(current["usage"], prior["usage"])
        self.assertEqual(len(w.events("start")), 1)
        w.call("apply", "test", "one", "--confirm", code=2)

    def test_tamper_backup_and_restart(self):
        self.old()
        w = self.w
        w.define(workflow.task("a"))
        self.run_old()
        self.upgrade()
        for field, value in (("version", "0.15.51-codex.77"), ("format", 2), ("plan_sha256", "abc")):
            obj = json.loads(self.raw)
            obj["state"][field] = value
            obj["sha256"] = digest(encode(obj["state"]))
            self.path.write_bytes(encode(obj))
            self.migrate(code=2)
        for key, value in (("status", "pending"), ("write_paths", ["a"]), ("role", "writer")):
            obj = json.loads(self.raw)
            obj["state"]["tasks"]["a"][key] = value
            obj["sha256"] = digest(encode(obj["state"]))
            self.path.write_bytes(encode(obj))
            self.migrate(code=2)
        self.assertFalse(self.backup.exists())
        self.path.write_bytes(self.raw)
        self.backup.symlink_to(self.path)
        self.migrate(code=2)
        self.backup.unlink()
        self.backup.write_bytes(b"bad")
        self.backup.chmod(0o600)
        self.migrate(code=2)
        self.assertEqual(self.path.read_bytes(), self.raw)
        self.backup.write_bytes(self.raw)  # crash between backup and replace
        self.migrate()
        seal = w.folder / "migration.json"
        seal.unlink()  # crash between replace and completion marker
        w.execute(action="resume", code=2)
        self.assertFalse(self.migrate()["migrated"])
        self.backup.write_bytes(b"changed")
        w.call("status", "test", code=2)
        self.backup.write_bytes(self.raw)
        self.path.write_bytes(self.raw)
        self.migrate(code=2)  # refuse reimport after a committed migration
        self.assertEqual(len(w.events("start")), 1)

    def earlier(self, version):
        self.old(version)
        self.w.define(workflow.task("a"))
        self.run_old()
        self.upgrade()
        self.assertEqual(self.migrate()["from"], "0.15.51-codex." + str(version))
        report = self.w.execute(action="resume")
        self.assertEqual(len(self.w.events("start")), 1)
        if version == 4:
            self.assertIsNone(report["usage"]["tokens"])

    def test_format2_from_v8(self):
        self.format2(8)

    def test_format2_from_v9(self):
        self.format2(9)

    def test_format2_from_v10(self):
        self.format2(10)

    def test_format2_from_v11(self):
        self.format2(11)

    def test_format2_from_v12(self):
        self.format2(12)

    def test_format2_from_v13(self):
        self.format2(13)

    def test_format2_from_v14(self):
        self.format2(14)

    def test_format2_from_v16(self):
        self.format2(16)

    def test_format2_from_v18(self):
        self.format2(18)

    def test_format2_from_v15(self):
        self.format2(15)

    def test_v11_unreported_tokens_remain_unknown(self):
        self.old(11)
        self.w.define(workflow.task("a", "unknown"), workflow.task("b"), budget={"tokens": 60})
        self.run_old(code=1)
        self.upgrade()
        self.assertFalse(self.migrate()["migrated"])
        data = self.w.execute(action="resume", code=1)
        self.assertIsNone(data["usage"]["remaining"]["tokens"])
        self.assertEqual(len(self.w.events("start")), 1)

    def format2(self, version):
        self.old(version)
        self.w.define(workflow.task("one"))
        self.run_old()
        self.upgrade()
        self.assertEqual(self.w.call("status", "test")["version"], f"0.15.51-codex.{version}")
        self.assertFalse(self.migrate()["migrated"])
        self.assertTrue(self.w.execute(action="resume")["ok"])
        self.assertEqual(self.raw, self.path.read_bytes())
        self.assertEqual(len(self.w.events("start")), 1)

    def test_v4(self):
        self.earlier(4)

    def test_v5(self):
        self.earlier(5)

    def test_v6(self):
        self.earlier(6)


if __name__ == "__main__":
    unittest.main()
