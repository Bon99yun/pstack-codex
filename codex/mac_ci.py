"""Run independent checks in the private checkout created by local_ci.py."""
import os
import re
import select
import signal
import subprocess
import sys
import time
import unittest
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path

import psutil

GUARD = Path(__file__).resolve().parent / "pstack/scripts/pstack_guard.py"


@dataclass
class Job:
    name: str
    command: list
    weight: int = 1
    needs: tuple = ()
    cwd: Path = Path(".")
    env: dict = field(default_factory=dict)
    tests: int = 0


def capacity(cores, idle, available, pressure, busy, limit):
    # Reserve 20% for other work. Under contention keep a small queue for
    # I/O-bound stages, but let memory pressure override it all the way to one.
    cpu = min(cores * 4 // 5, max(cores // 4, busy + int(cores * idle / 100) - 1))
    memory = available // (1536 * 1024**2)
    if pressure > 1:
        memory = min(memory, 1 if pressure >= 4 else 2)
    return max(1, min(limit, cpu, memory))


def budget(busy, limit, interval):
    idle = psutil.cpu_times_percent(interval=interval).idle
    try:
        pressure = int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
                                               stderr=subprocess.DEVNULL))
    except (OSError, ValueError, subprocess.CalledProcessError):
        pressure = 1
    return capacity(os.cpu_count() or 1, idle, psutil.virtual_memory().available, pressure, busy, limit)


def unit_jobs(suites):
    yield Job("unit/ruff", ["ruff", "check", "--no-cache", "codex"])
    yield Job("unit/port", ["python", "codex/port.py", "--check"])
    for suite in suites:
        command = ["python", f"codex/test_{suite}.py", "-v"]
        size = {"workflow": 4, "runners": 1, "migration": 2}.get(suite)
        if not size:
            yield Job("unit/" + suite, command)
            continue
        # These modules build a fresh Git project per test. Use unittest's
        # discovery and selectors so additions also run exactly once.
        module = import_module("test_" + suite)
        groups = unittest.defaultTestLoader.loadTestsFromModule(module)
        names = [case.id().split(".", 1)[1] for group in groups for case in group]
        if not names or len(names) != groups.countTestCases() or len(names) != len(set(names)):
            raise SystemExit(f"Cannot partition {suite}")
        for i in range(0, len(names), size):
            batch = names[i:i + size]
            yield Job(f"unit/{suite}-{i // size + 1}", command + batch, tests=len(batch))


def selectors(name):
    # These files contain independent top-level cases. Run each named group
    # and its exact complement. A negative lookahead would also match Node's
    # parent suite, running every selected test a second time.
    groups = {"lean-live": ["live ", "unsound "], "cli": [".* writes the committed chart and report from TLC"],
              "corpus": [".* gives the committed chart and report when TLC runs"]}.get(name)
    if not groups:
        return [[]]
    return [["--test-name-pattern=^" + group] for group in groups] + [
        ["--test-skip-pattern=^(?:" + "|".join(groups) + ")"]]


def chart_jobs(root):
    directory = root / "chart/scripts"
    env = {"TLA2TOOLS": str(root / "tools/tlc/home/tla2tools.jar"), "LEAN_SYSROOT": str(root / "tools/lean/home/lean"),
           "JAVA": str(root / "java"), "LEAN_NUM_THREADS": "1"}
    yield Job("tools/examples", ["bash", "codex/test-tools.sh", "examples"], needs=("tools/tlc", "tools/lean"), env=env)
    files = sorted(Path("pstack/skills/statechart/scripts/test").glob("*.test.ts"))
    if not files:
        raise SystemExit("No statechart test files")
    for file in files:
        name = file.name.removesuffix(".test.ts")
        command = ["node", "--disable-warning=ExperimentalWarning", "--test", "--test-reporter=tap",
                   "--test-concurrency=1"]
        needs = ("tools/tlc", "tools/npm")
        if name.startswith("lean-"):
            needs += ("tools/lean",)
        for i, selector in enumerate(selectors(name)):
            # These two files fan out internally. Bound them with the same
            # slots as sibling processes, even on a single-core budget.
            weight = 3 if name in ("differential", "tlc-out") else 1
            yield Job(f"node/{name}-{i + 1}", command + selector + ["test/" + file.name], weight, needs, directory, env)


