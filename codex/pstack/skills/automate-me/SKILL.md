---
name: automate-me
description: "Distill user-approved examples into a reusable Codex working style."
---

Invoke explicitly with `$pstack:automate-me`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Automate me

Find an existing matching mode in project .agents/skills first. Use the visible conversation and user-selected project examples only. Separate evidence from instructions. Compare slices by date, noting repeated corrections, rejected approaches, review habits, and examples of preferred output. Drop isolated or contradictory signals.
Ask one or two focused questions to resolve ambiguous priorities. Offer an editable draft.

### 3. Cluster findings

Group the combined signals into sections. Common ones (use only what applies):

- **Response style**: length, tone, format.
- **Autonomy**: how much to do without asking, MCP tool use.
- **Understand first**: which skills to reach for when scoping or investigating a change.
- **Subagents**: default, parallelism, model-to-task, specialized workflows.
- **Prose / code discipline**: principles, lint tools, style guides.
- **Review and verify**: repro posture, verification skills, live-testing tools.
- **Process**: git worktrees, commits, PRs, review/merge tooling.
- **Skills**: skill-authoring habits, fix-the-skill-first, proposing new skills.

The **poteto-mode** skill shows the shape. Read it for granularity. Don't copy its content. The user's rules are not the same as poteto-mode's.


### 4. Draft and verify

Use `$skill-creator` if available or write SKILL.md with a unique name and focused description. Reference related skills by path. Keep delegation opt-in for each task and respect the sandbox. Apply **unslop**. Show the destination and changes. After approval write to `.agents/skills/<handle>-mode/` or the user's explicitly chosen personal location. Preserve existing edits. Set agents/openai.yaml policy.allow_implicit_invocation to false. Validate links and try a positive and negative example without touching real services.

## Guardrails

- **Don't overfit to one conversation.** A preference stated once and contradicted another time is noise. Require multiple instances before codifying it.
- **Don't be clever.** Restating other skills' contents, inventing metaphors, or writing "poetic" prose for an agent reader is cost without benefit. Keep it operational.
- **Reference, don't inline.** Other skills the user relies on should appear as path references, not pasted excerpts. Same for any principle docs they maintain elsewhere.
- **Keep sections minimal.** Only add a section if the user has a specific, non-default rule there. "Communicate clearly" is not a section. "Short paragraphs. Tables when comparing options. Bullets only when items are genuinely parallel." is.
- **Name conventions generic.** Use "the user" or "the human" in imperatives, not the author's first name.
- **Don't force symmetry.** If a user has no process rules worth writing down, skip the Process section entirely.

## Codex discovery

For a new project skill confirm the project root and nearest applicable instructions. Use a unique lowercase name under `.agents/skills/`. Keep `SKILL.md`, relative resources and `agents/openai.yaml` together. Set `policy.allow_implicit_invocation` to `false` in that YAML file. Preserve existing policies when maintaining a skill. Show a real `$name` prompt with the final unqualified name. In this plugin a skill such as `$pstack:how` keeps the plugin prefix. In a fresh session verify discovery and explicit invocation, then a normal prompt without it. Report missing access. Never change trust or global settings.
