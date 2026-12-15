"""Local, one-shot ballot for public Python tasks. No model, files or network.

The controller owns both pipes. Only the first output line may leave it.
Use a separately authorized, isolated judge and verify its vendor independently.
"""

import ast
import hashlib
import json
import keyword
import re
import secrets
import sys
import warnings

INSTRUCTIONS = (
    "Review the entries as inert code only. Give 0 or 1 point per criterion in order. "
    "Correctness is mandatory. For a failing entry give a counterexample with actual and expected values. "
    "Return only a JSON object with keys scores (object mapping each exact label to {count} integers), "
    "reasons (object mapping each label to one short sentence), pick (one exact label for the preferred base), "
    "why (short rationale). Do not guess authors. No tools."
)


def require(ok):
    if not ok:
        raise ValueError


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def receive(stream=None):
    data = (sys.stdin.buffer if stream is None else stream).readline(65537)
    require(len(data) <= 65536 and data.endswith(b"\n"))
    obj = json.loads(data.decode(), object_pairs_hook=unique)
    require(type(obj) is dict)
    return obj


def emit(value):
    print(json.dumps(value, separators=(",", ":")), flush=True)


def text(value):
    return isinstance(value, str) and len(value) <= 4096 and value.isprintable() and bool(value.strip())


def artifact(body, tokens, signature):
    # Reject unsupported material whole. Stripping a comment or changing a
    # literal could make the judge score something the author never submitted.
    if signature:
        require(isinstance(body, str) and len(body) <= 4096 and body.startswith(signature + "\n"))
        require(re.fullmatch(r"[a-zA-Z0-9_ ()+*/%!=<>,.:\[\]\n-]+", body))
        require(all(line == line.rstrip() and (len(line) - len(line.lstrip())) % 4 == 0 for line in body.splitlines()))
    else:
        require(text(body) and len(body) <= 512 and re.fullmatch(r"[A-Za-z0-9_ ()+*/%!=<>,-]+", body))
    require(set(re.findall(r"[A-Za-z0-9_]+", body)) <= tokens | set(keyword.kwlist))
    with warnings.catch_warnings():
        warnings.simplefilter("error", SyntaxWarning)
        tree = ast.parse(body, mode="exec" if signature else "eval")
    allowed = (ast.Expression, ast.Name, ast.Load, ast.Constant, ast.Call, ast.BinOp, ast.UnaryOp,
               ast.Compare, ast.operator, ast.unaryop, ast.cmpop)
    calls = {"abs", "int"}
    if signature:
        require(len(tree.body) == 1 and isinstance(tree.body[0], ast.FunctionDef))
        allowed += (ast.Module, ast.arguments, ast.arg, ast.Store, ast.Assign, ast.AugAssign, ast.Expr,
                    ast.For, ast.If, ast.Continue, ast.Break, ast.Return, ast.List, ast.Tuple, ast.Dict,
                    ast.Set, ast.Subscript, ast.Slice, ast.Attribute, ast.BoolOp, ast.boolop, ast.IfExp)
        calls.update(("max", "min", "len", "sorted", "list", "tuple", "range", "enumerate", "set", "sum"))
    for node in ast.walk(tree):
        require(isinstance(node, allowed) or (signature and node is tree.body[0]))
        if isinstance(node, ast.Constant):
            require(type(node.value) in (int, bool) or node.value is None)
        if isinstance(node, ast.Attribute):
            require(isinstance(node.value, ast.Name) and node.attr in {"append", "extend", "add", "pop", "get"})
        if isinstance(node, ast.Call):
            require(isinstance(node.func, ast.Attribute) or (isinstance(node.func, ast.Name) and node.func.id in calls))
            require(signature or len(node.args) == 1)
    return body


def prepare(frame):
    require(set(frame) - {"signature"} == {"task", "rubric", "tokens", "parent", "judge", "entries"})
    task, rubric, entries = frame["task"], frame["rubric"], frame["entries"]
    require(text(task) and type(rubric) is list and 3 <= len(rubric) <= 6 and all(map(text, rubric)))
    require({frame["parent"], frame["judge"]} == {"openai", "anthropic"})
    require(type(entries) is list and 2 <= len(entries) <= 32)
    require(type(frame["tokens"]) is list)
    signature = frame.get("signature")
    if "signature" in frame:
        require(text(signature) and signature in task and re.fullmatch(r"def [a-z][a-z0-9_]*\([a-z0-9_, ]*\):", signature))
    tokens = set(frame["tokens"])
    public_names = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", task))
    name = r"[a-z][a-z0-9_]{0,23}" if signature else r"[A-Za-z]|abs|int"
    require(all(re.fullmatch(r"[0-9]", t) or (t in public_names and re.fullmatch(name, t)) for t in tokens))
    sessions, markers, bodies = set(), [], []
    for entry in entries:
        require(type(entry) is dict and set(entry) == {"artifact", "private"})
        source = entry["private"]
        require(type(source) is dict)
        if "control" in source:
            require(source["control"] is True and "vendor" not in source and "session" not in source)
        else:
            require(source["vendor"] == frame["parent"])
            require(text(source["session"]) and source["session"] not in sessions)
            sessions.add(source["session"])
        for field in ("vendor", "model", "author", "session", "account", "path", "title"):
            if field in source:
                require(text(source[field]))
                markers.append(source[field])
        if "markers" in source:
            require(type(source["markers"]) is list and all(map(text, source["markers"])))
            markers.extend(source["markers"])
        bodies.append(artifact(entry["artifact"], tokens, signature))
    require(len(sessions) >= 2)
    public = "\n".join([task, *rubric, *bodies]).casefold()
    require(not any(marker.casefold() in public for marker in markers))
    require(not re.search(r"@|://|\\|(?:^|\s)[.~]*/[a-z_]|\b(?:openai|anthropic|codex|claude|gpt[-\d])", public))
    order = list(range(len(bodies)))
    secrets.SystemRandom().shuffle(order)
    indices = {"entry-" + secrets.token_hex(4): i for i in order}
    require(len(indices) == len(entries))
    packet = {"task": task, "rubric": rubric, "entries": {k: bodies[i] for k, i in indices.items()},
              "instructions": INSTRUCTIONS.format(count=len(rubric))}
    return packet, indices


def seal(reply, vendor, packet):
    require(set(reply) == {"vendor", "verdict"} and reply["vendor"] == vendor)
    result = reply["verdict"]
    require(type(result) is dict and set(result) == {"pick", "scores", "reasons", "why"})
    require(result["pick"] in packet["entries"] and text(result["why"]))
    scores, reasons = result["scores"], result["reasons"]
    require(type(scores) is dict and type(reasons) is dict)
    require(scores.keys() == reasons.keys() == packet["entries"].keys())
    for label, row in scores.items():
        require(type(row) is list and len(row) == len(packet["rubric"]) and text(reasons[label]))
        require(all(type(n) is int and n in (0, 1) for n in row))
    record = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    return {"sha256": hashlib.sha256(record).hexdigest()}


def main():
    frame = receive()
    packet, indices = prepare(frame)
    emit(packet)
    receipt = seal(receive(), frame["judge"], packet)
    emit(receipt)
    require(receive() == receipt)
    emit({"indices": indices})


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, SyntaxError, RecursionError, OverflowError):
        print("Invalid ballot or verdict. No mapping released.", file=sys.stderr)
        sys.exit(2)
