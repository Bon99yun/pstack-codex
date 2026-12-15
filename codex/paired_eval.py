"""Matched synthetic Codex turns. The only prompt difference is one exact SKILL.md block."""
import argparse
import json
import math
import re
import statistics
import time
import uuid
from pathlib import Path

import live
import review_live

ARMS = ("without", "with")
MEASURED = {"pass", "mismatch", "shape"}
TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")
ALLOWANCE = 2_000_000
RESERVE = 32_768
MODE = "paired-inline-v2"
LEGACY = "paired-inline-v1"
# Even an inline reference in automate-me can pull in a second (built-in) skill.
# These overrides are scoped to the process, identically on both sides.
OPTIONS = ("-c", 'skills.config=[{name="skill-creator",enabled=false}]')


def fingerprint(value):
    return live.sha(json.dumps(value, sort_keys=True, ensure_ascii=False).encode())


def prompts(question, body):
    prefix = ("Solve the isolated fictional task using any supplied skill. "
              "No filesystem, external actions, shell, web, tools or delegation.\n")
    suffix = ("Task: " + question +
              "\nReply only with one JSON array of strings, in requested order, no Markdown or extra keys.")
    block = "<skill>\n" + body + "\n</skill>\n"
    control = prefix + suffix
    treatment = prefix + block + suffix
    if (not body.strip() or body in control or "<skill>" in control or "</skill>" in control
            or treatment.count(body) != 1 or treatment.replace(block, "", 1) != control):
        raise ValueError("ambiguous skill injection")
    return control, treatment


def command(mode=MODE):
    if mode not in (MODE, LEGACY):
        raise ValueError("unknown evaluation profile")
    argv = live.command("codex", False)
    if mode == MODE:
        argv[-1:-1] = OPTIONS
    return argv


def design(version, mode=MODE, only=None):
    config = {"mode": mode, "model": live.MODEL, "effort": "low", "cli": version,
              "sandbox": "read-only", "approval": "never", "skill_source": "inline SKILL.md",
              "command_sha256": fingerprint(command(mode))}
    cases = live.cases()
    del cases[live.TEAM]
    if len(cases) != 61:
        raise ValueError("expected 61 skill pairs")
    jobs = []
    for index, (name, (question, expected)) in enumerate(cases.items()):
        body = (live.HERE / "pstack/skills" / name / "SKILL.md").read_text()
        pair = dict(zip(ARMS, prompts(question, body)))
        for arm in (ARMS[::-1] if index % 2 else ARMS):
            prompt = pair[arm]
            info = {"name": name, "arm": arm, "order": len(jobs) + 1,
                    "task_sha256": live.sha(question.encode()), "rubric_sha256": fingerprint(expected),
                    "skill_sha256": live.sha(body.encode()) if arm == "with" else None,
                    "prompt_sha256": live.sha(prompt.encode())}
            jobs.append((info, prompt, expected))
    if only is not None:
        if mode != MODE or only not in cases:
            raise ValueError("unknown skill or unsupported profile")
        config["only"] = only
        jobs = [j for j in jobs if j[0]["name"] == only]
    config["suite"] = fingerprint([config, [info for info, _, _ in jobs]])
    return config, jobs


def link(run_id, info):
    return dict(info, pair_id=fingerprint([run_id, info["name"], info["task_sha256"]]))


def validate(data, config, jobs):
    if (any(data.get(k) != v for k, v in config.items()) or not re.fullmatch("[a-f0-9]{32}", data["run_id"])
            or len(data["attempts"]) > len(jobs) or type(data["limit_tokens"]) is not int
            or not 0 < data["limit_tokens"] <= ALLOWANCE):
        raise ValueError("suite, version, profile or call budget differs")
    seen = set()
    for row, (info, _, expected) in zip(data["attempts"], jobs):
        if any(row.get(k) != v or k not in row for k, v in link(data["run_id"], info).items()):
            raise ValueError("mixed pair, prompt, injection or order")
        tid = row.get("thread_sha256")
        if tid is not None:
            if not re.fullmatch("[a-f0-9]{64}", tid) or tid in seen:
                raise ValueError("invalid or repeated thread")
            seen.add(tid)
        if row["status"] in {"pass", "mismatch"}:
            checks = row.get("checks")
            if (not isinstance(checks, list) or len(checks) != len(expected)
                    or any(type(ok) is not bool for ok in checks) or all(checks) != (row["status"] == "pass")
                    or not re.fullmatch("[a-f0-9]{64}", row.get("response_sha256", ""))):
                raise ValueError("inconsistent grading evidence")


