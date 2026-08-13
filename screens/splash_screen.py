"""
Splash screen object — the first thing the app draws.

Deliberately thin, and honestly so: neither build carries a `testID` for this
screen (searched both bundles for `splash-screen`, `app-splash` and friends —
absent from each). There is nothing to locate by id, so readiness is defined the
only way it can be: the app is foreground, and the splash has given way to the
screen behind it.

That makes this less a page object than a gate — `wait_until_done()` is what the
screens after it depend on, and it exists so no other screen has to open with a
bare `sleep`.
"""

from typing import Optional

from appium.webdriver.webdriver import WebDriver

from config.settings import effective_app_package
from screens.base_screen import BaseScreen, test_id_locator


class SplashScreen(BaseScreen):
    """The launch screen, and waiting for it to hand over."""

    # The logo the welcome screen also shows; the first thing with an id to
    # appear once the splash is done on a first run.
    WELCOME_LOGO = test_id_locator("welcome-logo")
    APP_ROOT = test_id_locator("patrika-view")

    def __init__(self, driver: WebDriver):
        """
        Initialize the splash screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_app_launched(self) -> bool:
        """
        Whether the app itself reached the foreground.

        Returns:
            True when the app under test is the one on screen
        """
        return self.is_app_foreground(effective_app_package())

    def wait_until_done(self, timeout: int = 60) -> bool:
        """
        Wait for the splash to give way to the app's first real screen.

        Waits for content rather than for the splash to vanish: the splash has
        no id to watch for the absence of, and "something with an id rendered"
        is the same signal without depending on one.

        Args:
            timeout: Maximum time to wait, in seconds

        Returns:
            True once the app has drawn a screen behind the splash
        """
        return self.is_visible(self.APP_ROOT, timeout=timeout)

    def take_launch_screenshot(self, name: Optional[str] = None) -> str:
        """
        Capture the splash for visual conformance.

        Args:
            name: File name; defaults to 'splash.png'

        Returns:
            Path to the saved screenshot
        """
        return self.take_screenshot(name or "splash.png")
