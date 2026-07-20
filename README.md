# Patrika Automation Framework

Two automation layers, one repo, one configuration file.

| Layer | Tool | Target | Lives in |
| --- | --- | --- | --- |
| Mobile | Appium (sync) | Patrika Hindi News app (Android/iOS) | repo root |
| Web | Playwright (async) | www.patrika.com | `patrika-web/` |

The screen objects in `screens/` deliberately mirror the method names of the
page objects in `patrika-web/pages/`, so a test reads the same whether it drives the
site or the app.

```
patrika-mobile/
├── config/            # settings + Appium capability builders (shared by both layers)
├── core/              # Appium server lifecycle + driver factory
├── screens/           # mobile screen objects (BaseScreen, HomeScreen)
├── tests/             # mobile tests
├── conftest.py        # mobile fixtures: device guard, server, driver, screenshots
├── pytest.ini         # mobile pytest config (testpaths = tests)
├── .env               # single source of config for BOTH layers (gitignored)
└── patrika-web/       # the Playwright suite, self-contained with its own conftest/pytest.ini
```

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

Web — from `patrika-web/`:

```powershell
cd patrika-web
..\.venv\Scripts\python.exe -m pytest
```

With no device attached the mobile suite **skips** rather than fails — a missing
phone is a missing prerequisite, not a product defect. The Appium server is
started automatically unless one is already listening on the configured port
(`APPIUM_AUTO_START=false` to always use your own).

## Locators

`screens/home_screen.py` currently uses *structural* locators (scrollable
containers, widget classes, partial resource-id matches) because they have not
yet been verified against a running device. To pin down the real ids:

```powershell
.venv\Scripts\python.exe -m pytest tests\test_locator_discovery.py -s
```

It writes the live view hierarchy to `reports/page-source/home-screen.xml` and
prints every `resource-id` and `content-desc` on screen. Replace the
placeholders in `HomeScreen` with those values, then tighten the assertions in
`tests/test_home_screen.py`.

## Failure output

When a mobile test fails, `conftest.py` saves the screen state at the moment of
failure:

- `reports/screenshots/FAIL_<test>.png`
- `reports/page-source/FAIL_<test>.xml`
- `reports/mobile-report.html` — the full run report
- `reports/appium-server.log` — server output when the framework started it
