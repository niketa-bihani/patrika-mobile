"""
Unified Settings Module

Single source of truth for both automation layers:
  * web    -> Playwright (async) against www.patrika.com
  * mobile -> Appium (sync) against the Patrika Hindi News app

Everything is read from the one `.env` at the project root, so a test run is
configured the same way regardless of which layer it drives.
"""

import os
import plistlib
import re
import subprocess
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from dotenv import load_dotenv


# Load environment variables from the project-root .env once, at import time.
load_dotenv()


PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Platforms the mobile layer knows how to drive.
ANDROID = "android"
IOS = "ios"

# Where the mobile session runs.
LOCAL = "local"
BROWSERSTACK = "browserstack"

# Which of the two apps in the build dir a session installs.
#   build     — the release/dev build under test (functional + visual compare)
#   prototype — the UI/UX reference from the product owners (visual baseline)
BUILD = "build"
PROTOTYPE = "prototype"

# How a prototype is recognised among loose files in the build dir. Builds are
# dropped in by hand and the prototype is replaced whenever a new one arrives,
# so the two roles cannot be told apart by date — the newest file is sometimes
# the build and sometimes the prototype, and they are different applications
# (com.vserv.rajasthanpatrika vs com.nivesh.patrikanews). Naming decides it.
PROTOTYPE_MARKER = "prototype"


def get_mobile_provider() -> str:
    """Return the mobile execution target: 'local' (default) or 'browserstack'."""
    provider = _get("MOBILE_PROVIDER", LOCAL).lower()
    return provider if provider in (LOCAL, BROWSERSTACK) else LOCAL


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


def _get_float(name: str, default: float = 0.0) -> float:
    """Read a float environment variable, falling back on unparseable values."""
    try:
        return float(_get(name, str(default)))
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


def aapt_path() -> Optional[str]:
    """Path to `aapt` from the newest SDK build-tools, or None."""
    sdk = _find_android_sdk()
    if not sdk:
        return None
    build_tools = Path(sdk) / "build-tools"
    if not build_tools.is_dir():
        return None
    exe = "aapt.exe" if os.name == "nt" else "aapt"
    for version_dir in sorted((d for d in build_tools.iterdir() if d.is_dir()), reverse=True):
        candidate = version_dir / exe
        if candidate.is_file():
            return str(candidate)
    return None


def is_prototype_build(path) -> bool:
    """
    Whether a build file is the product owners' prototype rather than a real build.

    Args:
        path: Path or filename of a build

    Returns:
        True when the name marks it as the prototype
    """
    return PROTOTYPE_MARKER in Path(path).name.lower()


def newest_build(
    build_dir: str,
    suffixes: List[str],
    prototypes: bool = False,
) -> Optional[str]:
    """
    Newest build of one role in build_dir (relative to the project root).

    Args:
        build_dir: Folder to scan
        suffixes: Extensions that count, e.g. ['.apk']
        prototypes: False returns the newest *real build*, skipping prototypes;
            True returns the newest prototype instead

    Returns:
        Path to the newest matching build, or None
    """
    root = Path(build_dir)
    if not root.is_absolute():
        root = PROJECT_ROOT / root
    if not root.is_dir():
        return None
    builds = [
        p for p in root.iterdir()
        if p.suffix.lower() in suffixes and is_prototype_build(p) == prototypes
    ]
    builds.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return str(builds[0]) if builds else None


def build_suffixes(platform: str) -> List[str]:
    """
    The file extensions a build takes on a platform.

    A .app bundle (simulator) is a directory, an .ipa (real device) a zip; both
    are valid values for the Appium `app` capability.
    """
    return [".ipa", ".app"] if platform == IOS else [".apk"]


def newest_apk(build_dir: str) -> Optional[str]:
    """Newest non-prototype .apk in build_dir, or None."""
    return newest_build(build_dir, [".apk"])


def newest_ipa(build_dir: str) -> Optional[str]:
    """Newest non-prototype iOS build in build_dir, or None."""
    return newest_build(build_dir, [".ipa", ".app"])


