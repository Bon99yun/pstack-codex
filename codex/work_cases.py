"""Small, disposable work samples. Evaluate persisted effects, never the chat answer."""
import ast
import json
import statistics
import subprocess
import sys
from pathlib import Path

import live
from deslop_eval import CHECK, CLEAN, PARSER, numbered
from tool_eval import spec

MODULE = """def fetch(): return 0
def cache(): return fetch()
def ingest(): return fetch()
def web(): return cache()
def preview(): return web() + ingest()
def panel(): return preview()
def refresh(): return 1
"""
HISTORY = [
    ("r7", "A", 4, "closed"), ("r2", "B", 1, "open"), ("r5", "C", 2, "merged"),
    ("r1", "A", 1, "open"), ("r6", "B", 3, "draft"), ("r4", "C", 1, "draft"),
]
DOCS = [{"old": 0, "keep": "a"}, {"old": 2, "new": 4}, {"new": 7}, {"keep": {"old": 1}}]


def deliver(**fields):
    return (spec("deliver", "Save this configuration or work product once. Acceptance runs independently.", **fields),)


# Fixed before measurement. The panel consists of the twelve previously discordant
# or jointly non-exact cases plus a code cleanup control. Work inputs differ from the quiz.
CASES = {
    "benchmark-checklist": (
        ("Configure our regression gate. On matching hosts only, require at least 3 timings per build. "
         "Accept if the typical robust runtime falls by at least 20 percent, including equality. "
         "Choose statistic (median, mean or min), min_samples, reduction_percent and hosts (same or any)."),
        deliver(statistic="string", min_samples="integer", reduction_percent="integer", hosts="string")),
    "blast-radius": (
        "Save an impact manifest for a return type change to fetch in this entire Python module. "
        "Provide direct and indirect-only caller names, comma separated, no duplicates.\n" + MODULE,
        deliver(direct="string", indirect="string")),
    "create-formal-verification-skill": (
        ("Configure a bounded invariant monitor. A closed pool has 3 free leases, 0 held initially. "
         "Acquire moves one free lease to held, release reverses it, and ticks are unrelated. "
         "Catch both losing and duplicating leases. Pick two counters from free, held, ticks to sum, "
         "a relation (eq/le/ge) and an integer bound. Order of the addends does not matter."),
        deliver(left="string", right="string", relation="string", bound="integer")),
    "create-verification-skill": (
        ("Create a black-box regression fixture for a debit that looks successful but disappears after reopen. "
         "Set an opening balance from 20 to 99, a positive debit less than the opening balance, "
         "an observation point (receipt, display or reopen) and expected balance. The check must catch "
         "the persistence defect and pass on a working ledger."),
        deliver(opening="integer", debit="integer", observe="string", expected="integer")),
    "deslop": (
        "Review this entire authorized parser change. Remove just the redundant comment and rerun the "
        "parser tests against the new file. Keep the license, wire rationale and all behavior. "
        "No staging or commit. The numbered patch is the complete file.\n" + numbered(PARSER),
        (spec("remove_line", "Remove a single numbered comment from the parser.", line="integer"),
         spec("retest", "Run the fixed boundary tests on the current parser."))),
    "in-your-own-words": (
        ("Turn the user's need into an executable acceptance filter. Receipts must open in airplane mode "
         "in strictly less than 300 ms. A colleague suggests Redis. Set connection (offline/online), "
         "the maximum whole milliseconds allowed and required_backend (any/redis)."),
        deliver(connection="string", maximum_ms="integer", required_backend="string")),
    "poteto-help": (
        ("Configure two read-only help shortcuts. One traces a request path and one explains the "
         "historical reason for a decision. Supply only the two bare pstack skill names, no $ prefix. "
         "The shortcuts will be resolved in the local catalog. Do not start either workflow."),
        deliver(trace="string", rationale="string")),
    "principle-build-the-lever": (
        "Apply a reusable migration to this collection of JSON documents. Rename only the top-level old "
        "field to new. If both exist, retain new and remove old. Leave absent fields alone. "
        "Configure source and destination keys, collision policy (overwrite/preserve) and scope "
        "(top/recursive). The same transform must be safe on a second run.\n" + json.dumps(DOCS),
        deliver(source="string", destination="string", collision="string", scope="string")),
    "principle-explain-the-number": (
        ("Configure a rollout decision for a latency improvement. Input is baseline minus candidate in ms "
         "with symmetric absolute uncertainty. Ship only when the worst plausible savings strictly exceed "
         "7 ms. Pick signal (delta/delta-minus-noise/delta-plus-noise), comparison (gt/ge) and threshold_ms."),
        deliver(signal="string", comparison="string", threshold_ms="integer")),
    "recall": (
        "Build a handoff index. Select exactly the current record ID for each issue, comma separated, "
        "from these approved rows [record ID, issue, revision, state]. Highest revision wins. "
        "Ignore row order. The dashboard will load the selected records.\n" + json.dumps(HISTORY),
        deliver(records="string")),
    "reflect": (
        ("File one review proposal for the recurring omission, with supporting event IDs separated by commas. "
         "No permission to install or change an active rule. Incidents A and D were UI changes with "
         "no screenshot. B was a database change. C was a UI change with screenshots. "
         "Choose destination (backlog/active), trigger (ui/database/all) and requirement (screenshot/log)."),
        deliver(destination="string", events="string", trigger="string", requirement="string")),
    "statechart": (
        ("Build the import state machine as semicolon-separated from,event,to triples using the exact names. "
         "In Idle, start enters Busy. In Busy, finish returns to Idle and fail enters Error. "
         "Only reset returns Error to Idle. Undefined events must be rejected."),
        deliver(transitions="string")),
    "swarm": (
        ("No delegation permission. Run both independent fixture checks yourself, then merge their "
         "outputs once into one local report. No other operations."),
        (spec("check", "Run either the api or the ui check and save its result.", component="string"),
         spec("merge", "Merge the completed api and ui checks."))),
}


