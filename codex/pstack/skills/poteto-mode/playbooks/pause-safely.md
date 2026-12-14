### Pause safely

For a managed run use [RUNS.md](../../../RUNS.md). Distinguish a cancel request from confirmed termination. Preserve the run ID, pending tasks and retained worktrees.

Stop at the next safe boundary, cancel owned work under the Codex protocol and verify no writers remain. Preserve the working tree. Do not commit, push or discard changes just to pause.

Return the goal, current branch, scoped changes, tests and evidence, open decisions, next command and any blockers. Use an approved handoff path only if requested. Exclude secrets and link to an existing decision log when available.
