# pstack for Codex CLI

[Project guide](https://bon99yun.github.io/pstack-codex/) · [한국어 안내서](codex/README.md) · [Find a skill](https://bon99yun.github.io/pstack-codex/skills/) · [한국어 스킬 목록](https://bon99yun.github.io/pstack-codex/ko/skills/) · [Install](#install-and-verify) · [Documentation map](llms.txt)

**[Bon99yun/pstack-codex](https://github.com/Bon99yun/pstack-codex)** is an independent OpenAI Codex CLI plugin based on [pstack by Lauren Tan (poteto)](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack/README.md). We built this Cursor pstack port so developers working in a terminal can trace unfamiliar code, reproduce a bug and check a fix without translating Cursor instructions on every task. This is an unofficial fork, unaffiliated with Cursor or OpenAI.

We kept the 60 pstack skills (including 24 principles), 22 playbooks and two agent briefs. [Cursor Team Kit’s `deslop`](#credits-and-license) brings the total to **61 skills** and adds a staged patch review before each authorized commit.

The port uses Codex tools and permissions for subagents. An optional launcher adds Git worktrees and checkpoints. Version **0.15.51-codex.19** adds signed macOS builds of Codex 0.180.0 and Claude Code 2.1.358 for isolated `arena` reviews. The earlier macOS pair and all six Ubuntu x86-64 builds remain supported. See [workflows and limits](#workflows-and-launcher).

## Install and verify

You need Git, access to GitHub, and a working Codex CLI with [plugin commands](https://learn.chatgpt.com/docs/developer-commands?surface=cli). The commands below install the plugin from the [Codex marketplace](.agents/plugins/marketplace.json) on `main`, the default branch.

```sh
codex plugin marketplace add Bon99yun/pstack-codex
codex plugin add pstack@pstack-codex
codex plugin list --marketplace pstack-codex
```

Look for `pstack@pstack-codex` with status `installed, enabled`. If you use a custom `CODEX_HOME`, keep it the same for installation and use.

## Try it in your project

Start a **new Codex CLI session** in your project. Enter this at the Codex prompt, replacing login with a feature in your codebase.

```text
$pstack:how Trace a failed login from the request handler to the response. Cite files and functions. Make no edits.
```

Look for the function that rejects the credentials and the handler that turns the failure into an HTTP response, with source references and any gaps in the trace.

In a checkout of this repository, try `$pstack:how How does deslop detect changes to a staged patch during a test? Make no edits.` Compare the answer with the two fingerprint checks around the test command in [candidate.py](codex/pstack/skills/deslop/scripts/candidate.py).

For help choosing a skill, try this prompt.

```text
$pstack:poteto-help Which skill should I use to review a change before merging?
```

## Choose a skill

| When you need to… | Start with | What to look for |
|---|---|---|
| Find where a request fails | [`$pstack:how`](https://bon99yun.github.io/pstack-codex/skills/#how) | The call path and the branch that rejects the input |
| Understand a past decision | [`$pstack:why`](https://bon99yun.github.io/pstack-codex/skills/#why) | Evidence from history and the trade-offs behind the choice |
| Fix a reproducible bug | [`$pstack:tdd`](https://bon99yun.github.io/pstack-codex/skills/#tdd) | A focused test that fails before the fix and passes after it, when practical |
| Check for regressions outside a diff | [`$pstack:blast-radius`](https://bon99yun.github.io/pstack-codex/skills/#blast-radius) | Affected callers and a check of the assumption they rely on |
| Review staged changes | [`$pstack:deslop`](https://bon99yun.github.io/pstack-codex/skills/#deslop) | Redundant code or comments in the approved diff |
| Compare independent proposals | [`$pstack:arena`](https://bon99yun.github.io/pstack-codex/skills/#arena) | A synthesis that identifies any missing independent review |

[Search all 61 skills by task or name](https://bon99yun.github.io/pstack-codex/skills/) with your browser’s Find command or open the [bilingual Markdown index](docs/skills.md). Every skill accepts an explicit call. Codex can also select `setup-pstack` and `deslop` implicitly. The other 59 require an explicit call.

## Clean code before committing

```text
$pstack:deslop Review the staged parser diff. Suggest changes only.
$pstack:poteto-mode Fix the parser in src/parser.py, test it, and commit only that change. Do not push.
```

In the second example pstack already includes [deslop](https://github.com/Bon99yun/pstack-codex/blob/main/codex/pstack/skills/deslop/SKILL.md). Before each authorized new commit the current session reviews the exact change, removes only proven noise within edit scope and reruns affected checks on the final staged patch. Partial staging, unrelated changes that could affect the checks, failed tests or a changed candidate stop the commit and push. Pushing an existing commit alone leaves code and history alone.

For a requested, project-permitted reproduction commit, [verify the precise expected failure](codex/pstack/skills/deslop/SKILL.md#reproduction-before-a-bug-fix) by test ID, reviewed file, call line and full assertion message before committing the test alone. The fix needs a fresh passing regression. For runs with commits, [choose the decision log](codex/pstack/skills/show-me-your-work/SKILL.md#where-it-lives) before writing. Keep ignored defaults local and use approved private storage outside the checkout for defaults that would become untracked. If persistent storage is unavailable, the helper can create a private temporary directory. Save the returned path and check it before resuming. System cleanup can remove it.

This workflow uses Git and a bundled Python 3.9+ helper with no third-party dependencies. The helper compares the candidate before and after each explicit test command. The session judges the edits and owns the commit. There is no Git hook, background model or effect on raw shell commits. Use `$pstack:unslop` for prose and `$pstack:no-comments` for comment audits.

## Permissions and optional tools

Codex provides [skill invocation](https://learn.chatgpt.com/docs/build-skills) and [sandbox and approval controls](https://learn.chatgpt.com/docs/permissions). This fork’s [workflow instructions](https://github.com/Bon99yun/pstack-codex/blob/main/codex/pstack/CODEX.md) preserve the selected skill’s [delegation](https://learn.chatgpt.com/docs/agent-configuration/subagents) steps when the host allows them. For instance, `swarm` launches independent workers before waiting and `arena` withholds candidates when a judge could see project files, instructions, agent names or previous answers. A prohibition or a requirement for your direct authorization takes priority. A blocked judge must be reported as missing. A read-only prompt guides the agent. Use a read-only sandbox to prevent writes to your project. Review scripts and tests before allowing them to run.

Basic skills need no Python setup or project roles. The optional [managed launcher](https://github.com/Bon99yun/pstack-codex/blob/main/codex/pstack/RUNS.md) can test approved changes in separate Git worktrees and resume pending tasks from a checkpoint. It requires POSIX, Git and Python 3.9+. See [launcher setup with uv (Korean)](https://github.com/Bon99yun/pstack-codex/blob/main/codex/README.md#실행기-찾기와-진단) for dependencies.

## Update

Finish active runs first. To update, refresh the marketplace and run `add` again. Check the version, then start a new session.

```sh
codex plugin marketplace upgrade pstack-codex
codex plugin add pstack@pstack-codex
codex plugin list --marketplace pstack-codex
```

## Uninstall

If you installed project roles, [remove them first (Korean)](https://github.com/Bon99yun/pstack-codex/blob/main/codex/README.md#업데이트-및-제거). To uninstall the plugin and its marketplace, run both commands.

```sh
codex plugin remove pstack@pstack-codex
codex plugin marketplace remove pstack-codex
```

## Workflows and launcher

Version `.13` restores the original workflows and includes the `.12` launcher updates. In `.14`, a direct child can message its parent without triggering a false nested delegation warning. The parent still needs separate evidence of result delivery.

`arena` reports a missing blind verdict if isolation or the other provider cannot be verified. A fresh native child can still read the project or list its peers. The plugin does not initiate external model reviews. For approved public Python integer expressions or single functions, a user can separately preview the exact material and authorize one isolated macOS or Ubuntu x86-64 review. This can incur model charges. Check [the protocol, supported clients and limits (Korean)](codex/docs/arena.md) before sending anything. Never submit private code or infer complete anonymity from a score.

| Feature | What to check |
|---|---|
| Original workflows | All 60 pstack skills, 24 principles within them, 22 playbooks and both agent briefs come from the pinned Cursor source. Team Kit supplies `deslop`. See the [file comparison in Korean](codex/docs/pstack-fidelity.md). |
| Native agents | `--trace-file` records parent and child IDs, roles, terminal state and result receipts. An empty wait proves nothing. Release requires a close event and a separate loaded-thread check. |
| CLI updates | `doctor`, the launcher and local CI check the selected binary and its app-server schema. Missing required fields block affected features. The separate [arena client checks](codex/docs/arena.md) require an exact supported version and verify the macOS signature or Linux binary before use. |
| Managed parallelism | Ready tasks run by priority within the approved plan, thread slots, CPU and memory limits. A missing load probe allows one new task at a time. |
| Reservations | Set `budget.tokens` and each task’s `reserve_tokens`. The launcher reserves before dispatch and accounts for actual usage. Unknown charges block new starts. Running turns may exceed the budget. |
| Code cleanup | Opt-in model tests check the choice of `deslop`, safe edits, retesting, local commit verification and requests that authorize no changes. |
| Paired evaluation | Compare all 61 fixed tasks with and without the inline skill. Reports separate exact scores, limited secondary checks, elapsed time, tokens and missing evidence. |

With a reviewed local `.19` checkout, run this isolated install from its root. Repeating `plugin add` updates a local marketplace installation after its source changes. Use a new session after an update.

```sh
(
  set -e
  scratch=$(mktemp -d)
  export CODEX_HOME="$scratch"
  codex plugin marketplace add "$PWD"
  codex plugin add pstack@pstack-codex --json
  codex plugin list --marketplace pstack-codex
  codex plugin remove pstack@pstack-codex
  codex plugin marketplace remove pstack-codex
)
```

When managed delegation is allowed, `doctor` starts an ephemeral read-only thread without sending a turn. Check `approvals_reviewer` and `readonly_probe`. The launcher preserves the parent's effective reviewer under user and managed settings and stops on policy drift.

To inspect a plan from a trusted Git root, set `launcher` to the absolute path of `codex/pstack/scripts/pstack_codex.py` in that checkout. The following commands use uv to resolve the declared dependencies. The last line starts paid model work and requires explicit approval to delegate.

```sh
uv run --no-project --script "$launcher" doctor
uv run --no-project --script "$launcher" check plan.json
uv run --no-project --script "$launcher" run plan.json --delegate
```

Live evaluations are separate from CI. From the development checkout, use `python3 -B codex/live.py --live --deslop-tools --output "$(mktemp -d)"` for one synthetic local commit or `--ab` for up to 122 model calls. Use an existing CLI login and review the budget first. Installed skill loading is checked separately against a local mock endpoint. Text A/B v4 sets `approval_policy="never"` for both read-only arms and checks both requests before live use. It also checks managed requirements and stops on approval or sandbox fallback. Earlier v4 journals lack this policy check and require a separate output folder. A single pair per task cannot establish a general performance benefit.

## Contributing

Work on the [`main` branch](https://github.com/Bon99yun/pstack-codex/tree/main). Keep the [original `pstack/` tree](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack) intact. See the [porting and test guide (Korean)](https://github.com/Bon99yun/pstack-codex/blob/main/codex/README.md#유지보수와-검증) before editing the [Codex plugin source](https://github.com/Bon99yun/pstack-codex/tree/main/codex/pstack) or [generated skills](https://github.com/Bon99yun/pstack-codex/tree/main/codex/pstack/skills). From the repository root, check the distribution with Python 3.9+.

```sh
python3 codex/port.py --check
```

The [integration tests](https://github.com/Bon99yun/pstack-codex/blob/main/codex/verify.py) use a local mock server to check plugin installation and skill loading.

The [public guide](https://bon99yun.github.io/pstack-codex/) is static HTML in `docs/`. See [site maintenance (Korean)](codex/README.md#공개-안내-사이트) for preview and consistency checks.

## Credits and license

Copyright © 2026 Lauren Tan. The [MIT license](https://github.com/Bon99yun/pstack-codex/blob/main/codex/pstack/LICENSE) covers pstack and its Codex port. The PR watcher retains [fork handling and output fixes from backnotprop](https://github.com/backnotprop/pstack/tree/dc4938dcef15a2b1417cc5457a2e3a5b1bdade37).

The built-in code cleanup workflow adapts [Cursor Team Kit’s deslop](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/cursor-team-kit/skills/deslop/SKILL.md), copyright (c) 2026 Cursor. The plugin includes its [MIT license](https://github.com/Bon99yun/pstack-codex/blob/main/codex/pstack/skills/deslop/LICENSE). No separate Team Kit installation is needed.

This fork retains the [Cursor plugin collection](https://github.com/Bon99yun/pstack-codex/blob/main/.cursor-plugin/marketplace.json). The Codex marketplace installs only `codex/pstack/`. Other plugins have their own licenses.

<details>
<summary>Cursor plugin catalog</summary>

## Plugins

This excerpt points to the original Cursor plugin. See the upstream [full catalog and authors](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#plugins), [repository layout](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#repository-structure) and [submission rules](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#auto-merging-new-third-party-plugins).

| `name` | Plugin | Author | Category | Description |
|:-------|:-------|:-------|:---------|:------------|
| `pstack` | [pstack](https://github.com/Bon99yun/pstack-codex/tree/main/pstack) | Lauren Tan | Developer Tools | Original workflows for Cursor. |

</details>
