"""
Screenshot comparison for UI/UX conformance.

Diffs an actual screenshot against a baseline pixel by pixel and reports the
fraction that differs, ignoring noise below a per-pixel tolerance. Regions that
are expected to change (a news feed, timestamps, ads) can be masked so only the
stable UI chrome is compared.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageChops, ImageDraw

# A rectangle to ignore, in pixels: (left, top, right, bottom).
Region = Tuple[int, int, int, int]


@dataclass
class ComparisonResult:
    """Outcome of one screenshot comparison."""

    name: str
    passed: bool
    mismatch_ratio: float
    threshold: float
    diff_path: Optional[str]
    baseline_size: Tuple[int, int]
    actual_size: Tuple[int, int]
    note: str = ""

    @property
    def mismatch_pct(self) -> str:
        return f"{self.mismatch_ratio * 100:.2f}%"


def _mask(img: Image.Image, regions: Optional[List[Region]]) -> Image.Image:
    """Black out the given regions so they don't count toward the diff."""
    if regions:
        draw = ImageDraw.Draw(img)
        for r in regions:
            draw.rectangle(r, fill=(0, 0, 0))
    return img


def compare_images(
    baseline_path: str,
    actual_path: str,
    diff_path: Optional[str] = None,
    mask_regions: Optional[List[Region]] = None,
    threshold: float = 0.02,
    per_pixel_tolerance: int = 20,
) -> ComparisonResult:
    """
    Compare an actual screenshot against a baseline.

    Args:
        baseline_path: The reference image (captured from the prototype)
        actual_path: The image under test (from the real build)
        diff_path: Where to write a highlighted diff image; skipped if None
        mask_regions: Rectangles to ignore (dynamic content)
        threshold: Max allowed mismatch ratio for a pass (0.02 = 2%)
        per_pixel_tolerance: Per-channel difference below which a pixel counts
            as unchanged (absorbs anti-aliasing / compression noise)

    Returns:
        ComparisonResult
    """
    base = Image.open(baseline_path).convert("RGB")
    actual = Image.open(actual_path).convert("RGB")
    name = Path(actual_path).stem

    note = ""
    if actual.size != base.size:
        note = f"size differs (baseline {base.size}, actual {actual.size}); actual resized"
        actual_cmp = actual.resize(base.size)
    else:
        actual_cmp = actual

    b = _mask(base.copy(), mask_regions)
    a = _mask(actual_cmp.copy(), mask_regions)

    # Grayscale magnitude of the per-pixel difference, then threshold it.
    diff = ImageChops.difference(a, b).convert("L")
    changed_mask = diff.point(lambda p: 255 if p > per_pixel_tolerance else 0)

    changed = changed_mask.histogram()[255]
    total = base.size[0] * base.size[1]
    ratio = (changed / total) if total else 0.0

    out_path = None
    if diff_path:
        # Highlight changed pixels in red over the actual image.
        red = Image.new("RGB", base.size, (220, 20, 60))
        highlight = Image.composite(red, actual_cmp, changed_mask)
        Path(diff_path).parent.mkdir(parents=True, exist_ok=True)
        highlight.save(diff_path)
        out_path = str(diff_path)

    return ComparisonResult(
        name=name,
        passed=ratio <= threshold,
        mismatch_ratio=ratio,
        threshold=threshold,
        diff_path=out_path,
        baseline_size=base.size,
        actual_size=actual.size,
        note=note,
    )
