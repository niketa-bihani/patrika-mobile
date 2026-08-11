# Patrika Automation Framework

Three automation layers, one repo, one configuration file.

| Layer | Tool | Target | Lives in |
| --- | --- | --- | --- |
| Mobile | Appium (sync) | Patrika Hindi News app (Android/iOS) | repo root |
| Web | Playwright (async) | www.patrika.com | `patrika-web/` |
| API | Playwright APIRequestContext (async) | Patrika GraphQL/REST backend | `patrika-api/` |

Every layer reads the **same root `.env`** through the shared `config/` package —
there is no per-layer `.env`, `requirements.txt`, or `.gitignore`. The screen
objects in `screens/` deliberately mirror the method names of the page objects
in `patrika-web/pages/`, so a test reads the same whether it drives the site or
the app.

```
patrika-mobile/
├── config/            # settings + Appium capability builders — shared by ALL layers
├── core/              # Appium server lifecycle + driver factory
├── screens/           # mobile screen objects (BaseScreen, HomeScreen)
├── tests/             # mobile tests
├── visual/            # screenshot conformance — real build vs prototype baseline
├── conftest.py        # mobile fixtures: device guard, server, driver, screenshots
├── pytest.ini         # mobile pytest config (testpaths = tests)
├── requirements.txt   # dependencies for ALL layers
├── .env               # single source of config for ALL layers (gitignored)
├── patrika-web/       # Playwright web suite — own conftest/pytest.ini, shared config/.env
└── patrika-api/       # Playwright API suite  — own conftest/pytest.ini, shared config/.env
```

Each nested layer keeps only its own `conftest.py`, `pytest.ini`, and test code;
everything else (settings, dependencies, ignore rules) lives once at the root.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env       # then edit
npm install -g appium
appium driver install uiautomator2
```

Android also needs a JDK and the Android SDK platform-tools. `config/settings.py`
discovers Android Studio's bundled JDK and the default SDK location itself, so
`JAVA_HOME`/`ANDROID_HOME` usually need no manual setup.

For iOS add the XCUITest driver (`appium driver install xcuitest`). Driving an
iPhone **locally** additionally needs macOS and Xcode — Appium builds
WebDriverAgent with it — so from Windows the iOS suite runs on cloud devices
instead; see [iOS](#ios) below.

## Running

Mobile — from the repo root, with a device attached (`adb devices`):

```powershell
.venv\Scripts\python.exe -m pytest                 # whole mobile suite
.venv\Scripts\python.exe -m pytest -m smoke        # launch/feed smoke only
.venv\Scripts\python.exe -m pytest -m "not slow"
```

### Switching platform

**Android is the default.** `MOBILE_PLATFORM` is the only switch, and every
fallback in the framework lands on Android: unset it, misspell it, or set it to
anything but `ios` and you get an Android run (`config/settings.py::get_platform`).

Set it in one of three places, highest precedence first:

| Where | Scope | How |
| --- | --- | --- |
| Shell variable | One session | `$env:MOBILE_PLATFORM="ios"` |
| `.env` (line 6) | Everything, until changed | `MOBILE_PLATFORM=ios` |
| `run_all.py` flag | That run's mobile layer | `run_all.py --mobile-platform ios` |

A shell variable beats `.env` — `load_dotenv()` never overwrites what the
environment already holds — so a one-off iOS run needs no file edit.

That single value is the whole switch; **nothing else is platform-specific by
hand.** Everything below derives from it:

| Derived | Android | iOS |
| --- | --- | --- |
| Build picked from `builds/` | newest `.apk` | newest `.ipa`/`.app` |
| App id | package, from the APK manifest | bundle id, from the IPA's `Info.plist` |
| Capabilities | `UiAutomator2Options` | `XCUITestOptions` (local and cloud) |
| Locators | `platform_locator(android=…)` | `platform_locator(ios=…)` |
| Label attribute | `content-desc` | `name` / `label` |
| Device guard | `adb devices` | macOS check, then `xcrun xctrace` |
| BrowserStack vars | `BROWSERSTACK_APP`, `_DEVICE`, `_OS_VERSION` | the same names `+ _IOS` |
| Report / screenshots / baselines | `…-android…` | `…-ios…` |
| `@pytest.mark.android` / `.ios` | ios tests skip | android tests skip |

Two extras apply to **iOS only**, and they are environment facts rather than
platform switches — from Windows there is no local iOS path at all:

```powershell
$env:MOBILE_PROVIDER="browserstack"     # local iOS needs macOS + Xcode
# and BROWSERSTACK_APP_IOS must hold an uploaded build (one-time)
```

**On cloud devices (BrowserStack App Automate)** — no local device needed. Set
`BROWSERSTACK_USERNAME`/`BROWSERSTACK_ACCESS_KEY` in `.env`, upload the build,
then run with the cloud provider:

```powershell
.venv\Scripts\python.exe scripts\upload_browserstack.py    # -> prints bs://<hash>
# put that in .env as BROWSERSTACK_APP, pick BROWSERSTACK_DEVICE/OS_VERSION, then:
$env:MOBILE_PROVIDER="browserstack"; .venv\Scripts\python.exe -m pytest
```

The framework connects straight to BrowserStack's hub (no local Appium server),
runs the same tests, and the session appears in your App Automate dashboard.
`MOBILE_PROVIDER=local` (default) keeps everything on a connected device.

`BROWSERSTACK_DEVICE` and `BROWSERSTACK_OS_VERSION` together select the cloud
device, and the name must match BrowserStack's catalogue **exactly** — an
unknown name fails at session creation, not at collection. List what the account
offers, then override either one per run without editing `.env` (a shell
variable beats the file):

```powershell
.venv\Scripts\python.exe scripts\browserstack_devices.py --platform android
.venv\Scripts\python.exe scripts\browserstack_devices.py --search pixel

