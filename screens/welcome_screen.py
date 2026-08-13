"""
Welcome / onboarding screen object.

The iOS build opens on a welcome screen — a language toggle (हिंदी / English)
and a "चलिए शुरू करें" call to action — and the news feed sits behind it. This
was invisible until the first real iOS session: five feed tests failed against
it, and `test_app_launches` still passed, because the app *was* foreground; it
simply was not on the screen the tests assumed.

Unlike the home screen, this one is a pleasure to locate. React Native's testID
lands on `accessibilityIdentifier` (iOS `name`) and on `resource-id` (Android),
and this screen sets one on every control:

    welcome-screen  welcome-logo  welcome-cta
    patrika-language-toggle{,-hi,-en}

Those were read off a live iPhone 14 session on 11 Aug 2026. `onboarding-categories`
comes from the shipped bundle's string table rather than a live screen, so the
category step is handled defensively: taken if present, skipped if not.
"""

from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver

from screens.base_screen import BaseScreen, label_locator, test_id_locator


class WelcomeScreen(BaseScreen):
    """First-run onboarding: pick a language, then continue into the app."""

    # One testID per control in the source, but it does not arrive the same way
    # on both platforms — iOS gets an accessibility id, Android a resource-id —
    # so `test_id_locator` does that translation rather than each screen.
    SCREEN = test_id_locator("welcome-screen")
    LOGO = test_id_locator("welcome-logo")
    CTA = test_id_locator("welcome-cta")

    LANGUAGE_TOGGLE = test_id_locator("patrika-language-toggle")
    LANGUAGE_HINDI = test_id_locator("patrika-language-toggle-hi")
    LANGUAGE_ENGLISH = test_id_locator("patrika-language-toggle-en")

    # A second onboarding step seen in the bundle but not yet on a live screen.
    CATEGORIES = test_id_locator("onboarding-categories")

    # The CTA by its copy, for a build that has not been instrumented yet.
    CTA_BY_LABEL = label_locator("चलिए शुरू करें")

    def __init__(self, driver: WebDriver):
        """
        Initialize the welcome screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 10) -> bool:
        """
        Whether onboarding is currently in front of the app.

        Args:
            timeout: How long to wait for it to appear, in seconds

        Returns:
            True when the welcome screen is on display
        """
        return self.is_visible(self.SCREEN, timeout=timeout)

    def choose_language(self, language: str = "hi") -> bool:
        """
        Select the content language.

        Hindi by default: the feed assertions elsewhere are the app's own Hindi
        strings, so choosing English here would fail them for the wrong reason.

        Args:
            language: 'hi' or 'en'

        Returns:
            True when the toggle was found and tapped
        """
        locator = self.LANGUAGE_ENGLISH if language == "en" else self.LANGUAGE_HINDI
        if not self.is_visible(locator, timeout=5):
            return False
        self.click(locator)
        return True

    def complete(self, language: str = "hi", timeout: int = 20) -> bool:
        """
        
        Walk onboarding through to the app, if it is showing at all.

        Safe to call unconditionally: a build that has already been through
        onboarding (or never shows it) returns False without touching anything,
        which is what lets the home-screen fixture call this every session.

        Args:
            language: Content language to select
            timeout: How long to wait for the welcome screen

        Returns:
            True when onboarding was present and completed
        """
        if not self.is_showing(timeout=timeout):
            return False

        self.choose_language(language)
        if self.is_visible(self.CTA, timeout=5):
            self.click(self.CTA)

        # The category step follows on some builds; take its default and move on.
        if self.is_visible(self.CATEGORIES, timeout=5) and self.is_visible(self.CTA, timeout=3):
            self.click(self.CTA)

        # Permission prompts often follow the first tap, not the launch.
        self.dismiss_system_alerts()
        return True
