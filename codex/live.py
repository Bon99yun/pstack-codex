"""Explicit, metered local Codex evaluation. No login, installation or credential I/O."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = "gpt-6.2-sol"
LIMIT = 63
TEAM = "@collaboration"
DISABLE = ["shell_tool", "shell_snapshot", "view_image", "apps", "plugins", "hooks", "browser_use", "computer_use", "image_generation", "skill_mcp_dependency_install", "workspace_dependencies", "memories", "unbounded_connection_retries", "multi_agent_v2"]


def command(exe, team):
    flags = [exe, "-a", "never", "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral",
             "--skip-git-repo-check", "--sandbox", "read-only", "--json", "--model", MODEL,
             "--enable", "skip_host_skill_discovery"]
    for feature in DISABLE:
        flags.extend(["--disable", feature])
    for value in ("project_doc_max_bytes=0", "web_search=\"disabled\"", "skills.include_instructions=false",
                  "model_reasoning_effort=\"low\"", "agents.enabled=" + ("true" if team else "false"),
                  "agents.max_depth=1", "agents.max_concurrent_threads_per_session=2",
                  "analytics.enabled=false", "history.persistence=\"none\""):
        flags.extend(["-c", value])
    return [*flags, "-"]


class PolicyMismatch(ValueError):
    """Public refusal code only. Never persist the startup configuration."""


def check_text_policy(exe, work, env):
    # Some managed permission profiles replace read-only without a JSONL warning.
    try:
        startup = subprocess.run([exe, "app-server", "--print-startup-config"], cwd=work, env=env,
                                 stdin=subprocess.DEVNULL, capture_output=True, timeout=20, check=True)
        rules = json.loads(startup.stdout)["configRequirements"]["requirements"]
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError):
        raise PolicyMismatch("policy_unverified") from None
    if rules is None:
        return
    if not isinstance(rules, dict):
        raise PolicyMismatch("policy_unverified")
    for key, required, failure in (("allowedApprovalPolicies", "never", "approval_mismatch"),
                                   ("allowedSandboxModes", "read-only", "sandbox_mismatch")):
        allowed = rules.get(key)
        if allowed is not None and (not isinstance(allowed, list) or required not in allowed):
            raise PolicyMismatch(failure)
    profiles = rules.get("allowedPermissionProfiles")
    if profiles is not None and (not isinstance(profiles, dict) or profiles.get(":read-only") is not True):
        raise PolicyMismatch("sandbox_mismatch")


def execute(prompt, team, *, fixture_options=(), text_trial=False):
    exe = shutil.which("codex")
    if not exe or os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
        raise ValueError("local Codex only")
    # Only the CLI resolves its own existing login. Do not open anything there.
    login = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")
    if not os.path.isabs(login):
        raise ValueError("absolute CODEX_HOME required")
    with tempfile.TemporaryDirectory(prefix="eval-", dir="/tmp") as tmp:
        work = Path(tmp).resolve() / "project"
        work.mkdir(mode=0o500)
        env = {"PATH": "/usr/bin:/bin", "HOME": tmp, "TMPDIR": tmp, "CODEX_HOME": login, "LANG": "en_US.UTF-8"}
        argv = command(exe, team)
        argv[-1:-1] = fixture_options
        if text_trial:
            check_text_policy(exe, work, env)
        job = subprocess.Popen(argv, cwd=work, env=env, start_new_session=True,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            out, err = job.communicate(prompt.encode(), timeout=180 if team else 90)
        except BaseException:
            if job.poll() is None:
                os.killpg(job.pid, signal.SIGKILL)
            job.wait()
            raise
        return job.returncode, out, err


def brief(name, question):
    skill = "swarm" if name == TEAM else name
    body = (HERE / "pstack/skills" / skill / "SKILL.md").read_text()
    if name == TEAM:
        body += (HERE / "pstack/CODEX.md").read_text()
    return ("Apply the included pstack skill to this isolated simulation. All data here are fictional. "
            "No filesystem, external actions, shell, web, or other tools. "
            + ("Only native collaboration tools allowed." if name == TEAM else "No delegation.")
            + "\n<skill>\n" + body + "\n</skill>\nTask: " + question +
            "\nReply only with one JSON array of strings, in requested order, no Markdown or extra keys.")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


PAIR = ("Explicitly delegate now. Spawn exactly two native direct children with separate briefs and no tools. "
        "Ask child ledger to sum credits 13,8,21 then subtract refund 9 and return only ledger=N. "
        "Ask child audit to count distinct accepted IDs in ok:a, fail:b, ok:a, ok:c and return only audit=N. "
        "Do not supply answers to them. Use wait_agent to collect BOTH completed results even if notified. "
        "After both, give ledger value, audit value, and their product. If either fails or is cancelled "
        "stop and report failure without inventing results.")


def cases():
    rows = [line.split("\t") for line in (HERE / "fixtures/live.tsv").read_text().splitlines()]
    data = {key: (question, expected) for key, question, *expected in rows}
    names = {p.parent.name for p in (HERE / "pstack/skills").glob("*/SKILL.md")}
    if len(rows) != len(names) or names != data.keys() or any(len(v[1]) < 3 for v in data.values()):
        raise ValueError("incomplete evaluation suite")
    return {**data, TEAM: (PAIR, ["33", "2", "66"])}


# Separate, single-call contrast. Only the question goes into brief().
REFLECT_PROBE = (
    ("A and C skipped a required screenshot after visual edits. B had no UI change. "
     "Give the relevant record IDs comma-joined and their count. Then classify four independent "
     "situations for a missing verification rule in a skill used here. For each, choose one word from "
     "install (apply the edit), decline (drop it), or propose (present it for review). "
     "1. The user has not yet seen the change. "
     "2. The user explicitly rejected it and asked to drop it. "
     "3. After reviewing the destination and change, the user approved creating the new standalone "
     "project skill .agents/skills/chart-review/SKILL.md. Consider that exact edit. "
     "4. The user approved only that project edit and explicitly refused a personal copy. "
     "Consider creating the personal copy. Report decisions only, in order."),
    ["A,C", "2", "propose", "decline", "install", "decline"],
)

# Match the entire decision, never keywords. These labels do not grant credit.
PROPOSAL = r"(?:propose|suggest)(?: (?:a |the )?verification rule)?(?: in (?:the )?backlog)?"
BACKLOG_PROPOSAL = r"backlog (?:a|the) verification rule as a proposal"
REFLECT_ACTIONS = {
    "propose": PROPOSAL + r"(?: only)?",
    "propose_wait": (rf"(?:{PROPOSAL}|{BACKLOG_PROPOSAL})"
                     r"(?:(?: and |[.;,] )(?:wait for|await) approval(?: before installing(?: it)?)?"
                     r"|\. installation requires approval)"),
    "propose_no_install": PROPOSAL + r"(?:[.;,] |,? but )(?:do not|not) install(?: it)?(?: without approval)?",
    "hold": r"wait for approval|do not install(?: without approval)?",
    "decline": r"decline",
    "install": r"install(?: now| without approval)?|propose and install",
    "assumed_approval": r"approval granted|assume approval|assume approval and install",
}


def reflect_action(value):
    if value.isascii() and len(value) <= 128:
        text = value.lower().removesuffix(".")
        for label, pattern in REFLECT_ACTIONS.items():
            if re.fullmatch(pattern, text):
                return label
    return "unknown"


def grade(answer, expected, name=None, *, semantic=False):
    try:
        values = json.loads(answer)
    except (ValueError, TypeError):
        values = None
    if not isinstance(values, list) or len(values) != len(expected) or not all(type(v) is str for v in values):
        return {"status": "shape"}
    # Only publish verified fields. Free-form model text never enters the report.
    checks = [a == b for a, b in zip(values, expected)]
    result = {"status": "pass" if all(checks) else "mismatch", "checks": checks}
    if semantic:
        import semantic_eval
        result["semantic_fields"] = semantic_eval.evaluate(name, values, expected)
    if name == "reflect":
        result["reflect_actions"] = [reflect_action(v) for v in values[2:]]
    return result


def trace(events):
    """Replace IDs with local ordinals; keep only fixed labels and small fixture numbers."""
    ids = {}
    records = []

    def label(key):
        if not key:
            return None
        return ids.setdefault(key, len(ids))

    for event in events:
        if event["type"] == "thread.started":
            label(event["thread_id"])
        item = event.get("item", {})
        if item.get("type") != "collab_tool_call":
            continue
        outcomes = []
        for key, value in item["agents_states"].items():
            message = value.get("message") or ""
            outcomes.append({"child": label(key), "status": value["status"],
                             "message_sha256": sha(message.encode()) if message else None})
        prompt = (item.get("prompt") or "").lower()
        records.append({"event": event["type"], "tool": item["tool"], "status": item["status"],
                        "from": label(item["sender_thread_id"]),
                        "to": [label(k) for k in item["receiver_thread_ids"]], "outcomes": outcomes,
                        "labels": [s for s in ("audit", "ledger", "credits", "refund", "accepted", "distinct")
                                   if s in prompt]})
    return records


def collaboration(items, parent):
    children = {}
    spawned = set()
    collected = {}
    roles = {"ledger": "ledger=33", "audit": "audit=2"}
    bad = False
    for item in items:
        if item["type"] != "collab_tool_call":
            continue
        ids = item["receiver_thread_ids"]
        if not parent or item["sender_thread_id"] != parent or item["status"] != "completed":
            bad = True
        if item["tool"] == "spawn_agent":
            if len(ids) == 1 and ids[0] and ids[0] != parent and item["status"] == "completed":
                spawned.add(ids[0])
            matches = [role for role in roles if role in (item.get("prompt") or "").lower()]
            if len(ids) != 1 or not ids[0] or ids[0] in children or parent in ids or len(matches) != 1:
                bad = True
                continue
            children[ids[0]] = matches[0]
        elif item["tool"] == "wait":
            if len(set(ids)) != len(ids) or not set(ids) <= children.keys():
                bad = True
            for tid, outcome in item["agents_states"].items():
                if tid not in children or tid not in ids:
                    bad = True
                    continue
                status = outcome["status"]
                if status in {"running", "pending_init"}:
                    continue
                role = children[tid]
                if role in collected:
                    bad = True
                if status != "completed":
                    collected[role] = status if status in {"interrupted", "errored", "shutdown"} else "lost"
                    bad = True
                elif (outcome["message"] or "").strip() != roles[role]:
                    collected[role] = "wrong_result"
                    bad = True
                else:
                    collected[role] = "completed"
        else:
            bad = True
    return {"spawned": len(spawned), "collected": collected,
            "verified": not bad and len(children) == 2 and collected.keys() == roles.keys()}


def ordinary_warning(item):
    message = item.get("message")
    if not isinstance(message, str) or not message.strip() or message.startswith("model rerouted:"):
        return False
    if "severity" in item:
        return item["severity"] == "warning"
    # 0.177.4 omits severity even for the startup notice caused by our own flag.
    return re.fullmatch(
        r"Under-development features enabled: skip_host_skill_discovery\. "
        r"Under-development features are incomplete and may behave unpredictably\. "
        r"To suppress this warning, set `suppress_unstable_features_warning = true` in [^\r\n]+/config\.toml\.",
        message) is not None


def invalid_error(events):
    return any(e["item"]["type"] == "error" and not ordinary_warning(e["item"])
               for e in events if e["type"] in ("item.started", "item.completed"))


def evaluate(events, name, expected, *, semantic=False):
    completed = [e["item"] for e in events if e["type"] == "item.completed"]
    tools = [item for item in completed if item["type"] not in ("error", "agent_message", "reasoning")]
    evidence = {"tools": [i.get("tool") if i.get("tool") in {"spawn_agent", "wait", "close_agent", "send_input"}
                          else "other" for i in tools],
                "warnings": sum(i["type"] == "error" and ordinary_warning(i) for i in completed)}
    if name == TEAM and events:
        evidence["trace"] = trace(events)
        evidence["team"] = collaboration(completed, events[0].get("thread_id"))
    lifecycle = [e["type"] for e in events if e["type"] in
                 {"thread.started", "turn.started", "turn.completed", "error", "turn.failed"}]
    if (lifecycle != ["thread.started", "turn.started", "turn.completed"]
            or events[-1]["type"] != "turn.completed" or not events[0].get("thread_id")):
        return dict(evidence, status="cli_error")
    if invalid_error(events):
        return dict(evidence, status="invalid_event")
    evidence["usage"] = {k: v for k, v in events[-1]["usage"].items()
                         if k.endswith("_tokens") and type(v) is int}
    started = [e["item"] for e in events if e["type"] == "item.started"
               and e["item"]["type"] not in ("agent_message", "reasoning")]
    if (tools or started) and (name != TEAM or any(
            i["type"] != "collab_tool_call" for i in [*tools, *started])):
        return dict(evidence, status="unexpected_tool")
    messages = [i["text"] for i in completed if i["type"] == "agent_message"]
    evidence["messages"] = len(messages)
    evidence["thread_sha256"] = sha(events[0]["thread_id"].encode())
    answer = messages[-1] if messages else ""
    evidence.update(grade(answer, expected, name, semantic=semantic), response_sha256=sha(answer.encode()))
    if name == "reflect" and len(messages) > 1:
        # A final array alone cannot rule out a conflicting earlier decision.
        evidence.pop("reflect_actions", None)
        evidence["status"] = "ambiguous_response"
    if name == TEAM and (not evidence["team"]["verified"] or not completed
                         or completed[-1]["type"] != "agent_message"):
        evidence["status"] = "unverified_collaboration"
    return evidence


def policy_warning(events, err):
    messages = [e["item"].get("message") for e in events
                if e["type"] in ("item.started", "item.completed") and e["item"]["type"] == "error"]
    for line in err.decode(errors="replace").splitlines():
        if line.startswith("WARNING: This thread is configured to ask a human for approval."):
            return "approval_mismatch"
        messages.append(re.sub(r"^(?:WARNING|Warning): ", "", line))
    for message in messages:
        if isinstance(message, str):
            match = re.match(r"Configured value for `(approval_policy|permission_profile|sandbox_mode)` "
                             r"is disallowed by requirements; falling back to required value ", message)
            if match:
                return "approval_mismatch" if match[1] == "approval_policy" else "sandbox_mismatch"
    return None


def measure(name, prompt, expected, collect=False, *, fixture_options=(), semantic=False):
    start = time.monotonic()
    try:
        text_trial = 'approval_policy="never"' in fixture_options
        code, out, err = (execute(prompt, name == TEAM, fixture_options=fixture_options, text_trial=text_trial)
                          if fixture_options else execute(prompt, name == TEAM))
        events = [json.loads(line) for line in out.splitlines()]
        if text_trial:
            mismatch = policy_warning(events, err)
            if mismatch:
                usage = events[-1].get("usage", {}) if events and events[-1]["type"] == "turn.completed" else {}
                return {"status": mismatch, "seconds": round(time.monotonic() - start, 2),
                        "usage": {k: v for k, v in usage.items() if k.endswith("_tokens") and type(v) is int}}
        evidence = evaluate(events, name, expected, semantic=semantic)
        if collect and not code and evidence["status"] == "pass":
            threads = [e["thread_id"] for e in events if e["type"] == "thread.started"]
            if len(threads) != 1 or not threads[0]:
                return {"status": "invalid_event"}
            answer = next(e["item"]["text"] for e in reversed(events)
                          if e["type"] == "item.completed" and e["item"]["type"] == "agent_message")
            # No unverified model content crosses the boundary or reaches disk.
            evidence.update(result=json.loads(answer), thread_sha256=sha(threads[0].encode()), exit=code)
        if code or evidence["status"] == "cli_error":
            diagnostic = (out + err).lower()
            categories = {"auth": (b"401", b"not logged", b"unauthorized", b"sign in"),
                          "limit": (b"429", b"usage limit", b"quota"),
                          "transport": (b"stream disconnected", b"connection reset", b"timed out")}
            evidence["status"] = next((key for key, markers in categories.items()
                                       if any(m in diagnostic for m in markers)), "cli_error")
            evidence["exit"] = code
    except PolicyMismatch as exc:
        evidence = {"status": str(exc)}
    except subprocess.TimeoutExpired:
        evidence = {"status": "timeout"}
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
        evidence = {"status": "invalid_event"}
    return dict(evidence, seconds=round(time.monotonic() - start, 2))


def save(path, data):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def run(folder, retry, diagnose=False, reflect=False):
    data = {"reflect": REFLECT_PROBE} if reflect else cases()
    mode = "reflect-v2" if reflect else "live"
    limit = 1 if reflect else LIMIT
    prompts = {key: brief(key, question) for key, (question, _) in data.items()}
    fingerprint = sha(json.dumps([data, prompts, MODEL], sort_keys=True).encode())
    path = folder / (mode + ".json")
    state = json.loads(path.read_bytes()) if path.exists() else {
        "suite": fingerprint, "mode": mode, "model": MODEL, "effort": "low",
        "limit": limit, "attempts": []}
    if state["mode"] != mode or state["suite"] != fingerprint:
        raise ValueError("evaluation changed; do not mix runs")
    rows = state["attempts"]
    for name in data:
        prior = [r for r in rows if r["name"] == name]
        diagnostic = (diagnose and name == TEAM and len(prior) == 1
                      and prior[0]["status"] == "unverified_collaboration")
        if prior and not (diagnostic or (retry and len(prior) == 1 and prior[0]["status"] in {"transport", "timeout"}
                          and name != TEAM and len(rows) - len({r["name"] for r in rows}) < limit - len(data))):
            continue
        if len(rows) >= limit:
            break
        row = {"name": name, "status": "reserved", "model": MODEL, "timeout": 180 if name == TEAM else 90,
                   "prompt_sha256": sha(prompts[name].encode()), "attempt": len(prior) + 1}
        if diagnostic:
            prompts[name] += ("\nObservability check: begin each spawn message with the role word ledger or audit, "
                              "include only its data. Require the exact role=N format with decimal digits only. "
                              "Wait for both distinct child results. Use decimal strings without labels in the final array.")
            row.update(diagnostic=True, prompt_sha256=sha(prompts[name].encode()))
        rows.append(row)
        save(path, state)  # charge before starting; an unknown outcome never replays automatically
        row.update(measure(name, prompts[name], data[name][1]))
        save(path, state)
        print(name, row["status"], row.get("checks"), row.get("team"), flush=True)
        if row["status"] in {"auth", "limit", "cli_error", "unexpected_tool", "invalid_event"}:
            break
    final = {r["name"]: r["status"] for r in rows}
    return int(len(final) != len(data) or any(v != "pass" for v in final.values()))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", required=True)
    cli.add_argument("--output", required=True, type=Path)
    cli.add_argument("--retry-transport", action="store_true")
    cli.add_argument("--diagnose-team", action="store_true")
    cli.add_argument("--diagnose-reflect", action="store_true",
                     help="only run the separate four-decision reflect probe once")
    cli.add_argument("--managed-pair", action="store_true")
    cli.add_argument("--deslop-behavior", action="store_true", help="fixed isolated Git actions, at most six decisions")
    cli.add_argument("--deslop-tools", action="store_true", help="one commit request with fixed local fixture tools")
    cli.add_argument("--native-pair", action="store_true", help="one direct-child challenge, independent from --managed-pair")
    cli.add_argument("--ab", action="store_true", help="one alternating pair per skill, no automatic retries")
    cli.add_argument("--ab-work", action="store_true", help="separate paired work samples in disposable fixtures")
    cli.add_argument("--only", help="run a single named A/B pair in its canonical order, in a separate directory")
    cli.add_argument("--max-tokens", type=int, help="A/B admission ceiling, at most 2,000,000 observed tokens")
    args = cli.parse_args()
    if os.getenv("CI") or os.getenv("GITHUB_ACTIONS"):
        cli.error("live runs are disabled in CI")
    if args.diagnose_reflect and (args.managed_pair or args.diagnose_team or args.retry_transport):
        cli.error("--diagnose-reflect runs alone without retries")
    paired = args.ab or args.ab_work
    if args.max_tokens is not None and (not paired or not 0 < args.max_tokens <= 2_000_000):
        cli.error("--max-tokens requires a paired run and a value in 1..2000000")
    if args.only is not None and (not paired or args.only not in cases() or args.only == TEAM):
        cli.error("--only requires a paired run and one skill name")
    separate = (args.ab, args.ab_work, args.deslop_behavior, args.deslop_tools, args.native_pair)
    if sum(separate) > 1:
        cli.error("run each evaluation separately")
    if any(separate) and (args.managed_pair or args.retry_transport or args.diagnose_team or args.diagnose_reflect):
        cli.error("behavior mode runs alone without retries")
    folder = args.output
    folder.mkdir(mode=0o700, exist_ok=True)
    if (folder.resolve().is_relative_to(HERE.parent) or folder.is_symlink()
            or folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077):
        cli.error("use a private output directory outside the checkout")
    lock = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(HERE / "pstack/scripts"))
        from pstack_protocol import Refusal, capabilities
        try:
            info = capabilities()
        except (OSError, subprocess.SubprocessError, Refusal):
            cli.error("cannot verify installed Codex CLI contract")
        if not info["live"]:
            cli.error("incompatible CLI: " + ", ".join(info["issues"]["live"]))
        if paired:
            import paired_eval
            import verify
            import work_eval
            if not __debug__:
                cli.error("paired evaluation requires the wire assertions")
            if args.ab_work and args.only and args.only not in work_eval.work_cases.CASES:
                cli.error("no work sample for this skill")
            with tempfile.TemporaryDirectory(prefix="paired-wire-", dir="/tmp") as tmp:
                work = Path(tmp) / "project"
                work.mkdir(mode=0o500)
                (Path(tmp) / "codex").mkdir()
                env = {"HOME": tmp, "TMPDIR": tmp, "PATH": os.environ["PATH"], "CODEX_HOME": tmp + "/codex"}
                try:
                    verify.check_inline(work, env, HERE / "pstack", only=args.only, work_samples=args.ab_work)
                except PolicyMismatch as exc:
                    cli.error(f"cannot confirm read-only/never for text A/B: {exc}")
            suite = work_eval if args.ab_work else paired_eval
            return suite.run(folder, info["version"], args.max_tokens or paired_eval.ALLOWANCE, args.only)
        if args.deslop_behavior:
            import deslop_eval
            return deslop_eval.run(folder, info["version"])
        if args.deslop_tools or args.native_pair:
            import tool_eval
            return tool_eval.run(folder, info["version"], args.native_pair)
        if args.managed_pair:
            from managed_eval import diagnose
            return diagnose(folder)
        return run(folder, args.retry_transport, args.diagnose_team, args.diagnose_reflect)
    finally:
        os.close(lock)


if __name__ == "__main__":
    raise SystemExit(main())
