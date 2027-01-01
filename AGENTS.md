# Working on the Codex port

The port lives in `codex/`. Do not edit generated files under `codex/pstack/`: change `codex/guidance.py`, `codex/compat.json`, `codex/deslop.md` or `codex/port.py`, then run `python codex/port.py`. Files listed in `port.NATIVE`, such as `codex/pstack/CODEX.md`, are edited in place. `docs/` is this fork's guide site. Most other top-level folders come from the upstream collection.

Run `bash codex/ci.sh unit` before a commit. GitHub runs the same command for releases, manual runs and changes matched by `codex/ci/linux-paths.txt`. It skips the suites for other changes, so the local run is the only one.

## Repeated mistakes

When the operator corrects you, fix the mistake and add a row. A rule that is already here but not enforced is a repeat: enforce it in the same change. Delete a row once its mistake cannot happen.

| Rule | Enforced by |
|---|---|
| Name no release or CLI version on the guide site in `docs/`. | `check_site` in `codex/local_ci.py`, run for every push to `main` |
| Name a Codex CLI version in `README.md` or `codex/README.md` only on a line that names the release that added it. | `check_readmes` in `codex/local_ci.py`, run for every push to `main` |
| Tie no shipped instruction to a CLI version. Name the exposed tool or field. | `test_shipped_instructions_name_no_cli_version` in `codex/test_fidelity.py` |
| Classify every playbook that mentions commits in `guidance.COMMIT_BOOKS` or `NO_COMMIT_BOOKS`. | `guidance.adapt`, run by `codex/port.py --check` |
| Keep `collaboration` call signatures in the call list in `codex/pstack/CODEX.md`. Run `bash codex/ci.sh native` after changing a documented call. | `check_documented_calls` in `codex/test_native.py` compares the whole list with the CLI. `check_inline_calls` refuses only unknown argument names and direct `close_agent` in simple `name({...})` examples. |
| State CLI behavior in prose, such as what wakes a child, only when `codex/test_native.py` asserts it. | Nothing yet. Review by hand. |
