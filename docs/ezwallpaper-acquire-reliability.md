# Wallpaper acquisition reliability

The acquire wrapper retries transient child fetch failures up to three attempts, with exponential backoff and jitter (5s base) under a 180s default total budget. The bulk Wallhaven (landscape and portrait) and Pexels units override that fetch budget to 600 seconds and set a 300-second lock wait, giving larger batches room to complete over a slow tunnel and allowing them to queue behind another acquisition. The hourly two-image top-up and single-image Bing unit retain the 180-second fetch and 90-second lock defaults. A bulk fetch may now occupy roughly 600 seconds; if it first waits on the lock, one command can take up to roughly 900 seconds in total. Wallhaven's two commands run sequentially, and the portrait pool is fed entirely by the Wallhaven bulk unit, not by the landscape-only hourly top-up. Nonzero exits and subprocess timeouts are retried only while the destination pool remains unchanged; recognizable child configuration/authentication failures are not retried. Validation, manifest handling, publication, deduplication, and fail-closed retention are not retried. Failure diagnostics include exit status, timeout state, and a sanitized stderr tail; URLs, credential-like values, control characters, and response-body lines are suppressed.

Each acquire service uses `OnFailure=ezwallpaper-acquire-failure@%n.service`. The handler emits a `WALLPAPER_ACQUIRE_FAILURE` journal line naming the failed unit and attempts `notify-send` without allowing notification failure to affect the handler.

## Proxy readiness gate

Each acquisition service runs a provider-specific HTTPS probe before fetching,
with a 120-second total bound and a short per-request timeout. The tunnel uses
fake-IP TUN routing (for example, `wallhaven.cc` resolves to `198.18.0.87` on
link `Mihomo`), so a TCP connect can succeed while Clash/Mihomo is still
starting and the proxy path is unusable. The gate therefore requires an actual
HTTP response; any status, including 401/404, counts as ready, while DNS,
connection, TLS, and request-timeout errors trigger another attempt. If no
response arrives within 120 seconds, the pre-start check exits unsuccessfully,
acquisition does not run, and the service follows its normal failure handling.

## Deploy

Review the source changes with `chezmoi diff`, then apply them through the normal dotfiles deployment workflow. Reload the user manager with `systemctl --user daemon-reload`. The refill timer now runs at minute 35 rather than using an hourly randomized delay; enable or adjust timers only as appropriate for the local setup. The Pexels timer is opt-in and must be explicitly enabled with `systemctl --user enable --now ezwallpaper-acquire-pexel.timer` after confirming token availability. Inspect failures with `journalctl --user -g WALLPAPER_ACQUIRE_FAILURE` and the corresponding acquire service journal.
