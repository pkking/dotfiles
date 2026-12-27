#!/usr/bin/env bash
# Shared Bitwarden helpers for mise agent-launch tasks.

bw_ensure_unlocked() {
  local status session
  if ! status=$(bw status); then
    echo "agent-env: unable to check Bitwarden status" >&2
    return 1
  fi
  if grep -q '"status":"unlocked"' <<<"$status" || grep -q '"status": "unlocked"' <<<"$status"; then
    return 0
  fi
  echo "Bitwarden is locked; unlocking..." >&2
  if ! session=$(bw unlock --raw); then
    echo "agent-env: Bitwarden unlock failed" >&2
    return 1
  fi
  if [[ -z "$session" ]]; then
    echo "agent-env: Bitwarden unlock returned an empty session" >&2
    return 1
  fi
  BW_SESSION=$session
  export BW_SESSION
}

bw_export_secret() {
  if [[ $# -ne 2 ]]; then
    echo "usage: bw_export_secret <item> <var>" >&2
    return 2
  fi
  local item=$1 var=$2 value
  if ! value=$(bw get password "$item"); then
    echo "agent-env: failed to retrieve Bitwarden item '$item'" >&2
    return 1
  fi
  if [[ -z "$value" ]]; then
    echo "agent-env: Bitwarden item '$item' returned an empty value" >&2
    return 1
  fi
  printf -v "$var" '%s' "$value"
  export "$var"
}
