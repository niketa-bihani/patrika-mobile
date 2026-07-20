"""Shared driver plumbing for the unified web + mobile framework."""

from core.driver_factory import (
    AppiumServer,
    create_mobile_driver,
    list_android_devices,
    is_appium_running,
)

__all__ = [
    "AppiumServer",
    "create_mobile_driver",
    "list_android_devices",
    "is_appium_running",
]
