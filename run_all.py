#!/usr/bin/env python
"""
Unified test runner for the three-layer Patrika framework.

Runs each layer's suite in its own directory so every per-layer report is
produced exactly as it is when run by hand — this runner does not replace or
alter that. It then rolls the three results into one dashboard at
`reports/index.html`, linking each layer's own HTML report.

    .venv\\Scripts\\python.exe run_all.py                # run all three layers
    .venv\\Scripts\\python.exe run_all.py --only api web  # a subset
    .venv\\Scripts\\python.exe run_all.py --open          # open the dashboard after
    .venv\\Scripts\\python.exe run_all.py -- -m smoke     # pass args to each pytest

The mobile layer can run once per platform, giving the dashboard an Android card
and an iOS card for the two builds of the same app:

    .venv\\Scripts\\python.exe run_all.py --mobile-platform android ios

Counts come from a JUnit XML written per run via a command-line `--junitxml`
(never persisted in any pytest.ini), so the existing HTML reports are untouched.
"""

import argparse
import html
import os
import subprocess
import sys
import time
import webbrowser
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv

# The layer descriptions below read MOBILE_PLATFORM/MOBILE_PROVIDER, which live
# in the root .env like every other setting. Shell values still win.
load_dotenv()

ROOT = Path(__file__).resolve().parent
INDEX_PATH = ROOT / "reports" / "index.html"


def _mobile_layer(platform: str) -> Dict:
    """
    Describe one mobile run: which platform, and where its artefacts land.

    The mobile layer is the only one that can run twice in a dashboard — the
    Android APK and the iOS IPA are two builds of one product, and comparing
    their results side by side is the point of testing both.
    """
    engine = "XCUITest" if platform == "ios" else "uiautomator2"
    provider = (os.getenv("MOBILE_PROVIDER") or "local").strip().lower()
    where = " · BrowserStack" if provider == "browserstack" else " · local device"
    return {
        "key": "mobile",
        "name": f"Mobile ({'iOS' if platform == 'ios' else 'Android'})",
        "tool": f"Appium · {engine}{where}",
        "cwd": ROOT,
        # Matches the per-platform name conftest.py gives the report.
        "report": ROOT / "reports" / f"mobile-report-{platform}.html",
        "junit": ROOT / "reports" / f"junit-{platform}.xml",
        "env": {"MOBILE_PLATFORM": platform},
    }


# The non-mobile layers: where each runs, and where its own HTML report lands.
LAYERS: List[Dict] = [
    {
        "key": "web",
        "name": "Web",
        "tool": "Playwright (async)",
        "cwd": ROOT / "patrika-web",
        "report": ROOT / "patrika-web" / "reports" / "pytest-report.html",
        "junit": ROOT / "patrika-web" / "reports" / "junit.xml",
    },
    {
        "key": "api",
        "name": "API",
        "tool": "Playwright APIRequestContext · GraphQL",
        "cwd": ROOT / "patrika-api",
        "report": ROOT / "patrika-api" / "reports" / "api-report.html",
        "junit": ROOT / "patrika-api" / "reports" / "api-report.junit.xml",
    },
]


@dataclass
class Result:
    """Outcome of one layer's run."""

    key: str
    name: str
    tool: str
    report: Path
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    duration: float = 0.0
    returncode: Optional[int] = None
    status: str = "not run"  # passed | failed | skipped | no tests | error
    note: str = ""

    @property
    def total(self) -> int:
        return self.passed + self.failed + self.skipped + self.errors


def _parse_junit(path: Path) -> Optional[Dict[str, int]]:
    """Read totals from a JUnit XML file, or None when it is missing/unreadable."""
    if not path.is_file():
        return None
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return None
    # The root is <testsuites> (with nested <testsuite>) or a bare <testsuite>.
    suites = root.findall("testsuite") if root.tag == "testsuites" else [root]
    tests = failures = errors = skipped = 0
    for s in suites:
        tests += int(s.get("tests", 0))
        failures += int(s.get("failures", 0))
        errors += int(s.get("errors", 0))
        skipped += int(s.get("skipped", 0))
    return {
        "passed": tests - failures - errors - skipped,
        "failed": failures,
        "errors": errors,
        "skipped": skipped,
    }


