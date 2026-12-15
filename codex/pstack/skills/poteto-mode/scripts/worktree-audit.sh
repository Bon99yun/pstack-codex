#!/usr/bin/env bash
# Read-only local worktree inventory. No fetch, account, session or PR lookup.
set -euo pipefail
export GIT_OPTIONAL_LOCKS=0
base=
case "${1:-}" in
  -b|--base) base="$2"; shift 2 ;;
  -h|--help) echo "usage: worktree-audit.sh [-b BASE] [REPOSITORY]"; exit ;;
esac
cd -- "${1:-.}"
if [[ -z "$base" ]]; then
  for ref in origin/HEAD origin/main origin/master; do
    if git rev-parse --verify --quiet "$ref^{commit}" >/dev/null; then
      base="$ref"
      break
    elif [[ $? -ne 1 ]]; then
      echo "Could not check the local base" >&2
      exit 2
    fi
  done
fi
if [[ -z "$base" || "$base" == -* ]] || ! git rev-parse --verify --quiet "$base^{commit}" >/dev/null; then
  echo "Specify an existing local base with -b" >&2
  exit 2
fi
printf 'SIZE\tAGE\tMERGED\tDIRTY\tREMOTE\tBUCKET\tWORKTREE\n'
main=true
now=$(date +%s)
git worktree list --porcelain -z | while IFS= read -r -d '' record; do
  case "$record" in
    worktree\ *) wt=${record#worktree }; locked=false ;;
    locked*|prunable*|bare) locked=true ;;
    '') ;;
    *) continue ;;
  esac
  [[ -z "$record" ]] || continue
  if $main; then main=false; continue; fi
  if $locked || ! changes=$(git -C "$wt" status --porcelain); then
    printf '?\t?\t?\t?\t?\thold\t%q\n' "$wt"
    continue
  fi
  size=$(du -sh "$wt" | cut -f1)
  stamp=$(git -C "$wt" log -1 --format=%ct)
  merged=no
  if git -C "$wt" merge-base --is-ancestor HEAD "$base"; then
    merged=yes
  elif [[ $? -ne 1 ]]; then
    merged='?'
  fi
  dirty=clean
  if [[ -n "$changes" ]]; then dirty=dirty; fi
  # Detached worktrees may have no upstream. Discard partial counts on failure.
  if ! remote=$(git -C "$wt" rev-list --left-right --count 'HEAD...@{upstream}' 2>/dev/null | tr '\t' '/'); then
    remote=unknown
  fi
  bucket=hold
  if [[ "$dirty" == clean && "$merged" == yes ]]; then bucket=review; fi
  printf '%s\t%sd\t%s\t%s\t%s\t%s\t%q\n' "$size" "$(((now-stamp)/86400))" "$merged" "$dirty" "$remote" "$bucket" "$wt"
done | sort -hr
