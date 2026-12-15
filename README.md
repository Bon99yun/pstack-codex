# pstack for Codex CLI

[한국어 안내서](codex/README.md) · [Codex plugin source](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex/codex/pstack) · [All skills](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex/codex/pstack/skills)

Use pstack to trace unfamiliar code before editing it, reproduce a bug, or check what a change could break before merging. This unofficial port of [Lauren Tan’s pstack](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack) has **61 skills**. You can invoke all of them by name. The local build preserves the source invocation policy. Codex can also suggest `setup-pstack` and `deslop`. The other 59 require an explicit call.

This branch provides **0.15.51-codex.15**. Check your installed version before using the [restored workflows and launcher features](#workflows-and-launcher).

## Install and verify

You need Git, access to GitHub, and a working Codex CLI with [plugin commands](https://learn.chatgpt.com/docs/developer-commands?surface=cli). The commands below install the Codex plugin from `main`, the default branch. To use the [Codex marketplace](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/.agents/plugins/marketplace.json) from the [`pstack-codex` branch](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/README.md), append `--ref pstack-codex` to the first command.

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

For help choosing a skill, try this prompt.

```text
$pstack:poteto-help Which skill should I use to review a change before merging?
```

## Clean code before committing

```text
$pstack:deslop Review the staged parser diff. Suggest changes only.
$pstack:poteto-mode Fix the parser in src/parser.py, test it, and commit only that change. Do not push.
```

In the second example pstack already includes [deslop](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/skills/deslop/SKILL.md). Before each authorized new commit the current session reviews the exact change, removes only proven noise within edit scope and reruns affected checks on the final staged patch. Partial staging, unrelated changes that could affect the checks, failed tests or a changed candidate stop the commit and push. Pushing an existing commit alone leaves code and history alone.

This workflow uses Git and a bundled Python 3.9+ helper with no third-party dependencies. The helper compares the candidate before and after each explicit test command. The session judges the edits and owns the commit. There is no Git hook, background model or effect on raw shell commits. Use `$pstack:unslop` for prose and `$pstack:no-comments` for comment audits.

## Permissions and optional tools

Codex provides [skill invocation](https://learn.chatgpt.com/docs/build-skills) and [sandbox and approval controls](https://learn.chatgpt.com/docs/permissions). This fork’s [workflow instructions](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/CODEX.md) preserve the selected skill’s [delegation](https://learn.chatgpt.com/docs/agent-configuration/subagents) steps when the host allows them. For instance, `swarm` launches independent workers before waiting and `arena` withholds candidates when a judge could see project files, instructions, agent names or previous answers. A prohibition or a requirement for your direct authorization takes priority. A blocked judge must be reported as missing. A read-only prompt guides the agent. Use a read-only sandbox to prevent writes to your project. Review scripts and tests before allowing them to run.

Basic skills need no Python setup or project roles. The optional [managed launcher](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/RUNS.md) can test approved changes in separate Git worktrees and resume pending tasks from a checkpoint. It requires POSIX, Git and Python 3.9+. See [launcher setup with uv (Korean)](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/README.md#실행기-찾기와-진단) for dependencies.

## Update

Finish active runs first. To update, refresh the marketplace and run `add` again. Check the version, then start a new session.

```sh
codex plugin marketplace upgrade pstack-codex
codex plugin add pstack@pstack-codex
codex plugin list --marketplace pstack-codex
```

## Uninstall

If you installed project roles, [remove them first (Korean)](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/README.md#업데이트-및-제거). To uninstall the plugin and its marketplace, run both commands.

```sh
codex plugin remove pstack@pstack-codex
codex plugin marketplace remove pstack-codex
```

## Workflows and launcher

Version `.13` restores the original workflows and includes the `.12` launcher updates. In `.14`, a direct child can message its parent without triggering a false nested delegation warning. The parent still needs separate evidence of result delivery.

In `.15`, `arena` reports a missing blind verdict if isolation or the other provider cannot be verified. A fresh native child can still read the project or list its peers. The plugin does not initiate external model reviews. For approved public Python expressions and single functions, a user can separately preview and authorize one isolated macOS review. Check [the protocol, supported clients and limits (Korean)](codex/docs/arena.md) before sending anything. Never submit private code or infer complete anonymity from a score.

| Feature | What to check |
|---|---|
| Original workflows | All 60 pstack skills, 24 principles within them, 22 playbooks and both agent briefs come from the pinned Cursor source. Team Kit supplies `deslop`. See the [file comparison in Korean](codex/docs/pstack-fidelity.md). |
| Native agents | `--trace-file` records parent and child IDs, roles, terminal state and result receipts. An empty wait proves nothing. Release requires a close event and a separate loaded-thread check. |
| CLI updates | `doctor`, the launcher and local CI check the selected binary and its app-server schema. Missing required fields block affected features. Codex CLI 0.177.4 was tested on macOS. |
| Managed parallelism | Ready tasks run by priority within the approved plan, thread slots, CPU and memory limits. A missing load probe allows one new task at a time. |
| Reservations | Set `budget.tokens` and each task’s `reserve_tokens`. The launcher reserves before dispatch and accounts for actual usage. Unknown charges block new starts. Running turns may exceed the budget. |
| Code cleanup | Opt-in model tests check the choice of `deslop`, safe edits, retesting, local commit verification and requests that authorize no changes. |
| Paired evaluation | Compare all 61 fixed tasks with and without the inline skill. Reports separate exact scores, limited secondary checks, elapsed time, tokens and missing evidence. |

With a reviewed local `.15` checkout, run this isolated install from its root. Repeating `plugin add` updates a local marketplace installation after its source changes. Use a new session after an update.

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

To inspect a plan from a trusted Git root, set `launcher` to the absolute path of `codex/pstack/scripts/pstack_codex.py` in that checkout. The following commands use uv to resolve the declared dependencies. The last line starts paid model work and requires explicit approval to delegate.

```sh
uv run --no-project --script "$launcher" doctor
uv run --no-project --script "$launcher" check plan.json
uv run --no-project --script "$launcher" run plan.json --delegate
```

Live evaluations are separate from CI. From the development checkout, use `python3 -B codex/live.py --live --deslop-tools --output "$(mktemp -d)"` for one synthetic local commit or `--ab` for up to 122 model calls. Use an existing CLI login and review the budget first. Installed skill loading is checked separately against a local mock endpoint. A single pair per task cannot establish a general performance benefit.

## Contributing

Work on the [`pstack-codex` branch](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex). Keep the original `pstack/` tree intact. See the [porting and test guide (Korean)](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/README.md#유지보수와-검증) before editing generated files. From the repository root, check the distribution with Python 3.9+.

```sh
python3 codex/port.py --check
```

The [integration tests](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/verify.py) use a local mock server to check plugin installation and skill loading.

## Credits and license

Copyright © 2026 Lauren Tan. The [MIT license](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/LICENSE) covers pstack and its Codex port. The PR watcher retains [fork handling and output fixes from backnotprop](https://github.com/backnotprop/pstack/tree/dc4938dcef15a2b1417cc5457a2e3a5b1bdade37).

The built-in code cleanup workflow adapts [Cursor Team Kit’s deslop](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/cursor-team-kit/skills/deslop/SKILL.md), copyright (c) 2026 Cursor. The plugin includes its [MIT license](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/skills/deslop/LICENSE). No separate Team Kit installation is needed.

This fork retains the [Cursor plugin collection](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/.cursor-plugin/marketplace.json). The Codex marketplace installs only `codex/pstack/`. Other plugins have their own licenses.

<details>
<summary>Cursor plugin catalog</summary>

## Plugins

This excerpt points to the original Cursor plugin. See the upstream [full catalog and authors](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#plugins), [repository layout](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#repository-structure) and [submission rules](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#auto-merging-new-third-party-plugins).

| `name` | Plugin | Author | Category | Description |
|:-------|:-------|:-------|:---------|:------------|
| `pstack` | [pstack](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex/pstack) | Lauren Tan | Developer Tools | Original workflows for Cursor. |

</details>
