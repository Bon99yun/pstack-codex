---
name: arena
description: "Compare alternative solutions against a rubric, synthesize and verify a result."
---

Invoke explicitly with `$pstack:arena`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Arena

Open a plan with one entry per phase (Frame, Run passes, Evaluate, Pick, Graft, Verify) before launching anything.

## Phase A: Frame

Every candidate gets the same prompt, so the prompt is the contract.

1. State the artifact each candidate is producing.
2. Derive the rubric, 3-6 concrete gradeable criteria for what success looks like on *this* task. It is the picker's tool in Phase D. Candidates only see the task.
3. Read [CODEX.md](../../CODEX.md). Choose at least two distinct approaches, label them and keep the inputs fixed. Use the session model unless the user requested a supported override.
4. Use separate notes or authorized scratch locations. Never overwrite the user's checkout to stage an alternative.

## Phase B: Run passes

Produce alternatives sequentially yourself with the same brief. Record each artifact, rationale and rejected choices. Independent attempts may use agents only if the user explicitly requests agents and the protocol permits it. For a requested managed run use [RUNS.md](../../RUNS.md), distinct task IDs and disjoint write paths. Compare the results and retained patches before choosing.

If a candidate produces no output, proceed with N-1 and note the dropout.

## Phase C: Evaluate

Score labeled outputs locally against the rubric. Only use a separate read-only judge if explicitly requested and allowed under the protocol. Record whether independent judging was possible. Never label self-review as blind or cross-model.

## Phase D: Pick a base

Read every candidate end to end before picking. Score each against the rubric criterion by criterion, not on holistic feel, and compare with the cross-judge when Phase C ran one. Agreement on the base confirms the pick. Disagreement means one of you is biased or the rubric was ambiguous. Read both rationales before deciding.

Pick the base a future maintainer can extend most easily without breaking invariants. When two feel tied, prefer the cleaner boundary or smaller API, per the Laziness Protocol.

## Phase E: Graft

Walk each losing candidate once more for what is worth porting into the base, usually one or two things per candidate, not most of it. Fold each graft in by hand, per the **redesign-from-first-principles** principle skill, so the result stays coherent under one mental model. Don't paste mechanically.

If the candidates converge on one shape, that is strong agreement. Note it and ship the consensus shape. No graft is needed. If they wildly diverge, Phase A was under-specified. Reframe and re-run rather than averaging the divergence.

## Phase F: Verify

Verify the synthesized artifact like any other output, per the **prove-it-works** principle skill. If verification finds a problem the arena missed, either Phase A was wrong (re-frame and re-run) or a candidate caught it and you missed the graft (go back to Phase E). Don't paper over it.

## Outputs

One synthesized artifact, with a short synthesis note alongside naming the base and why, the cross-judge's verdict or that Phase C skipped the judge, each graft with its source candidate, what was rejected and why, any convergence or dropouts, and the verification result.

For specifically requested native delegation, check the live `collaboration` schema and [protocol](../../CODEX.md) first. Check capacity with `list_agents`, use `spawn_agent` only for independent permitted slices and record each returned `task_name`. Collect updates with `wait_agent` and reconcile every result. Check `interrupt_agent` and release behavior in the protocol before cancelling. If a requested role, tool or capacity is missing, report it and continue safe work sequentially. Never duplicate a pending writer.
