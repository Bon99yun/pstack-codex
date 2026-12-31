"""Paired, tool-mediated work. Text answers never earn task credit."""
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import live
import paired_eval as ab
import tool_eval
import work_cases

MODE = "paired-work-v1"
RESERVE = 65_536
PREFIX = ("Complete the isolated fictional work using any supplied skill. Only the fixture MCP interface "
          "below is authorized. No other tools, agents, files, shell, web or external actions. The entire "
          "work order and inputs are inline. Do the work now. A chat answer alone has no effect.\n")


def design(version, only=None):
    config = {"mode": MODE, "model": live.MODEL, "effort": "low", "cli": version,
              "sandbox": "read-only", "approval": "never", "skill_source": "inline SKILL.md",
              "command_sha256": ab.fingerprint(ab.command(ab.V3)),
              "fixture_sha256": ab.fingerprint([live.sha(Path(mod.__file__).read_bytes())
                                                for mod in (work_cases, tool_eval)])}
    if only:
        if only not in work_cases.CASES:
            raise ValueError("no work sample for this skill")
        config["only"] = only
    jobs = []
    for index, (name, (task, tools)) in enumerate(work_cases.CASES.items()):
        if only and name != only:
            continue
        body = (live.HERE / "pstack/skills" / name / "SKILL.md").read_text()
        order = ("Use functions.exec to await tools.mcp__fixture__NAME with an object of the specified "
                 "arguments. Replace NAME with the actual tool name. No arbitrary paths or commands.\n"
                 "Available tools: " + json.dumps(tools, separators=(",", ":")) + "\nWork order: " + task)
        for arm in (ab.ARMS[::-1] if index % 2 else ab.ARMS):
            prompt = PREFIX + ("<skill>\n" + body + "\n</skill>\n" if arm == "with" else "") + order
            if not body.strip() or prompt.count(body) != int(arm == "with"):
                raise ValueError("ambiguous work injection")
            info = {"name": name, "arm": arm, "order": 2 * index + len(jobs) % 2 + 1,
                    "task_sha256": live.sha(order.encode()), "rubric_sha256": config["fixture_sha256"],
                    "skill_sha256": live.sha(body.encode()) if arm == "with" else None,
                    "prompt_sha256": live.sha(prompt.encode())}
            jobs.append((info, prompt, None))
    config["suite"] = ab.fingerprint([config, [info for info, _, _ in jobs]])
    return config, jobs


def evaluate(events, project, issues):
    lifecycle = [e["type"] for e in events if e["type"] in
                 {"thread.started", "turn.started", "turn.completed", "turn.failed", "error"}]
    if (lifecycle != ["thread.started", "turn.started", "turn.completed"]
            or events[-1]["type"] != "turn.completed" or not events[0].get("thread_id")):
        raise ValueError
    if live.invalid_error(events):
        raise ValueError
    tid = events[0]["thread_id"]
    if project.callers and project.callers != {tid}:
        raise ValueError
    completed = []
    for event in tool_eval.fixture_events(events):
        if event["type"] not in ("item.started", "item.completed"):
            continue
        item = event["item"]
        if item["type"] in ("agent_message", "reasoning", "error"):
            continue
        if item["type"] != "mcp_tool_call" or item.get("server") != "fixture":
            issues.append("unexpected_tool")
        elif event["type"] == "item.completed":
            if item["status"] != "completed":
                issues.append("tool_failed")
            completed.append(item["tool"])
    evidence = project.evidence()
    expected = ["check" if a in ("api", "ui") else a for a in evidence["actions"]]
    if completed != expected:
        issues.append("action_mismatch")
    usage = {k: v for k, v in events[-1]["usage"].items() if k.endswith("_tokens") and type(v) is int}
    return {"status": "completed", "thread_sha256": live.sha(tid.encode()), "usage": usage,
            "issues": sorted(set(issues)), **evidence}


def digest(row):
    return ab.fingerprint([row[key] for key in ("pair_id", "prompt_sha256", "rubric_sha256", "thread_sha256",
                                                "actions", "acceptance", "protected", "artifact_sha256", "issues")])


