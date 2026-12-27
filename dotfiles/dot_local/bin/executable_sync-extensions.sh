#!/usr/bin/env bash
set -euo pipefail

mode=${1:-}
if [[ "$mode" != --manual && "$mode" != --apply ]]; then
  echo "usage: sync-extensions.sh --manual|--apply" >&2
  exit 2
fi

run_with_timeout() {
  local seconds=$1
  shift
  if command -v timeout >/dev/null 2>&1; then
    timeout "$seconds" "$@"
  else
    "$@"
  fi
}

if [[ "$mode" == --manual ]]; then
  if ! skillshare update --all; then
    echo "sync-extensions: WARNING skillshare update failed; continuing" >&2
  fi
  skillshare sync --all
  pi update --extensions
  chezmoi re-add "$HOME/.pi/agent/settings.json"
  git -C "$HOME/.local/share/chezmoi" status --short
else
  run_with_timeout 180 skillshare sync --all
  run_with_timeout 600 pi update --extensions
fi
