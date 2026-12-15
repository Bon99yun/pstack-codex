---
name: swarm
description: "Fan out N parallel workers, drain them, and return one report. Use for $pstack:swarm, 'swarm this', or parallel coverage, races, gauntlets, and exploration."
---

Follow higher-priority instructions, AGENTS.md, the user's scope and sandbox. Preserve others' work and secrets. Keep read-only results in chat. Resolve resources from this loaded SKILL.md and never edit the installed plugin. Use only available tools. Before delegation or privileged actions apply [Codex limits](../../CODEX.md). Delegate as directed only when permitted. Respect any user prohibition. Never start another CLI as a fallback. Report blocked steps and missing independent evidence. External writes, commits, installs and destructive actions need specific authorization.

Before each authorized new commit, including commit-and-push, follow [deslop](../deslop/SKILL.md) in this session. Review and clean only the authorized candidate, then reverify the final patch. Stop on failure or drift. Keep review-only and push-only requests unchanged.

# Swarm

## Start

Open a checklist (use `update_plan` when available) with one entry per phase before launching anything.

1. Frame
2. Fan out
3. Aggregate
4. Report

## Phase A: Frame

1. State the done predicate and the artifact or report the swarm must return.
2. Choose the shape. Partition into slices, race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before spawning.
3. Pick the worker model from the `swarm workers` line in the approved $pstack:setup-pstack role table. If it is missing, inherit the host default. For `auto` or `inherit-parent`, omit `model`. Check support and permitted overrides per [Codex limits](../../CODEX.md). If a model is rejected, follow the permitted fallback there and report the change. For a model race, name each arm's model up front. Pick each subagent's reasoning level for the job, per the Subagents section of the **poteto-mode** skill.
4. Give each worker its own writable output when it writes. When workers verify or measure commits, each brief names the exact SHAs. A measurement brief also names the method (sample count, what one sample is, order). The worker records both in its result.

## Phase B: Fan out

Spawn all N workers together using `collaboration.spawn_agent` with the step 3 model when permitted. Start independent workers before waiting. Limit concurrency to available slots, dispatch further waves as slots free up, and drain every worker. Use independent read-only contexts or isolated writable outputs. A native worker can share the checkout.

When a worker must start from a non-default branch, give it the exact approved base and isolated checkout. Verify the SHA. Never switch a shared branch. For an explicitly requested managed run use [RUNS.md](../../RUNS.md) instead of duplicating any slices.

Every brief stands alone. Include the goal, scope, exact slice or race arm, how to verify, and what to report. Reports use `PASS`, `ISSUES`, or `BLOCKED` with evidence. A worker that can prove a defect reports `ISSUES` and lists every issue it can prove, not only the first.

If a worker drops out, proceed with N-1 and note it. If delegation is prohibited or unavailable, perform only safe local checks and identify unstaffed slices, lost concurrency and unverified results. Never count a local check as a worker or an independent race arm.

## Phase C: Aggregate

Read the terminal results. Drop a result that does not record the SHAs and method its brief names, and respawn that worker once within its authorized budget after confirming it stopped. After a second miss, record a gap. A gap does not count as a pass. For coverage, every required slice needs a result. For a race, apply the selection rule declared up front. Use first pass, rank all, or best-of. Do not paste raw worker dumps.

## Phase D: Report

Return one consolidated in-chat report with a result table, issue one-liners, gaps or dropouts, and the race rule when used.