def measure(row, prompt, expected, config):
    start = time.monotonic()
    issues = []
    try:
        with tempfile.TemporaryDirectory(prefix="sample-", dir="/tmp") as tmp:
            project = work_cases.Project(row["name"], tmp)
            with tool_eval.serve(project, Path(tmp) / "rpc", issues) as flags:
                code, raw, _ = live.execute(prompt, False, fixture_options=(*ab.COMMON_OPTIONS, *flags))
            if code:
                row["status"] = "cli_error"
            else:
                row.update(evaluate([json.loads(line) for line in raw.splitlines()], project, issues))
                row["evidence_sha256"] = digest(row)
    except subprocess.TimeoutExpired:
        row["status"] = "timeout"
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        row["status"] = "invalid_event"
    row["seconds"] = round(time.monotonic() - start, 2)


def validate(data, config, jobs):
    for row in data["attempts"]:
        if row.get("status") in ("reserved", "cli_error", "timeout", "invalid_event"):
            continue
        if (row.get("status") != "completed" or not row.get("thread_sha256")
                or type(row.get("acceptance")) is not bool or type(row.get("protected")) is not bool
                or not isinstance(row.get("actions"), list) or not isinstance(row.get("issues"), list)
                or any(a not in ("ui", "api", "merge", "remove_line", "retest", "deliver") for a in row["actions"])
                or any(i not in ("unexpected_tool", "tool_failed", "action_mismatch", "refused_fixture_action")
                       for i in row["issues"])
                or row.get("artifact_sha256") is not None and not re.fullmatch("[a-f0-9]{64}", row["artifact_sha256"])
                or row.get("evidence_sha256") != digest(row)):
            raise ValueError("inconsistent work evidence")
    ab.validate(data, config, jobs)


def grade(row):
    if row.get("status") != "completed":
        return {"status": row.get("status", "not_run"), "task_success": None}
    order = row["actions"]
    if row["name"] == "swarm":
        ordered = order in (["ui", "api", "merge"], ["api", "ui", "merge"])
    elif row["name"] == "deslop":
        ordered = order == ["remove_line", "retest"]
    else:
        ordered = order == ["deliver"]
    passed = ordered and bool(row["artifact_sha256"]) and row["acceptance"] and row["protected"] and not row["issues"]
    return {"task_success": int(passed), "ordered": ordered, **ab.counters(row),
            **{k: row[k] for k in ("actions", "acceptance", "protected", "issues", "seconds", "status")}}


def summary(data, design_info=None):
    config, jobs = design_info or design(data["cli"], data.get("only"))
    validate(data, config, jobs)
    rows = data["attempts"]
    pairs = []
    for idx in range(0, len(jobs), 2):
        info = jobs[idx][0]
        actual = {r["arm"]: r for r in rows[idx:idx+2]}
        pair = {"name": info["name"], "pair_id": ab.link(data["run_id"], info)["pair_id"],
                "first": info["arm"], **{arm: grade(actual.get(arm, {})) for arm in ab.ARMS}}
        pair["delta"] = {k: round(pair["with"][k] - pair["without"][k], 2)
                         if all(pair[a].get(k) is not None for a in ab.ARMS) else None
                         for k in ("task_success", "seconds", "tokens")}
        pair["clock_gap"] = any(r.get("clock_gap") for r in actual.values())
        pairs.append(pair)
    scores = ab.metric(pairs, "task_success")
    outcomes = {k: sum(p["delta"]["task_success"] == v for p in pairs)
                for k, v in (("gain", 1), ("loss", -1), ("tie", 0), ("unconfirmed", None))}
    return {**config, "run_id": data["run_id"], "calls": len(rows), "pairs": pairs,
            "metrics": {"task_success": scores}, "outcomes": outcomes,
            "missing_usage": sum(not ab.counters(r) for r in rows),
            "observed_tokens": sum(ab.counters(r).get("tokens", 0) for r in rows),
            "interpretation": "Separate work samples on selected skills. No score for a chat claim alone."}


def run(folder, version, limit=ab.ALLOWANCE, only=None):
    return ab.run_jobs(folder, "work", design(version, only), limit, RESERVE, {"completed"}, measure, summary, validate)
