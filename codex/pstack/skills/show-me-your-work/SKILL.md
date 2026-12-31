---
name: show-me-your-work
description: "Keep a reviewable decision trail for long-running or unattended work: a TSV log with one row per decision (what, why, evidence, result). Local by default; commit it when a reviewer needs the trail to trust the result. Use for $pstack:show-me-your-work, autonomous or multi-phase runs, or work a human reviews after stepping away."
---

Follow higher-priority instructions, AGENTS.md, the user's scope and sandbox. Preserve others' work and secrets. Keep read-only results in chat. Resolve resources from this loaded SKILL.md and never edit the installed plugin. Use only available tools. Before delegation or privileged actions apply [Codex limits](../../CODEX.md). Delegate as directed only when permitted. Respect any user prohibition. Never start another CLI as a fallback. Report blocked steps and missing independent evidence. External writes, commits, installs and destructive actions need specific authorization.

Before each authorized new commit, including commit-and-push, follow [deslop](../deslop/SKILL.md) in this session. Review and clean only the authorized candidate, then reverify the final patch. Stop on failure or drift. Keep review-only and push-only requests unchanged.

# Show me your work

The helper requires POSIX and Python 3.9 or later. Resolve the approved directory with `pwd -P` first. For a catch-up request read the selected log only. If writes are outside scope, return the rows in chat. Otherwise set `skill_dir` to the absolute directory containing this loaded SKILL.md and `log` to an approved, unlinked project or scratch log. Keep one canonical log.

## The format

A single TSV file, one row per decision. Cells stay single-line. Evidence is a pointer, not prose.

Choose the path below before creating anything. The helper writes the header from `references/decision-log-template.tsv` on first use. Columns:

- **ts.** ISO8601 timestamp.
- **phase.** The phase or workstream.
- **decision.** What was chosen or done, one line.
- **why.** The reason in plain words. If a principle drove it, say it plainly, not as a jargon tag.
- **evidence.** A link or path that proves it: commit SHA, PR number, `file:line`, or an artifact, trace, or screenshot path. Never a paragraph.
- **result.** The outcome or predicate state: `tests green`, `reverted`, `pixel-diff 0`, `INCONCLUSIVE`, `open`.

An example, plain-spoken so a reviewer reads it at a glance.

```
ts	phase	decision	why	evidence	result
2026-05-24T09:02:00Z	frame	counted the work first, about 100 components and roughly 75 hours	wanted to know the size before starting a long run	commit 3a9f1c2	found 5 things to sort out before starting
2026-05-24T09:40:00Z	harness	took screenshots of the old version before changing anything	so we can compare old against new and catch any visual change	scripts/snapshot.sh, baseline/	saved 120 reference screenshots
2026-05-24T11:15:00Z	widget	moved the widget styles over without changing how it looks	keep the change small and the result identical	commit 7c21e0a, pixel-diff 0	looks identical, tests pass
2026-05-24T12:30:00Z	widget	threw out a helper's work because its screenshots were blank	checked the real files instead of trusting its summary	worktree reset	reverted, tightened the instructions for next time
```

## Logging a row

Write each entry the way you'd tell a teammate what you did. Plain words, concrete actions, no AI speak or abstract jargon (the **unslop** skill applies to log text too).

Use the helper `"$skill_dir/scripts/log.sh" "$log" "$phase" "$decision" "$why" "$evidence" "$result"`. It stamps `ts`, writes the header on first use, strips stray tabs/newlines, and prefixes any cell starting with `=`, `+`, `-`, or `@` with a single quote. Never append to a different format or a symlink.

Log decision points and checkpoints, not every action: a fork chosen, a unit completed with its verification result, a pivot or revert with its trigger, a blocker surfaced, a gate fixed. For loop runs, one row per iteration. Skip the trivial and self-evident.

A run is one agent conversation, including its later turns and any summary of it. A pickup, a replacement agent, or a new chat starts a new run. When a run adds to a log that already has rows, its first row has phase `start`, and so does its first row after another run's `start` row. So a run that comes back to a log in a later turn first reads the log's last rows to see whether another run wrote since. A `start` row names the `ts` range of the rows before it that this run did not write, and its evidence names this run, such as its agent id. Use phase `start` for nothing else.

