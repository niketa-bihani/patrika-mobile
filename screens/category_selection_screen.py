"""
Category-selection screen object.

Where the reader picks the topics their feed is built from — the first screen
past sign-in, reached on a Pixel 7 on 13 Aug 2026.

Everything here is read from that live hierarchy, and it corrected two things a
bundle-only reading had got wrong. `onboarding-categories` exists as a string in
both builds but is **not** what the screen renders; the container is the shared
`patrika-scroll-view`. And the heading is "आपको क्या पसंद है?" — "अपनी कैटेगरी चुनिए"
is how the *processing* screen refers to this step, not what this screen says.

The useful structure is the widget class, not an id: categories are `CheckBox`
nodes and the continue control is a `Button`, while both share the component id
`patrika-pressable`. That is what separates them.

Two behaviours worth knowing:

* **Continue is disabled until three are chosen** (`enabled=false`), and its
  label counts down the requirement — `3 विषय चुनें`. So the label is state, not
  identity; match the button by class and let `select()` drive the count.
* Each category's name is its `content-desc`, never its text.
"""

from typing import List

from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver

from screens.base_screen import BaseScreen, label_locator, platform_locator

# The topics offered on a fresh install, in screen order.
CATEGORIES = (
    "दुनिया", "भारत", "व्यापार", "तकनीक", "राजनीति", "खेल", "मनोरंजन",
    "जीवनशैली", "स्वास्थ्य", "विज्ञान", "शिक्षा", "मौसम", "ऑटो",
)

# The app asks for at least this many before it will let you continue.
MINIMUM_CHOICES = 3


class CategorySelectionScreen(BaseScreen):
    """Choosing the topics that shape the feed."""

    HEADING = label_locator("आपको क्या पसंद है?")

    # Categories are checkboxes; the continue control is a button. Both carry
    # the same component id, so the class is what tells them apart.
    CATEGORY_ITEMS = platform_locator(
        android=(AppiumBy.XPATH, "//android.widget.CheckBox"),
        ios=(AppiumBy.XPATH, '//*[@name="patrika-pressable"]'),
    )

    CONTINUE = platform_locator(
        android=(AppiumBy.XPATH, "//android.widget.Button"),
        ios=(AppiumBy.XPATH, '//XCUIElementTypeButton'),
    )

    def __init__(self, driver: WebDriver):
        """
        Initialize the category-selection screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 30) -> bool:
        """
        Whether category selection is on display.

        Returns:
            True when its heading is visible
        """
        return self.is_visible(self.HEADING, timeout=timeout)

    def get_categories(self) -> List[str]:
        """
        Return the topics on offer.

        Returns:
            Category names in screen order
        """
        return self.get_all_labels(self.CATEGORY_ITEMS)

    def select(self, name: str) -> bool:
        """
        Choose one topic by name.

        Args:
            name: The category as displayed, e.g. 'खेल'

        Returns:
            True when it was found and tapped
        """
        locator = label_locator(name)
        if not self.is_visible(locator, timeout=5) and not self.scroll_to_text(name):
            return False
        return self.tap(locator)

    def select_minimum(self) -> int:
        """
        Choose enough topics to satisfy the screen.

        Picks from the top of the list rather than asking for particular
        interests: the point is to get past the gate, and any three will do.

        Returns:
            How many were selected
        """
        chosen = 0
        for name in CATEGORIES:
            if chosen >= MINIMUM_CHOICES:
                break
            if self.select(name):
                chosen += 1
        return chosen

    def is_continue_enabled(self) -> bool:
        """
        Whether the app will let the reader move on.

        Returns:
            True once the minimum number of topics is chosen
        """
        elements = self.find_all(self.CONTINUE)
        if not elements:
            return False
        return (elements[-1].get_attribute("enabled") or "").lower() == "true"

    def continue_onwards(self) -> bool:
        """
        Move past the screen once enough topics are chosen.

        Returns:
            True when the continue control was tapped
        """
        elements = self.find_all(self.CONTINUE)
        if not elements:
            return False
        try:
            elements[-1].click()
            return True
        except Exception:  # noqa: BLE001 - fall back to the locator-based tap
            return self.tap(self.CONTINUE)

    def choose_and_continue(self) -> bool:
        """
        Select the minimum topics and move on, when the screen is showing.

        Safe to call unconditionally — returns False without acting when the
        screen is absent, so first-run steps can be chained.

        Returns:
            True when topics were chosen and the screen advanced
        """
        if not self.is_showing(timeout=15):
            return False
        self.select_minimum()
        return self.continue_onwards()
