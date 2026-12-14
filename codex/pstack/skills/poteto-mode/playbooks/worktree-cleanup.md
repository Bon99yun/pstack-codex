### Worktree cleanup

For a managed run use [RUNS.md](../../../RUNS.md) and its task-specific cleanup after review. Never remove retained worktrees by hand to silence a failed safety check.

Set `skill_dir` to the absolute poteto-mode directory and `repo` to the intended Git root. Confirm the local base and run `"$skill_dir/scripts/worktree-audit.sh" -b "$base" "$repo"`. It uses local refs only. Identify stale refs, open PRs, active sessions and untracked files separately with authorized evidence. Merged ancestry does not prove an idle checkout. Squash merges need separate verification.

Report sizes and hold dirty, locked, unavailable or uncertain worktrees. Do not read private chat logs. Only after explicit approval for named paths recheck activity, branch, head and clean status. Never force removal or delete unrelated branches. Verify remaining worktrees and reclaimed space.
