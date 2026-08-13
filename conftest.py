"""
Pytest Configuration and Fixtures — mobile (Appium) layer.

Owns the session lifecycle: start/reuse an Appium server, open one app session
for the whole run, hand each test a ready screen object, and capture a
screenshot plus the view hierarchy whenever a test fails.

The nested patrika-web/ suite has its own conftest.py for Playwright; the two never
share a session.
"""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

# Make `config`, `core` and `screens` importable no matter where pytest is
# invoked from.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import (  # noqa: E402
    ANDROID,
    BROWSERSTACK,
    IOS,
    PROTOTYPE,
    AndroidSettings,
    BrowserStackSettings,
    effective_app_package,
    ensure_android_env,
    get_app_target,
    get_mobile_provider,
    get_platform,
    ios_local_supported,
    ipa_metadata,
    resolve_app_path,
)
from core.driver_factory import (  # noqa: E402
    AppiumServer,
    create_mobile_driver,
    is_android_app_installed,
    list_android_devices,
    list_ios_devices,
)
from screens.home_screen import HomeScreen  # noqa: E402
from screens.welcome_screen import WelcomeScreen  # noqa: E402


def pytest_configure(config):
    """
    Register markers and make the Android toolchain visible to this process.
    """
    config.addinivalue_line("markers", "smoke: mark test as smoke test")
    config.addinivalue_line("markers", "regression: mark test as regression test")
    config.addinivalue_line("markers", "critical: mark test as critical test")
    config.addinivalue_line("markers", "slow: mark test as slow running")
    config.addinivalue_line("markers", "android: mark test as Android-only")
    config.addinivalue_line("markers", "ios: mark test as iOS-only")
    config.addinivalue_line("markers", "home: mark test as home-screen-related")
    config.addinivalue_line("markers", "discovery: locator discovery helper")
    config.addinivalue_line("markers", "visual: screenshot conformance vs prototype")

    _make_output_utf8()
    if get_platform() == ANDROID:
        ensure_android_env()
    os.makedirs("reports", exist_ok=True)
    _tag_report_per_platform(config)
    _print_run_banner()


