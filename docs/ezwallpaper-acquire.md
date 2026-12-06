# ezwallpaper multi-source acquisition

These source-managed, opt-in systemd user units fetch images into the existing
Mocha rotation pools. **Chezmoi does not enable these timers**: installing the
files does not schedule or start them. Enable a timer explicitly only after
reviewing the local setup and token availability.

## Schedules and pools

| Timer | Schedule | Fetch | Destination |
| --- | --- | --- | --- |
| `ezwallpaper-acquire-bing.timer` | Daily at 09:00, randomized by up to 5 minutes; persistent | Bing, one image | `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` |
| `ezwallpaper-acquire-wallhaven.timer` | Every 6 hours at minute 20 | Wallhaven `nature` landscape, then portrait; 12 images each | Both `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` and `~/.local/share/wallpapers/ezwallpaper-mocha/portrait` |
| `ezwallpaper-acquire-pexel.timer` | Every 12 hours at minute 50; disabled | Pexels landscape, 8 images | `~/.local/share/wallpapers/ezwallpaper-mocha/landscape` |

The Wallhaven orientations share one service because their persistent timers
could both catch up at once after suspend or reboot; the wrapper's single global
lock then rejected one job, skipping a pool's cycle. The single oneshot runs both
orientations sequentially, removing that contention by construction, while the
wrapper's global lock remains unchanged. Landscape is shared by all three
landscape sources, which lets newly acquired images join the live rotation
without changing its policy. Both pools are non-recursive in the active rotation
profile. The portrait job omits an explicit query and uses the upstream
Wallhaven default. Other provider schedules run independently; the acquisition
lock serializes concurrent jobs.

Pexels ships disabled like the other timers, and its service additionally has
an `ExecCondition` so it skips cleanly if `~/.config/ezwallpaper/pexels.token`
is absent. The token is already provisioned as an encrypted chezmoi source
file; this documentation does not call for adding or decrypting it. The
acquisition wrapper passes only its path to the client and does not print the
secret. The client requires a regular, non-symlink token file with no group or
other permission bits (normally mode `0600`).

## Ownership and retention safety

The chezmoi source file `dotfiles/dot_local/bin/executable_ezwallpaper-acquire.py`
is deployed as `~/.local/bin/ezwallpaper-acquire.py`; it invokes the pinned
`ezwallpaper fetch --json` client and performs no HTTP itself. Systemd units
must reference the deployed path, never the source filename or its
`executable_` attribute prefix. `StateDirectory=ezwallpaper-acquire` provides
`$XDG_STATE_HOME/ezwallpaper-acquire` (mode `0700`) and keeps it writable under
`ProtectHome=read-only`. The client may overwrite a same-named file and
provides no hash or garbage collection. The wrapper hashes
reported contents (streamed SHA-256), suppresses content already present in
its per-pool state index, and records successfully acquired files with name,
hash, acquisition time, and provider. A duplicate is removed only when it is a
newly created path; pre-existing paths are not removed as duplicate cleanup.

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
runs from interleaving.

Retention is per pool, not per provider: the landscape pool is shared by Bing,
Wallhaven, and Pexels, so the Wallhaven and Pexels landscape units can prune the
oldest owned entries there regardless of which provider wrote them. Retention
is oldest-first by `acquired_at` and can delete only entries recorded as owned;
unowned and pre-existing files are never removed. Bing is exempt because its
daily one-image fetch should not trigger pruning. Wallhaven and Pexels currently
use a shared budget of 40 files / 300 MB (approximately 300000000 bytes) per
pool; changing either budget is a single-flag edit in the relevant unit.

Wallhaven and Pexels can optionally use `--cycle-pages N`; the cursor is
persisted per pool and provider and wraps from page N to page 1. `--dry-run`
prints the planned client command and classifies retention deletions and
released unverified files without invoking the client or changing the filesystem.

## Pinned client limits

These limits come from the pinned upstream `ezwallpaper` implementation:

- **Bing:** count 1–8; `--bing-offset` is 0–7 and offset + count must be at
  most 8. `--resolution` is also accepted.
- **Wallhaven:** count 1–48; page 1–20; optional query and landscape/portrait
  orientation. Purity and categories are fixed upstream to SFW + general.
- **Pexels:** count 1–64; page 1–20; optional query and orientation; a safe
  `--token-file` is required.
- `fetch --json` uses schema version 1 and reports assets with `source`, `path`,
  and `size_bytes`; there is no hash field. The wrapper calculates hashes
  locally.
