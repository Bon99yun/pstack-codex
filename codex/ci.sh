#!/usr/bin/env bash
# Re-enter with a fresh environment, including for local reproductions.
set -euo pipefail
case "${1:-}" in
  auto|plan|full|push|install-hook|remove-hook)
    exec python3 -I codex/local_ci.py "$@"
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
[[ $# == 2 && $CI == true ]]
if [[ $1 == local ]]; then
  [[ $2 == feature || $2 == full ]]
else
  [[ $2 == isolated ]]
fi
if [[ $1 == arena-linux ]]; then
  exec python3 -I -B codex/arena_linux_test.py -v
fi
# Probe the exact PATH-selected executable before launching any installed workflow.
# The setup workflow can pin a reproducible binary. Local upgrades must satisfy the wire contract.
python -B codex/pstack/scripts/pstack_protocol.py
node --version
bun --version
cargo --version
units=(ci admission close_agent deslop fidelity live quality sync runners migration workflow)
case "$1" in
  local)
    # Only local_ci.py supplies the committed checkout and private profile.
    exec python -B codex/mac_ci.py "$2" "${units[@]}"
    ;;
  unit)
    ruff check --no-cache codex
    python codex/port.py --check
    failed=0
    for suite in "${units[@]}"; do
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
  tools|tlc|lean)
    case "$(uname -s)-$(uname -m)" in
      Darwin-arm64) os=darwin_aarch64; hash=65f22a4f047738ec742667b3247e836a86ebf06eabc12655c3dee00637e37866 ;;
      Darwin-x86_64) os=darwin; hash=c2fee70250444e46c1106a27bddfef948d1e563eef431eaac05bb946b2f73d3a ;;
      Linux-x86_64) os=linux; hash=47bf4bbd78f70c2e9670598ab7124d92b6efb7330ff33e5fbb4030f6fd72e4e4 ;;
      *) exit 1 ;;
    esac
    export LEAN_SYSROOT="$HOME/lean-4.34.1-$os" TLA2TOOLS="$HOME/tla2tools.jar"
    fetch_tool() {
      local file=$1 sha=$2 timeout=$3 url=$4
      if [[ -n ${PSTACK_TOOL_CACHE:-} && -f "$PSTACK_TOOL_CACHE/$sha" && ! -L "$PSTACK_TOOL_CACHE/$sha" ]]; then
        echo "Checking cached ${file##*/}"
        cp "$PSTACK_TOOL_CACHE/$sha" "$file"
      else
        echo "Downloading ${file##*/}"
        curl -fsSL --retry 2 --max-time "$timeout" "$url" -o "$file"
      fi
      printf '%s  %s\n' "$sha" "$file" | shasum -a 256 -c -
      # Publish verified bytes atomically. A race or different volume is a cache miss.
      if [[ -n ${PSTACK_TOOL_CACHE:-} && ! -e "$PSTACK_TOOL_CACHE/$sha" ]]; then
        cp "$file" "$file.copy"
        ln "$file.copy" "$PSTACK_TOOL_CACHE/$sha" 2>/dev/null || echo "Tool cache unavailable" >&2
        rm -f "$file.copy"
      fi
    }
    if [[ $1 != lean ]]; then
      fetch_tool "$TLA2TOOLS" 936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88 180 \
        https://github.com/tlaplus/tlaplus/releases/download/v1.7.4/tla2tools.jar
      java -version
    fi
    if [[ $1 != tlc ]]; then
      fetch_tool "$HOME/lean.zst" "$hash" 480 \
        "https://github.com/leanprover/lean4/releases/download/v4.34.1/lean-4.34.1-$os.tar.zst"
      zstd -dc "$HOME/lean.zst" | tar -xf - -C "$HOME"
      "$LEAN_SYSROOT/bin/lean" --version
    fi
    if [[ $1 == lean ]]; then
      mv "$LEAN_SYSROOT" "$HOME/lean"
    elif [[ $1 == tools ]]; then
      bash codex/test-tools.sh
    fi
    ;;
  *) exit 1 ;;
esac
