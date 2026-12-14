"""Detached, versioned integration bundles. No project command comes from JSON."""
import asyncio
import os
import stat
import sys
import tempfile
from pathlib import Path

from pstack_agents import verified_installation
from pstack_contract import digest, encode, private, require
from pstack_git import (
    check_scopes,
    check_tree,
    collect,
    create_tree,
    dirty,
    git,
    identity,
    safe_path,
    saved_patch,
    snapshot,
    transfer,
)
from pstack_rpc import Unreaped


def writers(state):
    return [row for _, row in sorted(state["tasks"].items()) if row["write_paths"]]


def new_bundle(state):
    return {"id": f"bundle-{len(state['history'])}", "status": "assembling",
            "write_paths": [p for row in writers(state) for p in row["write_paths"]]}


def tree_path(folder, row):
    return private(folder / "trees", True) / row["id"]


def checked_patch(root, folder, state, row):
    tree = tree_path(folder, row)
    check_tree(root, tree, state["owner"], row)
    patch = saved_patch(folder, row) if row.get("changes") else b""
    require(snapshot(tree, row["write_paths"]) == (row["changes"], patch),
            "saved result or worktree changed")
    return patch


def fingerprint(state, bundle):
    return digest(encode({"owner": state["owner"], "plan": state["plan_sha256"], "bundle": bundle["id"],
                          "patch": bundle["patch_sha256"],
                          "sources": {r["id"]: r.get("patch_sha256") for r in writers(state)}}))


def verify(root, folder, state):
    bundle = state["bundle"]
    require(identity(root) == state["owner"] and fingerprint(state, bundle) == bundle["digest"],
            "integration base or patch identity changed")
    for writer in writers(state):
        require(writer["status"] == "succeeded", "missing successful writer")
        checked_patch(root, folder, state, writer)
    checked_patch(root, folder, state, bundle)
    return tree_path(folder, bundle)


def assemble(root, folder, state, bundle):
    tree = tree_path(folder, bundle)
    create_tree(root, tree, state["owner"], bundle)
    sources = []
    for row in writers(state):
        patch = checked_patch(root, folder, state, row)
        if patch:
            check_scopes(tree, row["changes"], state["owner"]["base"])
            git(tree, "apply", "--check", "-", data=patch)
            git(tree, "apply", "-", data=patch)
            sources.append((row, patch))
    require(sources, "no patches to integrate")
    collect(root, folder, state, bundle)
    for row, patch in sources:
        require(snapshot(tree, row["write_paths"], row["changes"]) == (row["changes"], patch),
                "combined changes differ from writer patch")
    module = state["integration"].get("test")
    if module:
        info = safe_path(tree, "tests/" + (module["file"] if isinstance(module, dict) else module))
        require(info is not None and stat.S_ISREG(info.st_mode), "test must be a regular file in the bundle")
    bundle.update(digest=fingerprint(state, bundle), status="ready", worktree=str(tree))


def destination(root, allowed, with_agents):
    # Inspect the entire checkout including ignored files and index flags. Permit
    # only untracked files of the exact installation explicitly selected by the user.
    changes = dirty(root).split(b"\0")
    owned = verified_installation(root) if with_agents else set()
    for record in changes:
        if not record:
            continue
        status, name = record[:3], record[3:].decode()
        if status in (b"?? ", b"!! ") and name in owned:
            owned.remove(name)
            continue
        require(status in (b" M ", b" D ", b"?? ") and name in allowed,
                "integrated apply requires a clean base checkout. For an unchanged local "
                "role installation only, review agents status and use --with-project-agents")
    require(not owned, "all project agent files must be local and untracked")


