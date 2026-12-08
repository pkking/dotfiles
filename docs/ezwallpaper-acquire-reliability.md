# Wallpaper acquisition reliability

The acquire wrapper retries transient child fetch failures up to three attempts, with exponential backoff and jitter (5s base) under a 180s total budget. Nonzero exits and subprocess timeouts are retried only while the destination pool remains unchanged; recognizable child configuration/authentication failures are not retried. Validation, manifest handling, publication, deduplication, and fail-closed retention are not retried. Failure diagnostics include exit status, timeout state, and a sanitized stderr tail; URLs, credential-like values, control characters, and response-body lines are suppressed.

Each acquire service uses `OnFailure=ezwallpaper-acquire-failure@%n.service`. The handler emits a `WALLPAPER_ACQUIRE_FAILURE` journal line naming the failed unit and attempts `notify-send` without allowing notification failure to affect the handler.

## Sandbox diagnosis

The requested `systemd-run --user` reproduction was attempted with a temporary pool, `ProtectHome=read-only`, `ProtectSystem=strict`, `PrivateTmp=yes`, and `StateDirectory=ezwallpaper-acquire`. The user manager rejected the unit before execution with `226/NAMESPACE`; this environment therefore did not establish whether read-only `$HOME` causes the Wallhaven exit. All three acquire units already declare `StateDirectory=ezwallpaper-acquire`; no cache directory or additional home write access was justified. Transcript: `/tmp/wallpaper-evidence/reliability-diagnosis.log`.

## Deploy

Review the source changes with `chezmoi diff`, then apply them through the normal dotfiles deployment workflow. Reload the user manager with `systemctl --user daemon-reload`. Existing timers and rotation settings are unchanged; no timer enablement or frequency change is required. Inspect failures with `journalctl --user -g WALLPAPER_ACQUIRE_FAILURE` and the corresponding acquire service journal.
