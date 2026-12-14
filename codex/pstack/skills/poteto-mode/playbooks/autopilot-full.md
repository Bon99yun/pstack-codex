### Autopilot full

Use the Autonomous run limits. A planning request stops at the plan. Record each queue item, its scope, current head, base, dependency and acceptance checks. Process the queue sequentially unless the current user explicitly requests agents and the Codex protocol allows them.

Per item, use the relevant implementation playbook, review the diff, run tests, exercise the changed surface, inspect regressions and review unresolved threads. Separate any authorized independent verification from self-review. Rerun affected checks for a changed patch and CI for each new head. No weakening gates to pass. Keep a decision trail and record incomplete checks.

For every authorized new commit follow [deslop](../../deslop/SKILL.md) before committing and confirm the tested SHA before publishing. Only follow Opening a PR or Shipping for specifically authorized actions. Stop before merge by default. Return per-item evidence, links where available, failures, pending decisions and the next safe action.