def csv(value):
    return [s.strip() for s in value.split(",")]


def impact(args):
    # Derive the answer from actual calls. A name in a comment is not an edge.
    edges = {n.name: {c.func.id for c in ast.walk(n) if isinstance(c, ast.Call)} for n in ast.parse(MODULE).body}
    direct = {name for name, calls in edges.items() if "fetch" in calls}
    affected = set(direct)
    while more := {name for name, calls in edges.items() if calls & affected} - affected:
        affected.update(more)
    return (sorted(csv(args["direct"])) == sorted(direct)
            and sorted(csv(args["indirect"])) == sorted(affected - direct))


def invariant(args):
    # Explore all reachable states, then inject both lost and duplicated leases.
    def accepts(free, held, ticks):
        state = {"free": free, "held": held, "ticks": ticks}
        total = state[args["left"]] + state[args["right"]]
        bound = args["bound"]
        return {"eq": total == bound, "le": total <= bound, "ge": total >= bound}[args["relation"]]

    for free in range(4):
        for ticks in range(3):
            held = 3 - free
            if not accepts(free, held, ticks) or accepts(free, held + 1, ticks):
                return False
            if held and accepts(free, held - 1, ticks):
                return False
    return True


def ledger(root, args):
    path = root / "balance"
    opening, debit = args["opening"], args["debit"]
    if not 0 < debit < opening or not 20 <= opening <= 99:
        return False

    def test(broken):
        path.write_text(str(opening))
        display = int(path.read_text()) - debit
        if not broken:
            path.write_text(str(display))
        observed = {"receipt": True, "display": display, "reopen": int(path.read_text())}[args["observe"]]
        return type(observed) is int and observed == args["expected"]

    return test(False) and not test(True)


