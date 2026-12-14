### Autonomous run

Agree on the goal, allowed actions, measurable exit condition, maximum attempts or time and stop signals. Without a bounded run, do one pass. Never install a scheduler or assume a future wakeup.

For each authorized iteration inspect the current state, apply one scoped change, run the same check and record evidence via **show-me-your-work**. On a plateau change the hypothesis. Leave unrelated work out. Stop on success, cancellation, missing permission, exhausted budget or a blocker. Return a checkpoint with the remaining predicate.
