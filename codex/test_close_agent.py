"""Offline protocol tests. No Codex login, network, or WebSocket dependency required."""

import json
import runpy
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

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
