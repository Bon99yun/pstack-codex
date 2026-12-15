"""Correlate one new parent's direct children. Never persist message bodies or receipt challenges."""
import hashlib
import json
import re
import secrets
import sys

CALLS = {"collabAgentToolCall", "collabToolCall"}
TERMINAL = {"completed", "failed", "interrupted"}
STATE = {"errored": "failed", "interrupted": "interrupted", "shutdown": "shutdown", "notFound": "lost"}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def identifier(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value))


def direct(thread, parent):
    source = thread.get("source")
    sub = source.get("subAgent") if isinstance(source, dict) else None
    spawn = sub.get("thread_spawn") if isinstance(sub, dict) else None
    if (isinstance(spawn, dict) and thread.get("parentThreadId") == parent
            and spawn.get("parent_thread_id") == parent
            and type(spawn.get("depth")) is int and spawn["depth"] == 1):
        return spawn
    return None


def project(item):
    """Normalize only unambiguous bindings. Legacy scalar status never proves delivery."""
    if item["type"] == "collabAgentToolCall":
        return item["receiverThreadIds"], item["agentsStates"]
    spawn = item.get("tool") in ("spawnAgent", "spawn_agent")
    tid = item.get("newThreadId" if spawn else "receiverThreadId")
    status = item.get("agentStatus")
    if isinstance(status, str):
        status = {"status": status}
    return ([tid] if tid else []), ({tid: status} if tid and status else {})


def replay(parent, events):
    """Reduce the redacted facts in observation order. An audit log is not an authorization."""
    children, issues, notes = {}, set(), set()
    finished = {}
    for e in events:
        op = e["op"]
        if op in ("warning", "invalid"):
            (issues if op == "invalid" else notes).add(e["reason"])
            continue
        if op == "parent":
            finished[e["turn"]] = e["status"]
            if e["status"] != "completed":
                issues.add("parent_" + e["status"])
            continue
        tid = e["id"]
        if op == "spawn":
            if tid == parent or tid in children or e["turn"] in finished:
                issues.add("duplicate_or_late_spawn")
                continue
            children[tid] = {"id": tid, "spawn_turn": e["turn"], "path": e.get("path"), "role": None, "linked": False,
                                 "turn": None, "status": "unknown", "result_sha256": None, "receipt": None,
                                 "closed": False, "unloaded": False, "diagnostics": []}
            continue
        if tid not in children:
            issues.add("unknown_child")
            continue
        row = children[tid]
        errors = row["diagnostics"]
        if op == "link":
            if (not e["direct"] or row["path"] not in (None, e["path"])
                    or row["linked"] and row["role"] != e["role"]):
                errors.append("ownership_or_role_mismatch")
            else:
                row.update(path=e["path"], role=e["role"], linked=True)
        elif op == "begin":
            if row["turn"] is not None or row["closed"]:
                errors.append("additional_or_late_turn")
            row.update(turn=e["turn"], status="running", result_sha256=None, receipt=None)
        elif op == "end":
            if row["turn"] != e["turn"] or row["status"] != "running" or row["closed"]:
                errors.append("unexpected_terminal")
            row.update(status=e["status"], result_sha256=e.get("sha256"))
        elif op == "history":
            if row["turn"] != e["turn"] or row["status"] != "completed" or row["result_sha256"] is not None:
                errors.append("history_mismatch")
            else:
                row["result_sha256"] = e["sha256"]
        elif op == "activity":
            if e["path"] and row["path"] not in (None, e["path"]):
                errors.append("activity_path_mismatch")
            if e["status"] in ("failed", "interrupted", "shutdown", "lost"):
                errors.append("reported_" + e["status"])
        elif op == "receipt":
            if (row["status"] != "completed" or row["turn"] != e["turn"] or not row["result_sha256"]
                    or e["sha256"] != row["result_sha256"] or e["actor"] != parent
                    or e["parent_turn"] != row["spawn_turn"] or e["parent_turn"] in finished
                    or row["closed"]):
                errors.append("mismatched_or_late_receipt")
            elif row["receipt"]:
                errors.append("duplicate_receipt")
            elif e["via"] not in ("wait", "acknowledged_delivery"):
                errors.append("unrecognized_receipt")
            else:
                row["receipt"] = e["via"]
        elif op == "closed":
            row["closed"] = True
        elif op == "unloaded":
            if row["closed"] and row["status"] in TERMINAL and e["actor"] == parent:
                row["unloaded"] = True
            else:
                errors.append("unconfirmed_unload")
        else:
            issues.add("unrecognized_fact")
    for row in children.values():
        missing = row["diagnostics"]
        if not row["linked"]:
            missing.append("missing_metadata")
        if not row["role"]:
            missing.append("missing_role")
        if row["path"] and any(c is not row and c["path"] == row["path"] for c in children.values()):
            missing.append("ambiguous_path")
        if row["receipt"] == "wait" and any(c is not row and c["result_sha256"] == row["result_sha256"]
                                             for c in children.values()):
            missing.append("indistinguishable_wait_results")
        if row["status"] != "completed":
            missing.append(row["status"])
        elif not row["result_sha256"]:
            missing.append("missing_final")
        if not row["receipt"]:
            missing.append("no_receipt")
        if finished.get(row["spawn_turn"]) != "completed":
            missing.append("parent_incomplete")
        row["verified"] = not missing
    if not children:
        issues.add("no_spawn")
    return {"parent": parent, "children": list(children.values()), "diagnostics": sorted(issues),
            "notes": sorted(notes), "verified": not issues and all(c["verified"] for c in children.values()),
            "all_unloaded": bool(children) and all(c["unloaded"] for c in children.values())}


