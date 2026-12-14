"""One-way import of local format 1. No subprocess except the existing Git checks."""
import fcntl
import os
from collections import Counter

from pstack_contract import (
    PLUGIN,
    Refusal,
    atomic,
    digest,
    encode,
    identifier,
    owns,
    private,
    read_json,
    require,
    result_from,
)
from pstack_git import check_scopes, check_tree, identity, saved_patch, snapshot
from pstack_integration import checked_patch, fingerprint, writers
from pstack_usage import observe

LEGACY = tuple(f"0.15.51-codex.{n}" for n in range(4, 8))
# Format 2 is unchanged in .9. Preserve the actual producer even on a resumed .8 run.
FORMAT2 = {"0.15.51-codex.8", "0.15.51-codex.9"}
BACKUP = "checkpoint.v1.json"
SEAL = "migration.json"
TERMINAL = {"succeeded": "PASS", "issues": "ISSUES", "blocked": "BLOCKED"}
STATES = {*TERMINAL, "running", "failed", "timed_out", "cancelled", "interrupted"}


def verify_import(folder, state, finish=False):
    record = state.get("migration")
    sealed = folder / SEAL
    backup = folder / BACKUP
    if not record:
        require(not os.path.lexists(backup) and not os.path.lexists(sealed), "missing migration provenance")
        return
    require(record["version"] in LEGACY and record["source_sha256"] == digest(private(backup).read_bytes()),
            "damaged migration backup")
    if finish and not os.path.lexists(sealed):
        atomic(sealed, encode(record))
    require(private(sealed).read_bytes() == encode(record), "incomplete migration, repeat migrate")


def old_plan(plan):
    # .4 predates dependencies, cost tracking and integration.
    require("integration" not in plan and not plan["budget"] and not plan["prices"]
            and all(not t["depends_on"] and not t["inputs"] for t in plan["tasks"]),
            "unsupported additions to legacy plan")
    source = {k: v for k, v in plan.items() if k not in ("prices", "budget")}
    source["tasks"] = [{k: v for k, v in t.items() if k not in ("depends_on", "inputs")} for t in plan["tasks"]]
    return source


def attempts(row, task, plan, early):
    revision = row.get("revision", 0)
    seen = Counter()
    records = row["attempts"]
    require(isinstance(records, list) and row["status"] in STATES | {"pending"}, "unknown task state")
    for index, item in enumerate(records):
        if early:
            require(not {"usage", "complete_usage", "revision", "estimated_usd_micros"} & item.keys(),
                    "unexpected legacy usage fields")
            item.update(usage=None, estimated_usd_micros=None, revision=0)
        rev = item["revision"]
        require(type(rev) is int and 0 <= rev <= revision and (not index or rev >= records[index-1]["revision"])
                and item["status"] in STATES and type(item["started"]) is int, "invalid attempt")
        seen[rev] += 1
        require(seen[rev] <= task["retries"] + 1, "attempt limit mismatch")
        if item["usage"] is not None:
            check = {"model": item["model"]}
            observe(check, {"total": item["usage"]}, plan["prices"])
            require(not check.get("uncertain") and check["usage"] == item["usage"]
                    and item["estimated_usd_micros"] == check["estimated_usd_micros"], "usage mismatch")
        else:
            require(item["estimated_usd_micros"] is None, "cost without usage")
    if row["status"] == "pending":
        require(not seen[revision] or (task["idempotent"] and seen[revision] <= task["retries"]
                and records[-1]["status"] in {"failed", "timed_out", "interrupted", "cancelled"}),
                "pending task would replay completed work")
        return
    require(records and records[-1]["status"] == row["status"] and records[-1]["revision"] == revision,
            "task and attempt disagree")
    if row["status"] in TERMINAL:
        result = result_from(encode(row["result"]).decode(), row["id"], row.get("changes", []))
        require(result["status"] == TERMINAL[row["status"]], "task and evidence disagree")
        row["result"] = result
    else:
        require("result" not in row, "unexpected result")
    if row["status"] == "running":
        records[-1]["status"] = "interrupted"
        row.update(status="interrupted", handoff="review the interrupted attempt before any retry")


def evidence(root, folder, state, row):
    changes = row.get("changes", [])
    require(row.get("transfer") in (None, "applying", "applied") and
            (not row.get("transfer") or row["status"] == "succeeded"), "invalid transfer state")
    require(isinstance(changes, list) and all(owns(row["write_paths"], p) for p in changes)
            and bool(changes) == bool(row.get("patch_sha256")), "invalid recorded changes")
    if changes:
        patch = saved_patch(folder, row)
        if row.get("transfer") == "applied":
            require(snapshot(root, row["write_paths"], changes) == (changes, patch),
                    "applied patch differs, reconcile manually")
    if row.get("git_dir") and not row.get("removed"):
        if "changes" in row:
            checked_patch(root, folder, state, row)
        else:
            check_tree(root, folder / "trees" / row["id"], state["owner"], row)
    elif changes:
        require(row.get("removed") and row.get("transfer") == "applied", "missing retained tree")


