"""
Base Screen class for all screen objects in the mobile automation framework.
Provides common utilities for app interactions.

Deliberately mirrors the method names of the web layer's
`patrika-web/pages/base_page.py` BasePage (click, fill_input, get_text, is_visible,
wait_for_element, take_screenshot, go_back...) so a test reads the same whether
it drives the website or the app. The bodies differ — Playwright is async and
selector-string based, Appium is synchronous and locator-tuple based — but the
vocabulary does not.
"""

import os
from typing import List, Optional, Tuple

from appium.webdriver.applicationstate import ApplicationState
from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver
from appium.webdriver.webelement import WebElement
from selenium.common.exceptions import (
    NoAlertPresentException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.actions import interaction
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from config.settings import ANDROID, element_timeout, get_platform


# A locator is a (strategy, value) tuple, e.g. (AppiumBy.ID, "com.app:id/title").
Locator = Tuple[str, str]


def platform_locator(android: Locator, ios: Locator) -> Locator:
    """
    Pick the locator matching the platform under test.

    Lets a single screen object serve both Android and iOS:

        TITLE = platform_locator(
            android=(AppiumBy.ID, "com.vserv.rajasthanpatrika:id/toolbar_title"),
            ios=(AppiumBy.ACCESSIBILITY_ID, "Patrika"),
        )

    Args:
        android: Locator to use when MOBILE_PLATFORM=android
        ios: Locator to use when MOBILE_PLATFORM=ios

    Returns:
        The locator for the configured platform
    """
    return android if get_platform() == ANDROID else ios


# The attributes carrying an element's accessible label, in priority order.
#
# Android exposes one (`content-desc`). XCUITest exposes `name` — the
# accessibility identifier, i.e. React Native's testID — and `label`, the text a
# user would hear. `label` comes first because this app's testIDs come from a
# shared component library: every instance of its view emits `patrika-view` and
# every text `patrika-text` (confirmed on device, 11 Aug). Reading `name` first
# would return the component's type for every element instead of the headline.
# `name` stays as the fallback for views that set an identifier but no label.
_LABEL_ATTRIBUTES = {
    "android": ("content-desc",),
    "ios": ("label", "name"),
}


# The app renders some labels with non-breaking spaces rather than ordinary
# ones. An XPath written with a normal space then matches nothing and reads
# exactly like a missing element, so both forms are always tried.
NBSP = " "


def test_id_locator(value: str) -> Locator:
    """
    Locate by React Native's `testID`, which lands differently on each platform.

    One JSX prop becomes `accessibilityIdentifier` on iOS — which Appium matches
    as an accessibility id — and `resource-id` on Android, which it does not.
    Android ids are also sometimes package-qualified (`com.app:id/welcome-cta`),
    so the bare value is matched either way.

    Args:
        value: The testID as written in the app's source, e.g. 'welcome-cta'

    Returns:
        The locator for the configured platform
    """
    return platform_locator(
        android=(AppiumBy.XPATH,
                 f'//*[@resource-id="{value}"'
                 f' or substring-after(@resource-id, "/")="{value}"]'),
        ios=(AppiumBy.ACCESSIBILITY_ID, value),
    )


def label_locator(text: str) -> Locator:
    """
    Locate by the visible label, on either platform and either kind of space.

    The fallback for the many screens this app leaves without a testID: the
    only thing distinguishing one `patrika-pressable` from another is the Hindi
    copy it renders.

    Args:
        text: The label as displayed

    Returns:
        The locator for the configured platform
    """
    normal = text.replace(NBSP, " ")
    nbsp = text.replace(" ", NBSP)
    if get_platform() == ANDROID:
        # `contains` on the description, not equality: Android appends the
        # control's state to it, so the OTP button reads
        # '4 अंकों का OTP दर्ज करें, busy' while it is sending. An exact match
        # silently finds nothing and looks like the control is absent.
        return (AppiumBy.XPATH,
                f'//*[@text="{normal}" or @text="{nbsp}"'
                f' or contains(@content-desc, "{normal}")'
                f' or contains(@content-desc, "{nbsp}")]')
    return (AppiumBy.XPATH,
            f'//*[contains(@label, "{normal}") or contains(@label, "{nbsp}")]')


def label_attributes() -> Tuple[str, ...]:
    """
    Return the attribute names holding an element's accessible label.

    The Patrika app is React Native on both platforms and labels almost
    everything through accessibility rather than through text, so screen objects
    read labels rather than text — but the attribute's *name* differs per
    platform. Reading through this keeps one screen object serving both.

    Returns:
        Attribute names to try, in order
    """
    return _LABEL_ATTRIBUTES["android" if get_platform() == ANDROID else "ios"]


class BaseScreen:
    """
    Base class for all screen objects.
    Contains common methods for element interaction, waiting and navigation.
    """

    def __init__(self, driver: WebDriver, timeout: Optional[int] = None):
        """
        Initialize the base screen with an Appium driver.

        Args:
            driver: Appium WebDriver instance
            timeout: Default explicit-wait timeout in seconds; falls back to
                MOBILE_ELEMENT_TIMEOUT from .env
        """
        self.driver = driver
        self.timeout = timeout or element_timeout()

    # ------------------------------------------------------------------ #
    # Element lookup & waiting
    # ------------------------------------------------------------------ #
    def wait_for_element(self, locator: Locator, timeout: Optional[int] = None) -> WebElement:
        """
        Wait for an element to be present in the view hierarchy.

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds

        Returns:
            The located WebElement

        Raises:
            TimeoutException: If the element never appears
        """
        return WebDriverWait(self.driver, timeout or self.timeout).until(
            EC.presence_of_element_located(locator)
        )

    def wait_for_visible(self, locator: Locator, timeout: Optional[int] = None) -> WebElement:
        """
        Wait for an element to be present and displayed.

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds

        Returns:
            The visible WebElement

        Raises:
            TimeoutException: If the element never becomes visible
        """
        return WebDriverWait(self.driver, timeout or self.timeout).until(
            EC.visibility_of_element_located(locator)
        )

    def wait_for_element_gone(self, locator: Locator, timeout: Optional[int] = None) -> bool:
        """
        Wait for an element to disappear (splash screens, spinners, ad overlays).

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds

        Returns:
            True once the element is gone, False if it was still there on timeout
        """
        try:
            WebDriverWait(self.driver, timeout or self.timeout).until(
                EC.invisibility_of_element_located(locator)
            )
            return True
        except TimeoutException:
            return False

    def find(self, locator: Locator, timeout: Optional[int] = None) -> WebElement:
        """
        Find a single element, waiting for it to appear.

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds

        Returns:
            The located WebElement
        """
        return self.wait_for_element(locator, timeout)

    def find_all(self, locator: Locator) -> List[WebElement]:
        """
        Find all elements matching a locator, without waiting.

        Args:
            locator: (strategy, value) tuple

        Returns:
            List of matching elements; empty when none match
        """
        try:
            return self.driver.find_elements(*locator)
        except (NoSuchElementException, WebDriverException):
            return []

    def count(self, locator: Locator) -> int:
        """
        Count the elements matching a locator.

        Args:
            locator: (strategy, value) tuple

        Returns:
            Number of matching elements
        """
        return len(self.find_all(locator))

    # ------------------------------------------------------------------ #
    # Interaction
    # ------------------------------------------------------------------ #
    def click(self, locator: Locator, timeout: Optional[int] = None) -> None:
        """
        Tap an element once it is clickable.

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds
        """
        WebDriverWait(self.driver, timeout or self.timeout).until(
            EC.element_to_be_clickable(locator)
        ).click()

    def tap(self, locator: Locator, timeout: Optional[int] = None) -> bool:
        """
        Tap an element that is present, whether or not it reports as enabled.

        `click` waits for Selenium's element_to_be_clickable, which requires the
        element be *enabled*. That is too strict for this app: React Native sets
        `accessibilityState={{busy: true}}` on a control while it works, which
        Android surfaces as `enabled=false` even though the node stays
        `clickable=true` and a real finger taps it happily. The OTP entry does
        exactly this while the code is being sent — waiting for "clickable"
        there times out against a control the OS considers perfectly tappable.

        Falls back to tapping the element's centre by coordinate when the driver
        refuses the direct click, which is as close to a real finger as Appium
        gets.

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds

        Returns:
            True when the tap was delivered
        """
        element = self.wait_for_element(locator, timeout)
        try:
            element.click()
            return True
        except WebDriverException:
            pass

        try:
            rect = element.rect
        except WebDriverException:
            return False

        x = rect["x"] + rect["width"] // 2
        y = rect["y"] + rect["height"] // 2
        touch = PointerInput(interaction.POINTER_TOUCH, "touch")
        actions = ActionBuilder(self.driver, mouse=touch)
        actions.pointer_action.move_to_location(x, y)
        actions.pointer_action.pointer_down()
        actions.pointer_action.pause(0.1)
        actions.pointer_action.pointer_up()
        try:
            actions.perform()
            return True
        except WebDriverException:
            return False

    def fill_input(self, locator: Locator, text: str, clear: bool = True) -> None:
        """
        Type text into an input field.

        Args:
            locator: (strategy, value) tuple
            text: Text to enter
            clear: Whether to clear any existing value first
        """
        element = self.wait_for_visible(locator)
        if clear:
            element.clear()
        element.send_keys(text)

    def get_text(self, locator: Locator, timeout: Optional[int] = None) -> str:
        """
        Get the text content of an element.

        Args:
            locator: (strategy, value) tuple
            timeout: Override for the default wait, in seconds

        Returns:
            The element's text, stripped
        """
        return (self.wait_for_element(locator, timeout).text or "").strip()

    def get_all_texts(self, locator: Locator) -> List[str]:
        """
        Get the text of every element matching a locator.

        Args:
            locator: (strategy, value) tuple

        Returns:
            List of non-empty text values
        """
        texts = []
        for element in self.find_all(locator):
            try:
                value = (element.text or "").strip()
            except StaleElementReferenceException:
                continue
            if value:
                texts.append(value)
        return texts

    def get_all_attributes(self, locator: Locator, attribute: str) -> List[str]:
        """
        Get one attribute from every element matching a locator.

        The text-based sibling `get_all_texts` is useless on a screen whose
        labels live in `content-desc` rather than `text` — React Native and
        Compose surfaces are usually of that kind.

        Args:
            locator: (strategy, value) tuple
            attribute: Attribute name, e.g. 'content-desc'

        Returns:
            List of non-empty attribute values
        """
        values = []
        for element in self.find_all(locator):
            try:
                value = (element.get_attribute(attribute) or "").strip()
            except StaleElementReferenceException:
                continue
            # uiautomator2 reports an unset attribute as the string "null".
            if value and value != "null":
                values.append(value)
        return values

    def get_all_labels(self, locator: Locator) -> List[str]:
        """
        Get the accessible label of every element matching a locator.

        The platform-agnostic form of `get_all_attributes(locator,
        'content-desc')`: it reads `content-desc` on Android and `name`/`label`
        on iOS, so a screen object's content methods work unchanged on both.

        Args:
            locator: (strategy, value) tuple

        Returns:
            List of non-empty labels, in document order
        """
        attributes = label_attributes()
        labels = []
        for element in self.find_all(locator):
            for attribute in attributes:
                try:
                    value = (element.get_attribute(attribute) or "").strip()
                except StaleElementReferenceException:
                    break
                except WebDriverException:
                    continue
                # uiautomator2 reports an unset attribute as the string "null".
                if value and value != "null":
                    labels.append(value)
                    break
        return labels

    def get_label(self, element: WebElement) -> str:
        """
        Get one element's accessible label, whichever attribute carries it.

        Args:
            element: The element to read

        Returns:
            The label, or an empty string when the element carries none
        """
        for attribute in label_attributes():
            try:
                value = (element.get_attribute(attribute) or "").strip()
            except (StaleElementReferenceException, WebDriverException):
                return ""
            if value and value != "null":
                return value
        return ""

    def get_attribute(self, locator: Locator, attribute: str) -> Optional[str]:
        """
        Get an attribute value from an element.

        Args:
            locator: (strategy, value) tuple
            attribute: Attribute name, e.g. 'content-desc', 'enabled', 'text'

        Returns:
            Attribute value, or None when unset
        """
        return self.wait_for_element(locator).get_attribute(attribute)

    def is_visible(self, locator: Locator, timeout: int = 5) -> bool:
        """
        Check whether an element is visible, without failing the test.

        Args:
            locator: (strategy, value) tuple
            timeout: How long to wait, in seconds

        Returns:
            True if visible within the timeout, False otherwise
        """
        try:
            return self.wait_for_visible(locator, timeout).is_displayed()
        except (TimeoutException, NoSuchElementException, StaleElementReferenceException):
            return False

    def is_present(self, locator: Locator) -> bool:
        """
        Check whether an element exists in the hierarchy at all.

        Args:
            locator: (strategy, value) tuple

        Returns:
            True when at least one element matches
        """
        return self.count(locator) > 0

    # ------------------------------------------------------------------ #
    # Gestures
    # ------------------------------------------------------------------ #
    def swipe(self, start_x: int, start_y: int, end_x: int, end_y: int,
              duration_ms: int = 600) -> None:
        """
        Perform a swipe between two points.

        Implemented with the W3C actions API rather than a driver convenience
        method so it behaves identically on uiautomator2 and XCUITest.

        Args:
            start_x: Starting X coordinate
            start_y: Starting Y coordinate
            end_x: Ending X coordinate
            end_y: Ending Y coordinate
            duration_ms: Duration of the swipe movement in milliseconds
        """
        touch = PointerInput(interaction.POINTER_TOUCH, "touch")
        actions = ActionBuilder(self.driver, mouse=touch)
        actions.pointer_action.move_to_location(start_x, start_y)
        actions.pointer_action.pointer_down()
        actions.pointer_action.pause(duration_ms / 1000)
        actions.pointer_action.move_to_location(end_x, end_y)
        actions.pointer_action.pointer_up()
        actions.perform()

    def swipe_up(self, ratio: float = 0.6) -> None:
        """
        Swipe up, scrolling the content further down the feed.

        Args:
            ratio: Fraction of screen height to travel, 0-1
        """
        size = self.driver.get_window_size()
        width, height = size["width"], size["height"]
        start_y = int(height * 0.75)
        end_y = max(int(start_y - height * ratio), 0)
        self.swipe(width // 2, start_y, width // 2, end_y)

    def swipe_down(self, ratio: float = 0.6) -> None:
        """
        Swipe down, scrolling the content back up the feed.

        Args:
            ratio: Fraction of screen height to travel, 0-1
        """
        size = self.driver.get_window_size()
        width, height = size["width"], size["height"]
        start_y = int(height * 0.25)
        end_y = min(int(start_y + height * ratio), height - 1)
        self.swipe(width // 2, start_y, width // 2, end_y)

    def scroll_to_text(self, text: str, max_swipes: int = 8) -> bool:
        """
        Scroll until an element containing the given text is on screen.

        Uses UiScrollable on Android (a single native call) and falls back to
        repeated swipes on iOS.

        Args:
            text: Text to scroll into view
            max_swipes: Swipe attempts before giving up (iOS path only)

        Returns:
            True when the text was found, False otherwise
        """
        escaped = text.replace('"', '\\"')
        if get_platform() == ANDROID:
            selector = (
                "new UiScrollable(new UiSelector().scrollable(true))"
                f'.scrollIntoView(new UiSelector().textContains("{escaped}"))'
            )
            try:
                self.driver.find_element(AppiumBy.ANDROID_UIAUTOMATOR, selector)
                return True
            except WebDriverException:
                return False

        target = (
            AppiumBy.XPATH,
            f'//*[contains(@name, "{escaped}") or contains(@label, "{escaped}")]',
        )
        for _ in range(max_swipes):
            if self.is_present(target):
                return True
            self.swipe_up()
        return self.is_present(target)

    # ------------------------------------------------------------------ #
    # App & device level
    # ------------------------------------------------------------------ #
    def go_back(self) -> None:
        """
        Navigate back one screen.

        Android has a hardware back button, so `driver.back()` is exact. iOS has
        none: XCUITest maps the same call to the navigation bar's back button,
        which a custom header may not expose — hence the swipe-from-left-edge
        fallback, the gesture a user would actually make.
        """
        try:
            self.driver.back()
            return
        except WebDriverException:
            if get_platform() == ANDROID:
                raise

        size = self.driver.get_window_size()
        width, height = size["width"], size["height"]
        self.swipe(1, height // 2, int(width * 0.6), height // 2, duration_ms=300)

    def hide_keyboard(self) -> None:
        """Dismiss the on-screen keyboard, ignoring the error when none is shown."""
        try:
            self.driver.hide_keyboard()
        except WebDriverException:
            pass

    def get_current_activity(self) -> str:
        """
        Get the foreground Android activity name.

        Returns:
            Activity name, or an empty string on iOS or when unavailable
        """
        try:
            return self.driver.current_activity or ""
        except WebDriverException:
            return ""

    def get_current_package(self) -> str:
        """
        Get the foreground Android package name.

        Returns:
            Package name, or an empty string on iOS or when unavailable
        """
        try:
            return self.driver.current_package or ""
        except WebDriverException:
            return ""

    def type_with_keyboard(self, text: str) -> bool:
        """
        Type into whatever currently holds focus, without addressing an element.

        Needed for controls that are not text fields. The app's OTP entry draws
        four boxes but exposes them as a single button, so there is nothing for
        `send_keys` to target — the only text input on that screen is the phone
        field, which is disabled by then, and typing into it fails silently.
        Key events go to the focused component the way a real keypress would.

        Android takes keycodes (KEYCODE_0 is 7, so a digit is 7 + its value);
        iOS takes `mobile: keys`. Digits only on Android, which is all an OTP
        needs.

        Args:
            text: The characters to type

        Returns:
            True when every character was sent
        """
        try:
            if get_platform() == ANDROID:
                for char in text:
                    if not char.isdigit():
                        return False
                    self.driver.press_keycode(7 + int(char))
                return True
            self.driver.execute_script("mobile: keys", {"keys": list(text)})
            return True
        except WebDriverException:
            return False

    def dismiss_system_alerts(self, max_alerts: int = 3) -> int:
        """
        Accept any OS permission dialogs standing in front of the app.

        iOS asks for notifications (and often tracking) on first launch, and the
        dialog is presented by SpringBoard rather than by the app — so it covers
        the whole screen and every locator misses while it is up. The
        `autoAcceptAlerts` capability is supposed to handle this but does not
        cover SpringBoard alerts reliably, which cost a full cloud run: the app
        launched, the dialog appeared, and all five feed tests failed against a
        blocked screen. Accepting explicitly makes the suite independent of it.

        Args:
            max_alerts: How many stacked dialogs to clear

        Returns:
            Number of dialogs accepted
        """
        accepted = 0
        for _ in range(max_alerts):
            try:
                self.driver.switch_to.alert.accept()
                accepted += 1
            except (NoAlertPresentException, WebDriverException):
                break
        return accepted

    def is_app_foreground(self, app_id: str) -> bool:
        """
        Check whether an app is the one on screen, on either platform.

        `current_package` answers this on Android but returns nothing under
        XCUITest, so the check goes through `query_app_state`, which both
        drivers implement and which reports the same states for a package id and
        a bundle id alike.

        Args:
            app_id: Android package name or iOS bundle id

        Returns:
            True when the app is running in the foreground
        """
        if not app_id:
            return False
        try:
            return self.driver.query_app_state(app_id) == ApplicationState.RUNNING_IN_FOREGROUND
        except WebDriverException:
            return False

    def get_page_source(self) -> str:
        """
        Get the current screen's XML hierarchy.

        Returns:
            The page source XML
        """
        return self.driver.page_source

    def dump_page_source(self, filename: str) -> str:
        """
        Save the current screen hierarchy to a file for locator discovery.

        Args:
            filename: File name to write under reports/page-source/

        Returns:
            Path to the written file
        """
        output_dir = "reports/page-source"
        os.makedirs(output_dir, exist_ok=True)
        path = os.path.join(output_dir, filename)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.get_page_source())
        return path

    def take_screenshot(self, filename: str) -> str:
        """
        Take a screenshot and save it.

        Args:
            filename: Name of the screenshot file

        Returns:
            Path to the saved screenshot
        """
        screenshot_dir = "reports/screenshots"
        os.makedirs(screenshot_dir, exist_ok=True)
        path = os.path.join(screenshot_dir, filename)
        self.driver.get_screenshot_as_file(path)
        return path
