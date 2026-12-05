# Mocha wallpaper source configuration

The Noctalia template points its default and DP-1 wallpaper to the supplied
3840×2160 landscape PNG, and HDMI-A-1 to the separately composed 2160×3840
portrait PNG. Per-monitor browsing directories use the same pools. These are
source configuration and assets only; this change does not run `chezmoi apply`,
change a live session, or start/enable a timer.

The upstream template's `[wallpaper.automation] enabled = false` remains
unchanged. Native Noctalia wallpaper automation stays disabled; this project
configuration does not offer it as an alternative scheduler. With no
separately selected ezwallpaper scheduler, the wallpapers remain static. The
supplied one-image-per-orientation pools do not provide distinct candidates
for rotation.

Rotation is opt-in. Local rotation B (PR #95, documented in
[`ezwallpaper-rotation-b.md`](ezwallpaper-rotation-b.md)) uses the
`ezwallpaper-mocha` pools required by its preflight guard. It requires a
compatible `~/.local/bin/ezwallpaper` executable and valid distinct candidates
for rotation. Neither profile nor timer is added or enabled by this
asset/config change. B additionally requires the session/config/unit safeguards;
neither that private/local binary nor additional runtime images are supplied
here. An operator selecting B must review scoped `chezmoi diff`, establish B
as the sole rotation owner, deploy its files separately, verify the pools and
session prerequisites, and ensure Noctalia's
managed automation and any GUI override are off before separately enabling B.
This change does not enable B or run its timer.

Scheduler ownership is deliberately limited to the sole opt-in ezwallpaper
integration, #95 `ezwallpaper-rotate`, which is initially disabled. Native Noctalia wallpaper automation must remain disabled, including any GUI
override, whether the scheduler is selected or not. If no ezwallpaper scheduler is deliberately deployed, this
supplied one-image-per-orientation configuration remains static. This is
source guidance only: it does not deploy or enable a scheduler. The asset
provenance/license boundary above is unchanged; no third-party images are
bundled or implied.

The B preflight is a point-in-time guard, not a lock against later config or
unit changes, and cannot prove the running Noctalia process reloaded settings
or that rendered pixels are correct. No live setter, service, timer, reload,
or apply was run while preparing this source change.