def convert(root, folder, state, plan, expected):
    early = state["version"] == LEGACY[0]
    require(state["format"] == 1 and state["version"] in LEGACY and not state.get("unreaped")
            and "migration" not in state, "unknown or unreconciled legacy checkpoint")
    require(state["plan_sha256"] == digest(encode(old_plan(plan) if early else plan))
            and all(state[k] == expected[k] for k in ("id", "owner", "max_parallel"))
            and state["tasks"].keys() == expected["tasks"].keys(), "legacy plan, owner or revision differs")
    if early:
        require(not {"integration", "history", "bundle", "budget"} & state.keys(), "unsupported .4 fields")
        state.update(budget={}, integration=None, history=[], plan_sha256=expected["plan_sha256"])
    require(state["budget"] == plan["budget"] and state["integration"] == plan.get("integration"),
            "legacy budget or integration differs")
    config = state["integration"] or {}
    rule = config.get("repair", {})
    history = state["history"]
    require(isinstance(history, list) and len(history) <= rule.get("limit", 0)
            and isinstance(config.get("test", ""), str), "invalid legacy integration or repair count")
    private(folder / "trees", True)
    for task in plan["tasks"]:
        key = task["id"]
        row = state["tasks"][key]
        if early:
            require(not {"revision", "combined", "depends_on", "feedback"} & row.keys(), "unsupported .4 task")
            row.update(combined=False, depends_on=[])
        require(all(row[k] == v for k, v in expected["tasks"][key].items() if k not in ("status", "attempts")),
                "legacy task scope changed")
        revision = len(history) if row["combined"] or key == rule.get("writer") else 0
        require(row.get("revision", 0) == revision, "invalid repair revision")
        if row.get("feedback"):
            require(history and key == rule.get("writer") and row["feedback"] ==
                    dict(history[-1]["feedback"], digest=history[-1]["digest"]), "invalid repair feedback")
        check_scopes(root, row["write_paths"], state["owner"]["base"])
        attempts(row, task, plan, early)
        evidence(root, folder, state, row)
    paths = [p for writer in writers(state) for p in writer["write_paths"]]
    bundles = [*history] + ([state["bundle"]] if "bundle" in state else [])
    for index, bundle in enumerate(bundles):
        require(config and identifier(bundle["id"]) == f"bundle-{index}" and bundle["write_paths"] == paths
                and bundle["status"] in {"assembling", "ready", "testing", "tested", "awaiting_approval",
                                         "succeeded", "failed", "test_failed", "interrupted", "cancelled"},
                "unsafe legacy bundle")
        evidence(root, folder, state, bundle)
        if index < len(history):
            require(bundle["superseded_by_repair"] == rule["writer"] and not bundle.get("transfer"),
                    "invalid prior bundle")
            continue
        if bundle["status"] in {"testing", "assembling"}:
            bundle.update(status="interrupted", handoff="inspect retained integration artifacts")
        if bundle.get("digest") or bundle["status"] in {"ready", "awaiting_approval", "succeeded", "tested"}:
            require(bundle["digest"] == fingerprint(state, bundle), "bundle digest mismatch")
        if config.get("test") and bundle["status"] in {"tested", "succeeded"}:
            require(bundle["passed_test"] == bundle["digest"] and bundle["test_exit"] == 0
                    and bundle["test"] == config["test"], "missing prior test evidence")
            if not bundle.get("transfer"):
                # A historical test result is evidence only. Do not let a .5/.6 early
                # exit (or even a completed .7 test) authorize a new apply.
                bundle["previous_test"] = {k: bundle.pop(k) for k in ("passed_test", "test_exit", "test")}
                bundle.update(status="awaiting_approval", handoff="review digest and explicitly reapprove test")
    state.update(active=None, format=2, version=PLUGIN["version"])


def migrate(root, folder, plan):
    from pstack_jobs import load, new_state, save

    fd = os.open(folder, os.O_RDONLY)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refusal("active run, wait for completion") from None
        path = private(folder / "checkpoint.json")
        data = read_json(path, 16 * 1024 * 1024)
        state = data["state"]
        require(data.keys() == {"state", "sha256"} and digest(encode(state)) == data["sha256"]
                and type(state["format"]) is int and state["id"] == folder.name, "damaged checkpoint")
        if state["format"] == 2:
            require(state["version"] in FORMAT2
                    and state["owner"] == identity(root) and state["plan_sha256"] == digest(encode(plan)),
                    "not a matching migrated run")
            verify_import(folder, state, finish=True)
            load(root, folder, plan)
            return {"id": state["id"], "migrated": False, "version": state["version"]}
        require(not os.path.lexists(folder / SEAL), "refuse to roll back a completed migration")
        raw = path.read_bytes()
        require(raw == encode(data), "noncanonical checkpoint")
        version = state["version"]
        convert(root, folder, state, plan, new_state(identity(root), plan))
        state["migration"] = {"version": version, "source_sha256": digest(raw)}
        backup = folder / BACKUP
        if not os.path.lexists(backup):
            atomic(backup, raw)
        require(private(backup).read_bytes() == raw == private(path).read_bytes()
                and state["owner"] == identity(root), "backup or checkout changed")
        save(folder, state)
        verify_import(folder, state, finish=True)
        return {"id": state["id"], "migrated": True, "from": version, "version": PLUGIN["version"],
                "backup": BACKUP, "authorized": False}
    finally:
        os.close(fd)
