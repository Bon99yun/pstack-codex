"""Exercise real admission, reservation and retry code with reproducible load samples."""
import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent / "pstack/scripts"))
import pstack_capacity as resources
from pstack_jobs import Run
from pstack_protocol import Refusal
from pstack_usage import (
    observe,
    reservation_for,
    settlement,
    totals,
    usage_report,
    validate_ledger,
)


class Pressure(unittest.IsolatedAsyncioTestCase):
    def test_resource_limits(self):
        free = 12 * 1024**3
        self.assertEqual(resources.capacity(8, 0, 12, 99, free), (8, "plan"))
        self.assertEqual(resources.capacity(2, 0, 12, 99, free), (2, "plan"))
        self.assertEqual(resources.capacity(8, 0, 12, 99, 600 * 1024**2), (1, "memory"))
        self.assertEqual(resources.capacity(8, 4, 12, 0, free), (1, "cpu"))
        self.assertEqual(resources.capacity(8, 4, 12, 90, free, 4), (1, "memory_pressure"))
        self.assertEqual(resources.capacity(8, 4, None, 90, free), (1, "unavailable"))
        with patch("psutil.cpu_times_percent", side_effect=NotImplementedError):
            self.assertEqual(resources.sample(4, 0), (1, "unavailable"))
        with patch.object(sys, "platform", "darwin"), patch("subprocess.check_output", side_effect=OSError):
            self.assertEqual(resources.sample(4, 0), (1, "unavailable"))

    def job(self, budget=100):
        tasks = [{"id": name, "depends_on": [], "retries": 0, "reserve_tokens": 25} for name in "abcd"]
        run = Run(None, {"tasks": tasks, "max_parallel": 3}, None, False, False)
        run.rows = {t["id"]: {"status": "pending", "attempts": [], "combined": False} for t in tasks}
        run.state = {"tasks": run.rows, "budget": {"tokens": budget}}
        run.cancelled = lambda: False
        run.persist = Mock()
        return run

    async def test_shrinks_without_cancelling_and_recovers_before_completion(self):
        run = self.job()
        started = []
        resumed = asyncio.Event()
        limits = iter([(2, "cpu"), (1, "memory_pressure")])

        async def consume(task, row, attempt):
            started.append(task["id"])
            if task["id"] == "a":
                await asyncio.wait_for(resumed.wait(), 4)
            if task["id"] == "c":
                self.assertEqual(run.rows["a"]["status"], "running")
                resumed.set()
            attempt.update(status="succeeded", submitted=True, complete_usage=True, usage={"totalTokens": 20})
            row.update(status="succeeded")

        run.consume = consume
        with patch("pstack_jobs.sample", side_effect=lambda *_: next(limits, (3, "plan"))):
            await run.phase(False)
        self.assertEqual(started, list("abcd"))
        self.assertEqual([r["attempts"][0]["admission"]["slots"] for r in run.rows.values()], [2, 2, 3, 3])
        self.assertEqual(usage_report(run.state)["tokens"], 80)

    async def test_charge_is_visible_before_first_coroutine_yields(self):
        run = self.job(50)
        balances = []
        run.persist.side_effect = lambda: balances.append(usage_report(run.state)["remaining"]["tokens"])

        async def consume(task, row, attempt):
            self.assertEqual(balances, [25, 0])
            self.assertEqual(usage_report(run.state)["remaining"]["tokens"], 0)
            attempt.update(status="failed", submitted=True, complete_usage=True, usage={"totalTokens": 25})
            row.update(status="failed")

        run.consume = consume
        with patch("pstack_jobs.sample", return_value=(3, "plan")):
            await run.phase(False)
        self.assertEqual([r["status"] for r in run.rows.values()], ["failed", "failed", "pending", "pending"])

    async def test_preparing_hold_loses_capacity_before_server_or_before_turn(self):
        for stage in ("launch", "turn"):
            with self.subTest(stage=stage):
                run = self.job(40)
                run.exe, run.parent = "fixture", {}
                run.state["owner"] = {"base": "base"}
                run.plan.update(timeout_seconds=3)
                run.tasks["a"].update(write_paths=[])
                run.tasks["b"].update(reserve_tokens=15)
                row = run.rows["a"]
                row["route"] = {}
                waiting = run.reserve(run.tasks["a"], row, {})
                peer = run.reserve(run.tasks["b"], run.rows["b"], {})
                self.assertEqual(usage_report(run.state)["remaining"]["tokens"], 0)

                def overrun(*args, peer=peer, **kwargs):
                    # B's actual usage arrives before A can send turn/start.
                    peer.update(submitted=True, usage={"totalTokens": 20})
                    return {"thread": {"id": "a"}, "model": "fixture"}

                rpc = AsyncMock()
                rpc.config.return_value = {"agents": {"enabled": False}}
                rpc.start.side_effect = overrun
                if stage == "launch":
                    overrun()
                with patch("pstack_jobs.git_step", return_value=run.state["owner"]), patch(
                        "pstack_jobs.check_worker"), patch("pstack_jobs.server") as server:
                    server.return_value.__aenter__.return_value = rpc
                    await run.consume(run.tasks["a"], row, waiting)
                self.assertEqual(rpc.start.await_count, int(stage == "turn"))
                rpc.turn.assert_not_awaited()
                self.assertEqual(row["status"], "blocked")
                self.assertIn("before dispatch", row["handoff"])
                self.assertEqual(waiting["status"], "cancelled")
                self.assertFalse(waiting["submitted"])
                self.assertEqual(settlement(waiting), "released")
                self.assertEqual(usage_report(run.state)["remaining"], {"tokens": 20})
                self.assertIsNone(reservation_for(run.tasks["a"], usage_report(run.state)))
                self.assertEqual(reservation_for({"reserve_tokens": 20}, usage_report(run.state)), {"tokens": 20})
                validate_ledger(run.state)


