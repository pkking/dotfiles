# Hourly Wallhaven landscape top-up

`wallpaper-hourly-refill.timer` is an opt-in acquisition timer. It tops up the
existing live landscape rotation pool; it is not a renderer or rotation
scheduler. The existing `ezwallpaper-rotate` integration remains responsible
for rotation. Chezmoi installs these unit files but does not enable or start
them.

The service runs the deployed `~/.local/bin/ezwallpaper-acquire.py` wrapper
with the Wallhaven backend, requesting two landscape images into
`~/.local/share/wallpapers/ezwallpaper-mocha/landscape`. It cycles through up
to 20 pages, uses the shared per-orientation retention budget of 40 owned files
(300,000,000 bytes), and runs with the same filesystem hardening as the
Wallhaven acquisition service. Its timer fires at minute 35 of every hour
(`OnCalendar=*-*-* *:35`, `Persistent=false`); missed runs are not replayed.
The existing unit names are retained so the prior explicit enable path remains
valid.

The former Bing refill script was retired because it fetched Bing's same daily
`idx=0&n=1` image again, wrote into a pool the live non-recursive rotation
profile does not scan, and stopped permanently when its 12-file owned-file cap
filled. The new service writes directly into the live landscape pool and uses
the maintained acquisition wrapper. It does not introduce garbage collection
or delete unowned/hash-suffixed pool files; the wrapper's existing ownership
and retention behavior is unchanged.

## Acquisition cadence and nominal daily-new budget

| Channel | Cadence | Requested images per run | Nominal daily-new budget |
| --- | --- | ---: | ---: |
| Bing | Daily at 09:00 | 1 landscape | 1/day |
| Wallhaven scheduled service | Every 6 hours at minute 20 | 12 landscape + 12 portrait | Up to 48/day per orientation |
| Wallhaven hourly top-up | Every hour at minute 35 | 2 landscape | Up to 48/day landscape |
| Pexels | Every 12 hours at minute 50 | 8 landscape | Up to 16/day |

These are requested-image budgets, not guarantees of unique published files:
provider availability, duplicates, and the wrapper's retention/ownership rules
can reduce the number. The landscape and portrait pools each have a 40-owned-
file cap; oldest eligible owned files roll out under the wrapper's existing
retention behavior. Unowned files are not collected.

Pexels is also opt-in. After deployment and confirming the token is available,
a human must enable it with:

```sh
systemctl --user enable --now ezwallpaper-acquire-pexel.timer
```

The hourly top-up can be enabled explicitly with
`systemctl --user enable --now wallpaper-hourly-refill.timer`. No units are
enabled or started as part of editing or reviewing these source files. Do not
run `chezmoi apply` without separately authorized deployment.
