#!/bin/sh
# Runs after every apply; does real work only when the dotfiles source HEAD changed.
# Failures must never fail the apply - they are logged and the stamp is left stale so
# the next apply retries.
set -u

src="$HOME/.local/share/chezmoi"
stamp="$HOME/.local/state/chezmoi-sync-extensions.head"

if [ "${CHEZMOI_SKIP_SYNC_EXTENSIONS:-0}" = "1" ]; then
    echo "sync-extensions: skipped (CHEZMOI_SKIP_SYNC_EXTENSIONS=1)"
    exit 0
fi

head=$(git -C "$src" rev-parse HEAD 2>/dev/null) || head=""
if [ -z "$head" ]; then
    echo "sync-extensions: cannot read HEAD of $src, skipping"
    exit 0
fi

if [ -f "$stamp" ] && [ "$(cat "$stamp" 2>/dev/null)" = "$head" ]; then
    exit 0
fi

echo "sync-extensions: dotfiles source changed (${head%${head#???????}}), syncing skillshare and pi extensions..."

rc=0

if command -v skillshare >/dev/null 2>&1; then
    if command -v timeout >/dev/null 2>&1; then
        timeout 180 skillshare sync --all || { echo "sync-extensions: WARNING skillshare sync failed"; rc=1; }
    else
        skillshare sync --all || { echo "sync-extensions: WARNING skillshare sync failed"; rc=1; }
    fi
else
    echo "sync-extensions: skillshare not found, skipping"
fi

if command -v pi >/dev/null 2>&1; then
    if command -v timeout >/dev/null 2>&1; then
        timeout 600 pi update --extensions || { echo "sync-extensions: WARNING pi update --extensions failed"; rc=1; }
    else
        pi update --extensions || { echo "sync-extensions: WARNING pi update --extensions failed"; rc=1; }
    fi
else
    echo "sync-extensions: pi not found, skipping"
fi

if [ "$rc" -eq 0 ]; then
    mkdir -p "$(dirname "$stamp")"
    printf '%s\n' "$head" > "$stamp"
    echo "sync-extensions: done, stamp updated"
fi

exit 0
