"""Dependency graph, explicit handoff projection and repair boundaries."""
import re
from graphlib import CycleError, TopologicalSorter

from pstack_protocol import Refusal, require

FIELDS = {"findings", "decisions", "evidence"}
SECRET = re.compile(
    r"(?i)password|passwd|secret|credential|api[-_ ]?key|authorization|cookie|bearer|"
    r"private key|token\s*[:=]|(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-)\S+|"
    r"[\w+/.=-]{32,}|://\S+@|[\w.+-]+@[\w.-]+\.\w+|/(?:Users|home)/"
)


def validate_graph(plan):
    tasks = {t["id"]: t for t in plan["tasks"]}
    graph = {}
    for key, task in tasks.items():
        deps = task.setdefault("depends_on", [])
        require(isinstance(deps, list) and all(isinstance(x, str) and x in tasks for x in deps)
                and len(deps) == len(set(deps)), f"unknown or duplicate dependency for {key}")
        graph[key] = deps
        inputs = task.setdefault("inputs", {})
        require(isinstance(inputs, dict) and inputs.keys() <= set(deps) and len(inputs) <= 8,
                "inputs require at most 8 direct dependencies")
        for fields in inputs.values():
            require(isinstance(fields, list) and 1 <= len(fields) <= 3
                    and all(isinstance(f, str) and f in FIELDS for f in fields)
                    and len(fields) == len(set(fields)), "invalid dependency projection")
    try:
        order = list(TopologicalSorter(graph).static_order())
    except CycleError:
        raise Refusal("dependency cycle") from None
    if "integration" not in plan:
        return

    config = plan["integration"]
    require(isinstance(config, dict) and config.keys() <= {"test", "repair"}, "invalid integration")
    writers = {k for k, t in tasks.items() if t["write_paths"]}
    require(writers and not any(k.startswith("bundle-") for k in tasks),
            "integration requires writers and reserves bundle-*")
    ancestors = {}
    readers = set()
    for key in order:
        ancestors[key] = set(graph[key]).union(*(ancestors[d] for d in graph[key]))
        if writers & ancestors[key]:
            require(key not in writers and writers <= ancestors[key],
                    "integrated readers must depend on all writers, writers must be independent")
            readers.add(key)
            tasks[key]["combined"] = True
    if "test" in config:
        test = config["test"]
        if isinstance(test, dict):
            from pstack_runners import RUNNERS
            require(test.keys() == {"runner", "file"} and isinstance(test["runner"], str)
                    and test["runner"] in RUNNERS and isinstance(test["file"], str)
                    and re.fullmatch(RUNNERS[test["runner"]], test["file"]), "invalid fixed test selector")
        else:
            require(isinstance(test, str) and re.fullmatch(r"test_[a-zA-Z0-9_]{1,80}\.py", test),
                    "test must name one test_*.py module under tests/")
    require("test" in config or any(tasks[k]["role"] in ("reviewer", "verifier") for k in readers),
            "integration requires an integrated review, verification or test")
    if "repair" in config:
        fix = config["repair"]
        require(isinstance(fix, dict) and fix.keys() == {"writer", "on", "limit"}
                and isinstance(fix["writer"], str) and fix["writer"] in writers
                and type(fix["limit"]) is int and 1 <= fix["limit"] <= 2,
                "repair requires one writer, trigger and limit 1..2")
        trigger = fix["on"]
        require(isinstance(trigger, str) and (
            (trigger == "@test" and "test" in config) or
            (trigger in readers and tasks[trigger]["role"] in ("reviewer", "verifier"))),
            "repair trigger must be @test or an integrated reviewer/verifier")


def redact(line):
    if SECRET.search(line) or not line.isprintable() or any(c in line for c in "<>"):
        return "[redacted]"
    return line


def share(row, fields):
    # Never forward arbitrary tool output, assignments, raw prompts, paths or handoffs.
    return {"source": row["id"], "role": row["role"], "attempt": len(row["attempts"]),
            "records": {k: [redact(s)[:240] for s in row["result"][k][:3]] for k in fields}}


def context(task, rows):
    return [share(rows[key], fields) for key, fields in sorted(task["inputs"].items())]


def explain(rows, budget, bundle):
    # Derive blocked state on a copy. A resumed prerequisite can make the task ready again.
    for key in TopologicalSorter({k: r.get("depends_on", []) for k, r in rows.items()}).static_order():
        row = rows[key]
        if row["status"] != "pending":
            continue
        missing = {k: rows[k]["status"] for k in row.get("depends_on", []) if rows[k]["status"] != "succeeded"}
        if missing:
            row.update(status="blocked", blocked_by=missing, handoff="waiting for successful dependencies")
        elif budget:
            row.update(status="blocked", handoff=budget)
        elif row.get("combined") and bundle.get("status") not in ("ready", "tested", "succeeded"):
            row.update(status="blocked", handoff="integration: " + bundle.get("status", "not ready"))
