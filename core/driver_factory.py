"""
Mobile Driver Factory

Owns everything between "pytest wants a mobile session" and "here is a live
Appium driver": locating/starting the Appium server, checking that a device is
actually attached, and creating the WebDriver with the right capabilities.
"""

import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from appium import webdriver
from appium.webdriver.webdriver import WebDriver

from config.capabilities import build_browserstack_options, build_options
from config.settings import (
    ANDROID,
    BROWSERSTACK,
    IOS,
    AppiumSettings,
    BrowserStackSettings,
    adb_path,
    ensure_android_env,
    get_mobile_provider,
    get_platform,
    ios_local_supported,
)


def is_appium_running(url: Optional[str] = None, timeout: float = 3.0) -> bool:
    """
    Check whether an Appium server is answering on the configured URL.

    Args:
        url: Appium base URL; defaults to the one built from .env
        timeout: Socket timeout in seconds

    Returns:
        True when the server's /status endpoint responds successfully
    """
    base = (url or AppiumSettings.from_env().url).rstrip("/")
    try:
        with urllib.request.urlopen(f"{base}/status", timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return response.status == 200 and "value" in payload
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError):
        return False


class AppiumServer:
    """
    Lifecycle manager for a locally spawned Appium server.

    Starting the server is a no-op when one is already listening, so a
    developer running `appium` in their own terminal is never interrupted.
    """

    def __init__(self, settings: Optional[AppiumSettings] = None):
        """
        Initialize the server manager.

        Args:
            settings: Appium connection settings; defaults to values from .env
        """
        self.settings = settings or AppiumSettings.from_env()
        self._process: Optional[subprocess.Popen] = None
        self._log_file = None
        # True only when *this* object spawned the server, so stop() never
        # kills a server the developer started themselves.
        self._owns_process = False

    @property
    def url(self) -> str:
        """
        Return the Appium server URL.

        Returns:
            Server URL, e.g. 'http://127.0.0.1:4723'
        """
        return self.settings.url

    def start(self) -> bool:
        """
        Start the Appium server if one is not already running.

        Returns:
            True when a server is reachable by the time this returns

        Raises:
            RuntimeError: If the `appium` executable cannot be found on PATH
        """
        if is_appium_running(self.url):
            # ASCII only: a redirected run on Windows encodes stdout as cp1252,
            # and a non-encodable character raises mid-run.
            print(f"[appium] Reusing server already running at {self.url}")
            return True

        if not self.settings.auto_start:
            return False

        executable = shutil.which("appium")
        if not executable:
            raise RuntimeError(
                "Appium executable not found on PATH. Install it with "
                "`npm install -g appium`, or start the server manually and set "
                "APPIUM_AUTO_START=false in .env."
            )

        ensure_android_env()
        os.makedirs("reports", exist_ok=True)
        self._log_file = open("reports/appium-server.log", "w", encoding="utf-8")

        print(f"[appium] Starting server on {self.url} ...")
        self._process = subprocess.Popen(
            [
                executable,
                "--address", self.settings.host,
                "--port", str(self.settings.port),
                "--base-path", self.settings.base_path,
                "--log-timestamp",
            ],
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            shell=(os.name == "nt"),
        )
        self._owns_process = True

        deadline = time.time() + self.settings.start_timeout
        while time.time() < deadline:
            if is_appium_running(self.url):
                print(f"[appium] Server ready at {self.url}")
                return True
            if self._process.poll() is not None:
                self._close_log()
                raise RuntimeError(
                    "Appium server exited during startup. "
                    "See reports/appium-server.log for details."
                )
            time.sleep(1)

        self.stop()
        raise RuntimeError(
            f"Appium server did not become ready within "
            f"{self.settings.start_timeout}s. See reports/appium-server.log."
        )

    def stop(self) -> None:
        """Stop the Appium server, but only if this manager started it."""
        if self._process and self._owns_process:
            print("[appium] Stopping server ...")
            self._process.terminate()
            try:
                self._process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None
            self._owns_process = False
        self._close_log()

    def _close_log(self) -> None:
        """Close the server log file handle if it is open."""
        if self._log_file:
            self._log_file.close()
            self._log_file = None


def list_android_devices() -> List[str]:
    """
    Return the serials of Android devices/emulators currently attached.

    Returns:
        List of device serials; empty when adb is missing or nothing is attached
    """
    adb = adb_path() or shutil.which("adb")
    if not adb:
        return []
    try:
        result = subprocess.run(
            [adb, "devices"], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return []

    serials = []
    for line in result.stdout.splitlines()[1:]:
        parts = line.split()
        # Only "<serial>\tdevice" counts; skip 'offline' and 'unauthorized'.
        if len(parts) == 2 and parts[1] == "device":
            serials.append(parts[0])
    return serials


def list_ios_devices() -> List[str]:
    """
    Return the UDIDs of real iOS devices attached to this machine.

    Only meaningful on macOS: the lookup goes through Xcode's `xctrace`, and an
    iOS session cannot be driven locally from anywhere else anyway (see
    `ios_local_supported`). Simulators are excluded — the .ipa in builds/ is
    signed for real hardware and will not install on one.

    Returns:
        List of device UDIDs; empty off macOS or when nothing is attached
    """
    if not ios_local_supported():
        return []
    try:
        result = subprocess.run(
            ["xcrun", "xctrace", "list", "devices"],
            capture_output=True, text=True, timeout=60, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []

    udids = []
    for line in result.stdout.splitlines():
        if line.strip().startswith("== Simulators =="):
            break  # everything below this header is a simulator
        match = re.search(r"\(([0-9A-Fa-f-]{25,})\)\s*$", line.strip())
        if match and not line.strip().startswith("My Mac"):
            udids.append(match.group(1))
    return udids


def is_android_app_installed(package: str) -> bool:
    """
    Check whether a package is installed on the attached Android device.

    Args:
        package: Application package id, e.g. 'com.vserv.rajasthanpatrika'

    Returns:
        True when the package is present on the device
    """
    adb = adb_path() or shutil.which("adb")
    if not adb or not package:
        return False
    try:
        result = subprocess.run(
            [adb, "shell", "pm", "list", "packages", package],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return f"package:{package}" in result.stdout


def create_mobile_driver(
    platform: Optional[str] = None,
    overrides: Optional[Dict[str, Any]] = None,
    server_url: Optional[str] = None,
) -> WebDriver:
    """
    Create an Appium WebDriver session for the configured mobile platform.

    Args:
        platform: 'android' or 'ios'; defaults to MOBILE_PLATFORM from .env
        overrides: Extra capabilities merged over the env-derived ones
        server_url: Appium server URL; defaults to the one built from .env

    Returns:
        A connected Appium WebDriver
    """
    target = (platform or get_platform()).lower()
    if get_mobile_provider() == BROWSERSTACK:
        # Cloud run: connect straight to the BrowserStack hub, no local server.
        options = build_browserstack_options(target, overrides)
        url = BrowserStackSettings.HUB_URL
    else:
        if target == ANDROID:
            ensure_android_env()
        options = build_options(target, overrides)
        url = server_url or AppiumSettings.from_env().url

    driver = webdriver.Remote(command_executor=url, options=options)
    driver.implicitly_wait(0)  # Explicit waits only — see screens/base_screen.py
    return driver


__all__ = [
    "ANDROID",
    "IOS",
    "AppiumServer",
    "create_mobile_driver",
    "is_android_app_installed",
    "is_appium_running",
    "list_android_devices",
    "list_ios_devices",
]
