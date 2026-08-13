"""
Auto-location screen object — detecting the reader's city.

The thinnest evidence of any screen here, and worth saying plainly. Neither
bundle carries an id for it: `auto-location`, `detect-location`,
`location-permission` and `city-name` are all absent from both builds. What the
bundles do show is the machinery behind it — `reverse-geocode-client`,
`postal-code`, `postal-address-country` — which says the screen exists and how
it works, but not how to address it.

So this leans on two things that *are* observed: the step label the
onboarding-processing screen announces it by (read from a live dump of both
builds), and the OS location permission dialog, which is a system alert and
therefore identical in every app.

Treat the locators here as provisional. This is the screen most likely to need
correcting once a session reaches it — which is exactly why the discovery walk
dumps every screen it passes.
"""

from typing import Optional

from appium.webdriver.webdriver import WebDriver

from config.settings import ANDROID, get_platform
from screens.base_screen import BaseScreen, label_locator, test_id_locator


class AutoLocationScreen(BaseScreen):
    """City detection during first run."""

    # The step label the processing screen lists this by — observed on device.
    HEADING = label_locator("लोकेशन पहचानी जा रही है")

    # Structural fallbacks: the screen renders through the shared components.
    CONTAINER = test_id_locator("patrika-safe-area-view")
    POSTAL_CODE = test_id_locator("postal-code")

    # The OS permission prompt this screen triggers. Android and iOS word it
    # differently, and neither is the app's own string.
    ALLOW_BUTTONS = (
        ("While using the app", "Only this time", "Allow")
        if get_platform() == ANDROID else
        ("Allow While Using App", "Allow Once", "Allow")
    )

    def __init__(self, driver: WebDriver):
        """
        Initialize the auto-location screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 20) -> bool:
        """
        Whether location detection is on display.

        Returns:
            True when its step label is visible
        """
        return self.is_visible(self.HEADING, timeout=timeout)

    def grant_permission(self) -> bool:
        """
        Accept the OS location prompt, whichever wording it uses.

        Tries the app-level buttons first, then the generic alert accept — the
        prompt is a system alert, so on iOS `autoAcceptAlerts` may already have
        taken it before this is reached.

        Returns:
            True when a prompt was found and accepted
        """
        for label in self.ALLOW_BUTTONS:
            locator = label_locator(label)
            if self.is_visible(locator, timeout=4):
                self.click(locator)
                return True
        return self.dismiss_system_alerts() > 0

    def get_detected_city(self) -> Optional[str]:
        """
        Return the city the app settled on, when it shows one.

        Returns:
            The city name, or None when nothing is displayed
        """
        labels = self.get_all_labels(self.CONTAINER)
        return labels[0] if labels else None

    def wait_until_finished(self, timeout: int = 90) -> bool:
        """
        Wait for detection to complete and the screen to move on.

        Args:
            timeout: Maximum time to wait, in seconds

        Returns:
            True once the screen is gone
        """
        return self.wait_for_element_gone(self.HEADING, timeout=timeout)