def counters(row):
    usage = row.get("usage") or {}
    if (any(type(usage.get(k)) is not int or usage[k] < 0 for k in TOKENS)
            or usage["cached_input_tokens"] > usage["input_tokens"] or not usage["input_tokens"]):
        return {}
    return {**{k: usage[k] for k in TOKENS}, "tokens": usage["input_tokens"] + usage["output_tokens"]}


def grade(row, expected):
    status = row.get("status", "not_run")
    known = (status in MEASURED and row.get("messages") == 1 and row.get("thread_sha256")
             and row.get("tools") == [] and row.get("exit", 0) == 0)
    if not known:
        return {"status": status, "exact": None, "audit": "unresolved"}
    exact = status == "pass"
    if status == "mismatch":
        # validate() has already bound this arm to the exact current prompt.
        # Reuse the old finite full-array audit without changing its .10 hash policy.
        audit = review_live.audit({k: v for k, v in row.items() if k != "prompt_sha256"}, expected)
    else:
        audit = "exact" if exact else "unresolved"
    result = {"status": status, "exact": int(exact), "audit": audit,
              "failed_fields": [i + 1 for i, ok in enumerate(row.get("checks", [])) if not ok], **counters(row)}
    if row.get("name") == "reflect":
        result["reflect_action"] = next((label for label in live.REFLECT_ACTIONS
                                         if row.get("reflect_actions") == [label]), "unknown")
    seconds = row.get("seconds")
    if type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0:
        result["seconds"] = seconds
    return result


def summary(data, design_info=None, exclude_time=()):
    config, jobs = design_info or design(data["cli"], data["mode"], data.get("only"))
    validate(data, config, jobs)
    metrics = ("exact", "seconds", "tokens", *TOKENS)
    rows = data["attempts"]
    exclude = set(exclude_time)
    if exclude - {info["name"] for info, _, _ in jobs}:
        raise ValueError("unrecognized time exclusion")
    pairs = []
    for i in range(0, len(jobs), 2):
        info, _, expected = jobs[i]
        record = {"name": info["name"], "pair_id": link(data["run_id"], info)["pair_id"],
                  "first": info["arm"], "task_sha256": info["task_sha256"]}
        if config["mode"] == LEGACY and any("$skill-creator" in prompt for _, prompt, _ in jobs[i:i + 2]):
            record["isolation_warning"] = "legacy: reference can trigger a second built-in skill"
        actual = {r["arm"]: r for r in rows[i:i + 2]}
        for arm in ARMS:
            record[arm] = grade(actual.get(arm, {}), expected)
        record["delta"] = {key: round(record["with"][key] - record["without"][key], 2)
                           if all(record[arm].get(key) is not None for arm in ARMS) else None for key in metrics}
        record["timing"] = ("missing" if record["delta"]["seconds"] is None else
                            "wall_clock_gap" if any(r.get("clock_gap") for r in actual.values()) else
                            "excluded" if info["name"] in exclude else "included")
        pairs.append(record)
    totals = {arm: {} for arm in (*ARMS, "delta")}
    coverage = {}
    for key in metrics:
        complete = [p for p in pairs if p["delta"][key] is not None]
        coverage[key] = len(complete)
        for side, total in totals.items():
            total[key] = round(sum(p[side][key] for p in complete), 2) if complete else None
    for arm in ARMS:
        totals[arm]["equivalent_only"] = sum(p[arm]["audit"] == "equivalent" for p in pairs)
        totals[arm]["unresolved"] = sum(p[arm]["audit"] == "unresolved" for p in pairs)
    outcomes = {label: sum(p["delta"]["exact"] == value for p in pairs)
                for label, value in (("gain", 1), ("loss", -1), ("tie", 0), ("unconfirmed", None))}
    exact_groups = {label: [p["name"] for p in pairs if tuple(p[arm]["exact"] for arm in ARMS) == values]
                    for label, values in (("both", (1, 1)), ("with_only", (0, 1)),
                                          ("without_only", (1, 0)), ("neither", (0, 0)))}
    timed = [p for p in pairs if p["timing"] == "included"]
    timing = {"pairs": len(timed), "excluded": [p["name"] for p in pairs if p["timing"] != "included"]}
    for side in (*ARMS, "delta"):
        seconds = [p[side]["seconds"] for p in timed]
        timing[side] = {"total": round(sum(seconds), 2) if timed else None,
                        "median": round(statistics.median(seconds), 3) if timed else None}
    return {**config, "run_id": data["run_id"], "calls": len(rows), "paired_counts": coverage,
            "isolation_unconfirmed": [p["name"] for p in pairs if p.get("isolation_warning")],
            "exact_groups": exact_groups, "comparable_seconds": timing,
            "totals": totals, "outcomes": outcomes, "pairs": pairs, "difference": "with minus without",
            "observed_tokens": sum(counters(r).get("tokens", 0) for r in rows),
            "missing_usage": sum(not counters(r) for r in rows),
            "interpretation": "One pair per task. Exact and secondary audit are separate. No general quality inference."}


