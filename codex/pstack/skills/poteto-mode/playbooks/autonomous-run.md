### Autonomous run

For each authorized new commit follow [deslop](../../deslop/SKILL.md) and reverify the final patch. Apply [Codex limits](../../../CODEX.md) throughout.

**You own the exit condition. Define done, then drive to it without stopping.**

1. State the exit condition as a checkable predicate before the first iteration (tests green, repro fixed, all N PRs merged, pixel-diff zero).
2. Pick a wake mechanism available in the active session. Do not schedule a new job without explicit authorization. If no wake tool is available, use authorized in-session checks and say what cannot be monitored. For an event (CI, a merge, a ref advancing), use a permitted watcher subagent. Keep the parent turn active and use `wait_agent` with a long timeout for the report or heartbeat. Check the actual event on either. If delegation is unavailable, monitor directly within scope. No event gets a fixed-interval heartbeat sized to when the result is worth re-checking. Pick each subagent's reasoning level for the job, per the Subagents section.
3. Each iteration makes the smallest change the evidence justifies, verifies it against the predicate, commits if authorized and it advanced, discards only its own isolated changes that didn't help. Belt-and-suspenders that "might help" gets reverted, not left to ride.
   Sequence the work via the **sequence-verifiable-units** principle skill, verifying each unit before the next instead of batching checks at the end.
4. Mid-run discoveries that support the goal are yours. Address broken skills, related bugs, flaky verifiers, review noise, tooling failures, orphaned follow-ups, and fixable drift yourself via poteto-mode. Put authorized out-of-band fixes in their own PR. Report other discoveries without expanding scope. Do not park reversible in-scope work for the human or ask unnecessary questions. Surface only irreversible actions, genuine product or preference calls no experiment can settle, or a real dead end. Keep the predicate as the main drive, and return to it after each side fix.
5. Before the first log entry resolve the approved log path for the whole run. Checkpoint every iteration via the [**show-me-your-work** skill](../../show-me-your-work/SKILL.md), a row for what changed and whether the predicate moved.
6. Stop when the predicate is met. A plateau is not a stop, so keep going and pivot your approach to push past it. Surface a genuine dead end rather than spinning, and never relax the predicate to declare victory.

**Reply:** the exit condition, iterations run, what landed, what was discarded, final predicate state.
