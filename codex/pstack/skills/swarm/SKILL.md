---
name: swarm
description: "Partition a task or compare attempts and consolidate coverage. Sequential by default."
---

Invoke explicitly with `$pstack:swarm`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Swarm

## Start

Open a plan with one entry per phase before launching anything.

1. Frame
2. Run passes
3. Aggregate
4. Report

## Phase A: Frame

1. State the done predicate and the artifact or report the swarm must return.
2. Choose the shape. Partition into slices, race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before running the passes.
3. Read [CODEX.md](../../CODEX.md). Prepare a sequential queue of independent slices. Use different models only if expressly requested and supported. Name actual conditions for each race arm.

4. Give each worker its own writable output when it writes. When workers verify or measure commits, each brief names the exact SHAs. A measurement brief also names the method (sample count, what one sample is, order). The worker records both in its result.

## Phase B: Run passes

Process every slice yourself in order, collecting the same report per slice. Only with an explicit user request for agents and available tools may independent slices run concurrently under the protocol. Keep shared writes with a single owner. Preserve the requested base SHA. Mark sequential comparisons as such, with no parallel timing or independent-review claim.

For an explicitly requested managed CLI run use [RUNS.md](../../RUNS.md) and the [launcher](../../scripts/pstack_codex.py). Validate the approved plan with check before run. Use depends_on and explicit inputs for handoffs. For integrated reviews use the combined checkout. Check usage and status before any retry. Follow the recorded handoff on failure. Never launch the same slices separately.

Every brief stands alone. Include the goal, scope, exact slice or race arm, how to verify, and what to report. Reports use `PASS`, `ISSUES`, or `BLOCKED` with evidence. A worker that can prove a defect reports `ISSUES` and lists every issue it can prove, not only the first.

If a worker drops out, proceed with N-1 and note it.

## Phase C: Aggregate

Read the terminal results. Drop a result that does not record the SHAs and method its brief names, and repeat only an authorized, safe read once within its retry budget. After a second miss, record a gap. A gap does not count as a pass. For coverage, every required slice needs a result. For a race, apply the selection rule declared up front. Use first pass, rank all, or best-of. Do not paste raw worker dumps.

## Phase D: Report

Return one consolidated in-chat report with a result table, issue one-liners, gaps or dropouts, and the race rule when used.

For specifically requested native delegation, check the live `collaboration` schema and [protocol](../../CODEX.md) first. Check capacity with `list_agents`, use `spawn_agent` only for independent permitted slices and record each returned `task_name`. Collect updates with `wait_agent` and reconcile every result. Check `interrupt_agent` and release behavior in the protocol before cancelling. If a requested role, tool or capacity is missing, report it and continue safe work sequentially. Never duplicate a pending writer.
