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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    cases = live.cases()
    for record in json.loads(parser.parse_args().report.read_bytes())["attempts"]:
        if record["status"] == "mismatch":
            print(record["name"], audit(record, cases[record["name"]][1]))
