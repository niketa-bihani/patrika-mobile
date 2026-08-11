# builds/

Every app the mobile suite can install lives here — dropped in by hand today,
fetched by `scripts/fetch_diawi.py` once the Diawi integration lands.

## Two roles, not one pile

The folder holds two *different applications*, and the framework must never
guess between them:

| Role | What it is | Used for | Identifier today |
| --- | --- | --- | --- |
| **build** | the release/dev build from the developers | functional tests, visual compare | `com.vserv.rajasthanpatrika` (Android), `com.patrika.mobileapp` (iOS) |
| **prototype** | the product owners' UI/UX reference, replaced whenever a new one arrives | capturing the visual baselines | `com.nivesh.patrikanews` |

They cannot be told apart by date — the prototype is replaced regularly, so the
newest file here is sometimes the build and sometimes the reference. Picking
"the newest" would silently point the whole functional suite at the prototype
the day a new one arrives. So **location decides**:

```
builds/
├── app-release-5Aug-Sprint-1.apk        # Android build under test
├── app-release-10Aug-Sprint-1.ipa       # iOS build under test
└── prototype/
    └── Patrika app 2.0 prototype.apk    # the UI/UX reference
```

- Anything in **`builds/prototype/`** is the prototype, **whatever it is
  called** — so the next reference build needs no particular filename and no
  config change.
- A loose file here whose name contains **`prototype`** is also treated as one,
  which keeps an older layout working.
- Everything else is a build under test. Among those the **newest** for the
  platform wins, so a new sprint build takes over automatically.

## Which one a run installs

`MOBILE_PLATFORM` picks the platform (`.apk` vs `.ipa`); `APP_TARGET` picks the
role, and defaults to the build:

```powershell
.venv\Scripts\python.exe -m pytest                       # the build under test

$env:APP_TARGET="prototype"; $env:VISUAL_MODE="baseline" # capture the reference
.venv\Scripts\python.exe -m pytest -m visual
```

Every run prints what it resolved, so a wrong target is obvious immediately:

```
📱 android · local device · target=build
   app-release-5Aug-Sprint-1.apk → com.vserv.rajasthanpatrika
```

## Where the identifiers come from

Each build identifies itself, so a dev/staging id needs no config change:

| Platform | Read from | Gives |
| --- | --- | --- |
| Android | the APK manifest, via `aapt` | package + launch activity |
| iOS | `Payload/<App>.app/Info.plist` inside the `.ipa` | bundle id, version, minimum OS |

The iOS build here is Patrika News 2.2.0 (70), minimum iOS 15.1, signed for
**real hardware** (`CFBundleSupportedPlatforms: iPhoneOS`) — it will not install
on a simulator.

## Getting builds in

```powershell
# manual: copy the file in (today's workflow)

# Diawi, once the developers wire it up — handles .apk and .ipa alike:
..\.venv\Scripts\python.exe scripts\fetch_diawi.py <diawi-link> [--password <pw>]

# cloud devices: upload either build to BrowserStack
..\.venv\Scripts\python.exe scripts\upload_browserstack.py --platform ios
```

Binaries here are gitignored — only this README is tracked.
