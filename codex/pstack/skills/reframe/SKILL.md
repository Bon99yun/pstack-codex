---
name: reframe
description: "Teach the expert words for what the operator is building, borrow words from neighboring fields that solved the same problem, then rewrite their description with them. Use for $pstack:reframe."
---

Invoke explicitly with `$pstack:reframe`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

Teach the operator the expert words for what they are building. Start from their own files, code and description, not a summary.

If their description could name more than one problem, first list the two or three problems it could be, each with the one term that names it and the sign that would tell it apart from the others. Then teach the words for the most likely one and say why you picked it.

1. Give 8 to 12 terms, ranked by how much each would change what gets built. For each, give the word and its meaning in one plain sentence, the part of their description it names, one real project, paper or system that uses it that way, with a link, and what it lets them ask an agent for.
2. Pick 2 or 3 neighboring fields that solved the same shape of problem under other names. For each, say what carries over, where the analogy breaks, and which terms come back.
3. Name what they didn't mention but should care about.
4. Rewrite their description with the new words.

Open every link and confirm it uses the term that way. Cut any citation you can't confirm. No padding.