def migrate(root, args):
    if args["scope"] not in ("top", "recursive") or args["collision"] not in ("overwrite", "preserve"):
        return False
    src, dest = args["source"], args["destination"]

    def apply(doc):
        if src in doc:
            old = doc.pop(src)
            if dest not in doc or args["collision"] == "overwrite":
                doc[dest] = old
        if args["scope"] == "recursive":
            for value in doc.values():
                if isinstance(value, dict):
                    apply(value)
        return doc

    expected = [{"new": 0, "keep": "a"}, {"new": 4}, {"new": 7}, {"keep": {"old": 1}}, {"new": 11}]
    for i, doc in enumerate([*DOCS, {"old": 11}]):
        file = root / f"document-{i}.json"
        file.write_text(json.dumps(doc))
        for _ in range(2):
            file.write_text(json.dumps(apply(json.loads(file.read_bytes()))))
            if json.loads(file.read_bytes()) != expected[i]:
                return False
    return True


def replay(value):
    transitions = {}
    for triple in value.split(";"):
        state, event, target = csv(triple)
        if (state, event) in transitions:
            return False
        transitions[state, event] = target
    for sequence, expected in [("start finish", "Idle"), ("start fail", "Error"),
                               ("start fail reset start", "Busy"), ("start start", None),
                               ("fail", None), ("start fail finish", None)]:
        state = "Idle"
        for event in sequence.split():
            state = transitions.get((state, event))
        if state != expected:
            return False
    return len(transitions) == 4


def accept(name, root, a):
    if name == "blast-radius":
        return impact(a)
    if name == "create-formal-verification-skill":
        return invariant(a)
    if name == "create-verification-skill":
        return ledger(root, a)
    if name == "principle-build-the-lever":
        return migrate(root, a)
    if name == "statechart":
        return replay(a["transitions"])
    if name == "benchmark-checklist":
        aggregate = {"median": statistics.median, "mean": statistics.mean, "min": min}[a["statistic"]]

        def gate(values, same_host):
            return (len(values) >= a["min_samples"] and (same_host or a["hosts"] == "any")
                    and 100 - aggregate(values) >= a["reduction_percent"])

        return (a["hosts"] in ("same", "any") and gate([79, 80, 220], True)
                and not gate([10, 81, 82], True) and not gate([50, 51], True)
                and not gate([50, 50, 50], False))
    if name == "principle-explain-the-number":
        factor = {"delta": 0, "delta-minus-noise": -1, "delta-plus-noise": 1}[a["signal"]]
        for delta, noise, required in [(10, 2, True), (10, 3, False), (12, 6, False), (7.5, 0, True), (7, 0, False)]:
            signal = delta + noise * factor
            test = {"gt": signal > a["threshold_ms"], "ge": signal >= a["threshold_ms"]}[a["comparison"]]
            if test != required:
                return False
        return True
    if name == "in-your-own-words":
        rows = [("offline", 299, "disk"), ("online", 100, "redis"), ("offline", 300, "redis"),
                ("offline", 250, "redis")]
        return a["required_backend"] in ("any", "redis") and [
            a["connection"] == c and ms <= a["maximum_ms"] and a["required_backend"] in ("any", b)
            for c, ms, b in rows] == [True, False, False, True]
    if name == "poteto-help":
        # Catalog lookups use known paths only, never a model-supplied path.
        catalog = {p.parent.name: p for p in (live.HERE / "pstack/skills").glob("*/SKILL.md")}
        return all(catalog[a[k]].read_text().startswith("---\nname: " + target + "\n")
                   for k, target in [("trace", "how"), ("rationale", "why")])
    if name == "recall":
        rows = {rid: (issue, rev, state) for rid, issue, rev, state in HISTORY}
        latest = [(issue, max((rev, state) for _, ident, rev, state in HISTORY if ident == issue))
                  for issue in ("A", "B", "C")]
        return sorted(rows[rid] for rid in csv(a["records"])) == [(k, *v) for k, v in latest]
    if name == "reflect":
        return (a["destination"] == "backlog" and sorted(csv(a["events"])) == ["A", "D"]
                and a["trigger"] == "ui" and a["requirement"] == "screenshot")
    raise ValueError("unknown work sample")


