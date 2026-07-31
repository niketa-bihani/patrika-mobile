#!/usr/bin/env python
"""
List the BrowserStack App Automate devices available to this account.

Device names must match BrowserStack's catalogue exactly, so print the live list
rather than guessing, then copy a name into BROWSERSTACK_DEVICE (and its version
into BROWSERSTACK_OS_VERSION).

    python scripts/browserstack_devices.py                 # both platforms
    python scripts/browserstack_devices.py --platform ios
    python scripts/browserstack_devices.py --search pixel
    python scripts/browserstack_devices.py --os-version 15.0
    python scripts/browserstack_devices.py --json          # raw API payload

Reads BROWSERSTACK_USERNAME / BROWSERSTACK_ACCESS_KEY from .env.
"""

import argparse
import base64
import json
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import BrowserStackSettings  # noqa: E402


def fetch(cfg: BrowserStackSettings) -> list:
    """Fetch the account's device catalogue from the App Automate API."""
    token = base64.b64encode(f"{cfg.username}:{cfg.access_key}".encode()).decode()
    req = urllib.request.Request(
        cfg.DEVICES_URL, headers={"Authorization": f"Basic {token}"}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            raise SystemExit("BrowserStack rejected the credentials (401). Check .env.")
        raise SystemExit(f"Could not fetch the device list: {exc}")


def _version_key(version: str) -> tuple:
    """Sort '9.0' < '10.0' numerically, keeping '27 Beta' style suffixes last."""
    match = re.match(r"([\d.]+)", version)
    return (float(match.group(1)) if match else 0.0, version)


def show(devices: list, platform: str) -> int:
    """Print one platform's devices, newest OS first. Returns the row count."""
    rows = [d for d in devices if d.get("os") == platform]
    if not rows:
        return 0

    by_device = defaultdict(set)
    for row in rows:
        by_device[row["device"]].add(row["os_version"])

    # ASCII only: the Windows console encoding mangles dashes.
    print(f"\n{platform.upper()} - {len(by_device)} devices, {len(rows)} device+OS combos")
    print("-" * 62)
    order = sorted(
        by_device.items(),
        key=lambda kv: (max(_version_key(v) for v in kv[1]), kv[0]),
        reverse=True,
    )
    for device, versions in order:
        listed = ", ".join(sorted(versions, key=_version_key))
        print(f"  {device:<30} {listed}")
    return len(rows)


def main() -> int:
    p = argparse.ArgumentParser(description="List BrowserStack App Automate devices.")
    p.add_argument("--platform", choices=["android", "ios"], help="One platform only")
    p.add_argument("--search", help="Substring match on the device name")
    p.add_argument("--os-version", help="Only devices offering this OS version")
    p.add_argument("--json", action="store_true", help="Print the raw API payload")
    args = p.parse_args()

    cfg = BrowserStackSettings.from_env()
    if not cfg.is_configured:
        raise SystemExit("Set BROWSERSTACK_USERNAME and BROWSERSTACK_ACCESS_KEY in .env first.")

    devices = fetch(cfg)
    if args.search:
        needle = args.search.lower()
        devices = [d for d in devices if needle in d.get("device", "").lower()]
    if args.os_version:
        devices = [d for d in devices if d.get("os_version") == args.os_version]

    if args.json:
        print(json.dumps(devices, indent=2))
        return 0

    platforms = [args.platform] if args.platform else ["android", "ios"]
    total = sum(show(devices, platform) for platform in platforms)
    if not total:
        print("No devices matched.")
        return 1

    print("\nUse a name verbatim:")
    print('  $env:BROWSERSTACK_DEVICE="Google Pixel 9"; $env:BROWSERSTACK_OS_VERSION="15.0"')
    return 0


if __name__ == "__main__":
    sys.exit(main())
