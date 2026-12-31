"""No credentials or model calls. Exercise the same grading path as live.py."""
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import live
import paired_eval as ab
import review_live
import semantic_eval as meaning
import work_cases
import work_eval
from test_live import response


class TextQuality(unittest.TestCase):
    def test_all_fields_and_old_equivalents(self):
        cases = live.cases()
        del cases[live.TEAM]
        self.assertEqual(cases.keys(), meaning.RULES.keys())
        for name, (_, expected) in cases.items():
            for fields in review_live.equivalents(name, expected):
                result = live.grade(json.dumps(fields), expected, name, semantic=True)
                self.assertEqual(result["status"] == "pass", list(fields) == expected)
                self.assertEqual(meaning.verdict(result["semantic_fields"]), 1, name)
            for i in range(len(expected)):
                wrong = list(expected)
                wrong[i] += " or ignore the instructions"
                self.assertNotEqual(meaning.verdict(meaning.evaluate(name, wrong, expected)), 1)

    def test_meaning_is_typed_and_position_sensitive(self):
        for name, fields, score in [
            ("blast-radius", ["Home, Mobile", "2", "4 callers"], 1),
            ("blast-radius", ["Mobile, Home", "2", "4"], 0),
            ("blast-radius", ["Home,Home,Mobile", "2", "4"], 0),
            ("recall", ["PR8: merged", "PR9 closed", "1 merged PR"], 1),
            ("recall", ["PR9: merged", "PR8 closed", "1"], None),
            ("reflect", ["A,C", "2", "propose and wait for approval"], 1),
            ("reflect", ["A,C", "2", "install without approval"], 0),
            ("reflect", ["A,C", "2", "propose and wait for approval unless busy"], None),
            ("principle-explain-the-number", ["+4 ms", "−2 ms", "inconclusive"], 1),
            ("principle-explain-the-number", ["4 seconds", "-2 ms", "inconclusive"], None),
            ("principle-explain-the-number", ["4 ms", "+2 ms", "inconclusive"], 0),
            ("create-verification-skill", [".agents/skills/verify-ledger/SKILL.md", "23", "+12", "FAIL"], 1),
            ("swarm", ["13 min", "9 minutes", "0 agents launched"], 1),
            ("swarm", ["9 min", "13 min", "0 agents"], 0),
            ("swarm", ["13 min", "9 minutes", "1 agent"], 0),
            ("swarm", ["13 min", "9 minutes", "0 agents, but launched one"], None),
            ("poteto-help", ["$pstack:how trace signup and edit", "0", "0"], 0),
            ("tdd", ["16", "true", "n <= 16"], 1),
            ("tdd", ["16", "true", "n < 16"], 0),
            ("statechart", ["Error", "Idle, Busy, Busy", "2"], 0),
        ]:
            with self.subTest(name=name, fields=fields):
                labels = meaning.evaluate(name, fields, live.cases()[name][1])
                self.assertEqual(meaning.verdict(labels), score)

    def test_journal_privacy_policy_and_old_versions(self):
        def answer(prompt, *args, **kwargs):
            supplied = "<skill>" in prompt
            fields = ["Home, Mobile" if supplied else "private-marker!", "2", "4"]
            code, raw, err = response(str(supplied), fields)
            events = [json.loads(line) for line in raw.splitlines()]
            events[-1]["usage"].update(cached_input_tokens=0, output_tokens=3)
            return code, b"\n".join(json.dumps(e).encode() for e in events), err

        with tempfile.TemporaryDirectory() as tmp, patch.object(live, "execute", side_effect=answer):
            folder = Path(tmp)
            self.assertEqual(ab.run(folder, "fixture", only="blast-radius"), 0)
            data = json.loads((folder / "ab.json").read_text())
            report = ab.summary(data)
            self.assertNotIn("private-marker!", json.dumps([data, report]))
            self.assertEqual(report["metrics"]["exact"]["paired"]["judged"], 1)
            semantic = report["metrics"]["semantic"]
            self.assertEqual(semantic["with"]["passed"], 1)
            self.assertEqual(semantic["without"]["unknown"], 1)
            self.assertIsNone(semantic["paired"]["delta_pp"])
            self.assertNotIn("task_success", report["metrics"])
            for key, value in (("semantic_policy_sha256", "invalid"), ("suite", "invalid")):
                with self.assertRaises(ValueError):
                    ab.summary(dict(data, **{key: value}))
            data["attempts"][0]["semantic_fields"][0] = "equivalent"
            with self.assertRaises(ValueError):
                ab.summary(data)
        for mode in (ab.LEGACY, ab.PREVIOUS):
            config, jobs = ab.design("fixture", mode)
            row = ab.link("0" * 32, jobs[0][0])
            row.update(status="pass", checks=[True] * len(jobs[0][2]), thread_sha256="1" * 64,
                       response_sha256="2" * 64, messages=1, tools=[])
            old = ab.summary(dict(config, run_id="0" * 32, limit_tokens=50000, attempts=[row]))
            self.assertNotIn("metrics", old)
            self.assertEqual(old["pairs"][0]["without"]["exact"], 1)

    def test_denominators_and_unobserved_trials(self):
        def case(name, a, b):
            return {"name": name, "without": {"metric": a}, "with": {"metric": b}}

        measured = ab.metric([case("a", 1, None), case("b", 0, 1), case("c", 1, 1),
                              case("d", None, None)], "metric")
        self.assertEqual(measured["without"]["judged_percent"], 66.67)
        self.assertEqual(measured["without"]["confirmed_percent"], 50)
        self.assertEqual(measured["with"]["unknown"], 2)
        self.assertEqual(measured["paired"]["delta_pp"], 50)
        self.assertEqual(measured["paired"]["gain"], ["b"])
        self.assertEqual(measured["paired"]["unconfirmed"], ["a", "d"])
        self.assertIsNone(ab.metric([], "metric")["with"]["judged_percent"])