$env:BROWSERSTACK_DEVICE="Samsung Galaxy S25"; $env:BROWSERSTACK_OS_VERSION="15.0"
.venv\Scripts\python.exe -m pytest -m smoke
```

The app, device and OS version are **per platform** — `BROWSERSTACK_APP` /
`BROWSERSTACK_DEVICE` / `BROWSERSTACK_OS_VERSION` for Android, the same names
with an `_IOS` suffix for iOS — because the `.apk` and the `.ipa` are separate
uploads running on different hardware. Credentials and the project/build names
are shared, so both platforms' sessions group under one build in the dashboard.

The **app** also varies by [`APP_TARGET`](#builds-prototype-vs-build-under-test),
so the role means the same thing in the cloud as locally: `APP_TARGET=prototype`
installs `BROWSERSTACK_APP_PROTOTYPE`. Upload each role once —

```powershell
.venv\Scripts\python.exe scripts\upload_browserstack.py --platform android --target prototype
```

— and note the device deliberately does *not* vary by role, so a baseline
captured from the prototype and the diff taken from the build land on the same
screen. That makes cloud the more reliable place to capture visual baselines.

A cloud session gets the same behavioural capabilities as a local one
(`autoAcceptAlerts`, `autoGrantPermissions`, reset flags, launch timeouts) — a
cloud device is still a real device that shows the same permission dialogs.

### iOS

The iOS build is `builds/PatrikaNews.ipa` (`com.patrika.mobileapp`, min iOS
15.1). It is the same React Native codebase as the Android app, so the same
tests describe it — `MOBILE_PLATFORM` selects which build they run against:

```powershell
$env:MOBILE_PLATFORM="ios"; .venv\Scripts\python.exe -m pytest -m smoke
```

Nothing else changes. The framework reads the bundle id, version and minimum OS
out of the `.ipa`'s own `Info.plist` (`config/settings.py::ipa_metadata`) exactly
as it reads package and activity out of the APK manifest, so `IOS_BUNDLE_ID` is
only a fallback for running against an already-installed app, and a dev build
with a different bundle id needs no config change.

**Where an iOS run can happen.** XCUITest reaches the device through
WebDriverAgent, which only Xcode can build, so a local iOS run requires macOS.
On Windows the suite skips with that message rather than failing inside session
creation — run it on cloud devices instead, where the hub owns the Mac:

```powershell
.venv\Scripts\python.exe scripts\upload_browserstack.py --platform ios
# put the printed bs://<hash> in .env as BROWSERSTACK_APP_IOS, then:
$env:MOBILE_PLATFORM="ios"; $env:MOBILE_PROVIDER="browserstack"
.venv\Scripts\python.exe -m pytest
```

Pick the device the same way as for Android, from the `_IOS` variables:

```powershell
.venv\Scripts\python.exe scripts\browserstack_devices.py --platform ios
$env:BROWSERSTACK_DEVICE_IOS="iPhone 15"; $env:BROWSERSTACK_OS_VERSION_IOS="17"
```

The `.ipa` is signed for **real hardware** (`CFBundleSupportedPlatforms:
iPhoneOS`), so it will not install on a simulator — cloud real devices and
physical iPhones only.

**Two caveats on the iOS locators.** The XCUITest locators in
`screens/home_screen.py` are written from the shape the shared React Native
codebase produces (`XCUIElementTypeCell`, `XCUIElementTypeTabBar`, …) and the
content methods read labels through `get_all_labels`, which resolves
`content-desc` on Android and `name`/`label` on iOS. They have **not yet been
confirmed against a running iOS session** — the header icons in particular guess
at accessibility ids. Confirm and repair them with the discovery helper, which
prints the live iOS hierarchy grouped by element type:

```powershell
$env:MOBILE_PLATFORM="ios"
.venv\Scripts\python.exe -m pytest tests\test_locator_discovery.py -s
```

Web — from `patrika-web/`:

```powershell
cd patrika-web
..\.venv\Scripts\python.exe -m pytest
```

API — from `patrika-api/` (GraphQL suite runs with no auth; the login/JWT tests
skip until the auth endpoint is set in `.env`):

```powershell
cd patrika-api
..\.venv\Scripts\python.exe -m pytest
```

With no device attached the mobile suite **skips** rather than fails — a missing
phone is a missing prerequisite, not a product defect. The Appium server is
started automatically unless one is already listening on the configured port
(`APPIUM_AUTO_START=false` to always use your own).

### All three at once

`run_all.py` runs each layer in its own directory (so every per-layer report is
produced exactly as above) and writes a combined dashboard:

```powershell
.venv\Scripts\python.exe run_all.py                  # all three layers
.venv\Scripts\python.exe run_all.py --only api web   # a subset
.venv\Scripts\python.exe run_all.py --open           # open the dashboard when done

