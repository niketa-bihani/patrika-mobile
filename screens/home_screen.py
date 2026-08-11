"""
Home Screen Object
Contains locators and methods for the Patrika Hindi News app home feed.

The Android app is a React Native surface: apart from `action_bar_root` and
`android:id/content` it emits **no resource-ids at all**, so nothing here can be
located by id. What it does emit is a `content-desc` on every meaningful node —
the section tabs, each story card (carrying the full headline), and each bottom
nav item. Those are the anchors used below, verified against the live app on
2026-07-20 via `pytest tests/test_locator_discovery.py -s`.

Two consequences worth knowing before editing these locators:

* A story card's headline is its `content-desc`, not its text. The TextViews
  inside a card also cover chips ('@ नई दिल्ली') and timestamps ('51 मिनट पहले'),
  so reading text is unreliable where reading the description is exact.
* Three elements report `scrollable='true'` — a ViewPager and RecyclerView for
  the horizontal section pager, and the ScrollView holding the vertical feed.
  FEED names the ScrollView specifically; a bare `//*[@scrollable='true']`
  matches the pager first and silently scrolls the wrong axis.

The iOS build (`builds/app-release-10Aug-Sprint-1.ipa`, `com.patrika.mobileapp`)
is the same React Native codebase, but its locators come from a different and
much better source: **testID**. One JSX prop reaches both platforms — iOS
`accessibilityIdentifier` (XCUITest `name`) and Android `resource-id` — and this
build sets one on every component.

The ids below were recovered from the build itself: `main.jsbundle` is Hermes
bytecode, and its string table yields `patrika-card`, `patrika-scroll-view`,
`patrika-image`, `btn-shorts-mode` and `search-icon` with unambiguous
boundaries. An earlier attempt guessed at UIKit element types
(`XCUIElementTypeCell`, `TabBar`, `CollectionView`) — a live session found
**zero** of each, as React Native never emits them: it renders into flat
`XCUIElementTypeOther` and only the ids give it structure.

Two consequences:

* `patrika-card`, `patrika-view` and friends are *component-library* ids, shared
  by every instance, so they identify a node's kind, not the node. They make
  good collection locators and bad unique ones.
* Because every element therefore carries a `name`, content is read from
  `label` first (see `_LABEL_ATTRIBUTES`), or every headline would come back as
  the string "patrika-text".

Still unconfirmed on a live screen: the ids marked below are read from the
bundle, not yet seen rendered — the feed sits behind onboarding
(`screens/welcome_screen.py`), which no session had cleared when these were
written. Section tabs and bottom-nav items have no testID in the bundle at all,
so those stay label-driven, off the app's own Hindi strings.
"""

from typing import List

from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver

from config.settings import effective_app_package
from screens.base_screen import BaseScreen, platform_locator

# A story card is a clickable node carrying a content-desc, sitting inside the
# feed. The `not(ancestor::...)` clause keeps the match to the outermost such
# node: the category chip nested inside each card is also clickable and also
# carries a description, and would otherwise be counted as a card of its own.
_CARD = (
    "//android.widget.ScrollView//android.view.ViewGroup"
    "[@clickable='true' and string-length(@content-desc)>0"
    " and not(ancestor::android.view.ViewGroup"
    "[@clickable='true' and string-length(@content-desc)>0])]"
)

# The bottom bar's container, reached through the one item guaranteed present.
_BOTTOM_NAV = "//android.view.ViewGroup[@content-desc='होम']/parent::android.view.ViewGroup"

# The app's own Hindi labels for the section pager and the bottom bar. They come
# from the shared JS layer, so they are identical on both platforms — which is
# what lets iOS locate these by label where the build sets no testID for them.
_SECTION_TAB_LABELS = ("ताजा खबरें", "आपके लिए", "मेरा शहर")
_BOTTOM_NAV_LABELS = ("होम", "वीडियो", "ई-पेपर", "प्रोफाइल")


