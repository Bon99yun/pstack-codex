"""Codex-specific skill navigation. Never infer a skill path from the user's cwd."""
import re

RULE = """Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback."""

COMMIT = """Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests."""

AUTHORING = """## Codex discovery

For a new project skill confirm the project root and nearest applicable instructions. Use a unique lowercase name under `.agents/skills/`. Keep `SKILL.md`, relative resources and `agents/openai.yaml` together. Set `policy.allow_implicit_invocation` to `false` in that YAML file. Preserve existing policies when maintaining a skill. Show a real `$name` prompt with the final unqualified name. In this plugin a skill such as `$pstack:how` keeps the plugin prefix. In a fresh session verify discovery and explicit invocation, then a normal prompt without it. Report missing access. Never change trust or global settings."""

TOOLS = """## Find the installed tools

Use the absolute `<path>` supplied with this loaded skill. Set `skill_dir` to its parent and `plugin_root` to the directory two levels above that. These are local shell variables, not exported by Codex. Resolve them again after updates. Keep the user's current `CODEX_HOME` and use the target project as the working directory. For a Git project confirm `git rev-parse --show-toplevel` before changing directories.

For launcher help or diagnostics requested by the user, read [RUNS.md](../../RUNS.md). With dependencies already present, use `python3 "$plugin_root/scripts/pstack_codex.py" --help`, then `doctor` or `agents status`. These commands do not start a model turn. Report installed files separately from the roles visible to a fresh CLI. Do not run a plan or install anything to answer a help question."""

# Match the displayed list to the installed files at build time. Never send the
# model looking for a file derived from a translated title or punctuation.
def navigation(text, names):
    def principle(match):
        label = match.group(1)
        slug = re.sub("[^a-z0-9 -]", "", label.lower()).replace(" ", "-")
        name = "principle-" + slug
        if name not in names:
            raise ValueError(f"unknown principle: {label}")
        return f"- [**{label}.**](../{name}/SKILL.md)"

    text = text.replace("**Sequence Work into Verifiable Units** (**principle-sequence-verifiable-units**).",
                        "**Sequence Verifiable Units.**")
    text = re.sub(r"^- \*\*([A-Z][^*\n]+)\.\*\*", principle, text, flags=re.MULTILINE)
    text = re.sub(r"Each leaf is the .*", "Follow the link to the exact skill.", text)
    text = text.replace("open its steps at `playbooks/<title>.md`, with the title in kebab case",
                        "follow its link below")
    start = text.index("Investigation, Bug fix,")
    titles = text[start:].strip().rstrip(".").split(", ")
    return text[:start] + "\n".join(f"- [{label}](playbooks/{label.lower().replace(' ', '-')}.md)"
                                    for label in titles) + "\n"


def adapt(path, text, names):
    key = path.parts[1] if path.name == "SKILL.md" else path.stem
    if "feature-map-example" in path.parts:
        text = ("> Illustrative Notes fixture only. This plugin does not ship Notes or control-notes. "
                "Discover the real project commands and verify them in approved scratch space.\n\n" + text)
        text = text.replace("`NOTES_DATA_DIR=/tmp/notes-verify-$RUN_ID`", '`NOTES_DATA_DIR="$(mktemp -d)"`')
        text = text.replace("notes create --title <title> --body <body>", 'notes create --title "$title" --body "$body"')
        text = text.replace("notes search <query>", 'notes search "$query"')
    if key == "poteto-mode" and path.name == "SKILL.md":
        text = navigation(text, names)
    if key in {"setup-pstack", "poteto-help"}:
        text += "\n" + TOOLS + "\n"
    if key in {"create-verification-skill", "create-formal-verification-skill",
               "authoring-a-skill", "automate-me", "reflect"}:
        text += "\n" + AUTHORING + "\n"
    if key in {"swarm", "arena", "interrogate"}:
        text = text.replace("Fan out", "Run passes").replace("Cross-judge", "Evaluate")
        text += """
For specifically requested native delegation, check the live `collaboration` schema and [protocol](../../CODEX.md) first. Check capacity with `list_agents`, use `spawn_agent` only for independent permitted slices and record each returned `task_name`. Collect updates with `wait_agent` and reconcile every result. Check `interrupt_agent` and release behavior in the protocol before cancelling. If a requested role, tool or capacity is missing, report it and continue safe work sequentially. Never duplicate a pending writer.
"""
    if key == "statechart":
        text = text.replace("## Run\n", """## Run

Set `skill_dir` to the absolute directory containing this loaded SKILL.md. From the intended project or authorized scratch copy, bind the input file variables and a fresh output path `out`. Inspect input code first. Put options after the required arguments. The examples use a named config for TLA+ and a declaration for Lean.
""")
        text = re.sub(r"^<skill dir>/scripts/statechart SPEC.tla .*",
                      '\"$skill_dir/scripts/statechart\" \"$spec\" --config \"$cfg\" --out \"$out\"', text, flags=re.MULTILINE)
        text = re.sub(r"^<skill dir>/scripts/statechart FILE.lean .*",
                      '\"$skill_dir/scripts/statechart\" \"$file\" \"$theorem\" --out \"$out\"', text, flags=re.MULTILINE)
        text = text.replace("Work in a scratch folder in an authorized scratch directory",
                            "Work in an authorized scratch directory")
        text = text.replace("<skill dir>/scripts/statechart.ts", '"$skill_dir/scripts/statechart.ts"')
    if key == "show-me-your-work":
        text = text.replace("Keep one canonical log.", """The helper requires POSIX and Python 3.9 or later. Resolve the approved directory with `pwd -P` first. For a catch-up request read the selected log only. If writes are outside scope, return the rows in chat. Otherwise set `skill_dir` to the absolute directory containing this loaded SKILL.md and `log` to an approved, unlinked project or scratch log. Keep one canonical log.""")
        text = text.replace("`scripts/log.sh <logfile> <phase> <decision> <why> <evidence> <result>`",
                            '`"$skill_dir/scripts/log.sh" "$log" "$phase" "$decision" "$why" "$evidence" "$result"`')
        text = re.sub(r"A bare `printf` appending .*", "Never append to a different format or a symlink.", text)
    return text
