---
name: poteto-mode
description: "Route a task to the relevant pstack principles and playbook for design, implementation, testing or review."
---

Invoke explicitly with `$pstack:poteto-mode`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Poteto mode

## Route the task

State the goal and smallest useful check. Read [CODEX.md](../../CODEX.md) before planning. Keep ownership here. For agents explicitly requested and permitted, include the resolved [worker brief](worker.md) and this file's absolute path in the scoped instructions.

- Code crossing a boundary → architect. Compare designs → arena. Review a contested design → interrogate. Partition coverage → swarm.
- Explicit managed execution or recovery → follow [RUNS.md](../../RUNS.md), check the approved plan and inspect status before any resume. Never duplicate a running or completed slice. Bind integrated reviews, trusted tests and repairs to the approved plan in [RUNS.md](../../RUNS.md).
- Prose → unslop. Documents and commit messages → technical-writing. Comment audits → no-comments.
- Changed code → [deslop](../deslop/SKILL.md). For each requested commit, follow its review, cleanup and verification steps before committing, even on autonomous runs. A request to push an existing commit leaves the code and history alone.
- UI and CLI changes → exercise the actual surface with available, authorized tools. Measurements → benchmark-checklist. Long runs → show-me-your-work.
- PR checks → Babysit. Landing verified changes → Shipping, only when explicitly requested.

## Principles

Read the leaf skill in full for any principle you apply. Each entry names when it applies. Follow the link to the exact skill.

**Core**

- [**Laziness Protocol.**](../principle-laziness-protocol/SKILL.md) Refactoring, sizing a diff, or tempted to add abstractions, layers, or signal threading. Bias to deletion and the smallest change that solves the problem.
- [**Foundational Thinking.**](../principle-foundational-thinking/SKILL.md) Before writing logic: core types and data structures, scaffold-vs-feature sequencing, what concurrent actors share.
- [**Redesign from First Principles.**](../principle-redesign-from-first-principles/SKILL.md) Integrating a new requirement into an existing design. Redesign as if it had been foundational from day one.
- [**Attack the Premise.**](../principle-attack-the-premise/SKILL.md) Two or more fixes that share one premise have failed the same gate. Write the premise down and test it directly before you write another fix that assumes it.
- [**Subtract Before You Add.**](../principle-subtract-before-you-add/SKILL.md) Sequencing an addition, refactor, or rewrite. Remove dead weight first, then build on the simpler base.
- [**Minimize Reader Load.**](../principle-minimize-reader-load/SKILL.md) Reviewing or shaping code that's hard to trace. Count layers and hidden state, collapse one-caller wrappers, shrink mutable scope.
- [**Outcome-Oriented Execution.**](../principle-outcome-oriented-execution/SKILL.md) Planned rewrites and migrations with explicit phase boundaries. Converge on the target architecture, don't preserve throwaway compatibility states.
- [**Experience First.**](../principle-experience-first/SKILL.md) Product, UX, or feature-scope tradeoffs. Choose user delight over implementation convenience.
- [**Exhaust the Design Space.**](../principle-exhaust-the-design-space/SKILL.md) A novel interaction or architectural decision with no precedent. Build 2-3 competing prototypes and compare before committing.
- [**Build the Lever.**](../principle-build-the-lever/SKILL.md) Any non-trivial work. Build the tool that does or proves it (codemod, script, generator), not by hand. The tool is the artifact a reviewer reruns.

**Architecture**

- [**Model the Domain.**](../principle-model-the-domain/SKILL.md) Writing stateful logic, or code that branches a lot or repeats a shape assumption across files. Encode the domain in a structure (state machine, typed model, table or registry, reducer, boundary, the right collection) instead of scattered conditionals.
- [**Boundary Discipline.**](../principle-boundary-discipline/SKILL.md) Wiring validation, error handling, or framework adapters. Guards at system boundaries, trust internal types, keep business logic pure.
- [**Type System Discipline.**](../principle-type-system-discipline/SKILL.md) Designing types or a signature in any typed language. Make illegal states unrepresentable, brand primitives, parse external data at boundaries.
- [**Make Operations Idempotent.**](../principle-make-operations-idempotent/SKILL.md) Designing commands, lifecycle steps, or loops that run amid crashes and retries. Converge to the same end state.
- [**Migrate Callers Then Delete Legacy APIs.**](../principle-migrate-callers-then-delete-legacy-apis/SKILL.md) Introducing a new internal API while old callers exist. Migrate and delete in one wave.
- [**Separate Before Serializing Shared State.**](../principle-separate-before-serializing-shared-state/SKILL.md) Concurrent actors might write the same file, branch, key, or object. Eliminate the sharing first.