class HomeScreen(BaseScreen):
    """Home screen object containing locators and screen-specific methods."""

    # ---- Feed ----
    # The vertical feed. Named by class rather than by @scrollable to avoid the
    # horizontal section pager (see the module docstring).
    FEED = platform_locator(
        android=(AppiumBy.XPATH, "//android.widget.ScrollView"),
        # The shared scroll/list component wrapping the feed (from the bundle).
        ios=(AppiumBy.XPATH,
             '//*[@name="patrika-scroll-view" or @name="patrika-flat-list"]'),
    )

    ARTICLE_CARDS = platform_locator(
        android=(AppiumBy.XPATH, _CARD),
        # Every story card is a `patrika-card`. No `not(ancestor::…)` clause is
        # needed as on Android: the id names the card itself, so a nested chip
        # cannot be mistaken for one.
        ios=(AppiumBy.XPATH, '//*[@name="patrika-card"]'),
    )

    # ---- Section tabs: ताजा खबरें / आपके लिए / मेरा शहर ... ----
    # A horizontal pager above the feed. Matched by content-desc, not a TextView
    # child (only the active tab renders one). Excludes the feed ScrollView (story
    # cards), the bottom nav, and the header icons (empty content-desc).
    SECTION_TABS = platform_locator(
        android=(AppiumBy.XPATH,
                 "//android.view.ViewGroup[@clickable='true'"
                 " and string-length(@content-desc)>0"
                 " and not(ancestor::android.widget.ScrollView)"
                 " and not(parent::android.view.ViewGroup"
                 "[android.view.ViewGroup[@content-desc='होम']])]"),
        # No testID for the tabs in the bundle, so they are matched by the label
        # the shared JS layer renders — the same strings the Android side shows.
        ios=(AppiumBy.XPATH,
             " | ".join(f'//*[@label="{tab}"]' for tab in _SECTION_TAB_LABELS)),
    )

    # ---- Bottom nav: होम / वीडियो / (shorts) / ई-पेपर / प्रोफाइल ----
    # There is no XCUIElementTypeTabBar to find — React Native builds the bar out
    # of plain views — so the bar's presence is inferred from its first item.
    BOTTOM_NAV = platform_locator(
        android=(AppiumBy.XPATH, _BOTTOM_NAV),
        ios=(AppiumBy.XPATH, f'//*[@label="{_BOTTOM_NAV_LABELS[0]}"]'),
    )

    BOTTOM_NAV_ITEMS = platform_locator(
        android=(AppiumBy.XPATH, f"{_BOTTOM_NAV}/android.view.ViewGroup"),
        ios=(AppiumBy.XPATH,
             " | ".join(f'//*[@label="{item}"]' for item in _BOTTOM_NAV_LABELS)),
    )

    # The unlabelled centre shorts button, which does carry a testID.
    SHORTS_BUTTON = platform_locator(
        android=(AppiumBy.XPATH, f"{_BOTTOM_NAV}/android.view.ViewGroup[3]"),
        ios=(AppiumBy.ACCESSIBILITY_ID, "btn-shorts-mode"),
    )

    # ---- Header ----
    # Only the notification bell is described; the hamburger and search icons are
    # bare SVGs. Both are located by position relative to the bell, which is the
    # one stable anchor in the header row. Appium indexes this axis in document
    # order, so [1] is the leftmost icon (hamburger) and last() the rightmost
    # before the bell (search) — not the reverse-axis order XPath specifies.
    NOTIFICATIONS_BUTTON = platform_locator(
        android=(AppiumBy.ACCESSIBILITY_ID, "Unread notifications"),
        ios=(AppiumBy.ACCESSIBILITY_ID, "notifications"),
    )

    MENU_BUTTON = platform_locator(
        android=(AppiumBy.XPATH,
                 "(//android.widget.Button[@content-desc='Unread notifications']"
                 "/preceding-sibling::android.view.ViewGroup[@clickable='true'])[1]"),
        ios=(AppiumBy.ACCESSIBILITY_ID, "menu"),
    )

    SEARCH_BUTTON = platform_locator(
        android=(AppiumBy.XPATH,
                 "(//android.widget.Button[@content-desc='Unread notifications']"
                 "/preceding-sibling::android.view.ViewGroup[@clickable='true'])[last()]"),
        # From the bundle: the header search icon is the one header control with
        # an id, so iOS needs none of Android's position-relative-to-the-bell trick.
        ios=(AppiumBy.ACCESSIBILITY_ID, "search-icon"),
    )

    # Interstitial ads and one-time prompts that cover the feed on cold start.
    # These come from the ad SDK and the system, not from the React Native tree,
    # so unlike everything else here they do carry resource-ids.
    DISMISS_BUTTONS = platform_locator(
        android=(AppiumBy.XPATH,
                 "//*[contains(@resource-id, 'close') or "
                 "contains(@resource-id, 'skip') or "
                 "contains(@resource-id, 'dismiss') or "
                 "contains(@content-desc, 'Close') or "
                 "contains(@content-desc, 'Dismiss') or "
                 "contains(@content-desc, 'Interstitial close')]"),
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

        Waits for a story card rather than for the feed container: the
        ScrollView is laid out before the stories arrive over the network, so
        its presence alone does not mean the screen is usable.

        Args:
            timeout: Maximum time to wait, in seconds

        Returns:
            True when at least one story card has rendered
        """
        if self.is_visible(self.ARTICLE_CARDS, timeout=timeout):
            return True
        # A permission dialog can appear a beat *after* launch, i.e. after the
        # fixture already dismissed what was on screen. Clear it and re-check
        # before reporting the feed as never loading.
        if self.dismiss_system_alerts():
            return self.is_visible(self.ARTICLE_CARDS, timeout=timeout)
        return False

    def dismiss_interstitials(self, attempts: int = 3) -> int:
        """
        Close anything covering the feed: OS permission dialogs first, then ad
        interstitials and first-run prompts.

        The OS dialogs come first because they are modal — while iOS's
        notification prompt is up, nothing inside the app is reachable, so
        hunting for a close button underneath it can only fail.

        Args:
            attempts: How many overlays to try closing

        Returns:
            Number of overlays dismissed
        """
        dismissed = self.dismiss_system_alerts()
        for _ in range(attempts):
            buttons = self.find_all(self.DISMISS_BUTTONS)
            if not buttons:
                break
            try:
                buttons[0].click()
                dismissed += 1
            except Exception:  # noqa: BLE001 - a vanishing overlay is a success, not an error
                break
        return dismissed

    def is_app_in_foreground(self) -> bool:
        """
        Verify the Patrika app (not a browser or launcher) is in the foreground.

        Returns:
            True when the app under test is the one on screen
        """
        return self.is_app_foreground(effective_app_package())

    # ------------------------------------------------------------------ #
    # Feed content
    # ------------------------------------------------------------------ #
    def get_headlines(self) -> List[str]:
        """
        Return the headlines currently rendered in the feed.

        Read from each card's accessible label, which holds the full headline.
        The text nodes inside a card would need filtering — they also carry
        category chips and relative timestamps.

        Returns:
            List of headline strings, in feed order
        """
        return self.get_all_labels(self.ARTICLE_CARDS)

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
            The headline of the opened article

        Raises:
            IndexError: If fewer cards are rendered than the requested index
        """
        cards = self.find_all(self.ARTICLE_CARDS)
        if index >= len(cards):
            raise IndexError(f"Requested card {index} but only {len(cards)} are rendered")
        headline = self.get_label(cards[index])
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
    def get_section_tabs(self) -> List[str]:
        """
        Return the section tabs above the feed.

        Returns:
            Tab labels, e.g. ['ताजा खबरें', 'आपके लिए', 'मेरा शहर']
        """
        return self.get_all_labels(self.SECTION_TABS)

    def open_section(self, name: str) -> bool:
        """
        Switch to a section tab by its label.

        Args:
            name: Tab label as displayed, e.g. 'मेरा शहर'

        Returns:
            True when the tab was found and tapped
        """
        locator = (AppiumBy.ACCESSIBILITY_ID, name)
        if not self.is_visible(locator, timeout=5):
            return False
        self.click(locator)
        return True

    def get_bottom_nav_labels(self) -> List[str]:
        """
        Return the labels shown in the bottom tab bar.

        The centre shorts button is unlabelled and so is absent from the result.

        Returns:
            List of tab labels; empty when the bottom nav is not rendered
        """
        if not self.is_present(self.BOTTOM_NAV):
            return []
        return self.get_all_labels(self.BOTTOM_NAV_ITEMS)

    def open_bottom_nav(self, name: str) -> bool:
        """
        Tap a bottom nav destination by its label.

        Args:
            name: Nav label as displayed, e.g. 'ई-पेपर'

        Returns:
            True when the destination was found and tapped
        """
        locator = (AppiumBy.ACCESSIBILITY_ID, name)
        if not self.is_visible(locator, timeout=5):
            return False
        self.click(locator)
        return True

    def open_navigation_drawer(self) -> bool:
        """
        Open the side navigation drawer from the header.

        Returns:
            True when the drawer toggle was found and tapped
        """
        if not self.is_visible(self.MENU_BUTTON, timeout=5):
            return False
        self.click(self.MENU_BUTTON)
        return True

    def open_search(self) -> bool:
        """
        Open search from the header.

        Returns:
            True when the search icon was found and tapped
        """
        if not self.is_visible(self.SEARCH_BUTTON, timeout=5):
            return False
        self.click(self.SEARCH_BUTTON)
        return True

    def open_notifications(self) -> bool:
        """
        Open the notifications screen from the header bell.

        Returns:
            True when the bell was found and tapped
        """
        if not self.is_visible(self.NOTIFICATIONS_BUTTON, timeout=5):
            return False
        self.click(self.NOTIFICATIONS_BUTTON)
        return True

    def open_category(self, name: str) -> bool:
        """
        Open a category/section by its visible name.

        Tries the section tabs first, then falls back to scrolling the feed for
        a matching label — categories appear in both places depending on build.

        Args:
            name: Category label as displayed in the app

        Returns:
            True when the category was found and tapped
        """
        if self.open_section(name):
            return True
        if not self.scroll_to_text(name):
            return False
        # The attributes a label can live in differ by platform: text/content-desc
        # under uiautomator2, name/label under XCUITest.
        locator = platform_locator(
            android=(AppiumBy.XPATH, f'//*[@text="{name}" or @content-desc="{name}"]'),
            ios=(AppiumBy.XPATH, f'//*[@name="{name}" or @label="{name}"]'),
        )
        self.click(locator)
        return True