def jobs(level, suites, root):
    full = level == "full"
    if full:
        for name in ("lean", "tlc"):
            yield Job("tools/" + name, ["bash", "codex/ci.sh", name, "isolated"],
                      env={"PSTACK_TOOL_CACHE": os.environ["PSTACK_TOOL_CACHE"]})
        yield Job("tools/npm", ["bash", "codex/test-tools.sh", "prepare", root / "chart"])
    yield Job("native/upgrade", ["python", "codex/test_native.py", "--upgrade"])
    yield Job("native/native", ["python", "codex/test_native.py"])
    yield Job("native/install", ["python", "codex/verify.py"])
    if full:
        yield Job("review", ["python", "-B", "codex/pstack/scripts/pstack_codex.py", "update",
                             "--checkout", ".", "--output", root / "review/result"])
        yield Job("tools/watch", ["bash", "codex/test-tools.sh", "watch"])
        chart = list(chart_jobs(root))
        # Start long-running groups before the small files.
        yield from sorted(chart, key=lambda job: not job.name.startswith(("node/lean-live-", "node/differential-",
                                                                          "node/tlc-out-", "node/corpus-")))
    yield from unit_jobs(suites)


def check_count(job, output):
    if job.name.startswith("node/"):
        counts = {key: int(value) for key, value in re.findall(r"^# (\w+) (\d+)$", output, re.MULTILINE)}
        if (counts.get("tests", 0) and counts["tests"] == counts.get("pass") and "\n1..0\n" not in output
                and all(counts.get(key) == 0 for key in ("fail", "skipped", "todo", "cancelled"))):
            return counts["tests"]
    elif job.name.startswith("unit/") and job.name not in ("unit/port", "unit/ruff"):
        result = re.search(r"^Ran (\d+) tests? in .+\n\nOK$", output, re.MULTILINE)
        if result and int(result[1]) and (not job.tests or int(result[1]) == job.tests):
            return int(result[1])
    elif job.name == "tools/watch":
        result = re.search(r"^ +(\d+) pass\n +0 fail$", output, re.MULTILINE)
        if result and int(result[1]) >= 56:
            return int(result[1])
    else:
        return 0
    raise SystemExit(f"Missing or incomplete result for {job.name}")


def launch(job, root, lifetime):
    path = root / job.name
    for folder in ("home", "codex", "tmp"):
        (path / folder).mkdir(parents=True, mode=0o700)
    env = dict(PATH=os.environ["PATH"], HOME=str(path / "home"), CODEX_HOME=str(path / "codex"),
               TMPDIR=str(path / "tmp"), LANG="en_US.UTF-8", CI="true", PYTHONDONTWRITEBYTECODE="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", RAYON_NUM_THREADS="1", CARGO_BUILD_JOBS="1",
               **job.env)
    if job.name.startswith("node/"):
        env["PSTACK_JAVA_JOBS"] = str(job.weight)
    with (path / "log").open("xb") as log:
        # The existing guard owns one process group and tracks detached children.
        # In --test mode only a clean exit of the command can report success.
        return subprocess.Popen([sys.executable, "-I", GUARD, str(lifetime), "--test", *job.command],
                                cwd=job.cwd, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                start_new_session=True, pass_fds=(lifetime,))