# Android and iOS side by side, as two cards on one dashboard:
.venv\Scripts\python.exe run_all.py --mobile-platform android ios
```

It leaves `reports/index.html` — one page with a pass/fail/skip tally per layer,
each card linking to that layer's own report. Exit code is non-zero if any layer
had failures, so CI can gate on it.

## Builds: prototype vs build under test

`builds/` holds two *different applications*, and the framework never guesses
between them:

| Role | What it is | Used for | Package / bundle id |
| --- | --- | --- | --- |
| **build** | the release/dev build from the developers | functional tests, visual compare | `com.vserv.rajasthanpatrika` · `com.patrika.mobileapp` |
| **prototype** | the product owners' UI/UX reference, replaced whenever a new one arrives | capturing visual baselines | `com.nivesh.patrikanews` |

They cannot be told apart by date. The prototype is replaced regularly, so "the
newest file" is sometimes the build and sometimes the reference — resolving by
timestamp alone would silently point the whole functional suite at the prototype
the day a new one lands. **Location decides instead:**

```
builds/
├── app-release-5Aug-Sprint-1.apk        # Android build under test
├── app-release-10Aug-Sprint-1.ipa       # iOS build under test
└── prototype/
    └── Patrika app 2.0 prototype.apk    # the UI/UX reference
```

- anything in `builds/prototype/` → the prototype, **whatever it is called**, so
  the next reference build needs no particular filename and no config change;
- a loose file named `*prototype*` → also the prototype (keeps an older layout
  working);
- everything else → a build under test, newest per platform wins.

`APP_TARGET` picks which role a run installs, defaulting to `build`:

```powershell
.venv\Scripts\python.exe -m pytest                        # the build under test
$env:APP_TARGET="prototype"; .venv\Scripts\python.exe -m pytest -m visual
```

Every run prints what it resolved, so a wrong target is visible on line one
rather than ten minutes in:

```
📱 android · local device · target=build
   app-release-5Aug-Sprint-1.apk → com.vserv.rajasthanpatrika
```

Asking for a prototype that isn't there skips the run naming the gap, rather
than falling back to whatever happens to be installed. `builds/README.md` has
the full convention.

## Visual conformance

The app-2.0 prototype is the UI/UX reference, so the real build is checked
against it visually as well as functionally. `visual/` screenshots a screen and
diffs it against a committed baseline PNG: a per-pixel tolerance absorbs
anti-aliasing and compression noise, masked regions are ignored, and the check
passes if the mismatch stays under `VISUAL_THRESHOLD` (2% by default). A failing
check writes a diff image with the changed pixels in red.

Capture the baselines from the prototype, then diff any later build. The
prototype and the build are two different apps in `builds/`, so which one is
installed is chosen explicitly with `APP_TARGET` (see
[Builds](#builds-prototype-vs-build-under-test)):

```powershell
$env:APP_TARGET="prototype"; $env:VISUAL_MODE="baseline"
.venv\Scripts\python.exe -m pytest -m visual     # -> visual/baseline/<platform>/<screen>.png

