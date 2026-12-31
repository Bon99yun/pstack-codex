"""Check a single, predeclared unittest assertion for a repro-only candidate."""
import argparse
import ast
import sys
import traceback
import unittest
from pathlib import Path


class Reproduction(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.observed = []

    def addFailure(self, test, err):
        method = getattr(test, test.id().rsplit(".", 1)[-1])
        # setUp and tearDown can raise the same assertion as the target method.
        sites = [(Path(frame.f_code.co_filename).resolve(), line)
                 for frame, line in traceback.walk_tb(err[2]) if frame.f_code is method.__code__]
        self.observed.append((test.id(), sites, err[0], str(err[1])))
        super().addFailure(test, err)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("test_id")
    parser.add_argument("file", type=Path)
    parser.add_argument("line", type=int)
    parser.add_argument("assertion")
    args = parser.parse_args()
    source = args.file.resolve(strict=True)
    if not source.is_relative_to(Path.cwd()) or source.suffix != ".py":
        parser.error("Specify a reviewed test file inside this project")
    # One standalone call with its own literal message keeps the site unambiguous.
    tree = ast.parse(source.read_bytes())
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and node.lineno == args.line]
    if len(calls) != 1 or not isinstance(calls[0].func, ast.Attribute) or not calls[0].func.attr.startswith("assert"):
        parser.error("Put the intended assertion alone on the specified line")
    tags = [k.value.value for k in calls[0].keywords if k.arg == "msg" and isinstance(k.value, ast.Constant)
            and isinstance(k.value.value, str) and k.value.value.strip()]
    if len(tags) != 1 or not args.assertion.endswith(" : " + tags[0]):
        parser.error("Include the assertion's unique literal msg in the full expected failure")
    sys.path.insert(0, str(Path.cwd()))
    try:
        suite = unittest.defaultTestLoader.loadTestsFromName(args.test_id)
        if suite.countTestCases() != 1 or not args.assertion.strip():
            parser.error("Specify one test method and its exact expected assertion")
        result = unittest.TextTestRunner(resultclass=Reproduction, verbosity=2).run(suite)
    except SystemExit:
        sys.exit("Test discovery or execution terminated early")
    if (result.testsRun != 1 or len(result.failures) != 1 or result.errors or result.skipped
            or result.expectedFailures or result.unexpectedSuccesses
            or result.observed != [(args.test_id, [(source, args.line)], AssertionError, args.assertion)]):
        sys.exit("Did not reproduce the specified failure")
    print("Confirmed the expected assertion failure", file=sys.stderr)


if __name__ == "__main__":
    main()
