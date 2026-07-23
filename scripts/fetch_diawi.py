#!/usr/bin/env python
"""
Fetch a build from Diawi into the builds/ folder for the mobile suite to run on.

Diawi's public API is upload-only — there is no "list/download latest" endpoint —
so the unit of automation is a single build's share link. Point this at the link
the developer shared (or a direct .apk URL) and it downloads the APK.

    python scripts/fetch_diawi.py https://i.diawi.com/AbC123
    python scripts/fetch_diawi.py AbC123 --password s3cret
    python scripts/fetch_diawi.py --url https://.../app-release.apk   # direct link

The newest .apk in builds/ is what the suite runs (see ANDROID_BUILD_DIR), so a
fetch followed by `run_all.py` / the mobile suite tests that build.

NOTE: Diawi's Android download page is undocumented and may change. If link
resolution fails, pass the direct .apk URL with --url, or share a real Diawi
link so the resolver can be finalised against it.
"""

import argparse
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILDS = ROOT / "builds"
# A desktop-ish Android UA: Diawi serves the APK path to Android clients.
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"


def _hash_from(link: str) -> str:
    """Extract the Diawi hash from a full link or return the bare hash."""
    m = re.search(r"diawi\.com/(?:[a-z]+/)?([A-Za-z0-9]+)", link)
    return m.group(1) if m else link.strip("/ ").split("/")[-1]


def _get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def resolve_diawi_apk_url(link: str, password: str = "") -> str:
    """
    Best-effort: turn a Diawi link/hash into a direct .apk URL by reading the
    install page and pulling out the first .apk it references.
    """
    build_hash = _hash_from(link)
    page_url = f"https://i.diawi.com/{build_hash}"
    if password:
        page_url += f"?password={urllib.parse.quote(password)}"
    try:
        html = _get(page_url).decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"Could not open Diawi page {page_url}: {exc}")

    # Look for an explicit .apk URL anywhere in the page.
    apk = re.search(r"https?://[^\"'<> ]+\.apk[^\"'<> ]*", html)
    if apk:
        return apk.group(0)
    raise SystemExit(
        f"No .apk URL found on {page_url}. The link may be password-protected, "
        "expired, or Diawi's page format changed. Pass the direct .apk URL with "
        "--url, or share the link so the resolver can be finalised."
    )


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url}\n       ->  {dest}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        read = 0
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
            read += len(chunk)
            if total:
                print(f"\r  {read // 1024} / {total // 1024} KB", end="", flush=True)
    print()
    if dest.stat().st_size < 1024:
        raise SystemExit(f"Downloaded file is suspiciously small ({dest.stat().st_size} bytes).")
    return dest


def main() -> int:
    p = argparse.ArgumentParser(description="Fetch a Diawi build into builds/.")
    p.add_argument("link", nargs="?", help="Diawi share link or hash")
    p.add_argument("--url", help="Direct .apk URL (skips Diawi link resolution)")
    p.add_argument("--password", default="", help="Password for a protected Diawi link")
    p.add_argument("--out", help="Output filename (default: builds/<hash>.apk)")
    args = p.parse_args()

    if not args.link and not args.url:
        p.error("provide a Diawi link/hash, or a direct --url")

    if args.url:
        url = args.url
        name = args.out or Path(urllib.parse.urlparse(url).path).name or "app.apk"
    else:
        url = resolve_diawi_apk_url(args.link, args.password)
        name = args.out or f"{_hash_from(args.link)}.apk"

    if not name.endswith(".apk"):
        name += ".apk"
    dest = download(url, BUILDS / name)
    print(f"\nDone. The mobile suite will run against the newest APK in {BUILDS}.")
    print(f"Saved: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
