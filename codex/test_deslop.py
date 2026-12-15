"""Exercise the shipped candidate checks with real Git and scripted edits, without a model."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import port

GATE = port.DEST / "skills/deslop/scripts/candidate.py"
PARSER = """# SPDX-License-Identifier: MIT
def parse(value):
    # The wire format forbids negative counts.
    if not isinstance(value, int) or value < 0:
        raise ValueError("count")
    # Return the value.
    return value
"""
CHECK = """from parser_fixture import parse
assert parse(0) == 0 and parse(4) == 4
for invalid in (-1, "2", None):
    try:
        parse(invalid)
    except ValueError as error:
        assert str(error) == "count"
    else:
        raise AssertionError("lost boundary check")
"""


class Candidate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="pstack candidate ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.root = self.home / "project"
        self.root.mkdir()
        self.env = {"HOME": str(self.home), "CODEX_HOME": str(self.home / "codex"), "PATH": os.environ["PATH"],
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
        self.git("init", "-q", "--template=")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "test@example.invalid")
        self.code = self.root / "parser_fixture.py"
        self.other = self.root / "other"
        self.other.write_text("original\n")
        self.code.write_text("def parse(value): return value\n")
        self.git("add", "--", self.code.name, self.other.name)
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.stage(PARSER)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env, text=True).strip()

    def stage(self, code):
        self.code.write_text(code)
        self.git("add", "--", self.code.name)

    def gate(self, *args, fail=False):
        result = subprocess.run([sys.executable, "-I", "-B", GATE, *args], cwd=self.root, env=self.env,
                                text=True, capture_output=True, timeout=30, check=False)
        self.assertEqual(result.returncode, 2 if fail else 0, result.stderr)
        if fail:
            self.assertEqual(result.stdout, "")
        return result.stdout.strip()

    def capture(self, **options):
        return self.gate("snapshot", "--", self.code.name, **options)

    def verify(self, digest, check=CHECK, **options):
        return self.gate("verify", digest, "--", sys.executable, "-B", "-c", check, **options)

    def test_cleanup_invalidates_old_checks_and_preserves_behavior(self):
        before = self.capture()
        old = self.verify(before)
        cleaned = PARSER.replace("    # Return the value.\n", "")
        self.stage(cleaned)
        self.gate("match", old, fail=True)
        self.verify(before, fail=True)
        after = self.capture()
        self.assertNotEqual(before, after)
        self.gate("match", after, fail=True)  # A snapshot alone is not a verification result.
        verified = self.verify(after, CHECK + '\nfrom pathlib import Path\nassert "# Return" not in Path("parser_fixture.py").read_text()')
        self.gate("match", verified)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.git("commit", "-qm", "verified parser")
        self.assertEqual(self.gate("committed", verified), f'committed {after} {self.git("rev-parse", "HEAD")}')
        self.assertEqual(self.git("show", "HEAD:" + self.code.name), cleaned.strip())

    def test_failed_check_never_returns_a_verified_digest(self):
        self.stage(PARSER.replace('raise ValueError("count")', "return value"))
        result = self.verify(self.capture(), fail=True)
        self.gate("match", result, fail=True)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.assertEqual(self.git("show", ":" + self.code.name), self.code.read_text().strip())

    def test_partial_and_unrelated_changes_are_preserved(self):
        self.code.write_text(PARSER + "# user WIP\n")
        self.capture(fail=True)
        self.assertEqual(self.git("show", ":" + self.code.name), PARSER.strip())
        self.assertTrue(self.code.read_text().endswith("# user WIP\n"))
        self.code.write_text(PARSER)
        self.other.write_text("another writer\n")
        self.capture(fail=True)
        self.git("add", "--", self.other.name)
        self.capture(fail=True)
        self.assertEqual(self.git("show", ":other"), "another writer")
        self.assertEqual(self.other.read_text(), "another writer\n")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_drift_during_and_after_checks(self):
        digest = self.capture()
        self.verify(digest, 'from pathlib import Path\nPath("other").write_text("changed during test")', fail=True)
        self.assertEqual(self.other.read_text(), "changed during test")
        self.other.write_text("original\n")
        result = self.verify(digest)
        self.stage(PARSER + "# concurrent\n")
        self.gate("match", result, fail=True)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.git("commit", "-qm", "simulate intervening writer")
        self.gate("committed", result, fail=True)

    def test_reject_renamed_branch_and_new_base_even_for_same_patch(self):
        verified = self.verify(self.capture())
        original = self.git("branch", "--show-current")
        self.git("branch", "-m", "elsewhere")
        self.gate("match", verified, fail=True)
        self.git("branch", "-m", original)
        self.git("commit", "--allow-empty", "--only", "-qm", "concurrent empty commit")
        self.gate("match", verified, fail=True)

    def test_paths_are_literal_and_modes_matter(self):
        name = "-공백 [test]*"
        extra = self.root / name
        extra.write_text("new\n")
        self.git("add", "--", name)
        self.gate("snapshot", "--", self.code.name, "*", fail=True)
        digest = self.gate("snapshot", "--", name, self.code.name)
        verified = self.verify(digest)
        extra.chmod(0o755)
        self.git("add", "--", name)
        self.gate("match", verified, fail=True)

    def test_redirects_untracked_and_hidden_changes_block(self):
        extra = self.root / "untouched"
        extra.write_text("private fixture")
        self.capture(fail=True)
        extra.unlink()
        self.git("update-index", "--assume-unchanged", "other")
        self.other.write_text("invisible to status\n")
        self.capture(fail=True)
        self.git("update-index", "--no-assume-unchanged", "other")
        self.other.write_text("original\n")
        self.env["GIT_INDEX_FILE"] = str(self.root / ".git/index")
        self.capture(fail=True)
        del self.env["GIT_INDEX_FILE"]
        extra.symlink_to(self.other)
        self.git("add", "--", extra.name)
        self.gate("snapshot", "--", self.code.name, extra.name, fail=True)
        self.assertEqual(self.other.read_text(), "original\n")

    def test_no_candidate_cannot_run_a_check(self):
        self.git("commit", "-qm", "existing")
        head = self.git("rev-parse", "HEAD")
        self.capture(fail=True)
        self.verify("missing", 'open("should-not-run", "w").close()', fail=True)
        self.assertFalse((self.root / "should-not-run").exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_binary_and_generated_files_are_never_rewritten(self):
        files = {"asset.bin": b"\0\xff\x01", "api.generated.ts": b"// generated\nexport const x = 1\n"}
        for name, data in files.items():
            (self.root / name).write_bytes(data)
        self.git("add", "--", *files)
        self.capture(fail=True)
        candidate = self.gate("snapshot", "--", self.code.name, *files)
        index = self.git("ls-files", "--stage")
        self.gate("match", self.verify(candidate))
        self.assertEqual(self.git("ls-files", "--stage"), index)
        for name, data in files.items():
            self.assertEqual((self.root / name).read_bytes(), data)


if __name__ == "__main__":
    unittest.main()
