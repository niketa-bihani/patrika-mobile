# Visual conformance

Diffs the real build's screens against the **prototype** as the UI/UX baseline.
A screenshot is compared to a reference pixel by pixel, ignoring noise below a
per-pixel tolerance and any masked dynamic regions, and passes if the mismatch
stays under `VISUAL_THRESHOLD`.

```
visual/
├── compare.py    # image diff engine (Pillow): mismatch ratio + highlighted diff
├── comparer.py   # VisualComparer: capture -> save baseline OR diff vs baseline
└── baseline/     # committed reference PNGs (one per screen)
```

## Workflow

**1. Capture baselines from the prototype** (prototype is the newest apk in `builds/`):

```powershell
$env:VISUAL_MODE="baseline"
.venv\Scripts\python.exe -m pytest -m visual
```

Saves `visual/baseline/<screen>.png` for every `check()`.

**2. Diff the real build** (fetch it into `builds/`, then):

```powershell
$env:VISUAL_MODE="compare"
.venv\Scripts\python.exe -m pytest -m visual
```

Each screen is captured to `reports/visual/`, diffed against the baseline, and a
`<screen>.diff.png` (changes in red) is written. A check fails if the mismatch
exceeds the threshold. With no baseline yet, checks skip.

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
  **same device/emulator**.
- For a clean before/after, install fresh each run (`ANDROID_FULL_RESET=true`).
- Config: `VISUAL_MODE`, `VISUAL_THRESHOLD` (see `.env.example`).
