### Pause safely

For each authorized new commit follow [deslop](../../deslop/SKILL.md) and reverify the final patch. Apply [Codex limits](../../../CODEX.md) throughout.

**You own a clean stop. Leave a checkpoint a cold-start agent can resume from.** This is explicit only. On "keep going", "going to bed, keep going", or "don't stop", do not pause.

1. Stop at a safe boundary. Finish the current atomic step or back out of it. Start nothing new, and interrupt owned subagents. Confirm termination of their turns and reconcile partial writes. For managed execution preserve the run ID and retained worktrees and distinguish a cancellation request from confirmed termination per [RUNS.md](../../../RUNS.md).
2. Take no irreversible action to pause. No PR and no push unless already in flight and specifically authorized.
3. Make the work durable. With explicit commit authorization and passing final checks, commit only your scoped uncommitted edits as one clear `wip:` commit on the current branch so nothing is lost. Without permission or if the tree is broken, preserve the edits on disk and explain the blocker in the checkpoint. Never commit a failing candidate.
4. Write the resume note off-context. Capture intent, what you were doing, progress and what's verified, current state, next steps, key files, and gotchas. For an explicit pause, write it to a private, fresh file in authorized scratch space. With no write access, return the note in chat. Exclude secrets. If a show-me-your-work trail exists, point at it instead of duplicating it.

**Reply:** where you are in the loop, what's on disk versus still in your head (paths, no diff dumps), the commits you made and whether the tree is clean, and the first action on resume. This is a pause, not a final report.