def _make_output_utf8() -> None:
    """
    Let this process print the app's own text without dying.

    The app under test is a Hindi news app, so its headlines, tabs and nav
    labels are Devanagari — and a redirected stdout on Windows is cp1252, which
    cannot encode any of it. Printing a headline then raises UnicodeEncodeError
    from inside a test, failing it for a reason that has nothing to do with the
    product. Keeping the framework's own chrome ASCII is not enough: the
    content is the point.

    `errors="replace"` rather than strict, because a mangled character in a
    diagnostic is never worth losing the run over.
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):  # already detached, or not a text stream
                pass


def _tag_report_per_platform(config) -> None:
    """
    Name the HTML report after the platform it covers.

    pytest.ini can only hold one path, so an iOS run would otherwise overwrite
    the Android report (and vice versa) — two different products' results in one
    filename. An explicitly chosen path is left alone.
    """
    default = os.path.join("reports", "mobile-report.html")
    current = getattr(config.option, "htmlpath", None)
    if current and os.path.normpath(current) == default:
        config.option.htmlpath = os.path.join("reports", f"mobile-report-{get_platform()}.html")


def _print_run_banner() -> None:
    """
    Print what this run is actually driving.

    Worth the three lines on a framework that spans two platforms, two providers
    and two apps per platform: 'which app on which device' is the first question
    asked of any failure, and every part of the answer is derived rather than
    configured. The build dir holds the release build *and* the product owners'
    prototype — different applications — so naming the resolved file is what
    makes a wrong-target run obvious at a glance instead of ten minutes in.
    """
    platform = get_platform()
    provider = get_mobile_provider()
    role = get_app_target()
    app = resolve_app_path()

    if not app:
        build = "installed app"
    elif platform == IOS:
        meta = ipa_metadata(app)
        build = Path(app).name
        if meta.get("version"):
            build += f"  v{meta['version']} ({meta.get('build', '?')})"
    else:
        build = Path(app).name

    device = (
        f"{BrowserStackSettings.from_env().device} (BrowserStack)"
        if provider == BROWSERSTACK
        else "local device"
    )
    # ASCII only: stdout is cp1252 when a run is redirected to a file or a CI
    # log on Windows, and a non-encodable character here aborts the whole
    # session from pytest_configure, before a single test is collected.
    print(f"\n[run] {platform} | {device} | target={role}"
          f"\n      {build} -> {effective_app_package()}")


def pytest_collection_modifyitems(config, items):
    """
    Skip platform-specific tests that do not match MOBILE_PLATFORM.
    """
    platform = get_platform()
    other = "ios" if platform == ANDROID else "android"
    skip_other = pytest.mark.skip(reason=f"Only runs on {other}; MOBILE_PLATFORM={platform}")
    for item in items:
        if other in item.keywords:
            item.add_marker(skip_other)


# ---------------------------------------------------------------------- #
# Environment guards
# ---------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def device_ready() -> str:
    """
    Verify a usable device is available before any session is attempted.

    Skips the whole run rather than failing it: no phone plugged in — or no Mac
    to drive an iPhone from — is a missing prerequisite, not a product defect.

    Returns:
        An identifier for the device under test ('browserstack' on cloud runs)
    """
    if get_mobile_provider() == BROWSERSTACK:
        return _cloud_device_ready()
    _app_target_ready()
    if get_platform() == IOS:
        return _local_ios_device_ready()
    return _local_android_device_ready()


def _app_target_ready() -> None:
    """
    Check the requested app role actually exists for this platform.

    Without this, `APP_TARGET=prototype` with no prototype present would fall
    through to "run whatever is installed" — a silent wrong-target run, and the
    baselines captured from it would be worthless.

    Cloud runs check the same thing one level up: the role selects which
    uploaded app the session installs, and `_cloud_device_ready` skips naming
    the variable that is empty.
    """
    if get_app_target() != PROTOTYPE or resolve_app_path():
        return
    pytest.skip(
        f"APP_TARGET=prototype but no {get_platform()} prototype was found. "
        "Put it in builds/prototype/, or name the file so it contains "
        "'prototype', or set PROTOTYPE_APP_PATH."
    )


def _cloud_device_ready() -> str:
    """Check the BrowserStack prerequisites for the configured platform."""
    bs = BrowserStackSettings.from_env()
    if not bs.is_configured:
        pytest.skip("BrowserStack not configured — set BROWSERSTACK_USERNAME/ACCESS_KEY")
    if not bs.app:
        pytest.skip(
            f"No {bs.platform} app uploaded — run "
            f"`python scripts/upload_browserstack.py` and set {bs.app_env_var}"
        )
    return "browserstack"


def _local_android_device_ready() -> str:
    """Check that adb sees a device and the app under test can be launched on it."""
    devices = list_android_devices()
    if not devices:
        pytest.skip(
            "No Android device detected by adb. Connect a device with USB "
            "debugging enabled, or start an emulator, then re-run."
        )

    # An APK (explicit or newest in the build dir) is installed by Appium, so the
    # installed-check only applies when running against a pre-installed package.
    if not resolve_app_path(ANDROID):
        package = AndroidSettings.from_env().app_package
        if package and not is_android_app_installed(package):
            pytest.skip(
                f"App package {package!r} is not installed on {devices[0]}. "
                "Install it, drop an APK in the build dir, or set ANDROID_APP_PATH."
            )
    return devices[0]


def _local_ios_device_ready() -> str:
    """
    Check the prerequisites for driving a real iPhone from this machine.

    XCUITest reaches the device through WebDriverAgent, which only Xcode can
    build — so a local iOS run is macOS-only. Off macOS the run skips with the
    cloud alternative spelled out rather than failing deep inside session
    creation with an opaque driver error.
    """
    if not ios_local_supported():
        pytest.skip(
            "Local iOS runs need macOS + Xcode (Appium builds WebDriverAgent "
            "with it). Run the iOS suite on cloud devices instead: "
            "MOBILE_PROVIDER=browserstack (see README, 'iOS')."
        )

    devices = list_ios_devices()
    if not devices:
        pytest.skip(
            "No iOS device detected. Connect and trust an iPhone, or run the "
            "suite on cloud devices with MOBILE_PROVIDER=browserstack."
        )
    return devices[0]


@pytest.fixture(scope="session")
def appium_server(device_ready):
    """
    Start (or reuse) the Appium server for the duration of the test session.

    On BrowserStack the hub is remote, so no local server is started.

    Yields:
        The running AppiumServer manager (or a stub carrying the hub URL)
    """
    if get_mobile_provider() == BROWSERSTACK:
        yield SimpleNamespace(url=BrowserStackSettings.HUB_URL)
        return

    server = AppiumServer()
    server.start()
    yield server
    server.stop()


# ---------------------------------------------------------------------- #
# Driver & screens
# ---------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def driver(appium_server):
    """
    Provide one Appium session for the whole run.

    Session-scoped on purpose: a cold app launch costs 30-60s on a real device,
    which would dominate the suite if paid per test. Tests that need a clean
    slate can call `reset_app`.

    Yields:
        A connected Appium WebDriver
    """
    session = create_mobile_driver(server_url=appium_server.url)
    yield session
    try:
        session.quit()
    except Exception:  # noqa: BLE001 - teardown must never fail the run
        pass


@pytest.fixture(scope="session")
def onboarded(driver) -> bool:
    """
    Clear first-run onboarding once per session, before any test looks at a feed.

    The iOS build opens on a welcome screen (language toggle plus a call to
    action) with the feed behind it. Session-scoped because onboarding happens
    once per install, and because the driver it depends on is too: repeating it
    per test would cost a lookup on every test for a screen that is gone.

    Returns:
        True when onboarding was present and completed
    """
    return WelcomeScreen(driver).complete()


@pytest.fixture
def home_screen(driver, onboarded) -> HomeScreen:
    """
    Provide a HomeScreen object with the feed loaded and overlays dismissed.

    Args:
        driver: Session-scoped Appium WebDriver
        onboarded: Guarantees first-run onboarding is behind us

    Returns:
        Ready-to-use HomeScreen
    """
    screen = HomeScreen(driver)
    screen.dismiss_interstitials()
    screen.wait_until_loaded()
    return screen


@pytest.fixture
def visual(driver):
    """
    Provide a VisualComparer for screenshot-conformance checks.

    Baseline vs compare mode comes from VISUAL_MODE in .env.

    Baselines and diffs are kept per platform: an iPhone screenshot and an
    Android one differ in resolution, status bar and system chrome, so a shared
    folder would have each platform overwrite the other's reference.

    Returns:
        A VisualComparer bound to the session driver
    """
    from config.settings import VisualSettings  # noqa: E402
    from visual import VisualComparer  # noqa: E402

    cfg = VisualSettings.from_env()
    platform = get_platform()
    return VisualComparer(
        driver,
        cfg.mode,
        str(Path(cfg.baseline_dir) / platform),
        str(Path(cfg.output_dir) / platform),
        cfg.threshold,
    )


@pytest.fixture
def reset_app(driver):
    """
    Return a callable that relaunches the app, for tests needing a cold start.

    Returns:
        A zero-argument function that terminates and re-activates the app
    """
    package = effective_app_package()

    def _reset() -> None:
        driver.terminate_app(package)
        driver.activate_app(package)

    return _reset


# ---------------------------------------------------------------------- #
# Failure diagnostics
# ---------------------------------------------------------------------- #
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Capture a screenshot and the view hierarchy when a test fails.

    Locator drift is the usual cause of a mobile failure, and the hierarchy at
    the moment of failure is the only reliable way to see what actually changed.
    """
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return

    session = item.funcargs.get("driver")
    if session is None:
        return

    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in item.name)
    # Tagged with the platform so an iOS failure never overwrites the Android
    # evidence for the same test name.
    safe_name = f"{get_platform()}_{safe_name}"
    try:
        os.makedirs("reports/screenshots", exist_ok=True)
        session.get_screenshot_as_file(f"reports/screenshots/FAIL_{safe_name}.png")

        os.makedirs("reports/page-source", exist_ok=True)
        with open(f"reports/page-source/FAIL_{safe_name}.xml", "w", encoding="utf-8") as handle:
            handle.write(session.page_source)
    except Exception:  # noqa: BLE001 - diagnostics must never mask the real failure
        pass
