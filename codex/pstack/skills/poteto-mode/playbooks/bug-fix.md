### Bug fix

**You own this task. Plan, review, verify.**

Be scientific. Every shipped line traces to runtime evidence. Belt-and-suspenders that "might help" is a hypothesis, not a fix. It does not ship. When evidence refutes a hypothesis, revert what it motivated. The smallest change the evidence justifies ships, nothing more.

1. Reproduce it yourself on the matching surface with an available authorized harness, even when a debug or instrumentation protocol says to ask the user to reproduce. Ask the user only with a stated, specific reason the control surface cannot reach the target, and only after driving it as far as it goes. If it won't reproduce directly, synthesize the trigger, tighten conditions, or instrument until it fires.
2. Binary-search the cause. Form the candidate hypotheses, then rule them out until one survives. Seed them with a trace of the affected subsystem and the **why** skill for regression history. Each pass, take the split that cuts the most remaining problem space, get runtime evidence, eliminate. When program state is unclear, add instrumentation or logging and read it as the code runs. Don't guess. Bound retries by a concrete stop condition. Confirm the surviving *mechanism* with runtime evidence before step 3's `$pstack:architect` or a sequential `$pstack:interrogate` review.
3. Use **architect** for boundary changes. Implement only the proven fix and review its diff.
4. Verify on the same surface. The original repro now passes. "Inconclusive" or wrong-surface is not a pass. Flag it. Unit tests show branch behavior, not bug absence.
5. Keep the failing reproduction separate from the fix. Use **tdd** when a cheap local test is possible.
   This is the canonical **sequence-verifiable-units** principle skill, the failing test first and the fix on top.
6. Only if requested, follow **Opening a PR**.

**Reply:** what was broken, root cause, fix, how you verified. Show the failing and passing evidence with secrets redacted.
