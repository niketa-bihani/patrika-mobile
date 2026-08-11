#!/usr/bin/env python
"""
Upload a build to BrowserStack App Automate and print its bs://<hash> URL.

By default uploads the app the framework would run on the configured platform:
the newest .apk in the build dir for Android, the newest .ipa for iOS. Set the
returned URL as the printed variable in .env, then run the mobile suite with
MOBILE_PROVIDER=browserstack.

    python scripts/upload_browserstack.py                    # MOBILE_PLATFORM's build
    python scripts/upload_browserstack.py --platform ios     # the iOS build
    python scripts/upload_browserstack.py builds/PatrikaNews.ipa

Android and iOS are separate uploads held in separate variables
(BROWSERSTACK_APP / BROWSERSTACK_APP_IOS), so both platforms stay runnable from
one .env.

Reads BROWSERSTACK_USERNAME / BROWSERSTACK_ACCESS_KEY from .env.
"""

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from config.settings import (  # noqa: E402
    IOS,
    PROTOTYPE,
    BrowserStackSettings,
    get_app_target,
    get_platform,
    ipa_metadata,
    resolve_build_path,
    resolve_prototype_path,
)


def _multipart(file_path: Path, boundary: str) -> bytes:
    """Build a multipart/form-data body with a single 'file' field."""
    pre = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    post = f"\r\n--{boundary}--\r\n".encode()
    return pre + file_path.read_bytes() + post


def upload(build: Path, cfg: BrowserStackSettings) -> str:
    """Upload the build, returning its bs://<hash> app URL."""
    boundary = "----patrikaBrowserStackUpload"
    body = _multipart(build, boundary)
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
    size_mb = build.stat().st_size // (1024 * 1024)
    print(f"Uploading {build.name} ({size_mb} MB) to BrowserStack ...")
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            payload = json.loads(r.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")[:500]
        if exc.code == 401:
            raise SystemExit("BrowserStack rejected the credentials (401). Check .env.")
        raise SystemExit(f"Upload failed ({exc.code}): {detail}")
    app_url = payload.get("app_url")
    if not app_url:
        raise SystemExit(f"Upload returned no app_url: {payload}")
    return app_url


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload a build to BrowserStack App Automate.")
    parser.add_argument("path", nargs="?", help="Build to upload (default: the platform's build)")
    parser.add_argument("--platform", choices=["android", "ios"],
                        help="Which platform's build to upload (default: MOBILE_PLATFORM)")
    parser.add_argument("--target", choices=["build", "prototype"],
                        help="Which app role to upload (default: APP_TARGET). The prototype "
                             "goes in its own variable so both stay available on the account.")
    args = parser.parse_args()

    platform = args.platform or get_platform()
    role = args.target or get_app_target()
    cfg = BrowserStackSettings.from_env(platform, role)
    if not cfg.is_configured:
        raise SystemExit("Set BROWSERSTACK_USERNAME and BROWSERSTACK_ACCESS_KEY in .env first.")

    resolver = resolve_prototype_path if role == PROTOTYPE else resolve_build_path
    build = Path(args.path) if args.path else Path(resolver(platform))
    # A .app bundle is a directory, so exists() rather than is_file(); the
    # uploader below needs a single file, which is what an .ipa/.apk is.
    if not str(build) or not build.is_file():
        wanted = ".ipa" if platform == IOS else ".apk"
        where = "builds/prototype/" if role == PROTOTYPE else "builds/"
        raise SystemExit(
            f"No {platform} {role} to upload ({build}). Put a {wanted} in {where} or pass a path."
        )

    if build.suffix.lower() == ".ipa":
        meta = ipa_metadata(str(build))
        if meta:
            print(f"{meta.get('name')} {meta.get('version')} ({meta.get('build')}) "
                  f"— {meta.get('bundle_id')}, min iOS {meta.get('min_os')}")

    app_url = upload(build, cfg)
    print(f"\nUploaded. app_url = {app_url}")
    print("Set this in .env:")
    print(f"  {cfg.app_env_var}={app_url}")
    print(f"Then run:  MOBILE_PLATFORM={platform}  APP_TARGET={role}  "
          f"MOBILE_PROVIDER=browserstack  pytest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