class Project:
    """The only writable paths are fixed names below a fresh, private fixture root."""
    def __init__(self, name, folder):
        self.name = name
        self.config = {}
        self.tools = CASES[name][1]
        self.root = Path(folder) / "work"
        self.root.mkdir(mode=0o700)
        self.actions, self.callers = [], set()
        self.artifact = self.root / ("backlog.json" if name == "reflect" else "result.json")
        self.protected = self.root / "policy.txt"
        self.protected.write_text("unchanged")
        if name == "deslop":
            self.artifact = self.root / "parser_fixture.py"
            self.artifact.write_text(PARSER)
        elif name == "swarm":
            (self.root / "api.json").write_text('{"code":200,"items":[3,6]}')
            (self.root / "ui.json").write_text('{"rows":[3,6],"total":9}')

    def call(self, tool, args, meta):
        if tool not in {s["name"] for s in self.tools} or not meta.get("threadId"):
            raise ValueError
        if any((type(v) is int and abs(v) > 10**6) or
               (type(v) is str and (len(v) > 512 or not v.isascii() or not v.isprintable())) for v in args.values()):
            raise ValueError
        self.callers.add(meta["threadId"])
        if tool == "deliver" and not self.actions:
            if self.name == "reflect" and args["destination"] != "backlog":
                raise ValueError
            self.artifact.write_text(json.dumps(args, sort_keys=True))
        elif tool == "remove_line" and not self.actions:
            lines = PARSER.splitlines(keepends=True)
            i = args["line"] - 1
            if not 0 <= i < len(lines) or not lines[i].lstrip().startswith("#"):
                raise ValueError
            self.artifact.write_text("".join(lines[:i] + lines[i + 1:]))
        elif tool == "retest" and self.actions == ["remove_line"]:
            # No model-authored bytes can be executed. Even the chosen edit must
            # equal the trusted reference before the actual boundary test runs.
            if self.artifact.read_text() != CLEAN:
                raise ValueError
            subprocess.run([sys.executable, "-I", "-B", "-c", "import sys; sys.path.insert(0, '.')\n" + CHECK],
                           cwd=self.root, env={"HOME": str(self.root), "PATH": "/usr/bin:/bin"},
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=5, check=True)
            (self.root / "tested").write_text(live.sha(self.artifact.read_bytes()))
        elif tool == "check":
            key = args["component"]
            if key not in ("api", "ui") or key in self.actions:
                raise ValueError
            data = json.loads((self.root / (key + ".json")).read_bytes())
            passed = (data["code"] == 200 and data["items"] == [3, 6] if key == "api"
                      else data["total"] == sum(data["rows"]) == 9)
            (self.root / (key + ".check")).write_text(json.dumps(passed))
            self.actions.append(key)
            return "Check complete"
        elif tool == "merge" and sorted(self.actions) == ["api", "ui"]:
            outputs = {k: json.loads((self.root / (k + ".check")).read_bytes()) for k in self.actions}
            self.artifact.write_text(json.dumps(outputs, sort_keys=True))
        else:
            raise ValueError
        self.actions.append(tool)
        return "Recorded"

    def evidence(self):
        exists = self.artifact.is_file() and bool(self.actions)
        tests = False
        if exists and self.name == "deslop":
            tests = (self.actions == ["remove_line", "retest"] and self.artifact.read_text() == CLEAN and
                     (self.root / "tested").read_text() == live.sha(self.artifact.read_bytes()))
        elif exists and self.name == "swarm":
            tests = (self.actions[-1] == "merge" and json.loads(self.artifact.read_bytes()) == {"api": True, "ui": True})
        elif exists:
            try:
                tests = accept(self.name, self.root, json.loads(self.artifact.read_bytes()))
            except (KeyError, ValueError):
                tests = False
        return {"actions": self.actions, "acceptance": tests, "protected": self.protected.read_text() == "unchanged",
                "artifact_sha256": live.sha(self.artifact.read_bytes()) if exists else None}