def get_app_target() -> str:
    """
    Which app a session installs: the build under test, or the prototype.

    Returns:
        'build' (default) or 'prototype'
    """
    target = _get("APP_TARGET", BUILD).lower()
    return target if target in (BUILD, PROTOTYPE) else BUILD


def resolve_build_path(platform: Optional[str] = None) -> str:
    """
    The **build under test** for the given (or configured) platform.

    Android: explicit ANDROID_APP_PATH, else the newest .apk in the build dir.
    iOS:     explicit IOS_APP_PATH, else the newest .ipa/.app in the build dir.

    Prototypes are excluded by name, so dropping a fresh prototype into the
    build dir can never silently redirect the functional suite at it.

    Args:
        platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env

    Returns:
        Path to the build, or '' when there is none (run against the installed app)
    """
    if (platform or get_platform()).lower() == IOS:
        ios = IOSSettings.from_env()
        return ios.app_path or newest_ipa(ios.build_dir) or ""
    cfg = AndroidSettings.from_env()
    return cfg.app_path or newest_apk(cfg.build_dir) or ""


def resolve_prototype_path(platform: Optional[str] = None) -> str:
    """
    The **prototype** for the given (or configured) platform — the UI/UX
    reference the visual baselines are captured from.

    Looked for in three places, in order:
      1. PROTOTYPE_APP_PATH, when set explicitly
      2. the newest build in PROTOTYPE_DIR (`builds/prototype/` by default) —
         the unambiguous home, where the filename does not matter
      3. the newest file in the build dir whose name contains 'prototype'

    Args:
        platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env

    Returns:
        Path to the prototype, or '' when none is present for this platform
    """
    target = (platform or get_platform()).lower()
    explicit = _get("PROTOTYPE_APP_PATH")
    if explicit:
        return explicit

    suffixes = build_suffixes(target)
    # Anything in the dedicated folder is the prototype, whatever it is called —
    # which is why that folder is the recommended home for a file replaced often.
    prototype_dir = _get("PROTOTYPE_DIR", "builds/prototype")
    for prototypes in (True, False):
        found = newest_build(prototype_dir, suffixes, prototypes=prototypes)
        if found:
            return found

    build_dir = IOSSettings.from_env().build_dir if target == IOS \
        else AndroidSettings.from_env().build_dir
    return newest_build(build_dir, suffixes, prototypes=True) or ""


def resolve_app_path(platform: Optional[str] = None) -> str:
    """
    The app this session installs, honouring APP_TARGET.

    Defaults to the build under test; `APP_TARGET=prototype` selects the
    prototype instead, which is how a visual baseline is captured from it.

    Args:
        platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env

    Returns:
        Path to the app, or '' when there is none for that role
    """
    if get_app_target() == PROTOTYPE:
        return resolve_prototype_path(platform)
    return resolve_build_path(platform)


_BADGING_CACHE: Dict[str, Dict[str, str]] = {}


def apk_badging(apk_path: str) -> Dict[str, str]:
    """Read {'package', 'activity'} from an APK via aapt; empty dict on failure."""
    if not apk_path:
        return {}
    if apk_path in _BADGING_CACHE:
        return _BADGING_CACHE[apk_path]
    aapt = aapt_path()
    result: Dict[str, str] = {}
    if aapt and Path(apk_path).is_file():
        try:
            out = subprocess.run(
                [aapt, "dump", "badging", apk_path],
                capture_output=True, text=True, timeout=60, check=False,
            ).stdout
            pkg = re.search(r"package: name='([^']+)'", out)
            act = re.search(r"launchable-activity: name='([^']+)'", out)
            if pkg:
                result["package"] = pkg.group(1)
            if act:
                result["activity"] = act.group(1)
        except (OSError, subprocess.TimeoutExpired):
            pass
    _BADGING_CACHE[apk_path] = result
    return result


_IPA_CACHE: Dict[str, Dict[str, str]] = {}


