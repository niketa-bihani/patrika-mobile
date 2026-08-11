"""
Appium Capabilities Builder

Translates the values in `config.settings` into the typed Appium options
objects (`UiAutomator2Options` / `XCUITestOptions`) that the driver factory
hands to the Appium server.
"""

from typing import Any, Dict, Optional

from appium.options.android import UiAutomator2Options
from appium.options.ios import XCUITestOptions

from config.settings import (
    ANDROID,
    IOS,
    AndroidSettings,
    BrowserStackSettings,
    IOSSettings,
    apk_badging,
    get_platform,
    ipa_metadata,
    resolve_app_path,
)


def build_android_options(overrides: Optional[Dict[str, Any]] = None) -> UiAutomator2Options:
    """
    Build Android (uiautomator2) capabilities.

    The Patrika app is installed from the Play Store, so the session targets it
    by package rather than by APK. Set ANDROID_APP_ACTIVITY to the app's launch
    activity so the session waits for *that* activity to come foreground; left
    blank, the driver resolves the launcher activity itself and falls back to
    waiting for any activity.

    Args:
        overrides: Extra capabilities merged in last (wins over env settings)

    Returns:
        Configured UiAutomator2Options instance
    """
    cfg = AndroidSettings.from_env()
    options = UiAutomator2Options()

    options.platform_name = "Android"
    options.automation_name = "UiAutomator2"
    options.device_name = cfg.device_name
    options.no_reset = cfg.no_reset
    options.full_reset = cfg.full_reset
    options.auto_grant_permissions = cfg.auto_grant_permissions
    options.new_command_timeout = cfg.new_command_timeout

    if cfg.udid:
        options.udid = cfg.udid
    if cfg.platform_version:
        options.platform_version = cfg.platform_version
    if cfg.avd:
        options.avd = cfg.avd

    # An APK (explicit path or newest in the build dir) takes precedence over
    # the installed Play Store app. Its package/activity are read from the
    # manifest so foreground checks and launch work whatever the build's id is.
    apk = resolve_app_path()
    if apk:
        options.app = apk
        badging = apk_badging(apk)
        package = badging.get("package") or cfg.app_package
        activity = badging.get("activity") or cfg.app_activity
        if package:
            options.app_package = package
        if activity:
            options.app_activity = activity
            options.set_capability("appWaitActivity", activity)
        else:
            options.set_capability("appWaitActivity", "*")
    elif cfg.app_package:
        options.app_package = cfg.app_package
        if cfg.app_activity:
            options.app_activity = cfg.app_activity
            # Wait for the app's own activity, not '*' — '*' matches the
            # launcher and can return before the app is foreground.
            options.set_capability("appWaitActivity", cfg.app_activity)
        else:
            options.set_capability("appWaitActivity", "*")

    # Ride out slow cold starts on low-end devices and emulators.
    options.set_capability("appWaitDuration", 60000)
    options.set_capability("uiautomator2ServerLaunchTimeout", 90000)
    options.set_capability("adbExecTimeout", 60000)

    for key, value in (overrides or {}).items():
        options.set_capability(key, value)
    return options


