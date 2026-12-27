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

sync_script="$HOME/.local/bin/sync-extensions.sh"
if [ ! -x "$sync_script" ]; then
    echo "sync-extensions: WARNING $sync_script is missing or not executable; skipping without updating stamp"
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

echo "sync-extensions: dotfiles source changed (${head%"${head#???????}"}), syncing skillshare and pi extensions..."

if "$HOME/.local/bin/sync-extensions.sh" --apply; then
    mkdir -p "$(dirname "$stamp")"
    printf '%s\n' "$head" > "$stamp"
    echo "sync-extensions: done, stamp updated"
else
    echo "sync-extensions: WARNING sync failed; stamp left unchanged for retry" >&2
fi

# This lifecycle script is best-effort and must never fail chezmoi apply.
exit 0
