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

from screens.base_screen import BaseScreen


class WelcomeScreen(BaseScreen):
    """First-run onboarding: pick a language, then continue into the app."""

    # testID reaches both platforms from one JSX prop, so these need no
    # per-platform variant — unusual in this codebase, and worth the note.
    SCREEN = (AppiumBy.ACCESSIBILITY_ID, "welcome-screen")
    LOGO = (AppiumBy.ACCESSIBILITY_ID, "welcome-logo")
    CTA = (AppiumBy.ACCESSIBILITY_ID, "welcome-cta")

    LANGUAGE_TOGGLE = (AppiumBy.ACCESSIBILITY_ID, "patrika-language-toggle")
    LANGUAGE_HINDI = (AppiumBy.ACCESSIBILITY_ID, "patrika-language-toggle-hi")
    LANGUAGE_ENGLISH = (AppiumBy.ACCESSIBILITY_ID, "patrika-language-toggle-en")

    # A second onboarding step seen in the bundle but not yet on a live screen.
    CATEGORIES = (AppiumBy.ACCESSIBILITY_ID, "onboarding-categories")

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