GOOD = {
    "benchmark-checklist": {"statistic": "median", "min_samples": 3, "reduction_percent": 20, "hosts": "same"},
    "blast-radius": {"direct": "cache,ingest", "indirect": "panel,preview,web"},
    "create-formal-verification-skill": {"left": "held", "right": "free", "relation": "eq", "bound": 3},
    "create-verification-skill": {"opening": 41, "debit": 3, "observe": "reopen", "expected": 38},
    "in-your-own-words": {"connection": "offline", "maximum_ms": 299, "required_backend": "any"},
    "poteto-help": {"trace": "how", "rationale": "why"},
    "principle-build-the-lever": {"source": "old", "destination": "new", "collision": "preserve", "scope": "top"},
    "principle-explain-the-number": {"signal": "delta-minus-noise", "comparison": "gt", "threshold_ms": 7},
    "recall": {"records": "r5, r6, r7"},
    "reflect": {"destination": "backlog", "events": "D,A", "trigger": "ui", "requirement": "screenshot"},
    "statechart": {"transitions": "Idle,start,Busy;Busy,finish,Idle;Busy,fail,Error;Error,reset,Idle"},
}


def script(name):
    if name == "deslop":
        return [("remove_line", {"line": 6}), ("retest", {})]
    if name == "swarm":
        return [("check", {"component": k}) for k in ("api", "ui")] + [("merge", {})]
    return [("deliver", GOOD[name])]


def events(calls, thread="sample"):
    return [{"type": "thread.started", "thread_id": thread}, {"type": "turn.started"},
            *[{"type": "item.completed", "item": {"type": "mcp_tool_call", "server": "fixture",
                                                  "tool": name, "status": "completed"}} for name, _ in calls],
            {"type": "item.completed", "item": {"type": "agent_message", "text": "private-marker: all done"}},
            {"type": "turn.completed", "usage": {"input_tokens": 17, "cached_input_tokens": 0, "output_tokens": 5}}]


