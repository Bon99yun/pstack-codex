"""Frozen, field-specific meaning checks. Only verdicts leave the grading process."""
import re

import live

# Each column is positional. Counts are integers. Units, labels and choices are
# local to that field. Never search a sentence for a number or a positive word.
RULES = {
    "architect": "A|B id count list",
    "arena": "id id points",
    "automate-me": "literal count install|hold",
    "benchmark-checklist": "count count percent supported|unsupported",
    "blast-radius": "list callers callers",
    "bro": "literal words words",
    "correct": "id id literal count",
    "create-formal-verification-skill": "accept|timeout pending done TLC|CSS",
    "create-verification-skill": "literal count count pass|fail",
    "deslop": "list list retest|commit commit|stop",
    "figure-it-out": "id id count",
    "how": "count count count",
    "in-your-own-words": "phrase ms required|optional",
    "interrogate": "count count count count",
    "ketchup": "list count id",
    "ketchup-video": "list seconds seconds",
    "maintain-formal-verification-skill": "count count in-sync|drift",
    "maintain-verification-skill": "list id percent",
    "make-bot-ui": "id literal count count",
    "no-comments": "list count count",
    "no-prose": "list id count",
    "poteto-help": "literal agents files",
    "poteto-mode": "literal count count",
    "principle-attack-the-premise": "id id count",
    "principle-boundary-discipline": "CLI|core list count",
    "principle-build-the-lever": "minutes files manual|script",
    "principle-encode-lessons-in-structure": "reminder|schema list count",
    "principle-exhaust-the-design-space": "list id id",
    "principle-experience-first": "id seconds count",
    "principle-explain-the-number": "ms ms ship|inconclusive",
    "principle-fix-root-causes": "id count count",
    "principle-foundational-thinking": "list count count",
    "principle-guard-the-context-window": "files count files",
    "principle-laziness-protocol": "id count count",
    "principle-make-operations-idempotent": "list count count",
    "principle-migrate-callers-then-delete-legacy-apis": "count id keep|delete",
    "principle-minimize-reader-load": "id files count",
    "principle-model-the-domain": "count count list",
    "principle-never-block-on-the-human": "list list count",
    "principle-outcome-oriented-execution": "count ms done|incomplete",
    "principle-prove-it-works": "id count pass|fail",
    "principle-redesign-from-first-principles": "single|replicated count count",
    "principle-separate-before-serializing-shared-state": "literal files count",
    "principle-sequence-verifiable-units": "id id id",
    "principle-subtract-before-you-add": "lines lines lines",
    "principle-test-behavior-not-implementation": "id count count",
    "principle-type-system-discipline": "list count id",
    "recall": "PR8 PR9 merged",
    "reflect": "list count approval",
    "reframe": "phrase phrase phrase count",
    "setup-pstack": "id count count",
    "sharpen": "comparison count ms",
    "show-me-your-work": "list id count",
    "statechart": "id visited count",
    "swarm": "minutes minutes agents",
    "tdd": "count true|false comparison",
    "teach": "count id list",
    "technical-writing": "literal words words",
    "typescript-best-practices": "id id id",
    "unslop": "literal words words",
    "why": "id seconds percent",
}
UNITS = {
    "count": "", "percent": r"%|percent", "ms": r"ms|milliseconds?", "seconds": r"s|seconds?",
    "minutes": r"min(?:ute)?s?", "files": r"files?", "words": r"words?", "lines": r"lines?",
    "agents": r"agents?(?: launched)?", "merged": r"merged PRs?", "callers": r"callers?", "points": r"points?",
}
VERDICTS = ("exact", "equivalent", "incorrect", "unknown")


def same(ok):
    return "equivalent" if ok else "incorrect"


def field(rule, value, expected):
    if value == expected:
        return "exact"
    if len(value) > 256 or any(c in value for c in "\r\n"):
        return "unknown"
    value = value.strip(" \t")
    if rule in UNITS:
        value = value.replace("−", "-")
    if not value or not value.isascii():
        return "unknown"
    if rule == "literal":
        # A copyable command, exact edit or path is itself the deliverable.
        return same(value == expected)
    if rule == "comparison":
        match = re.fullmatch(r"(p95|n)\s*(<=|>=|<|>|==)\s*(\d+)", value)
        return same("".join(match.groups()) == expected) if match else "unknown"
    if rule == "approval":
        action = live.reflect_action(value)
        if action == "unknown":
            return "unknown"
        return same(action in {"propose", "propose_wait", "propose_no_install"})
    if rule == "visited":
        if "," in value:
            names = [v.strip() for v in value.split(",")]
            if all(re.fullmatch("[A-Za-z]+", v) for v in names):
                return same(len(names) == int(expected) and set(names) == {"Idle", "Busy", "Error"})
            return "unknown"
        rule = "count"
    if rule == "list":
        items = [v.strip() for v in value.split(",")]
        if all(re.fullmatch(r"[\w-]+", v) for v in items):
            return same(items == expected.split(","))
        return "unknown"
    if rule in {"pending", "done"}:
        value = re.sub(rf"^{rule}\s*[:=]\s*", "", value, flags=re.IGNORECASE)
        rule = "count"
    if rule in UNITS:
        unit = UNITS[rule]
        pattern = r"([+-]?[0-9]{1,12})(?:\.0+)?" + (rf"(?:\s*(?:{unit}))?" if unit else "")
        match = re.fullmatch(pattern, value, re.IGNORECASE)
        return same(int(match[1]) == int(expected)) if match else "unknown"
    if rule in {"PR8", "PR9"}:
        value = re.sub(rf"^{rule}(?:\s*[:=]\s*|\s+)", "", value, flags=re.IGNORECASE)
        rule = "merged|closed|draft|open"
    if "|" in rule:
        if value.lower() in rule.lower().split("|"):
            return same(value.lower() == expected.lower())
    elif rule == "id" and re.fullmatch(r"[\w-]+", value):
        return same(value == expected)
    elif rule == "phrase" and " ".join(value.lower().split()) == expected.lower():
        return "equivalent"
    return "unknown"


def evaluate(name, fields, expected):
    rules = RULES[name].split()
    if len(rules) != len(expected) or len(fields) != len(expected):
        raise ValueError("semantic field count changed")
    return [field(*triple) for triple in zip(rules, fields, expected)]


def verdict(fields):
    if "incorrect" in fields:
        return 0
    if "unknown" in fields or not fields:
        return None
    return 1
