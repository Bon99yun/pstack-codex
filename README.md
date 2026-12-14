# pstack for Codex CLI

[한국어 안내서](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/README.md) · [Codex plugin source](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex/codex/pstack) · [All skills](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex/codex/pstack/skills)

Use pstack to trace unfamiliar code before editing it, reproduce a bug, or check what a change could break before merging. This unofficial port of [Lauren Tan’s pstack](https://github.com/cursor/plugins/tree/0a7e681e52d45436846fd182ca728e7d5b5f7435/pstack) includes the shared workflows and a built-in Codex adaptation of deslop. Call a skill explicitly in Codex CLI.

## Install and verify

You need Git, access to GitHub, and a working Codex CLI with [plugin commands](https://learn.chatgpt.com/docs/developer-commands?surface=cli). Keep **`--ref pstack-codex`** to select the [Codex marketplace](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/.agents/plugins/marketplace.json). Without it, the CLI follows the default branch. The `main` branch contains the original Cursor collection and lacks the Codex plugin.

```sh
codex plugin marketplace add Bon99yun/pstack-codex --ref pstack-codex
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

In the second example pstack already includes [deslop](codex/pstack/skills/deslop/SKILL.md). Before each authorized new commit the current session reviews the exact change, removes only proven noise within edit scope and reruns affected checks on the final staged patch. Partial staging, unrelated changes that could affect the checks, failed tests or a changed candidate stop the commit and push. Pushing an existing commit alone leaves code and history alone.

This workflow uses Git and a bundled Python 3.9+ helper with no third-party dependencies. The helper compares the candidate before and after each explicit test command. The session judges the edits and owns the commit. There is no Git hook, background model or effect on raw shell commits. Use `$pstack:unslop` for prose and `$pstack:no-comments` for comment audits.

## Permissions and optional tools

Codex provides [skill invocation](https://learn.chatgpt.com/docs/build-skills) and [sandbox and approval controls](https://learn.chatgpt.com/docs/permissions). This fork’s [workflow instructions](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/CODEX.md) call for sequential work by default. Delegation requires your explicit request and host support. A read-only prompt guides the agent. Use a read-only sandbox to prevent writes to your project. Review scripts and tests before allowing them to run.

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

## Contributing

Work on the [`pstack-codex` branch](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex). Keep the original `pstack/` tree intact. See the [porting and test guide (Korean)](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/README.md#유지보수와-검증) before editing generated files. From the repository root, check the distribution with Python 3.9+.

```sh
python3 codex/port.py --check
```

The [integration tests](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/verify.py) use a local mock server to check plugin installation and skill loading.

## Credits and license

Copyright © 2026 Lauren Tan. The [MIT license](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/codex/pstack/LICENSE) covers pstack and its Codex port. The port also uses [common skill adaptations from backnotprop](https://github.com/backnotprop/pstack/tree/dc4938dcef15a2b1417cc5457a2e3a5b1bdade37).

The built-in code cleanup workflow adapts [Cursor Team Kit’s deslop](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/cursor-team-kit/skills/deslop/SKILL.md), copyright (c) 2026 Cursor. The plugin includes its [MIT license](codex/pstack/skills/deslop/LICENSE). No separate Team Kit installation is needed.

This fork retains the [Cursor plugin collection](https://github.com/Bon99yun/pstack-codex/blob/pstack-codex/.cursor-plugin/marketplace.json). The Codex marketplace installs only `codex/pstack/`. Other plugins have their own licenses.

<details>
<summary>Cursor plugin catalog</summary>

## Plugins

This excerpt points to the original Cursor plugin. See the upstream [full catalog and authors](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#plugins), [repository layout](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#repository-structure) and [submission rules](https://github.com/cursor/plugins/blob/0a7e681e52d45436846fd182ca728e7d5b5f7435/README.md#auto-merging-new-third-party-plugins).

| `name` | Plugin | Author | Category | Description |
|:-------|:-------|:-------|:---------|:------------|
| `pstack` | [pstack](https://github.com/Bon99yun/pstack-codex/tree/pstack-codex/pstack) | Lauren Tan | Developer Tools | Original workflows for Cursor. |

</details>
