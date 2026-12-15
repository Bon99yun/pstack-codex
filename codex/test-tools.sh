#!/usr/bin/env bash
# Opt-in test dependencies and upstream suites. Everything installs under a temporary HOME.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$(cd "$scratch" && pwd -P)"
export CODEX_HOME="$HOME/codex"
mkdir -m 700 "$CODEX_HOME"
export TMPDIR="$HOME" XDG_CACHE_HOME="$HOME/cache" npm_config_ignore_scripts=true
export BUN_INSTALL_CACHE_DIR="$HOME/bun-cache" npm_config_cache="$HOME/npm-cache"

watch_pr() {
  cp -R "$root/pstack/skills/poteto-mode" "$HOME/poteto-mode"
  cd "$HOME/poteto-mode/scripts"
  upstream="$root/../pstack/skills/poteto-mode/scripts/watch-pr"
  cp "$upstream/"*.test*.ts "$upstream/types.compile.ts" "$upstream/tsconfig.json" watch-pr/
  # Reuse the two reviewed mirror regressions on top of the vendor suite.
  python3 -B -c '
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import sources
records = sources.inputs()
for name in ("cli.test.ts", "github.test.ts"):
    Path("watch-pr", name).write_text(records["skills/poteto-mode/scripts/watch-pr/" + name][0])
' "$root"
  bun install --ignore-scripts --frozen-lockfile
  bun test watch-pr
  bun run tsc --project watch-pr/tsconfig.json --noEmit --strict
  help=$(./watch-pr/watch-pr --help)
  for flag in --owner --repo --pr --status-only --timeout --interval; do
    grep -Fq -- "$flag" <<<"$help"
  done
}

prepare_chart() {
  cp -R "$root/pstack/skills/statechart" "$1"
  cd "$1/scripts"
  cp -R "$root/../pstack/skills/statechart/scripts/test" .
  npm install --ignore-scripts --no-audit --no-fund
}

# Exercise the actual documented wrapper and arguments outside the skill tree.
examples() {
  mkdir "$HOME/검증 프로젝트"
  cd "$HOME/검증 프로젝트"
  skill_dir="$HOME/도구 복사본"
  cp -R "$root/pstack/skills/statechart" "$skill_dir"
  cp "$root"/../pstack/skills/statechart/scripts/test/corpus/Login/Login.{cfg,tla} .
  "$skill_dir/scripts/statechart" Login.tla --config Login.cfg --out "로그인 예시" >/dev/null
  grep -Fq "9 states and 18 steps" "로그인 예시/report.md"
  test -s "로그인 예시/chart.mmd"
  printf 'theorem demo : True := by trivial\n' > Demo.lean
  "$skill_dir/scripts/statechart" Demo.lean demo --out "증명 예시" >/dev/null
  grep -Fq 'Clean.' "증명 예시/report.md"
  test -s "증명 예시/proof.mmd"
  echo 'TLC and Lean wrapper examples passed from a separate Korean project path'
}

# The Mac scheduler gives these stages separate profiles and one shared CPU budget.
case "${1:-all}" in
  watch) watch_pr ;;
  prepare) prepare_chart "$2" ;;
  examples) examples ;;
  all)
    watch_pr
    prepare_chart "$HOME/statechart"
    tests=(test/*.test.ts)
    if [[ $(uname -s) == Darwin ]]; then
      tests=(--test-concurrency=3 "${tests[@]}")
    fi
    node --disable-warning=ExperimentalWarning --test "${tests[@]}"
    if [[ -n "${TLA2TOOLS:-}" && -n "${LEAN_SYSROOT:-}" ]]; then
      examples
    fi
    ;;
  *) exit 1 ;;
esac
