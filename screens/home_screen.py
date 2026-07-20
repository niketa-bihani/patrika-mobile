"""
Home Screen Object
Contains locators and methods for the Patrika Hindi News app home feed.

⚠️  LOCATOR STATUS: the locators below are *structural* (widget class, scrollable
containers, package-scoped resource-ids) rather than exact resource-ids, because
they have not yet been verified against a running device. They are good enough
for launch/feed smoke tests. To pin them down precisely, run:

    pytest tests/test_locator_discovery.py -s

which dumps the live view hierarchy to reports/page-source/ — then replace the
placeholders here with the real ids. See docs/LOCATOR_DISCOVERY.md.
"""

from typing import List

from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver

from config.settings import AndroidSettings
from screens.base_screen import BaseScreen, platform_locator


# Resource-ids on Android are namespaced by the app package.
PACKAGE = AndroidSettings.from_env().app_package


class HomeScreen(BaseScreen):
    """Home screen object containing locators and screen-specific methods."""

    # ---- Structural locators ----
    # The news feed is a scrollable list; every Patrika build has exactly one.
    FEED = platform_locator(
        android=(AppiumBy.XPATH, "//*[@scrollable='true']"),
        ios=(AppiumBy.XPATH, "//XCUIElementTypeCollectionView | //XCUIElementTypeTable"),
    )

    # Headline text nodes inside the feed.
    HEADLINES = platform_locator(
        android=(AppiumBy.XPATH, "//*[@scrollable='true']//android.widget.TextView"),
        ios=(AppiumBy.XPATH, "//XCUIElementTypeCell//XCUIElementTypeStaticText"),
    )

    # Story cards / rows in the feed.
    ARTICLE_CARDS = platform_locator(
        android=(AppiumBy.XPATH, "//*[@scrollable='true']/*"),
        ios=(AppiumBy.XPATH, "//XCUIElementTypeCell"),
    )

    # Top app bar.
    TOOLBAR = platform_locator(
        android=(AppiumBy.XPATH, "//*[contains(@resource-id, 'toolbar')]"),
        ios=(AppiumBy.XPATH, "//XCUIElementTypeNavigationBar"),
    )

    # Bottom tab bar.
    BOTTOM_NAV = platform_locator(
        android=(AppiumBy.XPATH, "//*[contains(@resource-id, 'bottom') or "
                                 "contains(@resource-id, 'navigation')]"),
        ios=(AppiumBy.XPATH, "//XCUIElementTypeTabBar"),
    )

    # Hamburger / drawer toggle.
    MENU_BUTTON = platform_locator(
        android=(AppiumBy.ACCESSIBILITY_ID, "Open navigation drawer"),
        ios=(AppiumBy.ACCESSIBILITY_ID, "menu"),
    )

    # Interstitial ads and one-time prompts that cover the feed on cold start.
    DISMISS_BUTTONS = platform_locator(
        android=(AppiumBy.XPATH,
                 "//*[contains(@resource-id, 'close') or "
                 "contains(@resource-id, 'skip') or "
                 "contains(@content-desc, 'Close') or "
                 "contains(@content-desc, 'Dismiss')]"),
        ios=(AppiumBy.XPATH,
             "//XCUIElementTypeButton[contains(@name, 'Close') or contains(@name, 'Skip')]"),
    )

    def __init__(self, driver: WebDriver):
        """
        Initialize the Home Screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    # ------------------------------------------------------------------ #
    # Launch & readiness
    # ------------------------------------------------------------------ #
    def wait_until_loaded(self, timeout: int = 45) -> bool:
        """
        Wait for the home feed to finish loading past any splash screen.

        Args:
            timeout: Maximum time to wait, in seconds

        Returns:
            True when the scrollable feed is present
        """
        return self.is_visible(self.FEED, timeout=timeout)

    def dismiss_interstitials(self, attempts: int = 3) -> int:
        """
        Close any ad interstitials or first-run prompts covering the feed.

        Args:
            attempts: How many overlays to try closing

        Returns:
            Number of overlays dismissed
        """
        dismissed = 0
        for _ in range(attempts):
            buttons = self.find_all(self.DISMISS_BUTTONS)
            if not buttons:
                break
            try:
                buttons[0].click()
                dismissed += 1
            except Exception:
                break
        return dismissed

    def is_app_in_foreground(self) -> bool:
        """
        Verify the Patrika app (not a browser or launcher) is in the foreground.

        Returns:
            True when the foreground package matches the configured app package
        """
        return self.get_current_package() == PACKAGE

    # ------------------------------------------------------------------ #
    # Feed content
    # ------------------------------------------------------------------ #
    def get_headlines(self, min_length: int = 15) -> List[str]:
        """
        Return the headline texts currently rendered in the feed.

        Short strings are filtered out because the same TextView class is used
        for category chips, timestamps and byline labels.

        Args:
            min_length: Minimum character count for a string to count as a headline

        Returns:
            List of headline strings, in feed order
        """
        return [text for text in self.get_all_texts(self.HEADLINES) if len(text) >= min_length]

    def get_headline_count(self) -> int:
        """
        Return the number of headlines visible in the feed.

        Returns:
            Headline count
        """
        return len(self.get_headlines())

    def get_article_card_count(self) -> int:
        """
        Return the number of story cards rendered in the feed.

        Returns:
            Card count
        """
        return self.count(self.ARTICLE_CARDS)

    def open_article(self, index: int = 0) -> str:
        """
        Open a story from the feed by position.

        Args:
            index: Zero-based position of the card to tap

        Returns:
            The headline text of the opened article

        Raises:
            IndexError: If fewer cards are rendered than the requested index
        """
        cards = self.find_all(self.ARTICLE_CARDS)
        if index >= len(cards):
            raise IndexError(f"Requested card {index} but only {len(cards)} are rendered")
        headline = (cards[index].text or "").strip()
        cards[index].click()
        return headline

    def scroll_feed(self, times: int = 1) -> None:
        """
        Scroll down the feed to trigger lazy-loaded stories.

        Args:
            times: Number of swipes to perform
        """
        for _ in range(times):
            self.swipe_up()

    def pull_to_refresh(self) -> None:
        """Pull down from the top of the feed to trigger a refresh."""
        self.swipe_down(ratio=0.5)

    # ------------------------------------------------------------------ #
    # Navigation
    # ------------------------------------------------------------------ #
    def open_navigation_drawer(self) -> bool:
        """
        Open the side navigation drawer.

        Returns:
            True when the drawer toggle was found and tapped
        """
        if not self.is_visible(self.MENU_BUTTON, timeout=5):
            return False
        self.click(self.MENU_BUTTON)
        return True

    def get_bottom_nav_labels(self) -> List[str]:
        """
        Return the labels shown in the bottom tab bar.

        Returns:
            List of tab labels; empty when the app has no bottom nav
        """
        if not self.is_present(self.BOTTOM_NAV):
            return []
        nav_locator = (
            self.BOTTOM_NAV[0],
            self.BOTTOM_NAV[1] + "//*[@text != '' or @label != '']",
        )
        return self.get_all_texts(nav_locator)

    def open_category(self, name: str) -> bool:
        """
        Open a category/section by its visible name (e.g. 'खेल', 'ई-पेपर').

        Args:
            name: Category label as displayed in the app

        Returns:
            True when the category was found and tapped
        """
        if not self.scroll_to_text(name):
            return False
        locator = (AppiumBy.XPATH, f'//*[@text="{name}" or @label="{name}" or @name="{name}"]')
        self.click(locator)
        return True
