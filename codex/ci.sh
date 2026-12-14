#!/usr/bin/env bash
# Re-enter with a fresh environment, including for local reproductions.
set -euo pipefail
case "${1:-}" in
  auto|plan|full|push|install-hook|remove-hook)
    exec python3 -I codex/local_ci.py "$@"
    ;;
  local)
    # local_ci.py supplies the isolated checkout, toolchain and profile.
    [[ $# == 2 && $CI == true && ( $2 == feature || $2 == full ) ]]
    suites=(unit native)
    failed=0
    if [[ $2 == full ]]; then
      suites+=(tools)
      python -B codex/pstack/scripts/pstack_codex.py update --checkout . --output "$HOME/review" || failed=1
    fi
    jobs=()
    for suite in "${suites[@]}"; do
      bash "$0" "$suite" &
      jobs+=("$!")
    done
    for i in "${!jobs[@]}"; do
      if wait "${jobs[$i]}"; then
        echo "Mac ${suites[$i]} passed"
      else
        echo "Mac ${suites[$i]} failed" >&2
        failed=1
      fi
    done
    exit "$failed"
    ;;
esac
if [[ $# == 1 ]]; then
  root=$(mktemp -d)
  trap 'rm -rf -- "$root"' EXIT
  root=$(cd "$root" && pwd -P)
  mkdir -m 700 "$root/home" "$root/codex" "$root/tmp"
  env -i PATH="$PATH" HOME="$root/home" CODEX_HOME="$root/codex" TMPDIR="$root/tmp" \
    CI=true PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 LANG=en_US.UTF-8 bash "$0" "$1" isolated
  exit
fi
[[ $2 == isolated && $CI == true ]]
test "$(codex --version)" = "codex-cli 0.177.4"
node --version
bun --version
cargo --version
case "$1" in
  unit)
    ruff check --no-cache codex
    python codex/port.py --check
    failed=0
    for suite in ci close_agent deslop live sync runners migration workflow; do
      if ! python "codex/test_$suite.py" -v; then
        echo "::error::test_$suite failed"
        failed=1
      fi
    done
    exit "$failed"
    ;;
  native)
    failed=0
    for suite in install native upgrade; do
      case "$suite" in
        install) command=(python codex/verify.py) ;;
        native) command=(python codex/test_native.py) ;;
        upgrade) command=(python codex/test_native.py --upgrade) ;;
      esac
      echo "Checking Codex $suite"
      if ! "${command[@]}"; then
        echo "::error::Codex $suite failed"
        failed=1
      fi
    done
    exit "$failed"
    ;;
  tools)
    case "$(uname -s)-$(uname -m)" in
      Darwin-arm64) os=darwin_aarch64; hash=65f22a4f047738ec742667b3247e836a86ebf06eabc12655c3dee00637e37866 ;;
      Darwin-x86_64) os=darwin; hash=c2fee70250444e46c1106a27bddfef948d1e563eef431eaac05bb946b2f73d3a ;;
      Linux-x86_64) os=linux; hash=47bf4bbd78f70c2e9670598ab7124d92b6efb7330ff33e5fbb4030f6fd72e4e4 ;;
      *) exit 1 ;;
    esac
    export LEAN_SYSROOT="$HOME/lean-4.34.1-$os" TLA2TOOLS="$HOME/tla2tools.jar"
    curl -fsSL --retry 2 --max-time 180 https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar -o "$TLA2TOOLS"
    curl -fsSL --retry 2 --max-time 480 "https://github.com/leanprover/lean4/releases/download/v4.34.1/lean-4.34.1-$os.tar.zst" -o "$HOME/lean.zst"
    printf '%s  %s\n' "$hash" "$HOME/lean.zst" 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 "$TLA2TOOLS" | shasum -a 256 -c -
    zstd -dc "$HOME/lean.zst" | tar -xf - -C "$HOME"
    "$LEAN_SYSROOT/bin/lean" --version
    java -version
    bash codex/test-tools.sh
    ;;
  *) exit 1 ;;
esac
