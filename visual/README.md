# Visual conformance

Diffs the real build's screens against the **prototype** as the UI/UX baseline.
A screenshot is compared to a reference pixel by pixel, ignoring noise below a
per-pixel tolerance and any masked dynamic regions, and passes if the mismatch
stays under `VISUAL_THRESHOLD`.

```
visual/
├── compare.py    # image diff engine (Pillow): mismatch ratio + highlighted diff
├── comparer.py   # VisualComparer: capture -> save baseline OR diff vs baseline
└── baseline/     # committed reference PNGs, one per screen, per platform
    ├── android/
    └── ios/
```

Baselines and run output are kept per platform (`visual/baseline/<platform>/`,
`reports/visual/<platform>/`): a screenshot's resolution and system chrome differ
between an iPhone and an Android phone before the app has drawn anything, so one
shared folder would have each platform overwrite the other's reference.

## Workflow

**1. Capture baselines from the prototype.** `APP_TARGET=prototype` installs the
product owners' reference build rather than the build under test — they are two
different applications in `builds/`, so this is an explicit choice, never an
inference from which file is newest (see `builds/README.md`):

```powershell
$env:APP_TARGET="prototype"; $env:VISUAL_MODE="baseline"
.venv\Scripts\python.exe -m pytest -m visual
```

Saves `visual/baseline/<platform>/<screen>.png` for every `check()`. Recapture
whenever the product owners send a new prototype — that is the moment the
reference legitimately moves.

**2. Diff the real build** (the default target, so unset `APP_TARGET`):

```powershell
$env:APP_TARGET="build"; $env:VISUAL_MODE="compare"
.venv\Scripts\python.exe -m pytest -m visual
```

Each screen is captured to `reports/visual/<platform>/`, diffed against the
baseline, and a `<screen>.diff.png` (changes in red) is written. A check fails if
the mismatch exceeds the threshold. With no baseline yet, checks skip.

## Writing a check

In a test with the `visual` fixture, navigate to a screen, then:

```python
result = visual.check("home", mask_regions=[(0, 435, 1080, 2284)])  # mask the feed
if result:                      # None in baseline mode
    assert result.passed, f"home differs by {result.mismatch_pct}"
```

## Notes

- **The news feed changes every load** — mask its region (or compare only the
  header/nav chrome), otherwise the diff always fails on real content.
- Baselines are resolution-specific; capture the baseline and compare on the
  **same device/emulator**, and on the same platform. Cloud devices are the
  easier way to guarantee that: `BROWSERSTACK_DEVICE` pins the screen, and the
  role only swaps which uploaded app is installed, so baseline and diff land on
  identical hardware.

  ```powershell
  $env:MOBILE_PROVIDER="browserstack"
  $env:APP_TARGET="prototype"; $env:VISUAL_MODE="baseline"
  .venv\Scripts\python.exe -m pytest -m visual
  $env:APP_TARGET="build";     $env:VISUAL_MODE="compare"
  .venv\Scripts\python.exe -m pytest -m visual
  ```
- A baseline captured from the *build* rather than the prototype compares the
  build against itself and will always pass. The run banner prints
  `target=build` / `target=prototype` — check it before trusting a green
  visual run.
- For a clean before/after, install fresh each run (`ANDROID_FULL_RESET=true`,
  or `IOS_FULL_RESET=true`).
- Config: `VISUAL_MODE`, `VISUAL_THRESHOLD` (see `.env.example`).
