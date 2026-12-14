### Autopilot stack

Follow [Autopilot-full](autopilot-full.md) through verification only. Map dependencies from the base up. Never merge. Report each current head and verdict, missing evidence and conflicts. After handoff wait for a new request before further writes.

If later asked to commit a slice, follow [deslop](../../deslop/SKILL.md) on that slice and verify against its current base.
