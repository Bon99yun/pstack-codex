### Authoring or modifying a skill

**You own the skill's voice.**

1. Use $skill-creator if available. For project skills use .agents/skills/<name>/SKILL.md and explicit invocation by default.
2. Validate the skill: frontmatter has `name` and `description`, referenced files exist, cross-skill links resolve.
3. Test cases if structural. Skip if subjective.
4. Only if requested, follow **Opening a PR**.

When in doubt, delete. Keep only prose that changes a decision. Tell it to do the thing and skip the reason. Explain only when the rule is confusing without one. Match tone to scope. Point at structural sources (types, READMEs, config) per the **encode-lessons-in-structure** principle skill. Read related skills by relative path. Don't restate. A workflow you keep hitting but isn't captured → propose a new skill.

**Reply:** summary of the skill, key design decisions, validation notes.

## Codex discovery

For a new project skill confirm the project root and nearest applicable instructions. Use a unique lowercase name under `.agents/skills/`. Keep `SKILL.md`, relative resources and `agents/openai.yaml` together. Set `policy.allow_implicit_invocation` to `false` in that YAML file. Preserve existing policies when maintaining a skill. Show a real `$name` prompt with the final unqualified name. In this plugin a skill such as `$pstack:how` keeps the plugin prefix. In a fresh session verify discovery and explicit invocation, then a normal prompt without it. Report missing access. Never change trust or global settings.
