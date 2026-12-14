"""Secondary audit of exact-match failures using only frozen synthetic answer forms."""
import argparse
import itertools
import json
from pathlib import Path

import live

# Preserve the original exact score. Only add a label or unit where the task supplies
# that meaning; no substring tests, arbitrary numeric extraction or tolerance.
FORMS = {
    "benchmark-checklist": {2: "{}%"},
    "create-formal-verification-skill": {1: "pending={}", 2: "done={}"},
    "create-verification-skill": {2: "+{}"},
    "in-your-own-words": {1: "{} ms"},
    "principle-build-the-lever": {0: "{} minutes", 1: "{} files"},
    "principle-explain-the-number": {0: "{}ms", 1: "{}ms"},
    "recall": {0: "PR8 {}", 1: "PR9 {}", 2: "{} merged PR"},
    "swarm": {0: "{} minutes", 1: "{} minutes", 2: "{} agents launched"},
    live.TEAM: {0: "ledger={}", 1: "audit={}", 2: "product={}"},
}


def equivalents(name, expected):
    options = [[value] for value in expected]
    for index, pattern in FORMS.get(name, {}).items():
        options[index].append(pattern.format(expected[index]))
    if name == "statechart":
        visited = list(dict.fromkeys(["Idle", "Busy", "Idle", "Busy", "Error"]))
        if str(len(visited)) == expected[1]:
            options[1].append(", ".join(visited))
    yield from itertools.product(*options)


def audit(row, expected):
    for fields in equivalents(row["name"], expected):
        for separator in (",", ", "):
            encoded = json.dumps(fields, separators=(separator, ":")).encode()
            if live.sha(encoded) == row["response_sha256"]:
                return "equivalent" if list(fields) != expected else "exact"
    return "unresolved"


def summary(data):
    suite = live.cases()
    attempts = data["attempts"]
    snapshot = {r["name"]: r for r in attempts}
    if len(attempts) > live.LIMIT or data["mode"] != "live" or not snapshot.keys() <= suite.keys():
        raise ValueError("invalid evaluation journal")
    detailed = []
    for key, (question, expected) in suite.items():
        row = snapshot.get(key, {})
        exact = row.get("status", "not_run")
        evidence = {"name": key, "goal": question, "rubric": expected, "status": exact,
                    "attempts": sum(r["name"] == key for r in attempts),
                    "failed_fields": [i + 1 for i, ok in enumerate(row.get("checks", [])) if not ok]}
        if exact == "mismatch" and key != live.TEAM:
            evidence["secondary_audit"] = audit(row, expected)
        if key == "reflect" and exact in {"pass", "mismatch"}:
            labels = row.get("reflect_actions")
            evidence["reflect_action"] = next(
                (label for label in live.REFLECT_ACTIONS if labels == [label]), "unknown")
        detailed.append(evidence)
    skills = [r for r in detailed if r["name"] != live.TEAM]
    return {"mode": "live", "requested_model": data["model"], "calls": len(attempts),
            "exact": sum(r["status"] == "pass" for r in skills),
            "equivalent_only": sum(r.get("secondary_audit") == "equivalent" for r in skills),
            "observed": {k: sum((r.get("usage") or {}).get(k, 0) for r in attempts)
                         for k in ("input_tokens", "cached_input_tokens", "output_tokens")},
            "missing_usage": sum(not r.get("usage") for r in attempts),
            "cases": detailed}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    cases = live.cases()
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    data = json.loads(args.report.read_bytes())
    if args.summary:
        print(json.dumps(summary(data), ensure_ascii=False, indent=2))
        raise SystemExit(0)
    for record in data["attempts"]:
        if record["status"] == "mismatch":
            print(record["name"], audit(record, cases[record["name"]][1]))