def run(folder, version, limit=ALLOWANCE, only=None):
    if type(limit) is not int or not 0 < limit <= ALLOWANCE:
        raise ValueError("invalid token allowance")
    config, jobs = design(version, only=only)
    path = folder / "ab.json"
    if path.is_symlink():
        raise ValueError("unsafe evaluation journal")
    data = json.loads(path.read_bytes()) if path.exists() else {
        **config, "run_id": uuid.uuid4().hex, "limit_tokens": limit, "attempts": []}
    if data["limit_tokens"] != limit:
        raise ValueError("do not raise or replace a run's token allowance")
    validate(data, config, jobs)
    rows = data["attempts"]
    started = time.monotonic()
    live.save(path, data)
    for info, prompt, expected in jobs[len(rows):]:
        if any(r["status"] not in MEASURED or not counters(r) for r in rows):
            break  # no automatic replay, including an interrupted reservation
        if sum(counters(r)["tokens"] for r in rows) + RESERVE > limit:
            break
        row = dict(link(data["run_id"], info), status="reserved")
        rows.append(row)
        live.save(path, data)
        row["started_unix"] = time.time()
        row.update(live.measure(info["name"], prompt, expected, fixture_options=OPTIONS))
        row["wall_seconds"] = round(time.time() - row["started_unix"], 2)
        row["clock_gap"] = abs(row["wall_seconds"] - row["seconds"]) > 2
        if row["status"] in MEASURED and row.get("messages") != 1:
            row["status"] = "ambiguous_response"
        live.save(path, data)
        validate(data, config, jobs)
        print(row["order"], row["name"], row["arm"], row["status"], counters(row).get("tokens"), flush=True)
    report = summary(data, (config, jobs))
    live.save(folder / "ab-summary.json", report)
    print("paired outcomes", report["outcomes"], "observed tokens", report["observed_tokens"],
          "elapsed seconds this invocation", round(time.monotonic() - started, 2))
    return int(report["outcomes"]["unconfirmed"] != 0 or report["missing_usage"] != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Recompute a paired report offline. No model calls.")
    parser.add_argument("journal", type=Path)
    parser.add_argument("--exclude-time", action="append", default=[], metavar="SKILL",
                        help="omit this whole pair from comparable_seconds only, preserving all measurements")
    args = parser.parse_args()
    print(json.dumps(summary(json.loads(args.journal.read_bytes()), exclude_time=args.exclude_time),
                     ensure_ascii=False, indent=2))
