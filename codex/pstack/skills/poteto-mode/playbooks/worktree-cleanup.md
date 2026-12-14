### Worktree cleanup

For a managed run use [RUNS.md](../../../RUNS.md) and its task-specific cleanup after review. Never remove retained worktrees by hand to silence a failed safety check.

Run scripts/worktree-audit.sh -b BASE REPO using the absolute path of this skill directory. It uses local refs only. Identify stale refs, open PRs, active sessions and untracked files separately with authorized evidence. Merged ancestry does not prove an idle checkout. Squash merges need separate verification.

Report sizes and hold dirty, locked, unavailable or uncertain worktrees. Do not read private chat logs. Only after explicit approval for named paths recheck activity, branch, head and clean status. Never force removal or delete unrelated branches. Verify remaining worktrees and reclaimed space.