def build_browserstack_options(
    platform: Optional[str] = None,
    overrides: Optional[Dict[str, Any]] = None,
):
    """
    Build capabilities for a BrowserStack App Automate (cloud) session.

    The app is the uploaded bs://<hash> URL; credentials, device, and run
    metadata go in the `bstack:options` capability. The automation engine
    follows the platform — uiautomator2 for Android, XCUITest for iOS — which is
    what makes an iOS cloud run possible from a non-macOS machine: the hub owns
    the Mac and the WebDriverAgent build, not this one.

    Args:
        platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env
        overrides: Extra capabilities merged in last

    Returns:
        UiAutomator2Options or XCUITestOptions targeting the BrowserStack hub
    """
    target = (platform or get_platform()).lower()
    cfg = BrowserStackSettings.from_env(target)

    # The behavioural capabilities are the same ones a local session gets: a
    # cloud device is still a real device that shows the same permission
    # dialogs and takes the same time to start. Sending only identity and
    # credentials cost a full iOS run — without autoAcceptAlerts the app sat
    # behind "Would Like to Send You Notifications" and every test failed on a
    # blocked screen.
    if target == IOS:
        ios = IOSSettings.from_env()
        options = XCUITestOptions()
        options.platform_name = "iOS"
        options.automation_name = "XCUITest"
        options.no_reset = ios.no_reset
        options.full_reset = ios.full_reset
        options.auto_accept_alerts = ios.auto_accept_alerts
        options.new_command_timeout = ios.new_command_timeout
        options.set_capability("wdaLaunchTimeout", ios.wda_launch_timeout * 1000)
        options.set_capability("appLaunchTimeout", 120000)
    else:
        android = AndroidSettings.from_env()
        options = UiAutomator2Options()
        options.platform_name = "Android"
        options.automation_name = "UiAutomator2"
        options.no_reset = android.no_reset
        options.full_reset = android.full_reset
        options.auto_grant_permissions = android.auto_grant_permissions
        options.new_command_timeout = android.new_command_timeout
        options.set_capability("appWaitDuration", 60000)
        options.set_capability("uiautomator2ServerLaunchTimeout", 90000)

    options.device_name = cfg.device
    options.platform_version = cfg.os_version
    if cfg.app:
        options.app = cfg.app  # bs://<hash>

    options.set_capability("bstack:options", {
        "userName": cfg.username,
        "accessKey": cfg.access_key,
        "projectName": cfg.project,
        "buildName": cfg.build,
        "sessionName": f"Patrika mobile ({target})",
    })

    for key, value in (overrides or {}).items():
        options.set_capability(key, value)
    return options


def build_ios_options(overrides: Optional[Dict[str, Any]] = None) -> XCUITestOptions:
    """
    Build iOS (XCUITest) capabilities.

    Mirrors the Android builder: a build in the build dir (or IOS_APP_PATH) wins
    over the installed app, and its bundle id comes from the build's own
    Info.plist rather than from .env, so a dev/staging bundle id works as-is.

    Args:
        overrides: Extra capabilities merged in last (wins over env settings)

    Returns:
        Configured XCUITestOptions instance
    """
    cfg = IOSSettings.from_env()
    options = XCUITestOptions()

    options.platform_name = "iOS"
    options.automation_name = "XCUITest"
    options.device_name = cfg.device_name
    options.platform_version = cfg.platform_version
    options.no_reset = cfg.no_reset
    options.full_reset = cfg.full_reset
    options.new_command_timeout = cfg.new_command_timeout
    options.auto_accept_alerts = cfg.auto_accept_alerts

    if cfg.udid:
        options.udid = cfg.udid

    app = resolve_app_path(IOS)
    if app:
        options.app = app
        bundle_id = ipa_metadata(app).get("bundle_id") or cfg.bundle_id
        if bundle_id:
            options.bundle_id = bundle_id
    elif cfg.bundle_id:
        options.bundle_id = cfg.bundle_id

    options.set_capability("wdaLaunchTimeout", cfg.wda_launch_timeout * 1000)
    # Ride out a slow first launch on a freshly installed build.
    options.set_capability("appLaunchTimeout", 120000)

    for key, value in (overrides or {}).items():
        options.set_capability(key, value)
    return options


def build_options(platform: Optional[str] = None, overrides: Optional[Dict[str, Any]] = None):
    """
    Build capabilities for the requested (or configured) mobile platform.

    Args:
        platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env
        overrides: Extra capabilities merged in last

    Returns:
        UiAutomator2Options or XCUITestOptions

    Raises:
        ValueError: If the platform is not supported
    """
    target = (platform or get_platform()).lower()
    if target == ANDROID:
        return build_android_options(overrides)
    if target == IOS:
        return build_ios_options(overrides)
    raise ValueError(f"Unsupported mobile platform: {target!r} (expected 'android' or 'ios')")