def publish(action, target, approval, root, folder, state, save, with_agents=False):
    """Only the current verified aggregate may be copied. Clean up each owner explicitly."""
    bundle = state.get("bundle", {})
    row = next((b for b in [bundle, *state["history"]] if b.get("id") == target), None)
    if not row:
        row = state["tasks"].get(target)
        require(action == "cleanup" and row and row["write_paths"] and bundle.get("transfer") == "applied",
                "use the verified bundle for integration, then clean up the writers")
        row["transfer"] = "applied"
    else:
        require(row.get("digest") and approval == row["digest"], "confirm the exact bundle --digest")
        if action == "apply":
            require(row is bundle and row["status"] == "succeeded"
                    and all(t["status"] == "succeeded" for t in state["tasks"].values()),
                    "only the current fully verified bundle can be applied")
            require(not state["integration"].get("test") or row.get("passed_test") == approval,
                    "missing test approval for this revision")
            for t in state["tasks"].values():
                if t.get("combined"):
                    require(t["attempts"][-1].get("digest") == approval, "stale review")
        elif row is not bundle:
            # Superseded bundles have their own immutable saved patches. Undo only those bytes.
            require(bundle.get("transfer") == "applied" and not row.get("removed"), "retain previous evidence")
            patch = checked_patch(root, folder, state, row)
            git(tree_path(folder, row), "apply", "--reverse", "-", data=patch)

    def recheck(applied=False):
        verify(root, folder, state)
        destination(root, set(row["changes"]) if applied else set(), with_agents)

    if action == "apply":
        recheck()
    transfer(action, root, folder, state, row, save, recheck)


# The sole accepted test selector is a module basename validated by plan_from.
# An entire project (including imported modules) must still be trusted by the operator.
TEST = """import importlib.util, os, sys, unittest
# Keep test output on the existing null sink. Only report a completed suite.
verdict = os.dup(1)
os.dup2(2, 1)
sys.path.insert(0, '.')
try:
    spec = importlib.util.spec_from_file_location('pstack_selected_test', 'tests/' + sys.argv[1])
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    result = unittest.TextTestRunner().run(suite)
except SystemExit:
    sys.exit(11)
if not result.testsRun or result.testsRun == len(result.skipped):
    sys.exit(11)
status = 0 if result.wasSuccessful() else 10
os.write(verdict, f'pstack-unittest-{status}'.encode())
sys.exit(status)
"""


async def run_test(exe, tree, module, lock, timeout):
    with tempfile.TemporaryDirectory(prefix="pstack-run-") as scratch:
        home = Path(scratch).resolve()
        (home / "codex").mkdir(mode=0o700)
        env = {"HOME": str(home), "CODEX_HOME": str(home / "codex"), "TMPDIR": str(home),
               "PATH": "/usr/bin:/bin", "PSTACK_WORKER_DEPTH": "1"}
        runtime = isinstance(module, dict)
        if runtime:
            from pstack_runners import prepare, verdict
            cwd, args = await asyncio.to_thread(prepare, tree, home, module, env)
        else:
            cwd = tree
            args = ["sandbox", "-P", ":read-only", "--", sys.executable, "-I", "-B", "-c", TEST, module]
        read, write = os.pipe()
        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-I", str(Path(__file__).with_name("pstack_guard.py")), str(read),
                "--runtime" if runtime else "--test", exe, *args,
                env=env, cwd=cwd, pass_fds=(read, lock), start_new_session=True,
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL)
        except BaseException:
            os.close(write)
            raise
        finally:
            os.close(read)
        try:
            # The guard propagates the exit status. Also require proof that unittest
            # actually ran: an early exit from a module or sandbox is not a verdict.
            async def collect_verdict():
                output = bytearray()
                while block := await proc.stdout.read(65536):
                    require(len(output) + len(block) <= 4_000_000, "runner failed: oversized report")
                    output.extend(block)
                return bytes(output), await proc.wait()

            output, code = await asyncio.wait_for(collect_verdict(), min(timeout, 120))
        finally:
            os.close(write)
            try:
                # A full output pipe can otherwise block wait() during cleanup.
                async def drain():
                    while await proc.stdout.read(65536):
                        pass
                    return await proc.wait()

                if await asyncio.wait_for(drain(), 6) == 1:
                    raise Unreaped("test process cleanup unconfirmed")
            except asyncio.exceptions.TimeoutError:
                raise Unreaped("test exit unconfirmed") from None
        if runtime:
            return verdict(module, home, code - 20, output)
        require(code in (0, 10) and output == f"pstack-unittest-{code}".encode(),
                "sandbox, test discovery or runner failed, check for missing/skipped tests")
        return code
