"""Unified configuration package for the web (Playwright) and mobile (Appium) layers."""

from config.settings import (
    AndroidSettings,
    AppiumSettings,
    IOSSettings,
    WebSettings,
    ensure_android_env,
    get_platform,
)

__all__ = [
    "AndroidSettings",
    "AppiumSettings",
    "IOSSettings",
    "WebSettings",
    "ensure_android_env",
    "get_platform",
]
