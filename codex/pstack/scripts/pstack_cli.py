"""Public commands shared by the installed launcher and integration tests."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from pstack_protocol import Refusal, capabilities, native_tools, require, supported


def parser():
    cli = argparse.ArgumentParser(description="Checked pstack runs from a Git project root", allow_abbrev=False,
                                  epilog="Start with doctor, then check PLAN. Use agents status for optional "
                                         "project roles. Normal skills run in Codex via $pstack:poteto-help.")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="probe Codex CLI, protocol and model availability without a model turn")
    update = commands.add_parser("update", help="review source drift before marketplace refresh", allow_abbrev=False)
    update.add_argument("--checkout", required=True, type=Path, help="matching reviewed pstack-codex checkout")
    update.add_argument("--output", required=True, type=Path, help="new outside review directory")
    update.add_argument("--offline", action="store_true")
    update.add_argument("--refresh-marketplace", action="store_true")
    agent = commands.add_parser("agents", help="manage owned project role files", allow_abbrev=False)
    agent.add_argument("action", choices=("install", "update", "status", "remove"))
    agent.add_argument("--routes", type=Path, help="explicit model/effort map for install or update")
    migration = commands.add_parser("migrate", allow_abbrev=False, help="import a verified .4 through .7 checkpoint")
    migration.add_argument("plan", type=Path)
    for action in ("check", "run", "resume"):
        cmd = commands.add_parser(action, allow_abbrev=False, help={
            "check": "validate a plan and its write paths without model calls",
            "run": "start an explicitly authorized managed plan",
            "resume": "continue the same checked plan with renewed authorization"}[action])
        cmd.add_argument("plan", type=Path)
        if action != "check":
            cmd.add_argument("--delegate", action="store_true", help="confirm delegation requested and permitted")
            cmd.add_argument("--allow-write", action="store_true", help="authorize the listed worktree writes")
            cmd.add_argument("--allow-repair", action="store_true", help="authorize the bounded repair rule")
        if action == "resume":
            cmd.add_argument("--trust-test", metavar="DIGEST", help="approve trusted tests on this exact bundle")
            cmd.add_argument("--retry-interrupted", action="store_true",
                             help="use remaining retry budget for interrupted idempotent reads")
    for action in ("status", "cancel", "diff", "apply", "cleanup"):
        cmd = commands.add_parser(action, allow_abbrev=False, help={
            "status": "report progress, usage and retained evidence",
            "cancel": "request cancellation, then verify with status",
            "diff": "show the saved patch for a task or bundle",
            "apply": "apply a verified patch after review",
            "cleanup": "remove one verified, reconciled worktree"}[action])
        cmd.add_argument("run_id")
        if action in ("diff", "apply", "cleanup"):
            cmd.add_argument("task_id")
        if action in ("apply", "cleanup"):
            cmd.add_argument("--confirm", action="store_true")
            cmd.add_argument("--digest", help="exact reviewed bundle fingerprint")
        if action == "apply":
            cmd.add_argument("--with-project-agents", action="store_true",
                             help="allow only the unchanged, untracked project role installation during bundle apply")
    return cli


def host(info, root):
    from pstack_rpc import inspect_host

    return asyncio.run(asyncio.wait_for(inspect_host(info["executable"], root), 25))


def dispatch(args):
    from pstack_agents import activate
    from pstack_contract import PLUGIN, ROLES, ROOT, plan_from, read_json, routes
    from pstack_git import check_scopes, exclusive, project_root, saved_patch, transfer
    from pstack_jobs import Run, cancel, live, load, location, report, save
    from pstack_rpc import check_policy, probe_reader, validate_route

    root = Path.cwd().resolve()
    action = args.command
    if action == "update":
        from pstack_update import update
        return update(args)
    if action == "doctor":
        info = capabilities()
    if action in ("doctor", "check", "status", "diff") or (action == "agents" and args.action == "status"):
        # These commands never run a worker or change the checkout. Preserve the caller's
        # relative plan path. A doctor probe must still reflect the caller's own config.
        root = project_root(root, optional=action == "doctor")
    if action == "doctor":
        cwd = Path.cwd().resolve()
        installation = activate(root, "status", {}) if root else {"owned": [], "version": None}
        info.update(plugin=str(ROOT), plugin_version=PLUGIN["version"], roles=list(ROLES),
                    cwd=str(cwd), git_root=str(root) if root else None,
                    project_agents=installation["owned"], agents_version=installation["version"],
                    native=native_tools(info["executable"], cwd, ROLES))
        if info["managed"]:
            config, parent, models = host(info, cwd)
            agents = config.get("agents") or {}
            cap = agents.get("max_concurrent_threads_per_session", agents.get("max_threads"))
            native = info["native"]
            effective = native["child_cap"] if native["available"] else None
            try:
                check_policy(config, parent, {"max_parallel": 1, "tasks": []})
            except Refusal:
                effective = None
            else:
                try:
                    asyncio.run(asyncio.wait_for(probe_reader(info["executable"], cwd, parent), 25))
                    info["readonly_probe"] = "ok"
                except Refusal as exc:
                    info["readonly_probe"] = str(exc)
                    info["managed"] = False
                    info["issues"]["managed"].append(str(exc))
                    effective = None
            if effective is not None:
                effective = min(effective, cap if cap is not None else 8, 8)
            info.update(model=parent["model"], effort=parent.get("reasoningEffort"),
                        sandbox=parent["sandbox"]["type"], models=models, approvals_reviewer=parent["approvalsReviewer"],
                        approval=parent["approvalPolicy"], agents_enabled=agents.get("enabled") is not False,
                        host_cap=cap, host_depth=agents.get("max_depth"), parallel_limit=effective,
                        subagent_model=agents.get("default_subagent_model"),
                        subagent_effort=agents.get("default_subagent_reasoning_effort"),
                        role_defaults=parent["roleDefaults"])
        info["ok"] = all(info[k] for k in ("managed", "close_agent", "native_trace", "token_usage"))
        info["ok"] = info["ok"] and "error" not in info["native"]
        return info
    if action == "check":
        plan = plan_from(args.plan)
        check_scopes(root, [p for task in plan["tasks"] for p in task["write_paths"]])
        return {"id": plan["id"], "tasks": [t["id"] for t in plan["tasks"]], "authorized": False, "git_root": str(root),
                "max_depth": plan["max_depth"], "max_parallel": plan["max_parallel"]}
    if action == "migrate":
        from pstack_migration import migrate
        plan = plan_from(args.plan)
        with exclusive(root):
            return migrate(root, location(root, plan["id"]), plan)
    if action in ("run", "resume"):
        plan = plan_from(args.plan)
        require(args.delegate, "delegation requires explicit user request and host permission, use --delegate")
        require(plan["max_depth"] == 1, "depth limit forbids delegation")
        require(args.allow_write or not any(t["write_paths"] for t in plan["tasks"]),
                "explicit authorization for scoped writes required (--allow-write)")
        require(not args.allow_repair or (plan.get("integration") or {}).get("repair"),
                "missing repair policy")
        with exclusive(root) as lock:
            job = Run(root, plan, lock, action == "resume",
                      getattr(args, "retry_interrupted", False), args.allow_repair, getattr(args, "trust_test", None))
            return asyncio.run(job.run())
    if action == "agents":
        require(project_root(root) == root,
                'run at the Git project root: cd "$(git rev-parse --show-toplevel)"')
        require(not args.routes or args.action in ("install", "update"), "unexpected routes option")
        with exclusive(root):
            choices = routes(read_json(args.routes)) if args.routes else {}
            if args.action == "update" and not args.routes:
                choices = routes(activate(root, "status", {})["routes"])
            if args.action in ("install", "update"):
                info = supported()
                if choices:
                    _, parent, models = host(info, root)
                    for route in choices.values():
                        validate_route(route, parent["roleDefaults"], models)
            return activate(root, args.action, choices)
    folder = location(root, args.run_id)
    if action in ("status", "cancel", "diff"):
        state = load(root, folder)
        if action == "status":
            return report(folder, state)
        if action == "cancel":
            return cancel(folder, state)
        options = [*state["tasks"].values(), state.get("bundle", {}), *state.get("history", [])]
        row = next((r for r in options if r.get("id") == args.task_id), None)
        require(row, "unknown task or bundle")
        sys.stdout.buffer.write(saved_patch(folder, row))
        return None
    require(args.confirm, "review the specific worktree first and explicitly --confirm")
    with exclusive(root):
        state = load(root, folder)
        require(not live(folder) and not state.get("unreaped"), "check active or uncertain processes first")
        if state.get("integration") is not None:
            from pstack_integration import publish
            publish(action, args.task_id, args.digest, root, folder, state, lambda: save(folder, state),
                    getattr(args, "with_project_agents", False))
            return {"id": state["id"], "task_id": args.task_id, "action": action, "ok": True}
        require(not args.digest and not getattr(args, "with_project_agents", False),
                "digest and project agent exception are only for integrated plans")
        row = state["tasks"].get(args.task_id)
        require(row and row["write_paths"] and row.get("git_dir"), "no owned worktree")
        transfer(action, root, folder, state, row, lambda: save(folder, state))
        return {"id": state["id"], "task_id": row["id"], "action": action, "ok": True}


def main(legacy):
    argv = sys.argv[1:]
    try:
        if argv and argv[0] in ("-h", "--help"):
            parser().print_help()
            print("\nFor a separate close_agent session use no arguments, -- PROMPT, or --exec [--trace | --trace-file FILE] PROMPT.")
            return 0
        require(os.name == "posix", "Unix sockets and POSIX process groups required")
        require(os.environ.get("PSTACK_WORKER_DEPTH", "0") == "0", "nested pstack execution forbidden")
        if not argv or argv[0] in {"--exec", "--trace", "--trace-file", "--"}:
            info = capabilities()
            require(info["close_agent"], "missing lifecycle APIs: " + ", ".join(info["issues"]["close_agent"]))
            return legacy(info)
        result = dispatch(parser().parse_args(argv))
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
            if result.get("source_status") == "failed":
                return 2
            return 0 if result.get("ok", True) else 1
        return 0
    except ImportError as exc:
        print(f"Missing {exc.name}. Run the launcher with uv run --no-project --script.", file=sys.stderr)
        return 2
    except (Refusal, OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, subprocess.SubprocessError,
            asyncio.exceptions.TimeoutError) as exc:
        error = str(exc) if isinstance(exc, Refusal) else f"{type(exc).__name__}: check CLI, files and permissions"
        print(json.dumps({"error": error, "delegation_fallback": "reconcile active work, continue only permitted unaffected steps and report missing independent evidence"}),
              file=sys.stderr)
        return 2
