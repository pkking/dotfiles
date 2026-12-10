# ezwallpaper multi-source acquisition

These source-managed, opt-in systemd user units fetch images into the existing
Mocha rotation pools. **Chezmoi does not enable these timers**: installing the
files does not schedule or start them. Enable a timer explicitly only after
reviewing the local setup and token availability.

## Schedules and pools

| Timer | Schedule | Fetch | Destination |
| --- | --- | --- | --- |
| `ezwallpaper-acquire-bing.timer` | Daily at 09:00, randomized by up to 5 minutes; persistent | Bing, 1 image | `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` |
| `ezwallpaper-acquire-wallhaven.timer` | Every 6 hours at minute 20; persistent | Wallhaven, 12 landscape + 12 portrait | Both `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` and `.../portrait` |
| `wallpaper-hourly-refill.timer` | Hourly at minute 35; not persistent | Wallhaven, 2 landscape images | `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` |
| `ezwallpaper-acquire-pexel.timer` | Every 12 hours at minute 50; persistent; opt-in | Pexels, 8 landscape images | `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` |

The Wallhaven scheduled service runs both orientations sequentially; portrait
acquisition depends entirely on this bulk unit. The bulk Wallhaven and Pexels
units use a 600-second fetch budget and wait up to 300 seconds for the shared
acquisition lock. The hourly top-up and Bing keep the defaults: 180 seconds for
fetches and 90 seconds for the lock. Before each acquisition, a provider-specific
HTTPS readiness probe waits up to 120 seconds
for an HTTP response from that provider; an HTTP error status still confirms
reachability. All channels write to the live, non-recursive Mocha pools. The
hourly channel replaces a legacy Bing refill that duplicated the daily Bing
image, wrote into an unscanned
pool, and permanently jammed at its owned-file cap. See
[`wallpaper-hourly-refill.md`](wallpaper-hourly-refill.md) for its requested
image budget and enable instructions.

Pexels' service has an `ExecCondition` so it skips cleanly if
`~/.config/ezwallpaper/pexels.token` is absent. The token is provisioned as an
encrypted chezmoi source file; this documentation does not call for adding or
decrypting it. The acquisition wrapper passes only its path to the client and
does not print the secret. The client requires a regular, non-symlink token
file with no group or other permission bits (normally mode `0600`). Chezmoi
does not enable the timer. After deployment and confirming token availability,
a human must run `systemctl --user enable --now ezwallpaper-acquire-pexel.timer`.

## Ownership and retention safety

The chezmoi source file `dotfiles/dot_local/bin/executable_ezwallpaper-acquire.py`
is deployed as `~/.local/bin/ezwallpaper-acquire.py`; it invokes the pinned
`ezwallpaper fetch --json` client and performs no HTTP itself. Systemd units
must reference the deployed path, never the source filename or its
`executable_` attribute prefix. `StateDirectory=ezwallpaper-acquire` provides
`$XDG_STATE_HOME/ezwallpaper-acquire` (mode `0700`) and keeps it writable under
`ProtectHome=read-only`. The client may overwrite a same-named file and
provides no hash or garbage collection. The wrapper hashes reported contents
(streamed SHA-256), suppresses content already present in its per-pool state
index, and records successfully acquired files with name, hash, acquisition
time, and provider. A duplicate is removed only when it is a newly created
path; pre-existing paths are not removed as duplicate cleanup.

The private state file lives at
`${XDG_STATE_HOME:-~/.local/state}/ezwallpaper-acquire/state.json`. **Only its
per-pool ownership records authorize retention deletion.** Unrecorded files
are not deleted or renamed, regardless of age, size, or name. `--keep N`
limits the number of owned files, and `--max-bytes N` limits their combined
recorded size; when either limit is exceeded, oldest owned entries are removed
first. Before unlinking, retention re-verifies the candidate's recorded
SHA-256. If its content no longer matches, the file is released from ownership
rather than deleted, so user re-authored files are never pruned. Each deletion
and release is reported. State corruption or a failed fetch/invalid manifest
fails closed before retention pruning. A single state lock prevents acquisition
runs from interleaving. The wrapper waits up to `--lock-timeout` (default 90
seconds) for that lock. It also adopts a file written by the client during the
run when its size and mtime changed and its hash matches the manifest.

Retention is per pool, not per provider: the landscape pool is shared by Bing,
Wallhaven, and Pexels, so Wallhaven and Pexels can prune oldest eligible owned
entries there regardless of which provider wrote them. Each orientation's
shared budget is 40 owned files / 300 MB (approximately 300000000 bytes).
Unowned files, including hash-suffixed files, are never garbage-collected.
Rotation applies an unowned content-hash copy (`wallhaven-<id>-<sha12>.jpg`)
for display, while retention deletes only files recorded in
`~/.local/state/ezwallpaper-acquire/state.json`; retention churn therefore
cannot delete the file currently displayed. Bing is exempt from retention
pruning because its daily one-image fetch should not trigger pruning.

Wallhaven and Pexels can optionally use `--cycle-pages N`; the cursor is
persisted per pool and provider and wraps from page N to page 1. `--dry-run`
prints the planned client command and classifies retention deletions and
released unverified files without invoking the client or changing the
filesystem.

## Pinned client limits

These limits come from the pinned upstream `ezwallpaper` implementation:

- **Bing:** count 1–8; `--bing-offset` is 0–7 and offset + count must be at
  most 8. `--resolution` is also accepted.
- **Wallhaven:** count 1–48; page 1–20; optional query and landscape/portrait
  orientation. Purity and categories are fixed upstream to SFW + general.
- **Pexels:** count 1–64; page 1–20; optional query and orientation; a safe
  `--token-file` is required.
- `fetch --json` uses schema version 1 and reports assets with `source`,
  `path`, and `size_bytes`; there is no hash field. The wrapper calculates
  hashes locally.
