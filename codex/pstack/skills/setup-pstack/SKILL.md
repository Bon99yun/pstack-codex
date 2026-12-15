---
name: setup-pstack
description: Configure which models pstack uses per role and at what reasoning budget. Detects your available models and offers a project rule that overrides the skill defaults. Use for $pstack:setup-pstack, "configure pstack models", "pstack budget", or changing pstack's model choices.
---

Follow higher-priority instructions, AGENTS.md, the user's scope and sandbox. Preserve others' work and secrets. Keep read-only results in chat. Resolve resources from this loaded SKILL.md and never edit the installed plugin. Use only available tools. Before delegation or privileged actions apply [Codex limits](../../CODEX.md). Delegate as directed only when permitted. Respect any user prohibition. Never start another CLI as a fallback. Report blocked steps and missing independent evidence. External writes, commits, installs and destructive actions need specific authorization.

Before each authorized new commit, including commit-and-push, follow [deslop](../deslop/SKILL.md) in this session. Review and clean only the authorized candidate, then reverify the final patch. Stop on failure or drift. Keep review-only and push-only requests unchanged.

# Setup pstack

Configure pstack's model and reasoning budget per role. Use a session table or, with explicit approval, an isolated pstack section in the applicable project AGENTS.md. These are workflow preferences, never authority to override a host restriction or run a model.

## Steps

### 1. Detect available models

Enumerate supported model IDs and reasoning efforts from the current host's actual agent schema and `list_agent_models` when exposed. For a requested CLI setup, check [RUNS.md](../../RUNS.md) and the local `doctor` catalog. Never inspect credentials or assume another session's entitlements. If you cannot detect any, ask the user to paste the slugs they have access to. Never write a real slug you have not confirmed is available. The aliases `inherit-parent` and `auto` are always valid even though they are not detected slugs.

### 2. Load current state

The default role-to-model mapping is the rule shape shown in step 5 below. If an approved pstack section already exists, read it and treat its `# budget` line and its role values as the current choices. Otherwise start from those defaults. A line whose role is not in step 5, such as `hardest tasks`, `architect runners`, `reflect tooling`, or `why investigators`, is from a retired role. Drop it from the proposed table only.

Review any previous setup before migration. For an older rule without `# defaults: 3`, identify retired defaults or unsupported family names and propose the closest supported choices for the same roles. Treat an old `unlimited` budget as `large`, because no role runs above `xhigh`. Do not infer a vendor or change a user choice silently. No automatic import of personal configuration.

Every other value is the user's choice and stays, including an old slug in any other role and every `inherit-parent` or `auto` value. Tell the user which values you replaced.

### 3. Budget, map, and confirm

**(a) Ask for a budget.** Prefer the host's structured question tool when available over free text. Offer these three options with these exact labels, and name the current budget when the rule records one. With no rule, say that `large` matches the skill defaults.

- `large — xhigh reasoning`
- `medium — high reasoning`
- `small — medium reasoning`

**(b) Apply it.** Build the working table from the skill defaults, and on a re-run keep any role you changed by family, list, or alias (`inherit-parent`, `auto`). Verify family and vendor from the available model catalog, as in Phase A of the **arena** skill. Each role has a target effort, which is its default's effort moved by the budget. `large` keeps it, `medium` lowers it one step, and `small` lowers it two steps, on the ladder `xhigh` > `high` > `medium` > `low`. No role runs above `xhigh`, and a target at the bottom of the ladder stays there. Most defaults are at `xhigh`, and each budget label names where those land. Use the model's supported `reasoning_effort` separately from its ID. Choose the highest permitted effort at or below the target within that family, otherwise mark the role as needing a choice. For example, `medium` moves xhigh to high and high to medium. Apply this to panel seats too. `inherit-parent` and `auto` keep host defaults. Show any unsupported overrides instead of promising they will run.

