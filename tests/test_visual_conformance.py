"""
Visual conformance — the real build's screens vs the prototype baseline.

Workflow:
  1. Capture baselines from the prototype:  VISUAL_MODE=baseline pytest -m visual
  2. Later, diff the real build:            VISUAL_MODE=compare  pytest -m visual

Each check screenshots a screen and compares it to the stored baseline, ignoring
masked dynamic regions (the news feed changes every load — mask it, or compare
only stable chrome). In compare mode with no baseline yet, the check skips.

This starts with the launch screen (build-agnostic). Per-screen checks are added
alongside the app-2.0 screen objects, navigating to each screen before check().
"""

import time

import pytest

# Give the app a moment to settle past the splash before capturing.
SETTLE_SECONDS = 5


@pytest.mark.visual
class TestVisualConformance:
    """Screenshot conformance against the prototype baseline."""

    def test_launch_screen_matches_prototype(self, driver, visual):
        """The launch/home screen matches the prototype within tolerance."""
        time.sleep(SETTLE_SECONDS)

        if not visual.is_baseline and not visual.baseline_exists("launch"):
            pytest.skip("No prototype baseline yet — run once with VISUAL_MODE=baseline")

        result = visual.check("launch")
        if result is None:
            pytest.skip("Baseline captured (VISUAL_MODE=baseline)")

        assert result.passed, (
            f"Launch screen differs from the prototype by {result.mismatch_pct} "
            f"(allowed {result.threshold * 100:.0f}%). Diff image: {result.diff_path}"
        )
