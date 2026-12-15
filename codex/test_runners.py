# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema==4.25.1", "psutil==7.1.3", "tomli==2.2.1; python_version < '3.11'"]
# ///
"""Actual offline runtimes and actual Codex sandbox. No model requests."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import test_workflow as workflow
from pstack_integration import run_test
from pstack_runners import prepare, tomllib, verdict

FILES = {"npm": "calc.test.mjs", "bun": "calc.test.js", "cargo": "calc.rs"}
NODE = """import test from 'node:test'
import { readFileSync, writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'
test('saved', () => {
  assert.throws(() => writeFileSync('escape','bad'))
  assert.equal(readFileSync('left.txt','utf8').trim(),'corrected left')
})
"""
BUN = NODE.replace("import test from 'node:test'", "import {test} from 'bun:test'")
RUST = """#[test]
fn saved() {
    assert!(std::fs::write("escape", "bad").is_err());
    assert_eq!(std::fs::read_to_string("left.txt").unwrap().trim(), "corrected left");
}
"""
CASES = {"npm": NODE, "bun": BUN, "cargo": RUST}


class Runners(unittest.TestCase):
    def setUp(self):
        self.w = workflow.Workflow()
        self.w.setUp()
        self.addCleanup(self.w.doCleanups)
        self.real = shutil.which("codex")
        self.assertTrue(self.real)
        (self.w.home / "sandbox-cli").write_text(self.real)

    def fixture(self, kind):
        w = self.w
        if kind == "cargo":
            (w.root / "Cargo.toml").write_text('[package]\nname="demo"\nversion="0.1.0"\nedition="2021"\n')
            (w.root / "Cargo.lock").write_text('version = 4\n\n[[package]]\nname = "demo"\nversion = "0.1.0"\n')
        else:
            (w.root / "package.json").write_text(json.dumps({"name": "demo", "scripts": {
                "test": "exit 77", "pretest": "exit 77", "posttest": "exit 77", "install": "exit 77"}}))
        w.git("add", ".")
        w.add_module(FILES[kind], CASES[kind])
        selector = {"runner": kind, "file": FILES[kind]}
        w.pipeline("check-both", test=selector, trigger="@test")
        return selector

    def pipeline(self, kind):
        w = self.w
        self.fixture(kind)
        w.execute(code=2)
        old = w.execute("--allow-write", code=1)["bundle"]
        self.assertEqual(old["status"], "awaiting_approval")
        flags = ("--allow-write", "--allow-repair", "--trust-test")
        w.execute(*flags, "wrong", action="resume", code=2)
        failed = w.execute("--allow-write", "--trust-test", old["digest"], action="resume", code=1)
        self.assertEqual(failed["bundle"]["status"], "test_failed", failed["bundle"].get("handoff"))
        self.assertEqual(failed["bundle"]["test_exit"], 10)
        w.call("apply", "test", old["id"], "--digest", old["digest"], "--confirm", code=2)
        repaired = w.execute(*flags[:2], action="resume", code=1)["bundle"]
        self.assertEqual(repaired["status"], "awaiting_approval")
        w.execute(*flags, old["digest"], action="resume", code=2)
        passed = w.execute(*flags, repaired["digest"], action="resume")
        self.assertEqual(passed["bundle"]["passed_test"], repaired["digest"])
        self.assertEqual(len(passed["history"]), 1)
        apply = ["apply", "test", repaired["id"], "--digest", repaired["digest"]]
        w.call(*apply, code=2)
        marker = Path(repaired["worktree"]) / "outside"
        marker.write_text("tampered")
        w.call(*apply, "--confirm", code=2)
        marker.unlink()
        w.call(*apply, "--confirm")
        self.assertEqual((w.root / "left.txt").read_text(), "corrected left\n")
        w.call(*apply, "--confirm", code=2)

    def test_npm(self):
        self.pipeline("npm")

    def test_bun(self):
        self.pipeline("bun")

    def test_cargo(self):
        self.pipeline("cargo")

    def rejected(self, kind, *sources):
        spec = self.fixture(kind)
        fd = os.open(self.w.root, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        for src in sources:
            with self.subTest(kind=kind, source=src):
                (self.w.root / "tests" / FILES[kind]).write_text(src)
                with self.assertRaises(workflow.Refusal):
                    asyncio.run(run_test(self.real, self.w.root, spec, fd, 25))

    def test_npm_no_verdict(self):
        self.rejected("npm", "", "process.exit(0)", "throw Error()", "import test from 'node:test';test.skip('x',()=>{})")

    def test_bun_no_verdict(self):
        self.rejected("bun", "", "process.exit(0)", "throw Error()", "import {test} from 'bun:test';test.skip('x',()=>{})")

    def test_cargo_no_verdict(self):
        self.rejected("cargo", "", "#[test] fn e(){std::process::exit(0)}", "syntax error", "#[test] #[ignore] fn e(){}")

    def test_minimal_filesystem(self):
        spec = self.fixture("npm")
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            (home / "codex").mkdir()
            (home / "outside").write_text("not a test input")
            (self.w.root / "tests" / FILES["npm"]).write_text("""import test from 'node:test'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
test('only prepared inputs', () => {
  assert.equal(readFileSync('left.txt','utf8').trim(), 'original')
  assert.throws(() => readFileSync('../outside'))
})
""")
            env = {"PATH": "/usr/bin:/bin", "CODEX_HOME": str(home / "codex")}
            cwd, args = prepare(self.w.root, home, spec, env)
            if sys.platform == "darwin":
                policy = tomllib.loads((home / "codex/config.toml").read_text())["permissions"]["test"]
                rules = policy["filesystem"]
                config = Path("/System/Library/OpenSSL/openssl.cnf")
                if config.is_file() and config.resolve() == config:
                    self.assertEqual(rules[str(config)], "read")
                self.assertTrue(all(str(parent) not in rules for parent in config.parents))
            result = subprocess.run([self.real, *args], check=False, env=env, cwd=cwd, capture_output=True, timeout=25)
            # Report only known categories from the public synthetic fixture.
            markers = ("no such file", "operation not permitted", "permission denied", "bwrap:",
                       "not found", "invalid", "unrecognized", "panic", "error:", "not ok")
            details = (result.stderr + result.stdout).lower()
            self.assertEqual(result.returncode, 0, [m for m in markers if m.encode() in details])
            self.assertEqual(verdict(spec, home, result.returncode, result.stdout), 0)

    def test_network_and_configuration(self):
        spec = self.fixture("npm")
        (self.w.root / "tests" / FILES["npm"]).write_text("""import test from 'node:test'
import {connect} from 'node:net'
import assert from 'node:assert/strict'
test('offline', async () => {
  const code = await new Promise(resolve => {
    connect(443,'127.0.0.1').on('error', e => resolve(e.code)).on('connect', () => resolve('open'))
  })
  assert.ok(['EPERM','EACCES','ENETUNREACH'].includes(code))
})
""")
        fd = os.open(self.w.root, os.O_RDONLY)
        self.addCleanup(os.close, fd)
        self.assertEqual(asyncio.run(run_test(self.real, self.w.root, spec, fd, 25)), 0)
        for name in (".npmrc", "bunfig.toml", "build.rs"):
            path = self.w.root / name
            path.write_text("denied")
            with self.assertRaises(workflow.Refusal):
                asyncio.run(run_test(self.real, self.w.root, spec, fd, 25))
            path.unlink()
        (self.w.root / "link").symlink_to(self.w.root / "left.txt")
        with self.assertRaises(workflow.Refusal):
            asyncio.run(run_test(self.real, self.w.root, spec, fd, 25))

    def test_bad_inputs(self):
        for spec in [{"runner": "npm", "file": "a.test.mjs; id"}, {"runner": "cargo", "file": "../lib.rs"},
                     {"runner": "bun", "file": "a.test.js", "args": []}, {"runner": "sh", "file": "a"}]:
            self.w.pipeline(test=spec)
            with self.assertRaises(workflow.Refusal):
                workflow.plan_from(self.w.plan)


if __name__ == "__main__":
    unittest.main()
