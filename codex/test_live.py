"""Synthetic controls only. Never dispatch a model from this suite."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import live
import managed_eval


def call(tool, ids, prompt=None, states=None):
    return {"type": "collab_tool_call", "sender_thread_id": "p", "receiver_thread_ids": ids,
            "status": "completed", "tool": tool, "prompt": prompt, "agents_states": states or {}}


def response(thread, answer):
    events = [{"type": "thread.started", "thread_id": thread}, {"type": "turn.started"},
              {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(answer)}},
              {"type": "turn.completed", "usage": {"input_tokens": 7}}]
    return 0, b"\n".join(json.dumps(event).encode() for event in events), b""


class Evaluation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        mock = patch.object(live, "execute", side_effect=AssertionError("no live calls"))
        self.execute = mock.start()
        self.addCleanup(mock.stop)

    def test_mutations_every_field(self):
        for key, (question, expected) in live.cases().items():
            self.assertEqual(live.grade(json.dumps(expected), expected)["status"], "pass")
            for pos in range(len(expected)):
                wrong = expected.copy()
                wrong[pos] += "?"
                self.assertEqual(live.grade(json.dumps(wrong), expected)["status"], "mismatch")
            for bad in (key, question, json.dumps(expected + ["extra"]), json.dumps([expected[0]] * len(expected))):
                self.assertNotEqual(live.grade(bad, expected)["status"], "pass")

    def test_equivalence_is_bounded(self):
        from review_live import FORMS, audit, equivalents
        cases = live.cases()
        for name in [*FORMS, "statechart"]:
            expected = cases[name][1]
            for fields in equivalents(name, expected):
                row = {"name": name, "response_sha256": live.sha(json.dumps(fields).encode())}
                self.assertEqual(audit(row, expected), "exact" if list(fields) == expected else "equivalent")
                row["response_sha256"] = live.sha(json.dumps([*fields[:-1], fields[-1] + "0"]).encode())
                self.assertEqual(audit(row, expected), "unresolved")

    def test_linkage_and_failure(self):
        states = {"a": {"status": "completed", "message": "ledger=33"},
                  "b": {"status": "completed", "message": "audit=2"}}
        items = [call("spawn_agent", ["a"], "ledger"), call("spawn_agent", ["b"], "audit"),
                 call("wait", ["a", "b"], states=states)]
        self.assertTrue(live.collaboration(items, "p")["verified"])
        for bad in [items[:2], items[1:], items + [items[0]], [items[0], *items],
                    [*items[:2], call("wait", [])], [items[0], items[0], items[-1]],
                    [dict(items[0], sender_thread_id="q"), *items[1:]]]:
            self.assertFalse(live.collaboration(bad, "p")["verified"])
        states["b"]["message"] = "ledger=33"
        self.assertFalse(live.collaboration(items, "p")["verified"])
        for state in ("interrupted", "shutdown", "errored", "running"):
            states["b"]["status"] = state
            self.assertFalse(live.collaboration(items, "p")["verified"])

    def test_fail_closed_transport_and_tool(self):
        key = "arena"
        expected = live.cases()[key][1]
        events = [json.loads(line) for line in response("thread", expected)[1].splitlines()]
        self.assertEqual(live.evaluate(events, key, expected)["status"], "pass")
        for broken in [events[1:], events + events, events[:-1], [],
                       [*events[:-1], {"type": "turn.failed"}, events[-1]]]:
            self.assertEqual(live.evaluate(broken, key, expected)["status"], "cli_error")
        events.insert(2, {"type": "item.started", "item": {"type": "command_execution"}})
        self.assertEqual(live.evaluate(events, key, expected)["status"], "unexpected_tool")

    def test_managed_pair(self):
        def reply(prompt, team):
            self.assertFalse(team)
            for role, (_, expected) in managed_eval.SLICES.items():
                if "pstack-" + role + '"' in prompt:
                    return response(role, expected)
            self.assertIn('["PASS", "fee", "23"]', prompt)
            self.assertIn('["PASS", "3", "1"]', prompt)
            return response("parent", ["23", "3", "68"])

        self.execute.side_effect = reply
        self.assertEqual(managed_eval.diagnose(self.folder), 0)
        with self.assertRaises(ValueError):
            managed_eval.diagnose(self.folder)
        self.assertEqual(self.execute.call_count, 3)

    def test_managed_failure_blocks_parent(self):
        self.execute.side_effect = [subprocess.TimeoutExpired("codex", 90), response("child", ["made up"])]
        self.assertEqual(managed_eval.diagnose(self.folder), 1)
        self.assertEqual(self.execute.call_count, 2)
        self.assertIsNone(json.loads((self.folder / "managed.json").read_bytes())["parent"])

    def test_ci_denied(self):
        with patch.dict(os.environ, CI="true"), self.assertRaises(ValueError):
            self.execute.side_effect = None
            self.execute.return_value = None
            # Exercise the real entry guard without calling a subprocess.
            with patch("sys.argv", ["live.py", "--live", "--output", str(self.folder)]), patch(
                    "argparse.ArgumentParser.error", side_effect=ValueError):
                live.main()

    def test_partial_summary(self):
        from review_live import summary
        data = {"mode": "live", "model": live.MODEL, "attempts": [
            {"name": "architect", "status": "timeout"}, {"name": "arena", "status": "pass",
                                                         "usage": {"input_tokens": 10, "output_tokens": 3}}]}
        result = summary(data)
        self.assertEqual(result["observed"]["input_tokens"], 10)
        self.assertEqual(result["missing_usage"], 1)
        self.assertEqual(result["exact"], 1)
        self.assertEqual(result["cases"][2]["status"], "not_run")
        with self.assertRaises(ValueError):
            summary(dict(data, mode="synthetic"))

    def test_resume_reserves_each_once(self):
        self.execute.side_effect = [(1, b"", b"401")]
        self.assertEqual(live.run(self.folder, False), 1)
        self.execute.side_effect = [(1, b"", b"401")]
        self.assertEqual(live.run(self.folder, True), 1)
        self.assertEqual(self.execute.call_count, 2)
        rows = json.loads((self.folder / "live.json").read_bytes())["attempts"]
        self.assertEqual([r["name"] for r in rows], ["architect", "arena"])


if __name__ == "__main__":
    unittest.main()