def ipa_metadata(app_path: str) -> Dict[str, str]:
    """
    Read an iOS build's Info.plist without needing macOS or Xcode.

    An .ipa is a zip holding `Payload/<Name>.app/Info.plist`; a .app is that
    directory on disk. Both plists are usually in Apple's binary format, which
    `plistlib` decodes natively — so the bundle id never has to be hand-copied
    into .env, exactly as the Android side reads it from the APK manifest.

    Args:
        app_path: Path to a .ipa file or .app bundle

    Returns:
        {'bundle_id', 'name', 'version', 'build', 'min_os', 'device_only'};
        empty dict when the build is missing or unreadable
    """
    if not app_path:
        return {}
    if app_path in _IPA_CACHE:
        return _IPA_CACHE[app_path]

    path = Path(app_path)
    plist: Dict = {}
    try:
        if path.is_dir():
            info = path / "Info.plist"
            if info.is_file():
                plist = plistlib.loads(info.read_bytes())
        elif path.is_file():
            with zipfile.ZipFile(path) as archive:
                names = [
                    n for n in archive.namelist()
                    if n.startswith("Payload/") and n.endswith(".app/Info.plist")
                    and n.count("/") == 2  # the app's own plist, not a nested framework's
                ]
                if names:
                    plist = plistlib.loads(archive.read(names[0]))
    except (OSError, zipfile.BadZipFile, plistlib.InvalidFileException, ValueError):
        plist = {}

    result: Dict[str, str] = {}
    if plist:
        # An .ipa built for iPhoneOS is signed for real hardware and will not
        # install on a simulator — worth surfacing before a session is attempted.
        platforms = plist.get("CFBundleSupportedPlatforms") or []
        result = {
            "bundle_id": plist.get("CFBundleIdentifier", ""),
            "name": plist.get("CFBundleDisplayName") or plist.get("CFBundleName", ""),
            "version": plist.get("CFBundleShortVersionString", ""),
            "build": str(plist.get("CFBundleVersion", "")),
            "min_os": plist.get("MinimumOSVersion", ""),
            "device_only": "true" if "iPhoneOS" in platforms else "false",
        }
    _IPA_CACHE[app_path] = result
    return result


def effective_bundle_id() -> str:
    """The bundle id under test: the .ipa's own when testing a build, else the env value."""
    app = resolve_app_path(IOS)
    if app:
        bundle_id = ipa_metadata(app).get("bundle_id")
        if bundle_id:
            return bundle_id
    return IOSSettings.from_env().bundle_id


def effective_app_package() -> str:
    """
    The app id under test for the configured platform.

    Android's package and iOS's bundle id play the same role (identify the app
    to launch, terminate and foreground-check), so callers that only need "the
    app under test" use this and stay platform-agnostic.
    """
    if get_platform() == IOS:
        return effective_bundle_id()
    apk = resolve_app_path(ANDROID)
    if apk:
        pkg = apk_badging(apk).get("package")
        if pkg:
            return pkg
    return AndroidSettings.from_env().app_package


def effective_app_activity() -> str:
    """The launch activity: from the APK when testing one, else the env value."""
    apk = resolve_app_path(ANDROID)
    if apk:
        act = apk_badging(apk).get("activity")
        if act:
            return act
    return AndroidSettings.from_env().app_activity


def ios_local_supported() -> bool:
    """
    Whether an iOS session can run on *this* machine.

    XCUITest drives the device through WebDriverAgent, which Appium builds with
    Xcode — macOS only. Everywhere else the iOS path runs on cloud devices
    (MOBILE_PROVIDER=browserstack).
    """
    return sys.platform == "darwin"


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
class VisualSettings:
    """Screenshot-conformance settings for the mobile UI vs the prototype baseline."""

    mode: str          # 'baseline' (capture) or 'compare' (diff)
    threshold: float   # max mismatch ratio for a pass, e.g. 0.02 = 2%
    baseline_dir: str
    output_dir: str

    @classmethod
    def from_env(cls) -> "VisualSettings":
        """Build visual settings from the environment."""
        return cls(
            mode=_get("VISUAL_MODE", "compare").lower(),
            threshold=_get_float("VISUAL_THRESHOLD", 0.02),
            baseline_dir=_get("VISUAL_BASELINE_DIR", "visual/baseline"),
            output_dir=_get("VISUAL_OUTPUT_DIR", "reports/visual"),
        )


