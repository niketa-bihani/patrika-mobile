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
    AndroidSettings,
    BrowserStackSettings,
    effective_app_package,
    ensure_android_env,
    get_mobile_provider,
    get_platform,
    resolve_app_path,
)
from core.driver_factory import (  # noqa: E402
    AppiumServer,
    create_mobile_driver,
    is_android_app_installed,
    list_android_devices,
)
from screens.home_screen import HomeScreen  # noqa: E402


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

    ensure_android_env()
    os.makedirs("reports", exist_ok=True)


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
    Verify a usable device is attached before any session is attempted.

    Skips the whole run rather than failing it: no phone plugged in is a
    missing prerequisite, not a product defect.

    Returns:
        The serial of the device under test (empty string on iOS)
    """
    if get_platform() != ANDROID:
        return ""

    # Cloud run: no local device needed — just credentials and an uploaded app.
    if get_mobile_provider() == BROWSERSTACK:
        bs = BrowserStackSettings.from_env()
        if not bs.is_configured:
            pytest.skip("BrowserStack not configured — set BROWSERSTACK_USERNAME/ACCESS_KEY")
        if not bs.app:
            pytest.skip("No app uploaded — run scripts/upload_browserstack.py and set BROWSERSTACK_APP")
        return "browserstack"

    devices = list_android_devices()
    if not devices:
        pytest.skip(
            "No Android device detected by adb. Connect a device with USB "
            "debugging enabled, or start an emulator, then re-run."
        )

    # An APK (explicit or newest in the build dir) is installed by Appium, so the
    # installed-check only applies when running against a pre-installed package.
    if not resolve_app_path():
        package = AndroidSettings.from_env().app_package
        if package and not is_android_app_installed(package):
            pytest.skip(
                f"App package {package!r} is not installed on {devices[0]}. "
                "Install it, drop an APK in the build dir, or set ANDROID_APP_PATH."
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


@pytest.fixture
def home_screen(driver) -> HomeScreen:
    """
    Provide a HomeScreen object with the feed loaded and overlays dismissed.

    Args:
        driver: Session-scoped Appium WebDriver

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

    Returns:
        A VisualComparer bound to the session driver
    """
    from config.settings import VisualSettings  # noqa: E402
    from visual import VisualComparer  # noqa: E402

    cfg = VisualSettings.from_env()
    return VisualComparer(driver, cfg.mode, cfg.baseline_dir, cfg.output_dir, cfg.threshold)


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
    try:
        os.makedirs("reports/screenshots", exist_ok=True)
        session.get_screenshot_as_file(f"reports/screenshots/FAIL_{safe_name}.png")

        os.makedirs("reports/page-source", exist_ok=True)
        with open(f"reports/page-source/FAIL_{safe_name}.xml", "w", encoding="utf-8") as handle:
            handle.write(session.page_source)
    except Exception:  # noqa: BLE001 - diagnostics must never mask the real failure
        pass