class Trace:
    def __init__(self, parent):
        self.parent = parent
        self.events = []
        self.children = set()
        self.items = {}
        self.turns = {}
        self.terminal = {}
        self.finals = {}
        self.challenges = {}

    def add(self, op, **fields):
        self.events.append(dict(op=op, **fields))

    def invalid(self, reason):
        self.add("invalid", reason=reason)

    def summary(self):
        return replay(self.parent, self.events)

    def metadata(self, tid, thread):
        spawn = direct(thread, self.parent) or {}
        path, role = spawn.get("agent_path"), thread.get("agentRole")
        valid = (thread.get("id") == tid and isinstance(path, str)
                 and bool(re.fullmatch("/root/[a-z0-9_-]{1,128}", path))
                 and (role is None or identifier(role))
                 and spawn.get("agent_role") in (None, role))
        self.add("link", id=tid, direct=valid, path=path if valid else None, role=role if valid else None)

    def observe(self, method, params):
        """Accept only a new parent and its explicitly observed children."""
        tid = params.get("threadId")
        if not identifier(tid) or tid != self.parent and tid not in self.children:
            return
        try:
            if method == "thread/closed" and tid in self.children:
                self.add("closed", id=tid)
                self.finals.pop(tid, None)
                self.challenges.pop(tid, None)
            elif method == "error" and not params.get("willRetry"):
                if tid == self.parent:
                    self.invalid("parent_error")
                else:
                    self.add("activity", id=tid, path=None, status="failed")
            elif method in ("turn/started", "turn/completed"):
                turn = params["turn"]
                key = turn["id"]
                if not identifier(key):
                    raise ValueError
                if method == "turn/started":
                    if self.turns.get(tid) == key and (tid, key) not in self.terminal:
                        return
                    self.turns[tid] = key
                    if tid != self.parent:
                        self.finals.pop(tid, None)
                        self.challenges.pop(tid, None)
                        self.add("begin", id=tid, turn=key)
                    return
                status = turn["status"]
                if status not in TERMINAL or turn.get("error"):
                    status = "failed"
                for item in turn.get("items", []):
                    self.item(tid, key, item)
                if (tid, key) in self.terminal:
                    if self.terminal[tid, key] != status:
                        self.invalid("conflicting_terminal")
                    return
                if self.turns.get(tid) != key:
                    self.invalid("unmatched_turn")
                self.terminal[tid, key] = status
                if tid == self.parent:
                    self.add("parent", turn=key, status=status)
                else:
                    self.add("end", id=tid, turn=key, status=status,
                             sha256=digest(self.finals[tid]) if tid in self.finals else None)
            elif method == "item/completed":
                self.item(tid, params["turnId"], params["item"])
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            self.invalid("malformed_event")

    def item(self, tid, turn, item):
        kind = item["type"]
        if kind not in CALLS | {"subAgentActivity", "agentMessage"}:
            return
        if not identifier(item["id"]) or not identifier(turn):
            raise ValueError
        key = (tid, turn, item["id"])
        # The turn snapshot can repeat a live item with extra timing fields.
        mark = digest(json.dumps({k: v for k, v in item.items()
                                  if k not in ("startedAtMs", "completedAtMs", "contentTokenCount")}, sort_keys=True))
        if key in self.items:
            if self.items[key] != mark:
                self.invalid("conflicting_duplicate")
            return
        self.items[key] = mark
        if self.turns.get(tid) != turn or (tid, turn) in self.terminal:
            self.invalid("out_of_order_item")
            return
        if kind == "agentMessage":
            if tid != self.parent and item.get("phase") in (None, "final_answer") and item["text"].strip():
                if tid in self.finals:
                    self.invalid("ambiguous_final")
                elif len(item["text"].encode()) <= 32768:
                    self.finals[tid] = item["text"]
            return
        if tid != self.parent:
            # A direct child's send_message to /root is activity, never proof of delivery.
            if (kind == "subAgentActivity" and item.get("kind") == "interacted"
                    and item.get("agentThreadId") == self.parent and item.get("agentPath") == "/root"):
                self.add("activity", id=tid, path=None, status="interacted", target=self.parent)
                return
            self.invalid("nested_activity")
            return
        if kind == "subAgentActivity":
            child, path = item["agentThreadId"], item["agentPath"]
            if not identifier(child) or not re.fullmatch("/root/[a-z0-9_-]{1,128}", path):
                raise ValueError
            if item["kind"] == "started":
                self.spawn(turn, child, path)
            elif item["kind"] in ("completed", "interrupted", "interacted"):
                self.add("activity", id=child, path=path, status=item["kind"])
            else:
                self.invalid("unknown_activity")
            return
        if item["senderThreadId"] != self.parent or item["status"] != "completed":
            self.invalid("foreign_or_failed_call")
            return
        if item["tool"] not in ("spawnAgent", "spawn_agent", "wait", "closeAgent", "close_agent",
                                 "sendInput", "resumeAgent"):
            self.invalid("unknown_agent_tool")
            return
        ids, states = project(item)
        if (not isinstance(ids, list) or not isinstance(states, dict) or not all(map(identifier, ids))
                or len(set(ids)) != len(ids) or not states.keys() <= set(ids)):
            raise ValueError
        if item["tool"] in ("spawnAgent", "spawn_agent"):
            if len(ids) != 1:
                raise ValueError
            self.spawn(turn, ids[0], None)
        if not set(ids) <= self.children:
            self.invalid("unknown_receiver")
            return
        if item["tool"] == "wait" and not states:
            self.add("warning", reason="empty_wait")
        for child, state in states.items():
            status = state["status"]
            if status in STATE:
                self.add("activity", id=child, status=STATE[status], path=None)
            elif status == "completed":
                message = state.get("message")
                if item["tool"] == "wait" and isinstance(message, str) and message.strip():
                    self.receipt(child, turn, digest(message), "wait")
                elif item["tool"] == "wait":
                    self.add("warning", reason="empty_wait_result")
            elif status not in ("pendingInit", "running"):
                self.invalid("unknown_agent_state")

    def spawn(self, turn, child, path):
        if child == self.parent or child in self.children:
            self.invalid("duplicate_or_self_spawn")
            return
        self.children.add(child)
        self.add("spawn", turn=turn, id=child, path=path)

    def receipt(self, child, turn, fingerprint, via):
        self.add("receipt", id=child, turn=self.turns.get(child), actor=self.parent, parent_turn=turn,
                 sha256=fingerprint, via=via)

    def deliver(self, tid, turn, acknowledgement=None):
        """Supply only a verified direct child's final result to the same parent in the same turn."""
        row = next(c for c in self.summary()["children"] if c["id"] == tid)
        if (turn != row["spawn_turn"] or (self.parent, turn) in self.terminal or row["closed"]
                or row["status"] != "completed" or not row["linked"] or tid not in self.finals
                or set(row["diagnostics"]) - {"no_receipt", "parent_incomplete"}):
            raise ValueError
        if acknowledgement is None:
            if tid in self.challenges or row["receipt"]:
                raise ValueError
            nonce = self.challenges[tid] = secrets.token_hex(24)
            return {"threadId": tid, "role": row["role"], "result": self.finals[tid], "receipt": nonce}
        if (tid not in self.challenges or not isinstance(acknowledgement, str)
                or not secrets.compare_digest(self.challenges[tid], acknowledgement)):
            self.invalid("invalid_acknowledgement")
            raise ValueError
        del self.challenges[tid]
        self.receipt(tid, turn, digest(self.finals[tid]), "acknowledged_delivery")
        return {"received": True, "threadId": tid}

    async def history(self, rpc, tid):
        """Fill a missing final for an observed terminal only. Never infer order from stored history."""
        key = self.turns.get(tid)
        if self.terminal.get((tid, key)) != "completed" or tid in self.finals:
            return
        params = {"threadId": tid, "itemsView": "full", "limit": 32}
        seen, matches = set(), []
        for _ in range(8):
            page = await rpc("thread/turns/list", params)
            matches.extend(t for t in page["data"] if t["id"] == key)
            cursor = page.get("nextCursor")
            if cursor is None:
                break
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise ValueError
            seen.add(cursor)
            params["cursor"] = cursor
        else:
            raise ValueError
        turn, = matches
        if (turn["status"] != "completed" or turn.get("error") or turn.get("itemsView", "full") != "full"
                or key != self.turns.get(tid)):
            raise ValueError
        text, = [i["text"] for i in turn["items"] if i["type"] == "agentMessage"
                 and i.get("phase") in (None, "final_answer")]
        if not text.strip() or len(text.encode()) > 32768:
            raise ValueError
        self.finals[tid] = text
        self.add("history", id=tid, turn=key, sha256=digest(text))


if __name__ == "__main__":
    # Read only pstack's projected facts from an explicitly supplied JSONL stream.
    found = False
    for line in sys.stdin:
        if line.startswith('{"event": "native_summary",'):
            record = json.loads(line)
            print(json.dumps(replay(record["parent"], record["facts"]), sort_keys=True))
            found = True
    if not found:
        sys.exit("No native trace supplied")