$env:APP_TARGET="build"; $env:VISUAL_MODE="compare"
.venv\Scripts\python.exe -m pytest -m visual     # -> reports/visual/<platform>/<screen>.diff.png
```

Recapture the baselines whenever the product owners send a new prototype — that
is the moment the reference legitimately moves.

With no baseline captured yet the checks skip rather than fail. Two things to
know before trusting a result:

- **The news feed changes on every load.** Mask its region in `check()` (or
  compare only the header/nav chrome), otherwise the diff fails on new
  content instead of on a real regression.
- **Baselines are resolution-specific** — capture and compare on the same
  device or emulator. They are therefore kept per platform, under
  `visual/baseline/<platform>/`, with run output in `reports/visual/<platform>/`:
  an iPhone screenshot and an Android one differ in resolution and system
  chrome before the app has drawn anything.

`visual/README.md` has the diff engine's details and how to write a per-screen
check.

## Reports

Each layer writes its own **self-contained** `pytest-html` report (single file,
no external assets) under a `reports/` folder next to where it runs — all
gitignored:

| Layer | Report |
| --- | --- |
| Mobile | `reports/mobile-report-<platform>.html` (+ `screenshots/`, `page-source/`, `appium-server.log` on failure) |
| Web | `patrika-web/reports/pytest-report.html` |
| API | `patrika-api/reports/api-report.html` |
| Combined | `reports/index.html` — from `run_all.py` |
| Visual | `reports/visual/<platform>/<screen>.png` + `<screen>.diff.png` (compare mode) |

The mobile report and the failure artefacts carry the platform in their names,
so an iOS run never overwrites the Android evidence for the same test.

## Locators

The Android app is a **React Native** surface. It emits exactly two
resource-ids — `action_bar_root` and `android:id/content` — so nothing on the
screen can be located by id. Every locator in `screens/home_screen.py` is
anchored on `content-desc` instead, which the app does set on each section tab,
story card and nav item.

Two things follow from that, and both have already bitten:

- **A story card's headline is its `content-desc`, not its text.** The
  TextViews inside a card also carry category chips (`@ नई दिल्ली`) and relative
  timestamps (`51 मिनट पहले`), so reading text needs filtering where reading
  the description is exact.
- **Three elements report `scrollable='true'`** — a ViewPager and RecyclerView
  for the horizontal section pager, plus the ScrollView holding the vertical
  feed. A bare `//*[@scrollable='true']` matches the pager first and scrolls the
  wrong axis, so `FEED` names the ScrollView by class.

iOS is the same codebase and the same principle — labels live in accessibility,
not in text — but the vocabulary differs: XCUITest exposes element *types* plus
`name` (the accessibility identifier) and `label` (what VoiceOver reads), not
`resource-id`/`content-desc`. `platform_locator()` picks the right locator per
platform, and `get_all_labels()` reads whichever attribute carries the label, so
one screen object and one test serve both builds.

When the app's layout changes, re-run the discovery helper — it adapts its dump
to the platform under test:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_locator_discovery.py -s
```

It writes the live view hierarchy to
`reports/page-source/home-screen-<platform>.xml` and prints every `resource-id`
and `content-desc` on Android, or every element type with its `name`/`label` on
iOS.

## Connecting a device

If `adb devices` is empty while the phone is plugged in, check Device Manager
before anything else. Windows may have bound the generic **WinUsb Device**
driver to the phone's ADB interface; `adb` only finds devices exposing Google's
ADB interface GUID, so it reports nothing even though the hardware enumerated
fine. Installing the Google USB Driver (Android Studio → SDK Manager → SDK
Tools) fixes it.

Wireless debugging sidesteps the driver stack entirely and needs no admin
rights:

```powershell
adb pair 192.168.1.8:<pairing-port> <6-digit-code>   # from the pairing dialog
adb connect 192.168.1.8:<connect-port>               # from the main screen
```

The two ports differ, and the pairing code expires when you leave the dialog.
`adb mdns services` is supposed to discover both automatically but returns
nothing on Windows when the network profile is *Public*.

An iPhone has no equivalent path from Windows — the connection is Xcode's, not a
driver's. On a Mac, connect and trust the device and it appears in
`xcrun xctrace list devices`, which is what `list_ios_devices()` reads; the
`.ipa` must also be signed for that device's UDID. Everywhere else, use cloud
devices.

## Failure output

When a mobile test fails, `conftest.py` saves the screen state at the moment of
failure:

- `reports/screenshots/FAIL_<test>.png`
- `reports/page-source/FAIL_<test>.xml`
- `reports/mobile-report.html` — the full run report
- `reports/appium-server.log` — server output when the framework started it
