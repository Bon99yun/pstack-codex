---
name: principle-migrate-callers-then-delete-legacy-apis
description: "Apply when introducing a new internal API while old callers still exist. Migrate callers and delete the old API in the same wave instead of preserving compatibility layers."
---

Follow higher-priority instructions, AGENTS.md, the user's scope and sandbox. Preserve others' work and secrets. Keep read-only results in chat. Resolve resources from this loaded SKILL.md and never edit the installed plugin. Use only available tools. Before delegation or privileged actions apply [Codex limits](../../CODEX.md). Delegate as directed only when permitted. Respect any user prohibition. Never start another CLI as a fallback. Report blocked steps and missing independent evidence. External writes, commits, installs and destructive actions need specific authorization.

Before each authorized new commit, including commit-and-push, follow [deslop](../deslop/SKILL.md) in this session. Review and clean only the authorized candidate, then reverify the final patch. Stop on failure or drift. Keep review-only and push-only requests unchanged.

# Migrate Callers Then Delete Legacy APIs

- Update tests to assert the new contract, and delete tests that only protect pre-refactor implementation details

**When this applies:**
- No external users depend on backward compatibility
- The project can absorb coordinated breaking changes
- The new API is part of a simplification or refactor initiative
