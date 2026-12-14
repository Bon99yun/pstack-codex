#!/usr/bin/env bash
# Opt-in test dependencies and upstream suites. Everything installs under a temporary HOME.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$(cd "$scratch" && pwd -P)"
export TMPDIR="$HOME" XDG_CACHE_HOME="$HOME/cache" npm_config_ignore_scripts=true
export BUN_INSTALL_CACHE_DIR="$HOME/bun-cache" npm_config_cache="$HOME/npm-cache"

for skill in poteto-mode statechart; do
  cp -R "$root/pstack/skills/$skill" "$HOME/$skill"
done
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
./watch-pr/watch-pr --help >/dev/null

cd "$HOME/statechart/scripts"
cp -R "$root/../pstack/skills/statechart/scripts/test" .
npm install --ignore-scripts --no-audit --no-fund
node --disable-warning=ExperimentalWarning --test test/*.test.ts
