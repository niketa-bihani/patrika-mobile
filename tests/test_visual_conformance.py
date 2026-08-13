"""
Visual conformance — screenshot diffs of the app's screens.

Two distinct questions get asked of the same engine, and they are worth keeping
apart because only one of them needs the product owners:

* **Design conformance** — does this build match the prototype? Capture the
  baseline with `APP_TARGET=prototype`, diff it with `APP_TARGET=build`. Both
  runs must be the same platform on the same device: the comparison is
  pixel-based, so an Android prototype screenshot (1080x2400) and an iPhone's
  (1170x2532) differ in aspect before either app has drawn anything.
* **Visual regression** — has the UI moved since the last build? Capture the
  baseline from the build itself, diff the next one against it. This needs no
  prototype at all, which is what makes it available on iOS today.

Workflow either way:

    $env:VISUAL_MODE="baseline"   # capture -> visual/baseline/<platform>/<screen>.png
    $env:VISUAL_MODE="compare"    # diff    -> reports/visual/<platform>/<screen>.diff.png

Screen order matters. The driver is session-scoped and onboarding happens once
per install, so the welcome screen is only capturable while it is still up —
hence it comes first here and skips cleanly once it has been dismissed, rather
than silently photographing whatever replaced it.
"""

import time

import pytest

from screens.welcome_screen import WelcomeScreen

# Give the app a moment to settle past the splash before capturing.
SETTLE_SECONDS = 5

# The news feed renders today's stories, so it changes on every load and would
# dominate any diff. Masking the band between the section tabs and the bottom
# bar leaves the chrome — header, tabs, nav — which is what actually encodes the
# design. Fractions, not pixels, so one figure serves both platforms.
FEED_BAND = (0.0, 0.22, 1.0, 0.90)


@pytest.mark.visual
class TestVisualConformance:
    """Screenshot conformance for the app's stable chrome."""

    def test_welcome_screen(self, driver, visual):
        """
        The first-run welcome screen matches its reference.

        Fully static — no feed, no timestamps — so it is compared unmasked and
        is the most trustworthy check here.
        """
        time.sleep(SETTLE_SECONDS)

        welcome = WelcomeScreen(driver)
        if not welcome.is_showing(timeout=10):
            pytest.skip("Onboarding already dismissed — nothing to capture")

        if not visual.is_baseline and not visual.baseline_exists("welcome"):
            pytest.skip("No welcome baseline yet — run once with VISUAL_MODE=baseline")

        result = visual.check("welcome")
        if result is None:
            pytest.skip("Baseline captured (VISUAL_MODE=baseline)")

        assert result.passed, (
            f"Welcome screen differs by {result.mismatch_pct} "
            f"(allowed {result.threshold * 100:.0f}%). Diff: {result.diff_path}"
        )

    def test_home_screen_chrome(self, home_screen, visual):
        """
        The home screen's chrome matches its reference, ignoring the live feed.

        Takes `home_screen`, so onboarding is cleared and the feed has loaded
        before anything is captured — a screenshot taken mid-load would diff
        against a spinner.
        """
        if not visual.is_baseline and not visual.baseline_exists("home"):
            pytest.skip("No home baseline yet — run once with VISUAL_MODE=baseline")

        result = visual.check("home", mask_fractions=[FEED_BAND])
        if result is None:
            pytest.skip("Baseline captured (VISUAL_MODE=baseline)")

        assert result.passed, (
            f"Home chrome differs by {result.mismatch_pct} "
            f"(allowed {result.threshold * 100:.0f}%). Diff: {result.diff_path}"
        )