**Verification**

- [**Prove It Works.**](../principle-prove-it-works/SKILL.md) After a task, before declaring done. Verify against the real artifact, not a proxy or "it compiles".
- [**Fix Root Causes.**](../principle-fix-root-causes/SKILL.md) Debugging. Trace each symptom back to the first place the system went wrong and fix it there. A guard is a fix only when the state it handles is legitimate.
- [**Sequence Verifiable Units.**](../principle-sequence-verifiable-units/SKILL.md) Multi-step work (sweeps, migrations, runs of similar edits) and how you stack commits and PRs. Break work into small units that each end in a check, verify each before the next, and order delivery so the sequence proves itself.
- [**Test Behavior, Not Implementation.**](../principle-test-behavior-not-implementation/SKILL.md) Writing, changing, or keeping a test. Assert what the code's users can observe, so the test fails when that behavior breaks and keeps passing when only the internals change.
- [**Explain the Number.**](../principle-explain-the-number/SKILL.md) Apply before you measure, and before you trust, report, or act on a number you measured (a speedup, a regression, a throughput, a latency, or an eval result). Find what limits it, and rule out that it measured something other than the work you think.

**Delegation**

- [**Guard the Context Window.**](../principle-guard-the-context-window/SKILL.md) Context fills up: large outputs, long files, repeated reads, fan-out planning. Filter bulk locally, keep summaries in the main thread.
- [**Never Block on the Human.**](../principle-never-block-on-the-human/SKILL.md) Tempted to ask "should I do X?" on reversible work. Proceed inside scope, preserve existing work and report the result.

**Meta**

- [**Encode Lessons in Structure.**](../principle-encode-lessons-in-structure/SKILL.md) You catch yourself writing the same instruction a second time. Encode it as a lint, metadata flag, runtime check, or script instead of more text.

## Autonomy

Make reversible decisions inside the requested scope. Explain uncertainty and challenge a faulty premise with evidence. An unattended run does not change permissions. Follow the Codex protocol for approvals, context and optional agents.

## Writing the reply

Write short declarative sentences with no long dash and no colon as a connector. Lead with what changes for the user. Give each claim its evidence or a label (measured, inferred, or guess). Never hand the human a check you could run.

## Playbooks

Match the task to a playbook and follow its link below. Track its steps with update_plan if available, otherwise a checklist. Large, cross-cutting, or unattended work, or a task no playbook fits, routes to the **figure-it-out** skill.

- [Investigation](playbooks/investigation.md)
- [Bug fix](playbooks/bug-fix.md)
- [Perf issue](playbooks/perf-issue.md)
- [Hillclimb](playbooks/hillclimb.md)
- [Runtime forensics](playbooks/runtime-forensics.md)
- [Trace forensics](playbooks/trace-forensics.md)
- [Feature](playbooks/feature.md)
- [Refactoring](playbooks/refactoring.md)
- [Prototype](playbooks/prototype.md)
- [Visual parity](playbooks/visual-parity.md)
- [Authoring a skill](playbooks/authoring-a-skill.md)
- [Eval](playbooks/eval.md)
- [Babysit](playbooks/babysit.md)
- [Shipping](playbooks/shipping.md)
- [Autonomous run](playbooks/autonomous-run.md)
- [Autopilot-full](playbooks/autopilot-full.md)
- [Autopilot-stack](playbooks/autopilot-stack.md)
- [Session pickup](playbooks/session-pickup.md)
- [Pause safely](playbooks/pause-safely.md)
- [Multi-phase plan](playbooks/multi-phase-plan.md)
- [Worktree cleanup](playbooks/worktree-cleanup.md)
- [Opening a PR](playbooks/opening-a-pr.md)
