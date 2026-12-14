### Feature

**You own the design. Plan, review, verify.**

1. Trace the affected subsystem.
2. `$pstack:architect` for the shape.
3. Write the throughput checkpoint as four todo items. A dimension that genuinely does not apply (single file, no fan-out) keeps its item with `n/a: <reason>` rather than being dropped:
   - **Blocking first steps.** Gates run before fan-out.
   - **Independent workstreams.** Identify independent files, services or layers. Shared writes serialize.
   - **Shared mutable state.** Default to splitting the target (the **separate-before-serializing-shared-state** principle skill). Serialize only for real invariants.
   - **Smallest safe decomposition.** If one worker is best, name why.
4. Implement the smallest scoped change. Name files, data shape and success criteria. Use **arena** for competing designs, then check each affected caller.
5. Verify on the matching surface. "Inconclusive" or wrong-surface is not a pass. Flag it.
6. Keep units small and independently verifiable.
   Apply **principle-sequence-verifiable-units** and test each before continuing.
7. If the design is contested, `$pstack:interrogate` before shipping.
8. Only if requested, follow **Opening a PR**.

Keep coupled changes together and revisit the checkpoint at phase boundaries.

**Reply:** what you built, what you chose and why, the throughput checkpoint, open decisions. Tables for design alternatives.
