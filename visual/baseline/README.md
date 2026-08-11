# visual/baseline/

Reference screenshots captured from the **prototype** (`VISUAL_MODE=baseline`).
The real build is diffed against these. One PNG per screen, named by the
`check()` name, in a folder per platform:

```
visual/baseline/android/launch.png
visual/baseline/ios/launch.png
```

Split by platform because a baseline is resolution- and chrome-specific: an
iPhone screenshot and an Android one differ before the app has drawn anything,
so a shared folder would have each platform overwrite the other's reference.

Baselines are **committed** — they are the shared source of truth — but
recapture if the baseline device changes. Run screenshots and diffs go to
`reports/visual/<platform>/` (gitignored), not here.