## Where it lives

By default the log is a working artifact, not committed. Keep it at `decisions.tsv` in the work dir, or `.audit/<task-slug>.tsv` when several efforts run at once, and leave it out of git.

Honor project rules, explicit paths and existing logs first. For a new default in a run that includes commits, first confirm write scope for the log and any temporary fallback. Resolve it once at the Git root before the first row. Use `log=$("$skill_dir/scripts/log.sh" --commit-default decisions.tsv)` or substitute `.audit/<task-slug>.tsv`. If ignored, it stays local. Otherwise the helper prints a persistent path under `$XDG_STATE_HOME/pstack-logs` (default `~/.local/state/pstack-logs`) keyed by the physical worktree. If that state location is unavailable, the helper creates a private 0700 directory in the approved TMPDIR (otherwise /tmp) for a new 0600 log. On macOS the helper accepts the system /var and /tmp aliases for this fallback only and returns the physical path. Record the returned absolute path in the checkpoint and handoff. On resume, check the saved file and use that same path with the six-argument writer. Never reselect the default or silently recreate missing history. Temporary storage can disappear on cleanup or reboot. Write only within granted scope. On refusal, conflicting paths or missing write authority, preserve the files, keep rows in chat and report the constraint. Never change ignores, move, delete or stage logs to clear a commit check.

Commit it only when the work is ambitious enough that a reviewer needs the trail to trust the result.

## Rules

- Append-only. A wrong call gets a new row that supersedes it. Never edit or delete history.
- Prefer evidence produced by committed scripts over hand-made one-offs (the **encode-lessons-in-structure** principle skill).

## Audit the log against the transcript

At the end of the run, before handing back, check the log told the truth. Read only the visible conversation and selected redacted records of this run. Never scan the session store. Report missing coverage. Walk this run's rows against what actually happened. Each stretch of them begins at one of this run's `start` rows, or at the first row if this run created the log, and ends at the next `start` row of another run:

- Check that every row maps to a real decision or action.
- Check that each row's evidence resolves and shows what the row claims.
- A fork, pivot, or abandoned approach that shaped the work but isn't logged is a gap. Add it.

Correct the log, not the story. The audit never edits or removes a row, even an invented one. When a row records neither a real decision nor a real action, or its claim or evidence is wrong, add a row that supersedes it with what actually happened and a pointer that resolves. This audit does not check rows outside this run's stretches. If this run's own work shows one of them is wrong, supersede it like any wrong call.

## Cross-model review of the trail

Before handing back, spawn a subagent on another vendor's model than the one that did the work. Self-review is not a substitute. Give the subagent only the authorized, redacted trail and run evidence. It reports any missing coverage, then flags what the user should pay attention to. Not a redo of the work, a scan for what's suboptimal or risky. Pick each subagent's reasoning level for the job, per the Subagents section of the **poteto-mode** skill.

- Decisions logged with weak or absent evidence.
- Verification steps skipped or claimed without proof in the transcript.
- Choices that look risky in hindsight (premature, scope-creeping, papering over a symptom).
- Gaps the user would otherwise miss on a casual skim.

Every reply for a run that produced a trail ends with an "Attention" section. Lead with the reviewer's model on its own line (`reviewed by <model>`), then list each flag pointing to specific rows or moments. "No flags" is a valid value. The model name is not. If cross-vendor review cannot run or its identity is unverified, keep the Attention section, state the missing review and why, and label any permitted same-vendor review and your own observations separately. Do not invent a reviewer.

## Reviewing the trail

Read top to bottom, follow the evidence pointers, spot-check. GitHub renders a committed TSV as a table. `column -s$'\t' -t decisions.tsv` renders it in a terminal.

## Composing this skill

Other skills route their audit trail here instead of inventing one. Reference it by name and let it own the format. Don't restate the columns.
