"""
VisualComparer — capture a screen and either store it as the baseline or
compare it against the stored baseline.

Two modes (VISUAL_MODE in .env):
  * baseline — screenshots are saved as the reference (run against the prototype)
  * compare  — screenshots are diffed against the baseline (run against the real
               build); returns a ComparisonResult to assert on
"""

import shutil
from pathlib import Path
from typing import List, Optional

from visual.compare import ComparisonResult, Region, compare_images


class VisualComparer:
    """Drives screenshot capture and comparison for one test session."""

    def __init__(
        self,
        driver,
        mode: str,
        baseline_dir: str,
        output_dir: str,
        threshold: float = 0.02,
    ):
        """
        Args:
            driver: Appium WebDriver
            mode: 'baseline' or 'compare'
            baseline_dir: Where reference images live
            output_dir: Where run screenshots and diffs are written
            threshold: Max mismatch ratio for a pass
        """
        self.driver = driver
        self.mode = mode.lower()
        self.baseline_dir = Path(baseline_dir)
        self.output_dir = Path(output_dir)
        self.threshold = threshold

    @property
    def is_baseline(self) -> bool:
        return self.mode == "baseline"

    def baseline_exists(self, name: str) -> bool:
        """Whether a baseline image has been captured for `name`."""
        return (self.baseline_dir / f"{name}.png").is_file()

    def check(
        self,
        name: str,
        mask_regions: Optional[List[Region]] = None,
        threshold: Optional[float] = None,
    ) -> Optional[ComparisonResult]:
        """
        Capture the current screen as `name`.

        In baseline mode it is saved as the reference and None is returned.
        In compare mode it is diffed against the baseline and a
        ComparisonResult is returned.

        Args:
            name: Screen name, e.g. 'home', 'article', 'login'
            mask_regions: Rectangles to ignore (dynamic content)
            threshold: Per-check override of the session threshold

        Returns:
            None in baseline mode; a ComparisonResult in compare mode

        Raises:
            AssertionError: In compare mode when no baseline exists for `name`
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)
        actual = self.output_dir / f"{name}.png"
        self.driver.get_screenshot_as_file(str(actual))

        baseline = self.baseline_dir / f"{name}.png"
        if self.is_baseline:
            self.baseline_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(actual, baseline)
            return None

        if not baseline.exists():
            raise AssertionError(
                f"No baseline image for {name!r} at {baseline}. "
                "Capture it first with VISUAL_MODE=baseline against the prototype."
            )

        return compare_images(
            baseline_path=str(baseline),
            actual_path=str(actual),
            diff_path=str(self.output_dir / f"{name}.diff.png"),
            mask_regions=mask_regions,
            threshold=threshold if threshold is not None else self.threshold,
        )
