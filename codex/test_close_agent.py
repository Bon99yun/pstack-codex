"""Offline protocol tests. No Codex login, network, or WebSocket dependency required."""

import json
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / "pstack/scripts"))
launcher = runpy.run_path(str(Path(__file__).parent / "pstack/scripts/pstack_codex.py"))
Lifecycle, Bridge, Refused = (launcher[k] for k in ("Lifecycle", "Bridge", "Refused"))


def child(tid="child", parent="parent", path="/root/a", depth=1, state="idle"):
    return {
        "id": tid, "parentThreadId": parent, "status": {"type": state},
        "source": {"subAgent": {"thread_spawn": {
            "parent_thread_id": parent, "agent_path": path, "depth": depth,
        }}},
    }


class CloseTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.life = Lifecycle(self.rpc)
        self.life.parents.add("parent")
        self.threads = {"child": child()}
        self.loaded = {"parent", "child"}
        self.release = []
        self.status = "unsubscribed"
        self.notify = True
        self.after = {"parent"}
        self.completed()

    def completed(self, tid="child", status="completed"):
        self.life.observe("turn/completed", {"threadId": tid, "turn": {"status": status}})

    async def rpc(self, method, params):
        if method == "thread/loaded/list":
            return {"data": list(self.loaded)}
        tid = params["threadId"]
        if method == "thread/read":
            self.assertFalse(params["includeTurns"])
            return {"thread": self.threads[tid]}
        self.assertEqual(method, "thread/unsubscribe")
        self.release.append(tid)
        if self.notify:
            self.life.observe("thread/closed", {"threadId": tid})
        self.loaded = self.after
        return {"status": self.status}

    async def test_path_then_no_repeat(self):
        result = await self.life.close_agent("parent", "/root/a")
        self.assertEqual(result, {"status": "unloaded", "threadId": "child", "historyDeleted": False})
        with self.assertRaises(Refused):
            await self.life.close_agent("parent", "child")
        self.assertEqual(self.release, ["child"])

    async def test_interrupted_by_id(self):
        self.completed(status="interrupted")
        self.assertEqual((await self.life.close_agent("parent", "child"))["status"], "unloaded")

    async def test_unknown_or_other_caller(self):
        for parent, target in [("child", "child"), ("parent", "parent"), ("parent", "a"),
                               ("parent", None), ("other", "/root/a")]:
            with self.assertRaises(Refused):
                await self.life.close_agent(parent, target)
        self.assertFalse(self.release)

    async def test_ownership_and_idle_checks(self):
        for thread in [child(parent="foreign"), child(depth=2), child(state="active"),
                       child(tid="wrong"), dict(child(), source="cli"),
                       dict(child(), parentThreadId="foreign"),
                       dict(child(parent="foreign"), parentThreadId="parent")]:
            self.threads["child"] = thread
            with self.assertRaises(Refused):
                await self.life.close_agent("parent", "child")
        self.assertFalse(self.release)

    async def test_new_turn_invalidates_old_result(self):
        self.life.observe("turn/started", {"threadId": "child"})
        with self.assertRaises(Refused):
            await self.life.close_agent("parent", "child")
        self.assertFalse(self.release)

    async def test_ambiguous_path(self):
        self.threads["other"] = child("other")
        self.loaded.add("other")
        self.completed("other")
        with self.assertRaises(Refused):
            await self.life.close_agent("parent", "/root/a")
        self.assertFalse(self.release)

    async def test_partial_page(self):
        self.life.rpc = AsyncMock(return_value={"data": ["parent", "child"], "nextCursor": "next"})
        with self.assertRaises(Refused):
            await self.life.close_agent("parent", "child")
        self.life.rpc.assert_awaited_once_with("thread/loaded/list", {})

    async def test_unconfirmed_is_not_success(self):
        with patch("asyncio.sleep", new_callable=AsyncMock):
            for after, notify, status in [
                ({"parent"}, False, "unsubscribed"),
                ({"parent", "child"}, True, "unsubscribed"),
                (set(), True, "unsubscribed"),
                ({"parent"}, True, "notSubscribed"),
            ]:
                self.loaded = {"parent", "child"}
                self.life.observe("turn/started", {"threadId": "child"})
                self.completed()
                self.after, self.notify, self.status = after, notify, status
                with self.assertRaises(Refused):
                    await self.life.close_agent("parent", "child")


class EvidenceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.trace = launcher["Trace"]("parent")
        self.trace.observe("turn/started", {"threadId": "parent", "turn": {"id": "p"}})

    def call(self, tool, ids, states=None, **fields):
        item = {"type": "collabAgentToolCall", "tool": tool, "senderThreadId": "parent",
                "status": "completed", "id": "call-" + tool, "receiverThreadIds": ids,
                "agentsStates": states or {}, **fields}
        self.trace.observe("item/completed", {"threadId": "parent", "turnId": "p", "item": item})
        return item

    def spawn(self, name="a", **fields):
        self.call("spawnAgent", [name], id="s-" + name)
        self.trace.metadata(name, {**child(tid=name, path="/root/" + name), "agentRole": "role-" + name, **fields})
        self.trace.observe("turn/started", {"threadId": name, "turn": {"id": "t-" + name}})

    def finish(self, name="a", text="answer", status="completed"):
        items = [] if text is None else [{"type": "agentMessage", "id": "final", "text": text}]
        turn = {"id": "t-" + name, "status": status, "items": items}
        self.trace.observe("turn/completed", {"threadId": name, "turn": turn})

    def report(self):
        self.trace.observe("turn/completed", {"threadId": "parent", "turn": {"id": "p", "status": "completed"}})
        return self.trace.summary()

    def test_two_bound_receipts_and_redacted_replay(self):
        import pstack_trace
        tokens = []
        for name in ("a", "b"):
            self.spawn(name)
            self.finish(name, "private-" + name)
            data = self.trace.deliver(name, "p")
            self.assertEqual(data["result"], "private-" + name)
            tokens.append(data["receipt"])
        self.assertNotEqual(*tokens)
        for name, token in zip("ba", reversed(tokens)):
            self.trace.deliver(name, "p", token)
        self.call("wait", [])
        result = self.report()
        self.assertTrue(result["verified"])
        self.assertFalse(result["all_unloaded"])
        self.assertIn("empty_wait", result["notes"])
        saved = json.dumps(self.trace.events)
        self.assertEqual(result, pstack_trace.replay("parent", json.loads(saved)))
        for text in ["private-", *tokens]:
            self.assertNotIn(text, saved)

    def test_derived_answer_or_exchanged_challenges_are_not_receipts(self):
        for mode in ("answer", "swapped", "empty", "replay", "wrong-turn"):
            with self.subTest(mode=mode):
                self.setUp()
                for name in "ab":
                    self.spawn(name)
                    self.finish(name)
                token = self.trace.deliver("a", "p")["receipt"]
                self.trace.deliver("b", "p")
                if mode == "replay":
                    self.trace.deliver("a", "p", token)
                with self.assertRaises(ValueError):
                    self.trace.deliver("b" if mode == "swapped" else "a", "q" if mode == "wrong-turn" else "p",
                                       {"answer": "answer", "empty": ""}.get(mode, token))
                self.assertFalse(self.report()["verified"])

    def test_wait_map_and_documented_variant(self):
        for documented in (False, True):
            self.setUp()
            self.spawn()
            self.finish()
            state = {"status": "completed", "message": "answer"}
            if documented:
                self.call("wait", [], type="collabToolCall", receiverThreadId="a", agentStatus=state)
            else:
                self.call("wait", ["a"], {"a": state})
            self.assertTrue(self.report()["verified"])

    def test_child_contacting_parent_is_neither_a_spawn_nor_a_receipt(self):
        for acknowledge in (False, True):
            with self.subTest(acknowledge=acknowledge):
                self.setUp()
                self.spawn()
                self.trace.observe("item/completed", {
                    "threadId": "a", "turnId": "t-a",
                    "item": {"type": "subAgentActivity", "id": "update", "kind": "interacted",
                             "agentThreadId": "parent", "agentPath": "/root"}})
                self.finish()
                self.call("wait", [])
                if acknowledge:
                    receipt = self.trace.deliver("a", "p")["receipt"]
                    self.trace.deliver("a", "p", receipt)
                result = self.report()
                self.assertEqual(result["diagnostics"], [])
                self.assertEqual(len(result["children"]), 1)
                self.assertEqual(result["verified"], acknowledge)
                self.assertEqual("no_receipt" in result["children"][0]["diagnostics"], not acknowledge)

    def test_other_child_activity_still_invalidates_trace(self):
        for kind, target, path in (("started", "parent", "/root"), ("interrupted", "parent", "/root"),
                                   ("interacted", "other", "/root"), ("interacted", "parent", "/root/b"),
                                   ("started", "grandchild", "/root/a/nested")):
            with self.subTest(kind=kind, target=target, path=path):
                self.setUp()
                self.spawn()
                self.trace.observe("item/completed", {
                    "threadId": "a", "turnId": "t-a",
                    "item": {"type": "subAgentActivity", "id": "activity", "kind": kind,
                             "agentThreadId": target, "agentPath": path}})
                self.finish()
                self.call("wait", ["a"], {"a": {"status": "completed", "message": "answer"}})
                result = self.report()
                self.assertIn("nested_activity", result["diagnostics"])
                self.assertFalse(result["verified"])

    def test_ambiguous_paths_results_or_missing_roles(self):
        for problem in ("same-path", "same-message", "no-role", "repeat", "conflicting-error"):
            with self.subTest(problem=problem):
                self.setUp()
                self.spawn(agentRole=None if problem == "no-role" else "ledger")
                self.finish(text="answer")
                self.spawn("b", source=child("b", path="/root/a" if problem == "same-path" else "/root/b")["source"])
                second = "answer" if problem == "same-message" else "two"
                self.finish("b", second)
                states = {"a": {"status": "completed", "message": "answer"},
                          "b": {"status": "completed", "message": second}}
                self.call("wait", ["a", "b"], states)
                if problem == "repeat":
                    self.call("wait", ["a", "b"], states, id="again")
                if problem == "conflicting-error":
                    self.trace.observe("error", {"threadId": "b", "willRetry": False})
                self.assertFalse(self.report()["verified"])

    def test_ambiguous_duplicate_unknown_foreign_and_reversed(self):
        good = {"status": "completed", "message": "answer"}
        for mode in ("before", "foreign", "unknown", "empty", "sender", "bad", "twice", "conflict",
                     "duplicate-receiver", "late", "failed", "interrupted", "no-message", "role", "unbound"):
            with self.subTest(mode=mode):
                self.setUp()
                self.spawn(parentThreadId="other" if mode == "foreign" else "parent")
                if mode == "before":
                    self.call("wait", ["a"], {"a": good})
                if mode == "twice":
                    self.call("spawnAgent", ["a"], id="another")
                if mode == "role":
                    self.trace.metadata("a", dict(child(tid="a"), agentRole="unexpected"))
                self.finish(status=mode if mode in ("failed", "interrupted") else "completed")
                if mode == "late":
                    self.report()
                if mode == "conflict":
                    self.finish(text="changed")
                if mode == "unbound":
                    self.call("wait", [], type="collabToolCall", receiverThreadId="a", agentStatus="completed")
                elif mode != "before":
                    ids = ["a", "a"] if mode == "duplicate-receiver" else ["a"]
                    status = dict(good, message={"bad": "wrong", "no-message": ""}.get(mode, "answer"))
                    self.call("wait", ids, {} if mode == "empty" else {"x" if mode == "unknown" else "a": status},
                              senderThreadId="other" if mode == "sender" else "parent")
                self.assertFalse(self.report()["verified"])

    def test_deduplicate_repeated_notifications_and_new_turn(self):
        self.spawn()
        self.finish()
        self.finish()
        item = self.call("wait", ["a"], {"a": {"status": "completed", "message": "answer"}})
        self.trace.observe("item/completed", {"threadId": "parent", "turnId": "p", "item": item})
        self.assertEqual(sum(e["op"] == "receipt" for e in self.trace.events), 1)
        self.trace.observe("turn/started", {"threadId": "a", "turn": {"id": "t2"}})
        self.assertFalse(self.report()["verified"])

    async def test_page_only_matching_observed_turn(self):
        self.spawn()
        self.finish(text=None)
        response = {"data": [{"id": "t-a", "status": "completed", "itemsView": "full",
                              "items": [{"type": "agentMessage", "text": "answer"}]}]}
        page = {"data": [], "nextCursor": "cursor"}
        for incomplete in ([page, page], [dict(response, nextCursor="next"), response],
                           [{"data": [dict(response["data"][0], itemsView="summary")]}]):
            with self.assertRaises(ValueError):
                await self.trace.history(AsyncMock(side_effect=incomplete), "a")
        rpc = AsyncMock(side_effect=[page, response])
        await self.trace.history(rpc, "a")
        self.assertEqual(rpc.call_args.args[0], "thread/turns/list")
        self.assertEqual(rpc.call_args.args[1]["cursor"], "cursor")
        self.assertEqual(self.trace.deliver("a", "p")["result"], "answer")
        self.assertFalse(self.report()["verified"])  # delivery without an ACK


class RelayTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_new_sessions_and_no_namespace_collision(self):
        existing = {"name": "other"}
        messages = [
            {"id": 1, "method": "thread/start", "params": {"dynamicTools": [existing]}},
            {"id": 2, "method": "thread/resume", "params": {}},
            {"id": 3, "method": "thread/start", "params": {"dynamicTools": [{"name": "pstack"}]}},
            {"id": 4, "result": {"decision": "decline"}},
        ]

        async def client():
            for message in messages:
                yield json.dumps(message)

        bridge = Bridge(None, client(), False)
        bridge.send = AsyncMock()
        await bridge.from_client()
        sent = [call.args[0] for call in bridge.send.await_args_list]
        self.assertEqual(sent[0]["params"]["dynamicTools"], [existing, launcher["TOOL"]])
        self.assertEqual(sent[1:], messages[1:])
        self.assertEqual(bridge.start_ids, {1})


if __name__ == "__main__":
    unittest.main()
