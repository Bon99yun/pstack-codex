### Shipping

Ship only the verified head. If a new local commit is specifically requested, first follow [deslop](../../deslop/SKILL.md), then recheck the resulting SHA, reviews, CI and release authorization. Never add a cleanup commit to a push, merge or deployment request.

An explicit merge request must identify the permitted repository and PRs. Otherwise report readiness only. Confirm branch protection, required review and current CI. Compare each patch against its tested head and base. Use git patch-id to diagnose drift, never to waive required checks. Recheck the actual surface and distinguish independent verification from self-review.

Walk contiguous verified PRs bottom-up. Stop at a conflict, changed head, unmet gate or unexpected base. Use the authorized method with a current-head guard if available. Read the PR back to verify merged state and target. A queued merge remains pending. Re-evaluate the next base and checks. Never auto-merge, force-push, retarget, deploy or bypass checks by implication.