def run_layer(layer: Dict, extra_args: List[str]) -> Result:
    """Run one layer's pytest and capture its result."""
    res = Result(key=layer["key"], name=layer["name"], tool=layer["tool"], report=layer["report"])
    junit: Path = layer["junit"]
    junit.parent.mkdir(parents=True, exist_ok=True)
    if junit.exists():
        junit.unlink()  # avoid reading a stale file if this run bails early

    cmd = [sys.executable, "-m", "pytest", f"--junitxml={junit}", *extra_args]
    print(f"\n{'=' * 70}\n▶ {layer['name']} layer  ({layer['tool']})\n  {' '.join(cmd)}\n{'=' * 70}",
          flush=True)  # flush so this header precedes the child's inherited stdout

    # A layer may pin part of its environment (the mobile layer pins the
    # platform, so both can run in one dashboard from one .env).
    env = None
    if layer.get("env"):
        env = {**os.environ, **layer["env"]}

    start = time.perf_counter()
    completed = subprocess.run(cmd, cwd=layer["cwd"], env=env)
    res.duration = time.perf_counter() - start
    res.returncode = completed.returncode

    counts = _parse_junit(junit)
    if counts is not None:
        res.passed, res.failed = counts["passed"], counts["failed"]
        res.skipped, res.errors = counts["skipped"], counts["errors"]

    # Pytest exit codes: 0 ok, 1 failures, 2 interrupted, 3 internal, 4 usage, 5 no tests.
    if res.returncode == 5:
        res.status, res.note = "no tests", "No tests were collected."
    elif counts is None:
        res.status = "error"
        res.note = f"pytest exited {res.returncode} without producing a report."
    elif res.failed or res.errors:
        res.status = "failed"
    elif res.total and res.skipped == res.total:
        res.status = "skipped"
        res.note = "Every test skipped (missing prerequisite — e.g. no device, or unconfigured)."
    else:
        res.status = "passed"
    return res


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
_STATUS_STYLE = {
    "passed": ("#1a7f37", "PASSED"),
    "failed": ("#cf222e", "FAILED"),
    "skipped": ("#9a6700", "SKIPPED"),
    "no tests": ("#57606a", "NO TESTS"),
    "error": ("#cf222e", "ERROR"),
    "not run": ("#57606a", "NOT RUN"),
}


def _card(res: Result) -> str:
    colour, label = _STATUS_STYLE.get(res.status, ("#57606a", res.status.upper()))
    link = ""
    if res.report.is_file():
        rel = os.path.relpath(res.report, INDEX_PATH.parent).replace(os.sep, "/")
        link = f'<a class="report-link" href="{html.escape(rel)}">Open full report →</a>'
    else:
        link = '<span class="report-link muted">no report file</span>'
    note = f'<p class="note">{html.escape(res.note)}</p>' if res.note else ""
    return f"""
    <section class="card">
      <div class="card-head">
        <div>
          <h2>{html.escape(res.name)}</h2>
          <p class="tool">{html.escape(res.tool)}</p>
        </div>
        <span class="badge" style="background:{colour}">{label}</span>
      </div>
      <div class="metrics">
        <div class="metric"><span class="num pass">{res.passed}</span><span class="lbl">passed</span></div>
        <div class="metric"><span class="num fail">{res.failed + res.errors}</span><span class="lbl">failed</span></div>
        <div class="metric"><span class="num skip">{res.skipped}</span><span class="lbl">skipped</span></div>
        <div class="metric"><span class="num">{res.duration:.1f}s</span><span class="lbl">duration</span></div>
      </div>
      {note}
      {link}
    </section>"""