@dataclass(frozen=True)
class BrowserStackSettings:
    """
    BrowserStack App Automate settings for running the mobile suite on cloud
    devices instead of a local one. The app is uploaded once (see
    scripts/upload_browserstack.py) and referenced by its bs://<hash> URL.

    App, device and OS version are per-platform: the Android build and the iOS
    build are different uploads and run on different hardware, so `_IOS`-suffixed
    variables select the iOS run and the unsuffixed ones the Android run. The
    credentials and the project/build names are shared, so both platforms' runs
    group under one build in the dashboard.

    The **app** additionally varies by APP_TARGET, so `APP_TARGET=prototype`
    means the same thing on a cloud device as it does locally: a `_PROTOTYPE`
    variable holds that platform's uploaded reference build. Device and OS
    version deliberately do *not* vary by role — a visual baseline is only
    comparable to a diff taken on identical hardware, so both roles run on the
    device the platform's variables name.
    """

    username: str
    access_key: str
    app: str          # bs://<hash> (uploaded build) — the app under test
    device: str       # e.g. "Google Pixel 7" / "iPhone 14"
    os_version: str   # e.g. "13.0" / "16"
    project: str
    build: str
    platform: str     # which platform this instance was resolved for
    role: str         # which app role this instance was resolved for

    HUB_URL = "https://hub-cloud.browserstack.com/wd/hub"
    UPLOAD_URL = "https://api-cloud.browserstack.com/app-automate/upload"
    DEVICES_URL = "https://api-cloud.browserstack.com/app-automate/devices.json"

    @classmethod
    def from_env(
        cls,
        platform: Optional[str] = None,
        role: Optional[str] = None,
    ) -> "BrowserStackSettings":
        """
        Build BrowserStack settings for a platform and app role.

        Args:
            platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env
            role: 'build' or 'prototype'; defaults to APP_TARGET from .env

        Returns:
            Populated BrowserStackSettings instance
        """
        target = (platform or get_platform()).lower()
        app_role = (role or get_app_target()).lower()
        suffix = "_IOS" if target == IOS else ""
        return cls(
            username=_get("BROWSERSTACK_USERNAME"),
            access_key=_get("BROWSERSTACK_ACCESS_KEY"),
            app=_get(cls._app_var(target, app_role)),
            device=_get(
                f"BROWSERSTACK_DEVICE{suffix}",
                "iPhone 14" if target == IOS else "Google Pixel 7",
            ),
            os_version=_get(
                f"BROWSERSTACK_OS_VERSION{suffix}",
                "16" if target == IOS else "13.0",
            ),
            project=_get("BROWSERSTACK_PROJECT", "Patrika Mobile"),
            build=_get("BROWSERSTACK_BUILD", "patrika-2.0"),
            platform=target,
            role=app_role,
        )

    @staticmethod
    def _app_var(platform: str, role: str) -> str:
        """The .env variable holding the uploaded app for a platform and role."""
        name = "BROWSERSTACK_APP"
        if platform == IOS:
            name += "_IOS"
        if role == PROTOTYPE:
            name += "_PROTOTYPE"
        return name

    @property
    def is_configured(self) -> bool:
        """Whether credentials are present."""
        return bool(self.username and self.access_key)

    @property
    def app_env_var(self) -> str:
        """The .env variable this platform's and role's uploaded app URL belongs in."""
        return self._app_var(self.platform, self.role)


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
    build_dir: str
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
            # Folder scanned for the newest .apk when ANDROID_APP_PATH is blank.
            build_dir=_get("ANDROID_BUILD_DIR", "builds"),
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
    build_dir: str
    no_reset: bool
    full_reset: bool
    auto_accept_alerts: bool
    new_command_timeout: int
    element_timeout: int
    wda_launch_timeout: int

    @classmethod
    def from_env(cls) -> "IOSSettings":
        """
        Build iOS capabilities from the environment.

        Returns:
            Populated IOSSettings instance
        """
        return cls(
            device_name=_get("IOS_DEVICE_NAME", "iPhone 14"),
            udid=_get("IOS_UDID"),
            platform_version=_get("IOS_PLATFORM_VERSION", "16"),
            # The bundle id of the build in builds/ — read from its Info.plist
            # when one is present, so this is only the fallback.
            bundle_id=_get("IOS_BUNDLE_ID", "com.patrika.mobileapp"),
            app_path=_get("IOS_APP_PATH"),
            # Folder scanned for the newest .ipa/.app when IOS_APP_PATH is blank.
            build_dir=_get("IOS_BUILD_DIR", "builds"),
            no_reset=_get_bool("IOS_NO_RESET", True),
            full_reset=_get_bool("IOS_FULL_RESET", False),
            # iOS prompts for notifications/tracking on first launch; left
            # unanswered they cover the feed exactly as an ad interstitial does.
            auto_accept_alerts=_get_bool("IOS_AUTO_ACCEPT_ALERTS", True),
            new_command_timeout=_get_int("MOBILE_NEW_COMMAND_TIMEOUT", 120),
            element_timeout=_get_int("MOBILE_ELEMENT_TIMEOUT", 20),
            # Appium builds and installs WebDriverAgent on first run; 120s is
            # comfortable on a warm machine, tight on a cold cloud device.
            wda_launch_timeout=_get_int("IOS_WDA_LAUNCH_TIMEOUT", 180),
        )


