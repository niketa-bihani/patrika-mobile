# visual/baseline/

Reference screenshots captured from the **prototype** (`VISUAL_MODE=baseline`).
The real build is diffed against these. One PNG per screen, named by the `check()`
name (e.g. `launch.png`, `home.png`).

Baselines are **committed** — they are the shared source of truth — but they are
device/resolution-specific: recapture if the baseline device changes. Run
screenshots and diffs go to `reports/visual/` (gitignored), not here.