def write_dashboard(results: List[Result], started_at: str, total_duration: float) -> None:
    passed = sum(r.passed for r in results)
    failed = sum(r.failed + r.errors for r in results)
    skipped = sum(r.skipped for r in results)
    overall = "failed" if failed else ("passed" if passed else "skipped")
    ocolour, olabel = _STATUS_STYLE[overall]

    cards = "\n".join(_card(r) for r in results)
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Patrika Framework — Test Summary</title>
<style>
  :root {{
    --bg:#f6f8fa; --card:#ffffff; --ink:#1f2328; --muted:#57606a; --line:#d0d7de;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{ --bg:#0d1117; --card:#161b22; --ink:#e6edf3; --muted:#8b949e; --line:#30363d; }}
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
    font:14px/1.5 "Segoe UI", system-ui, sans-serif; padding:32px 20px; }}
  .wrap {{ max-width:920px; margin:0 auto; }}
  header {{ border-left:6px solid #c8102e; padding-left:16px; margin-bottom:24px; }}
  h1 {{ margin:0 0 4px; font-size:24px; }}
  .sub {{ color:var(--muted); font-size:13px; }}
  .overall {{ display:flex; align-items:center; gap:16px; background:var(--card);
    border:1px solid var(--line); border-radius:12px; padding:18px 22px; margin-bottom:20px; }}
  .overall .badge {{ font-size:15px; padding:6px 14px; }}
  .overall .tallies {{ color:var(--muted); }}
  .overall .tallies b {{ color:var(--ink); }}
  .grid {{ display:grid; grid-template-columns:1fr; gap:16px; }}
  @media (min-width:720px) {{ .grid {{ grid-template-columns:1fr 1fr 1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:18px; }}
  .card-head {{ display:flex; justify-content:space-between; align-items:flex-start; gap:10px; }}
  .card h2 {{ margin:0; font-size:17px; }}
  .tool {{ margin:2px 0 0; color:var(--muted); font-size:12px; }}
  .badge {{ color:#fff; font-weight:700; font-size:11px; letter-spacing:.4px;
    padding:4px 10px; border-radius:999px; white-space:nowrap; }}
  .metrics {{ display:flex; gap:14px; margin:16px 0 6px; }}
  .metric {{ display:flex; flex-direction:column; }}
  .num {{ font-size:22px; font-weight:700; }}
  .num.pass {{ color:#1a7f37; }} .num.fail {{ color:#cf222e; }} .num.skip {{ color:#9a6700; }}
  .lbl {{ font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:.3px; }}
  .note {{ color:var(--muted); font-size:12px; margin:8px 0 0; }}
  .report-link {{ display:inline-block; margin-top:12px; font-size:13px; color:#0969da; text-decoration:none; }}
  .report-link:hover {{ text-decoration:underline; }}
  .report-link.muted {{ color:var(--muted); }}
  footer {{ margin-top:26px; color:var(--muted); font-size:12px; text-align:center; }}
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>Patrika Automation — Test Summary</h1>
      <div class="sub">Mobile · Web · API &nbsp;|&nbsp; run {html.escape(started_at)} &nbsp;|&nbsp; {total_duration:.1f}s total</div>
    </header>

    <div class="overall">
      <span class="badge" style="background:{ocolour}">{olabel}</span>
      <div class="tallies">
        <b>{passed}</b> passed &nbsp;·&nbsp; <b>{failed}</b> failed &nbsp;·&nbsp; <b>{skipped}</b> skipped
        &nbsp; across {len(results)} layers
      </div>
    </div>

    <div class="grid">
      {cards}
    </div>

    <footer>
      Each card links to that layer's own self-contained pytest-html report.
      Generated by <code>run_all.py</code>.
    </footer>
  </div>
</body>
</html>"""
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(page, encoding="utf-8")


# --------------------------------------------------------------------------- #
def main() -> int:
    parser = argparse.ArgumentParser(description="Run all framework layers and build a combined report.")
    parser.add_argument("--only", nargs="+", choices=["mobile", "web", "api"],
                        help="Run only these layers (default: all).")
    parser.add_argument("--mobile-platform", nargs="+", choices=["android", "ios"],
                        help="Which mobile platform(s) to run (default: MOBILE_PLATFORM from .env). "
                             "Give both to put an Android and an iOS card on one dashboard.")
    parser.add_argument("--open", action="store_true", help="Open the dashboard when done.")
    parser.add_argument("pytest_args", nargs="*",
                        help="Extra args passed to each pytest (put them after `--`).")
    args = parser.parse_args()

    platforms = args.mobile_platform or [
        (os.getenv("MOBILE_PLATFORM") or "android").strip().lower()
    ]
    all_layers = [_mobile_layer(p) for p in platforms] + LAYERS
    selected = [l for l in all_layers if not args.only or l["key"] in args.only]
    started_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    overall_start = time.perf_counter()
    results = [run_layer(layer, args.pytest_args) for layer in selected]
    total_duration = time.perf_counter() - overall_start

    write_dashboard(results, started_at, total_duration)

    # Terminal summary.
    print(f"\n{'=' * 70}\nSUMMARY\n{'=' * 70}")
    for r in results:
        print(f"  {r.name:<7} {r.status.upper():<9} "
              f"passed={r.passed} failed={r.failed + r.errors} skipped={r.skipped}  ({r.duration:.1f}s)")
    print(f"\n  Dashboard: {INDEX_PATH}")

    if args.open:
        webbrowser.open(INDEX_PATH.as_uri())

    # Non-zero exit if any layer had failures/errors, so CI can gate on it.
    return 1 if any(r.failed or r.errors for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