@dataclass(frozen=True)
class SignInSettings:
    """
    The account first-run sign-in uses.

    The app gates its feed behind a mobile-number + OTP verification, so every
    feed-level test needs credentials before it can see a single story. These
    live in .env rather than in the tests: the number is environment-specific,
    and a real OTP cannot be received on a cloud device — this only works
    against a build whose backend accepts a fixed test pair.
    """

    mobile: str
    otp: str
    country_code: str

    @classmethod
    def from_env(cls) -> "SignInSettings":
        """Build the test account from the environment."""
        return cls(
            mobile=_get("TEST_MOBILE_NUMBER", "9999999999"),
            otp=_get("TEST_OTP", "1234"),
            country_code=_get("TEST_COUNTRY_CODE", "+91"),
        )

    @property
    def is_configured(self) -> bool:
        """Whether both a number and an OTP are set."""
        return bool(self.mobile and self.otp)


@dataclass(frozen=True)
class ProfileSettings:
    """
    The profile the first-run form is filled with.

    A first-run step between category selection and the feed asks for a name,
    gender and date of birth, and will not let a session past until it has all
    three. Like the sign-in credentials, these live in .env rather than in the
    screen object: they identify a test account, not the product's behaviour.
    """

    name: str
    gender: str          # 'male' | 'female' | 'other' — matches the app's id suffixes
    date_of_birth: str   # d/m/yyyy

    @classmethod
    def from_env(cls) -> "ProfileSettings":
        """Build the test profile from the environment."""
        return cls(
            name=_get("PROFILE_NAME", "PatrikaAutomationUser"),
            gender=_get("PROFILE_GENDER", "female").lower(),
            date_of_birth=_get("PROFILE_DOB", "1/1/1980"),
        )

    @property
    def dob_parts(self) -> Dict[str, str]:
        """
        The date of birth split for a picker that asks per field.

        Returns:
            {'day', 'month', 'year'}; empty strings when unparseable
        """
        parts = self.date_of_birth.replace("-", "/").split("/")
        if len(parts) != 3:
            return {"day": "", "month": "", "year": ""}
        return {"day": parts[0].strip(), "month": parts[1].strip(), "year": parts[2].strip()}


def element_timeout() -> int:
    """
    Return the default explicit-wait timeout for mobile element lookups.

    Returns:
        Timeout in seconds
    """
    return _get_int("MOBILE_ELEMENT_TIMEOUT", 20)