**(c) Show the roles and confirm.** Show every role with its model, marking any real slug not in the detected set as needing a choice. Also list each line step 2 dropped. Ask whether to accept as-is or change specific roles, offering the detected models at `xhigh` or below plus `inherit-parent` and `auto` (both omit explicit overrides and respect the host's inheritance and role defaults) as the options. Prefer the host's structured question tool when available over free text. For panel roles (arena runners, interrogate reviewers) the value is a list, and one subagent runs per entry, alias entries included, so the list length sets the count. `arena cross-judge pool` is also a list, but Arena runs one judge. It tries only values from a vendor other than the parent's, in list order, so order it by preference. Different families from one vendor do not qualify. An `inherit-parent` or `auto` value never judges. `swarm workers` is the default model for every worker unless a race or comparison assigns another model per arm.

### 4. Validate

Every real slug written must be in the detected set and at `xhigh` or below. `inherit-parent` and `auto` always pass. If a chosen real slug or effort is not available or not permitted, stop and ask again. Check actual permissions for every use.

### 5. Write the rule

Show a preview and confirm the destination. For persistence, back up the existing file before writing, recheck for concurrent edits, and update only the approved pstack section in AGENTS.md. Preserve all other guidance. For a read-only or session-only setup, return the table without writing. Do not change trust, account settings, model availability or `agents.enabled`. Native role installation is separate and opt-in per [RUNS.md](../../RUNS.md). Use the following shape with the chosen budget and validated models and efforts. Inheritance is a placeholder for the host choice. Panel positions count separately, including repeated aliases. Use only confirmed cross-vendor choices for the judge pool or leave it empty and report the gap.

```
# pstack model configuration. One line per role. Delete a line to fall back to the skill default.
# `inherit-parent` and `auto` omit explicit overrides. List entries set the panel width.
# defaults: 3
# budget: large (xhigh)
feature, refactoring: inherit-parent
bug-fix: inherit-parent
perf-issue: inherit-parent
hillclimb: inherit-parent
judgment and prose: inherit-parent
arena runners: inherit-parent, inherit-parent, inherit-parent
arena cross-judge pool: []
swarm workers: inherit-parent
interrogate reviewers: inherit-parent, inherit-parent, inherit-parent
```

### 6. Confirm

Say which choices were saved and which apply only to this session. For saved project guidance verify the section on disk and confirm loading in a fresh session when possible. Report anything unverified. Re-running this skill updates the selected table.

### 7. Offer a verification skill (optional)

Check whether the project has a way to drive the real app for proof (a `verify-*` skill, or an existing harness). If not, offer once: "want a project-local verification skill, so agents can drive the app the way a user does and prove changes work? I can generate one with $pstack:create-verification-skill." On yes, follow the bundled [`$pstack:create-verification-skill`](../create-verification-skill/SKILL.md) in this session. On no, move on without pushing.

### 8. Offer a formal verification skill (optional)

Check whether the project already has a formal verification skill (a project skill that runs a model checker, a proof, or another verifier against the code). If not, offer once: "want a formal verification skill, so agents can prove a key property of your code holds in every case in scope, not only the cases tests reach? I can generate one with $pstack:create-formal-verification-skill." On yes, follow the bundled [`$pstack:create-formal-verification-skill`](../create-formal-verification-skill/SKILL.md) in this session. On no, move on without pushing.
## Find the installed tools

Use the absolute `<path>` supplied with this loaded skill. Set `skill_dir` to its parent and `plugin_root` to the directory two levels above that. These are local shell variables, not exported by Codex. Resolve them again after updates. Keep the user's current `CODEX_HOME` and use the target project as the working directory. For a Git project confirm `git rev-parse --show-toplevel` before changing directories.

For launcher help or diagnostics requested by the user, read [RUNS.md](../../RUNS.md). With dependencies already present, use `python3 "$plugin_root/scripts/pstack_codex.py" --help`, then `doctor` or `agents status`. These commands do not start a model turn. Report installed files separately from the roles visible to a fresh CLI. Do not run a plan or install anything to answer a help question.
