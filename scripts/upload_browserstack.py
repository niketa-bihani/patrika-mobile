#!/usr/bin/env python
"""
Upload a build to BrowserStack App Automate and print its bs://<hash> URL.

By default uploads the app the framework would run (ANDROID_APP_PATH, else the
newest .apk in the build dir). Set the returned URL as BROWSERSTACK_APP in .env,
then run the mobile suite with MOBILE_PROVIDER=browserstack.

    python scripts/upload_browserstack.py
    python scripts/upload_browserstack.py path/to/app.apk

Reads BROWSERSTACK_USERNAME / BROWSERSTACK_ACCESS_KEY from .env.
"""

import base64
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import BrowserStackSettings, resolve_app_path  # noqa: E402


def _multipart(file_path: Path, boundary: str) -> bytes:
    """Build a multipart/form-data body with a single 'file' field."""
    pre = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    post = f"\r\n--{boundary}--\r\n".encode()
    return pre + file_path.read_bytes() + post


def upload(apk: Path, cfg: BrowserStackSettings) -> str:
    """Upload the APK, returning its bs://<hash> app URL."""
    boundary = "----patrikaBrowserStackUpload"
    body = _multipart(apk, boundary)
    token = base64.b64encode(f"{cfg.username}:{cfg.access_key}".encode()).decode()
    req = urllib.request.Request(
        cfg.UPLOAD_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Basic {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    print(f"Uploading {apk.name} ({apk.stat().st_size // (1024 * 1024)} MB) to BrowserStack ...")
    with urllib.request.urlopen(req, timeout=600) as r:
        payload = json.loads(r.read().decode())
    app_url = payload.get("app_url")
    if not app_url:
        raise SystemExit(f"Upload returned no app_url: {payload}")
    return app_url


def main() -> int:
    cfg = BrowserStackSettings.from_env()
    if not cfg.is_configured:
        raise SystemExit("Set BROWSERSTACK_USERNAME and BROWSERSTACK_ACCESS_KEY in .env first.")

    apk = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(resolve_app_path())
    if not apk or not apk.is_file():
        raise SystemExit(f"No APK to upload ({apk}). Put one in the build dir or pass a path.")

    app_url = upload(apk, cfg)
    print(f"\nUploaded. app_url = {app_url}")
    print("Set this in .env:")
    print(f"  BROWSERSTACK_APP={app_url}")
    print("Then run:  MOBILE_PROVIDER=browserstack  pytest  (from the repo root)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
