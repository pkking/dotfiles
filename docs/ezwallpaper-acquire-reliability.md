# Wallpaper acquisition reliability

The acquire wrapper retries transient child fetch failures up to three attempts, with exponential backoff and jitter (5s base) under a 180s total budget. Nonzero exits and subprocess timeouts are retried only while the destination pool remains unchanged; recognizable child configuration/authentication failures are not retried. Validation, manifest handling, publication, deduplication, and fail-closed retention are not retried. Failure diagnostics include exit status, timeout state, and a sanitized stderr tail; URLs, credential-like values, control characters, and response-body lines are suppressed.

Each acquire service uses `OnFailure=ezwallpaper-acquire-failure@%n.service`. The handler emits a `WALLPAPER_ACQUIRE_FAILURE` journal line naming the failed unit and attempts `notify-send` without allowing notification failure to affect the handler.

## Sandbox diagnosis

A sandbox reproduction was attempted with a temporary pool and the acquire service's filesystem protections, but aborted before execution with `226/NAMESPACE`. A `ReadWritePaths=` entry pointing at a pool directory that does not exist is the likely cause; the reproduction did not establish whether read-only `$HOME` causes the Wallhaven exit.

## Deploy

Review the source changes with `chezmoi diff`, then apply them through the normal dotfiles deployment workflow. Reload the user manager with `systemctl --user daemon-reload`. The refill timer now runs at minute 35 rather than using an hourly randomized delay; enable or adjust timers only as appropriate for the local setup. The Pexels timer is opt-in and must be explicitly enabled with `systemctl --user enable --now ezwallpaper-acquire-pexel.timer` after confirming token availability. Inspect failures with `journalctl --user -g WALLPAPER_ACQUIRE_FAILURE` and the corresponding acquire service journal.
