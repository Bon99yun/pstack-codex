### Opening a-pr

Only on an explicit request. Verify owner, repository, base, branch, diff and local changes. Preserve unrelated edits. Review the scoped patch and checks. Never rewrite history. When publication is not authorized, return a proposed description only.

For each separately approved new commit, follow [deslop](../../deslop/SKILL.md) first. Verify the final patch and resulting SHA before publication. For an existing head only, leave the checkout and history untouched.

Use a short type(scope) title and concise Why, What changed, Scope, Tradeoffs, Blast Radius and Verification sections where useful. Respect requested draft status. With permission, push only the named branch and create the PR with the available forge integration or gh using explicit base and head. Verify the returned URL and actual head. Do not start monitoring implicitly.