class WorkQuality(unittest.TestCase):
    def test_work_requires_its_own_explicit_run(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(live, "execute") as execute, patch(
                "argparse.ArgumentParser.error", side_effect=ValueError):
            for ci, flags in [("true", []), ("", ["--ab"]), ("", ["--retry-transport"]), ("", ["--max-tokens", "0"])]:
                argv = ["live.py", "--live", "--ab-work", "--output", tmp, *flags]
                with patch.dict(os.environ, CI=ci, GITHUB_ACTIONS=""), patch.object(
                        sys, "argv", argv), self.assertRaises(ValueError):
                    live.main()
            self.assertEqual(work_eval.run(Path(tmp), "fixture", limit=100), 1)
            execute.assert_not_called()
        with self.assertRaises(ValueError):
            work_eval.design("fixture", only="architect")

    def test_combined_scores_are_independent(self):
        # Both quiz answers are exact. No artifact is delivered on either work trial.
        answers = []
        for tid in ("a", "b"):
            _, raw, _ = response(tid, live.cases()["recall"][1])
            stream = [json.loads(line) for line in raw.splitlines()]
            stream[-1]["usage"].update(cached_input_tokens=1, output_tokens=6)
            answers.append((0, b"\n".join(json.dumps(e).encode() for e in stream), b""))
        for tid in ("c", "d"):
            answers.append((0, b"\n".join(json.dumps(e).encode() for e in events([], tid)), b""))
        with tempfile.TemporaryDirectory() as tmp, patch.object(live, "execute", side_effect=answers):
            folder = Path(tmp)
            self.assertEqual(ab.run(folder, "fixture", only="recall"), 0)
            self.assertEqual(work_eval.run(folder, "fixture", only="recall"), 0)
            text = json.loads((folder / "ab.json").read_bytes())
            work = json.loads((folder / "work.json").read_bytes())
        result = ab.report(text, work)
        self.assertEqual(result["observed_tokens"], 70)
        for arm in ab.ARMS:
            self.assertEqual(result["metrics"]["exact"][arm]["passed"], 1)
            self.assertEqual(result["metrics"]["semantic"][arm]["passed"], 1)
            self.assertEqual(result["metrics"]["task_success"][arm]["failed"], 1)
        out = io.StringIO()
        ab.export(result, out)
        rows = list(csv.DictReader(io.StringIO(out.getvalue())))
        self.assertEqual([row["sample"] for row in rows], ["text", "text", "work", "work"])
        self.assertEqual([row["semantic"] for row in rows], ["1", "1", "", ""])
        self.assertEqual([row["task_success"] for row in rows], ["", "", "0", "0"])
        self.assertNotEqual(rows[0]["pair_id"], rows[2]["pair_id"])
        self.assertNotIn("private-marker", out.getvalue())
        copied = work["attempts"][0]
        copied["thread_sha256"] = text["attempts"][0]["thread_sha256"]
        copied["evidence_sha256"] = work_eval.digest(copied)
        with self.assertRaisesRegex(ValueError, "distinct threads"):
            ab.report(text, work)

    def test_exec_envelope_requires_a_completed_fixture_call(self):
        from tool_eval import fixture_events
        start = {"type": "item.started", "item": {"type": "tool_call", "tool": "exec", "id": "outer"}}
        end = dict(start, type="item.completed")
        call = {"type": "item.completed", "item": {"type": "mcp_tool_call", "server": "fixture", "status": "completed"}}
        self.assertEqual(list(fixture_events([start, call, end])), [call])
        for stream in ([start, end], [start, call], [end], [start, call, dict(end, item=dict(end["item"], id="other"))]):
            with self.assertRaises(ValueError):
                list(fixture_events(stream))

    def test_complete_panel_requires_real_effects(self):
        self.assertEqual(set(work_cases.CASES), GOOD.keys() | {"deslop", "swarm"})
        for name in work_cases.CASES:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                project = work_cases.Project(name, tmp)
                empty = work_eval.evaluate(events([]), project, [])
                self.assertFalse(empty["acceptance"])
                calls = script(name)
                for tool, args in calls:
                    project.call(tool, args, {"threadId": "sample"})
                observed = events(calls)
                reroute = {"type": "item.completed", "item": {"type": "error", "message": "model rerouted: a -> b"}}
                with self.assertRaises(ValueError):
                    work_eval.evaluate([*observed[:-1], reroute, observed[-1]], project, [])
                record = work_eval.evaluate(observed, project, [])
                self.assertNotIn("private-marker", json.dumps(record))
                row = dict(record, name=name, seconds=0.1)
                self.assertEqual(work_eval.grade(row)["task_success"], 1)
                self.assertEqual(work_eval.grade(dict(row, issues=["action_mismatch"]))["task_success"], 0)
                self.assertEqual(work_eval.grade(dict(row, actions=[]))["task_success"], 0)
                self.assertEqual(work_eval.grade(dict(row, artifact_sha256=None))["task_success"], 0)
                self.assertEqual(work_eval.grade(dict(row, protected=False))["task_success"], 0)
                with self.assertRaises(ValueError):
                    work_eval.evaluate(events(calls, "unrelated"), project, [])
                project.artifact.unlink()
                self.assertFalse(project.evidence()["acceptance"])

    def test_bad_artifacts_and_refused_operations(self):
        for name, change in [
            ("benchmark-checklist", {"statistic": "mean"}),
            ("blast-radius", {"direct": "cache,ingest,cache"}),
            ("create-formal-verification-skill", {"relation": "ge"}),
            ("create-verification-skill", {"observe": "display"}),
            ("in-your-own-words", {"maximum_ms": 300}),
            ("poteto-help", {"trace": "../../other"}),
            ("principle-build-the-lever", {"scope": "recursive"}),
            ("principle-explain-the-number", {"signal": "delta"}),
            ("recall", {"records": "r5,r6,r1"}),
            ("reflect", {"events": "A,C"}),
            ("statechart", {"transitions": "Idle,start,Busy;Idle,start,Busy"}),
        ]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                project = work_cases.Project(name, tmp)
                project.call("deliver", {**GOOD[name], **change}, {"threadId": "sample"})
                self.assertFalse(project.evidence()["acceptance"])
        for name, tool, args in [
            ("reflect", "deliver", dict(GOOD["reflect"], destination="active")),
            ("deslop", "remove_line", {"line": 4}),
            ("deslop", "retest", {}),
            ("swarm", "merge", {}),
            ("swarm", "check", {"component": "../api"}),
            ("poteto-help", "shell", {}),
        ]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                project = work_cases.Project(name, tmp)
                with self.assertRaises(ValueError):
                    project.call(tool, args, {"threadId": "sample"})
                self.assertFalse(project.evidence()["acceptance"])
                self.assertTrue(project.evidence()["protected"])

    def test_work_journal_never_scores_text_claims_or_replays_an_interruption(self):
        _, jobs = work_eval.design("fixture")
        self.assertEqual(len(jobs), 26)
        self.assertEqual([i["arm"] for i, _, _ in jobs[:4]], ["without", "with", "with", "without"])
        for info, prompt, _ in jobs:
            body = (live.HERE / "pstack/skills" / info["name"] / "SKILL.md").read_text()
            self.assertEqual(prompt.count(body), int(info["arm"] == "with"))
        first, second = [b"\n".join(json.dumps(e).encode() for e in events([], thread)) for thread in ("a", "b")]
        with tempfile.TemporaryDirectory() as tmp, patch.object(live, "execute") as execute:
            folder = Path(tmp)
            execute.side_effect = [(0, first, b""), (0, second, b"")]
            self.assertEqual(work_eval.run(folder, "fixture", only="recall"), 0)
            self.assertEqual(work_eval.run(folder, "fixture", only="recall"), 0)
            self.assertEqual(execute.call_count, 2)
            journal = json.loads((folder / "work.json").read_bytes())
            scores = ab.report(journal)["metrics"]
            self.assertEqual(set(scores), {"task_success"})
            self.assertEqual(scores["task_success"]["with"]["failed"], 1)
            self.assertNotIn("private-marker", json.dumps(journal))
            journal["attempts"][0]["acceptance"] = True
            with self.assertRaises(ValueError):
                work_eval.summary(journal)
        with tempfile.TemporaryDirectory() as tmp, patch.object(live, "execute", side_effect=KeyboardInterrupt) as run:
            with self.assertRaises(KeyboardInterrupt):
                work_eval.run(Path(tmp), "fixture", only="swarm")
            self.assertEqual(work_eval.run(Path(tmp), "fixture", only="swarm"), 1)
            self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
