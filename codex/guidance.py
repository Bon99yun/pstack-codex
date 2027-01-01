"""Translate only the reviewed host-specific fragments of the official text."""
import json
import re
from pathlib import Path

RULE = """Follow higher-priority instructions, AGENTS.md, the user's scope and sandbox. Preserve others' work and secrets. Keep read-only results in chat. Resolve resources from this loaded SKILL.md and never edit the installed plugin. Use only available tools. Before delegation or privileged actions apply [Codex limits](../../CODEX.md). Delegate as directed only when permitted. Respect any user prohibition. Never start another CLI as a fallback. Report blocked steps and missing independent evidence. External writes, commits, installs and destructive actions need specific authorization."""

COMMIT = """Before each authorized new commit, including commit-and-push, follow [deslop](../deslop/SKILL.md) in this session. Review and clean only the authorized candidate, then reverify the final patch. Stop on failure or drift. Keep review-only and push-only requests unchanged."""

EDITS = json.loads(Path(__file__).with_name("compat.json").read_text())


def calls(text, names):
    return re.sub(r"(?<![\w./])/({})(?![\w/-])".format("|".join(map(re.escape, names))), r"$pstack:\1", text)


def translate(path, text):
    # Match literal spans exactly once. A changed anchor must never swallow a
    # new instruction at a refresh, even when its surrounding headings survive.
    for before, after in EDITS.get(path.as_posix(), []):
        if not before or text.count(before) != 1:
            raise ValueError(f"Review changed upstream text in {path}: {before[:55]!r}")
        text = text.replace(before, after)
    return text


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
                        "[**Sequence Work into Verifiable Units**](../principle-sequence-verifiable-units/SKILL.md) "
                        "(**principle-sequence-verifiable-units**).")
    text = re.sub(r"^- \*\*([A-Z][^*\n]+)\.\*\*", principle, text, flags=re.MULTILINE)
    titles, count = re.subn(r"^Investigation, Bug fix, [^\n]+Opening a PR\.$",
                            lambda m: ", ".join(f"[{label}](playbooks/{label.lower().replace(' ', '-')}.md)"
                                                for label in m[0][:-1].split(", ")) + ".",
                            text, flags=re.MULTILINE)
    if count != 1:
        raise ValueError("review playbook routes")
    return titles


EXAMPLE = ("> Illustrative Notes fixture only. This plugin does not ship Notes or control-notes. "
           "Discover the real project commands and verify them in approved scratch space.\n\n")
# Playbooks that make commits carry BOOK_COMMIT. adapt() refuses any other that mentions one.
COMMIT_BOOKS = {"autonomous-run", "autopilot-full", "autopilot-stack", "babysit", "bug-fix", "feature",
                "hillclimb", "opening-a-pr", "pause-safely", "refactoring", "shipping"}
NO_COMMIT_BOOKS = {"worktree-cleanup"}  # Only inspects existing commits before pruning.
BOOK_COMMIT = ("For each authorized new commit follow [deslop](../../deslop/SKILL.md) "
               "and reverify the final patch. Apply [Codex limits](../../../CODEX.md) throughout.")


def adapt(path, text, names):
    text = calls(translate(path, text), names)
    text = text.replace(".cursor/skills/", ".agents/skills/")
    key = path.parts[1] if path.name == "SKILL.md" else path.stem
    if "feature-map-example" in path.parts:
        text = EXAMPLE + text
    if key == "poteto-mode" and path.name == "SKILL.md":
        text = navigation(text, names)
    if key in {"setup-pstack", "poteto-help"}:
        text += "\n" + TOOLS + "\n"
    if key in {"swarm", "arena", "interrogate", "figure-it-out"}:
        text = text.replace("a todolist", "a checklist (use `update_plan` when available)")
        text = text.replace("the todolist", "the checklist")
    if key in {"setup-pstack", "automate-me"}:
        text = text.replace("Prefer AskQuestion", "Prefer the host's structured question tool when available")
    if path.parent.name == "playbooks":
        text = re.sub(r"`playbooks/([\w-]+\.md)`", r"[\1](\1)", text)
        text = text.replace(" (default `claude-opus-5-5-xhigh-fast`)", " (inherit unless configured and allowed)")
        if key not in COMMIT_BOOKS | NO_COMMIT_BOOKS and re.search("commit", text, re.IGNORECASE):
            raise ValueError(f"{path} mentions commits. Add {key} to guidance.COMMIT_BOOKS, "
                             "or to NO_COMMIT_BOOKS if it never makes one")
        if key in COMMIT_BOOKS:
            text = text.replace("\n", "\n\n" + BOOK_COMMIT + "\n", 1)
    return text.strip() + "\n"
