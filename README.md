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

## Running

Mobile — from the repo root, with a device attached (`adb devices`):

```powershell
.venv\Scripts\python.exe -m pytest                 # whole mobile suite
.venv\Scripts\python.exe -m pytest -m smoke        # launch/feed smoke only
.venv\Scripts\python.exe -m pytest -m "not slow"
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

Cloud runs are Android-only today: the capability builder is `UiAutomator2Options`
with `platformName=Android`, so an iOS cloud session needs an XCUITest variant of
`build_browserstack_options` and an uploaded `.ipa`.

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
```

It leaves `reports/index.html` — one page with a pass/fail/skip tally per layer,
each card linking to that layer's own report. Exit code is non-zero if any layer
had failures, so CI can gate on it.

## Visual conformance

The app-2.0 prototype is the UI/UX reference, so the real build is checked
against it visually as well as functionally. `visual/` screenshots a screen and
diffs it against a committed baseline PNG: a per-pixel tolerance absorbs
anti-aliasing and compression noise, masked regions are ignored, and the check
passes if the mismatch stays under `VISUAL_THRESHOLD` (2% by default). A failing
check writes a diff image with the changed pixels in red.

Capture the baselines from the prototype once, then diff any later build:

```powershell
$env:VISUAL_MODE="baseline"   # against the prototype -> visual/baseline/<screen>.png
.venv\Scripts\python.exe -m pytest -m visual

$env:VISUAL_MODE="compare"    # against the real build -> reports/visual/<screen>.diff.png
.venv\Scripts\python.exe -m pytest -m visual
```

With no baseline captured yet the checks skip rather than fail. Two things to
know before trusting a result:

- **The news feed changes on every load.** Mask its region in `check()` (or
  compare only the header/nav chrome), otherwise the diff fails on new
  content instead of on a real regression.
- **Baselines are resolution-specific** — capture and compare on the same
  device or emulator.

`visual/README.md` has the diff engine's details and how to write a per-screen
check.

## Reports

Each layer writes its own **self-contained** `pytest-html` report (single file,
no external assets) under a `reports/` folder next to where it runs — all
gitignored:

| Layer | Report |
| --- | --- |
| Mobile | `reports/mobile-report.html` (+ `screenshots/`, `page-source/`, `appium-server.log` on failure) |
| Web | `patrika-web/reports/pytest-report.html` |
| API | `patrika-api/reports/api-report.html` |
| Combined | `reports/index.html` — from `run_all.py` |
| Visual | `reports/visual/<screen>.png` + `<screen>.diff.png` (compare mode) |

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

When the app's layout changes, re-run the discovery helper:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_locator_discovery.py -s
```

It writes the live view hierarchy to `reports/page-source/home-screen.xml` and
prints every `resource-id` and `content-desc` on screen.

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

## Failure output

When a mobile test fails, `conftest.py` saves the screen state at the moment of
failure:

- `reports/screenshots/FAIL_<test>.png`
- `reports/page-source/FAIL_<test>.xml`
- `reports/mobile-report.html` — the full run report
- `reports/appium-server.log` — server output when the framework started it