class Accounting(unittest.TestCase):
    def test_cumulative_not_double_counted_and_cost_held(self):
        budget = {"tokens": 100, "usd_micros": 150}
        row = {"status": "running", "model": "m", "reservation": {"tokens": 50, "usd_micros": 75},
               "submitted": True}
        for n in (1, 2, 2, 1):
            observe(row, {"total": {"inputTokens": n * 8, "cachedInputTokens": n * 3, "outputTokens": n * 2,
                                     "totalTokens": n * 10, "reasoningOutputTokens": 0}},
                    {"m": {"input": 1000000, "cached": 1000000, "output": 2000000}})
        before = totals([row], budget)
        self.assertEqual(before["observed_tokens"], 20)
        self.assertEqual(before["reserved"], {"tokens": 30, "usd_micros": 51})
        self.assertEqual(before["remaining"], {"tokens": 50, "usd_micros": 75})
        self.assertIsNone(reservation_for({"reserve_tokens": 50, "reserve_usd_micros": 76}, before))
        row.update(complete_usage=True, status="failed")
        self.assertEqual(totals([row], budget)["remaining"], {"tokens": 80, "usd_micros": 126})

    def test_legacy_missing_report_and_malformed_holds(self):
        before = totals([{"status": "interrupted", "usage": None}], {"tokens": 30})
        self.assertIsNone(reservation_for({}, before))
        for hold in ({}, {"tokens": -1}, {"tokens": True}, {"tokens": 31}, {"other": 10}):
            with self.assertRaises(Refusal):
                validate_ledger({"budget": {"tokens": 30}, "tasks": {"a": {"attempts": [
                    {"reservation": hold, "status": "interrupted", "submitted": True}]}}})
        with self.assertRaises(Refusal):
            validate_ledger({"budget": {"tokens": 30}, "tasks": {"a": {"attempts": [
                {"reservation": {"tokens": 30}, "status": "interrupted", "submitted": False, "turn_id": "t"}]}}})


if __name__ == "__main__":
    unittest.main()