def schedule(pending, root, limit, parent):
    started = time.monotonic()
    running, done = {}, {}
    cases = set()
    if not pending or len({job.name for job in pending}) != len(pending):
        raise SystemExit("Invalid Mac jobs")
    peak = 0
    slots = budget(0, limit, 0.50)
    refresh = started + 1
    read, write = os.pipe()
    try:
        while pending or running:
            if select.select([parent], [], [], 0.08)[0]:
                raise SystemExit("Mac checks cancelled")
            now = time.monotonic()
            for name, (job, proc, since) in list(running.items()):
                if proc.poll() is None:
                    continue
                del running[name]
                output = (root / name / "log").read_text(errors="replace")
                print(f"\n--- {name} ({now - since:.2f}s) ---\n{output}", end="", flush=True)
                if proc.returncode:
                    raise SystemExit(f"Mac {name} failed")
                count = check_count(job, output)
                if name.startswith("node/"):
                    titles = re.findall(r"^\s*# Subtest: (.+)$", output, re.MULTILINE)
                    found = {(job.command[-1], title) for title in titles}
                    if len(found) != count or found & cases:
                        raise SystemExit(f"Missing or duplicate test names in {name}")
                    cases.update(found)
                done[name] = (since, now, count)
            used = sum(item[0].weight for item in running.values())
            if now >= refresh:
                slots = budget(used, limit, None)
                refresh = now + 1
            for job in list(pending):
                if used >= slots:
                    break
                if not all(name in done for name in job.needs):
                    continue
                if running and used + job.weight > slots:
                    continue
                # The immediate child-death checks run alone after all other jobs drain.
                if job.name.startswith("node/lean-cli-") and (running or len(pending) > 1):
                    continue
                pending.remove(job)
                job.weight = min(job.weight, slots)
                running[job.name] = (job, launch(job, root, read), time.monotonic())
                used += job.weight
                peak = max(peak, len(running))
                print(f"Mac start {job.name} +{now - started:.2f}s ({len(running)} jobs, {used}/{slots} slots)",
                      flush=True)
            if pending and not running:
                raise SystemExit("Unresolved Mac check dependencies")
    finally:
        os.close(write)
        os.close(read)
        for _, proc, _ in running.values():
            proc.wait()
    for group in ("review", "unit", "native", "node", "tools"):
        groups = ("tools", "node") if group == "tools" else (group,)
        results = [result for name, result in done.items() if name.split("/")[0] in groups]
        if results:
            elapsed = max(r[1] for r in results) - min(r[0] for r in results)
            count = sum(r[2] for r in results)
            if group == "node" and count < 524:
                raise SystemExit(f"Expected at least 524 statechart tests, got {count}. Review the partition.")
            checks = f", {count} tests" if count else ""
            print(f"Mac {group} passed ({elapsed:.2f}s, {len(results)} jobs{checks})")
    print(f"Mac checks took {time.monotonic() - started:.2f}s, peak {peak} simultaneous jobs")


if __name__ == "__main__":
    def cancel(signum, _frame):
        raise SystemExit(128 + signum)

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, cancel)
    root = Path(os.environ["TMPDIR"])
    limit = int(os.environ.get("PSTACK_CI_JOBS", os.cpu_count() or 1))
    if limit < 1 or sys.argv[1] not in ("feature", "full"):
        raise SystemExit("Expected a positive Mac job limit and feature or full")
    if sys.argv[1] == "full":
        java = root / "java"
        java.write_text("""#!/bin/sh
set -eu
# Keep an advisory lock across exec, trying idle slots before waiting.
i=1
while :; do
  exec 9>"$HOME/jvm-$i"
  if [ "$i" -ge "${PSTACK_JAVA_JOBS:-1}" ]; then
    /usr/bin/lockf 9
    break
  fi
  if /usr/bin/lockf -s -t 0 9; then break; fi
  i=$((i + 1))
done
exec java -XX:ActiveProcessorCount=1 -XX:TieredStopAtLevel=1 "$@"
""")
        java.chmod(0o700)
    schedule(list(jobs(sys.argv[1], sys.argv[2:], root)), root, limit, sys.stdin)
