"""
Unified Settings Module

Single source of truth for both automation layers:
  * web    -> Playwright (async) against www.patrika.com
  * mobile -> Appium (sync) against the Patrika Hindi News app

Everything is read from the one `.env` at the project root, so a test run is
configured the same way regardless of which layer it drives.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


# Load environment variables from the project-root .env once, at import time.
load_dotenv()


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Platforms the mobile layer knows how to drive.
ANDROID = "android"
IOS = "ios"


# ---------------------------------------------------------------------- #
# Env readers
# ---------------------------------------------------------------------- #
def _get(name: str, default: str = "") -> str:
    """
    Read a string environment variable, trimming surrounding whitespace.

    Args:
        name: Environment variable name
        default: Value to return when unset or empty

    Returns:
        The variable's value, or the default
    """
    value = (os.getenv(name) or "").strip()
    return value if value else default


def _get_bool(name: str, default: bool = False) -> bool:
    """
    Read a boolean environment variable ("true"/"1"/"yes" are all True).

    Args:
        name: Environment variable name
        default: Value to return when unset

    Returns:
        Parsed boolean value
    """
    raw = _get(name)
    if not raw:
        return default
    return raw.lower() in ("true", "1", "yes", "on")


def _get_int(name: str, default: int = 0) -> int:
    """
    Read an integer environment variable, falling back on unparseable values.

    Args:
        name: Environment variable name
        default: Value to return when unset or non-numeric

    Returns:
        Parsed integer value
    """
    try:
        return int(_get(name, str(default)))
    except ValueError:
        return default


def get_platform() -> str:
    """
    Return the mobile platform under test.

    Returns:
        'android' or 'ios' (defaults to 'android')
    """
    platform = _get("MOBILE_PLATFORM", ANDROID).lower()
    return platform if platform in (ANDROID, IOS) else ANDROID


# ---------------------------------------------------------------------- #
# Android/Java toolchain discovery
# ---------------------------------------------------------------------- #
def _find_android_sdk() -> Optional[str]:
    """
    Locate the Android SDK directory.

    Returns:
        Absolute SDK path, or None when no SDK can be found
    """
    for candidate in (
        _get("ANDROID_HOME"),
        _get("ANDROID_SDK_ROOT"),
        os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk"),
        os.path.expanduser("~/Library/Android/sdk"),
        os.path.expanduser("~/Android/Sdk"),
    ):
        if candidate and Path(candidate).is_dir():
            return str(Path(candidate))
    return None


def _find_java_home() -> Optional[str]:
    """
    Locate a JDK, preferring the JetBrains Runtime bundled with Android Studio.

    Returns:
        Absolute JDK path, or None when no JDK can be found
    """
    candidates = [
        _get("JAVA_HOME"),
        r"C:\Program Files\Android\Android Studio\jbr",
        "/Applications/Android Studio.app/Contents/jbr/Contents/Home",
    ]
    for candidate in candidates:
        if candidate and (Path(candidate) / "bin").is_dir():
            return str(Path(candidate))
    return None


def ensure_android_env() -> None:
    """
    Populate ANDROID_HOME / JAVA_HOME and extend PATH for the current process.

    Appium's uiautomator2 driver shells out to `adb` and needs a JDK, but those
    variables are easy to lose depending on how the test runner was launched.
    Setting them in-process makes a run self-sufficient.
    """
    sdk = _find_android_sdk()
    if sdk:
        os.environ.setdefault("ANDROID_HOME", sdk)
        os.environ.setdefault("ANDROID_SDK_ROOT", sdk)
        for sub in ("platform-tools", "emulator", "tools/bin"):
            path_entry = str(Path(sdk) / sub)
            if Path(path_entry).is_dir() and path_entry not in os.environ.get("PATH", ""):
                os.environ["PATH"] = path_entry + os.pathsep + os.environ.get("PATH", "")

    java_home = _find_java_home()
    if java_home:
        os.environ.setdefault("JAVA_HOME", java_home)
        java_bin = str(Path(java_home) / "bin")
        if java_bin not in os.environ.get("PATH", ""):
            os.environ["PATH"] = java_bin + os.pathsep + os.environ.get("PATH", "")


def adb_path() -> Optional[str]:
    """
    Return the absolute path to the `adb` executable.

    Returns:
        Path to adb, or None when the SDK platform-tools are missing
    """
    sdk = _find_android_sdk()
    if not sdk:
        return None
    exe = "adb.exe" if os.name == "nt" else "adb"
    candidate = Path(sdk) / "platform-tools" / exe
    return str(candidate) if candidate.is_file() else None


# ---------------------------------------------------------------------- #
# Settings objects
# ---------------------------------------------------------------------- #
@dataclass(frozen=True)
class WebSettings:
    """Playwright/browser configuration for the web layer."""

    base_url: str
    browser: str
    headless: bool
    slow_mo: int
    timeout: int

    @classmethod
    def from_env(cls) -> "WebSettings":
        """
        Build web settings from the environment.

        Returns:
            Populated WebSettings instance
        """
        return cls(
            base_url=_get("BASE_URL", "https://www.patrika.com"),
            browser=_get("BROWSER", "chromium"),
            # HEADED=true runs a visible browser; anything else is headless.
            headless=not _get_bool("HEADED", False),
            slow_mo=_get_int("SLOW_MO", 0),
            timeout=_get_int("TIMEOUT", 30000),
        )


@dataclass(frozen=True)
class ApiSettings:
    """
    Configuration for the API layer (Playwright APIRequestContext, async).

    The Patrika API is GraphQL-first — single-article fetches go through
    `graphql_url` — with a REST surface behind `base_url` and a REST login that
    returns a JWT access token plus a refresh token. The request/response field
    names are env-driven rather than hardcoded so the layer can be pointed at
    the real endpoints without a code change once the contract is known.
    """

    base_url: str
    graphql_url: str
    login_url: str
    refresh_url: str
    username: str
    password: str
    # Request body keys sent to the login endpoint.
    user_field: str
    password_field: str
    # Response keys the tokens are read back from.
    token_field: str
    refresh_field: str
    # Refresh request body key that carries the refresh token.
    refresh_request_field: str
    auth_scheme: str
    timeout: int
    perf_budget_ms: int

    @classmethod
    def from_env(cls) -> "ApiSettings":
        """
        Build API settings from the environment.

        Returns:
            Populated ApiSettings instance
        """
        return cls(
            base_url=_get("API_BASE_URL"),
            graphql_url=_get("API_GRAPHQL_URL"),
            login_url=_get("API_LOGIN_URL"),
            refresh_url=_get("API_REFRESH_URL"),
            username=_get("API_USERNAME"),
            password=_get("API_PASSWORD"),
            user_field=_get("API_USER_FIELD", "email"),
            password_field=_get("API_PASSWORD_FIELD", "password"),
            token_field=_get("API_TOKEN_FIELD", "accessToken"),
            refresh_field=_get("API_REFRESH_FIELD", "refreshToken"),
            refresh_request_field=_get("API_REFRESH_REQUEST_FIELD", "refreshToken"),
            auth_scheme=_get("API_AUTH_SCHEME", "Bearer"),
            timeout=_get_int("API_TIMEOUT", 30000),
            perf_budget_ms=_get_int("API_PERF_BUDGET_MS", 2000),
        )

    @property
    def is_configured(self) -> bool:
        """
        Whether enough is set for the API layer to run against a real server.

        Returns:
            True once a GraphQL endpoint (the primary surface) is configured
        """
        return bool(self.graphql_url)

    @property
    def has_credentials(self) -> bool:
        """
        Whether a login can be attempted.

        Returns:
            True when a login URL and both credentials are present
        """
        return bool(self.login_url and self.username and self.password)


@dataclass(frozen=True)
class AppiumSettings:
    """Appium server connection settings, shared by Android and iOS."""

    host: str
    port: int
    base_path: str
    auto_start: bool
    start_timeout: int

    @classmethod
    def from_env(cls) -> "AppiumSettings":
        """
        Build Appium server settings from the environment.

        Returns:
            Populated AppiumSettings instance
        """
        return cls(
            host=_get("APPIUM_HOST", "127.0.0.1"),
            port=_get_int("APPIUM_PORT", 4723),
            base_path=_get("APPIUM_BASE_PATH", "/"),
            auto_start=_get_bool("APPIUM_AUTO_START", True),
            start_timeout=_get_int("APPIUM_START_TIMEOUT", 60),
        )

    @property
    def url(self) -> str:
        """
        Return the Appium server URL used by the WebDriver client.

        Returns:
            Server URL, e.g. 'http://127.0.0.1:4723'
        """
        base = self.base_path.rstrip("/")
        return f"http://{self.host}:{self.port}{base}"


@dataclass(frozen=True)
class AndroidSettings:
    """Capabilities for the Android (uiautomator2) mobile layer."""

    device_name: str
    udid: str
    platform_version: str
    app_package: str
    app_activity: str
    app_path: str
    no_reset: bool
    full_reset: bool
    auto_grant_permissions: bool
    new_command_timeout: int
    element_timeout: int
    avd: str

    @classmethod
    def from_env(cls) -> "AndroidSettings":
        """
        Build Android capabilities from the environment.

        Returns:
            Populated AndroidSettings instance
        """
        return cls(
            device_name=_get("ANDROID_DEVICE_NAME", "Android Device"),
            udid=_get("ANDROID_UDID"),
            platform_version=_get("ANDROID_PLATFORM_VERSION"),
            app_package=_get("ANDROID_APP_PACKAGE", "com.vserv.rajasthanpatrika"),
            app_activity=_get("ANDROID_APP_ACTIVITY"),
            app_path=_get("ANDROID_APP_PATH"),
            # The app is installed from the Play Store, so preserve its state by
            # default rather than wiping it on every session.
            no_reset=_get_bool("ANDROID_NO_RESET", True),
            full_reset=_get_bool("ANDROID_FULL_RESET", False),
            auto_grant_permissions=_get_bool("ANDROID_AUTO_GRANT_PERMISSIONS", True),
            new_command_timeout=_get_int("MOBILE_NEW_COMMAND_TIMEOUT", 120),
            element_timeout=_get_int("MOBILE_ELEMENT_TIMEOUT", 20),
            avd=_get("ANDROID_AVD"),
        )


@dataclass(frozen=True)
class IOSSettings:
    """Capabilities for the iOS (XCUITest) mobile layer."""

    device_name: str
    udid: str
    platform_version: str
    bundle_id: str
    app_path: str
    no_reset: bool
    new_command_timeout: int
    element_timeout: int

    @classmethod
    def from_env(cls) -> "IOSSettings":
        """
        Build iOS capabilities from the environment.

        Returns:
            Populated IOSSettings instance
        """
        return cls(
            device_name=_get("IOS_DEVICE_NAME", "iPhone 15"),
            udid=_get("IOS_UDID"),
            platform_version=_get("IOS_PLATFORM_VERSION", "17.0"),
            bundle_id=_get("IOS_BUNDLE_ID", "com.rajasthanpatrika.patrika"),
            app_path=_get("IOS_APP_PATH"),
            no_reset=_get_bool("IOS_NO_RESET", True),
            new_command_timeout=_get_int("MOBILE_NEW_COMMAND_TIMEOUT", 120),
            element_timeout=_get_int("MOBILE_ELEMENT_TIMEOUT", 20),
        )


def element_timeout() -> int:
    """
    Return the default explicit-wait timeout for mobile element lookups.

    Returns:
        Timeout in seconds
    """
    return _get_int("MOBILE_ELEMENT_TIMEOUT", 20)
