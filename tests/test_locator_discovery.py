"""
Locator Discovery Helper

Not an assertion suite — a tool. Run it against a connected device to dump the
live view hierarchy so the locators in `screens/home_screen.py` can be written
(or repaired) against what the app actually renders:

    pytest tests/test_locator_discovery.py -s

It adapts to the platform under test, because the two drivers describe a screen
in different vocabularies: uiautomator2 exposes `resource-id` and `content-desc`,
XCUITest exposes element types plus `name`/`label`. The iOS locators in
`home_screen.py` were written from the shape of the shared React Native codebase
and still need confirming against a real session — this is what confirms them.

Output lands in reports/page-source/ and reports/screenshots/, named per
platform so an iOS dump never overwrites the Android one.
"""

import pytest
from appium.webdriver.common.appiumby import AppiumBy

from config.settings import ANDROID, effective_app_package, get_platform
from screens.home_screen import HomeScreen


@pytest.mark.discovery
class TestLocatorDiscovery:
    """Dumps the app's view hierarchy for manual locator authoring."""

    def test_dump_home_hierarchy(self, driver):
        """
        Dump the home screen hierarchy and print the elements worth locating.
        """
        platform = get_platform()
        screen = HomeScreen(driver)
        screen.dismiss_interstitials()
        screen.wait_until_loaded()

        source_path = screen.dump_page_source(f"home-screen-{platform}.xml")
        shot_path = screen.take_screenshot(f"home-screen-{platform}.png")

        # ASCII only — this output is usually redirected to a file, and Windows
        # encodes that as cp1252 (see conftest's banner for the same reason).
        print(f"\nHierarchy : {source_path}")
        print(f"Screenshot: {shot_path}")
        print(f"App       : {effective_app_package()}")
        if platform == ANDROID:
            print(f"Activity  : {screen.get_current_activity()}")

        if platform == ANDROID:
            self._dump_android(screen)
        else:
            self._dump_ios(screen)

        assert source_path, "Failed to write the page source dump"

    @staticmethod
    def _dump_android(screen: HomeScreen) -> None:
        """Print the resource-ids and content-descs uiautomator2 exposes."""
        # Every element carrying a resource-id is a locator candidate.
        print("\n--- resource-ids on screen ---")
        seen = set()
        for element in screen.find_all((AppiumBy.XPATH, "//*[@resource-id]")):
            try:
                resource_id = element.get_attribute("resource-id")
                text = (element.text or "").strip()
            except Exception:  # noqa: BLE001 - stale nodes are expected while scrolling
                continue
            if resource_id and resource_id not in seen:
                seen.add(resource_id)
                print(f"  {resource_id}" + (f"   <- {text[:60]!r}" if text else ""))

        print("\n--- content-desc values on screen ---")
        for element in screen.find_all((AppiumBy.XPATH, "//*[@content-desc]")):
            try:
                desc = element.get_attribute("content-desc")
            except Exception:  # noqa: BLE001
                continue
            if desc:
                print(f"  {desc}")

    @staticmethod
    def _dump_ios(screen: HomeScreen) -> None:
        """
        Print the XCUITest element types and labels on screen.

        Grouped by element type because that is how an iOS locator is written —
        `//XCUIElementTypeCell`, `//XCUIElementTypeTabBar/XCUIElementTypeButton`
        — so seeing which types the app actually emits, and how many of each, is
        what tells you whether a locator will match.
        """
        print("\n--- element types on screen (count) ---")
        counts = {}
        for element in screen.find_all((AppiumBy.XPATH, "//*")):
            try:
                counts[element.tag_name] = counts.get(element.tag_name, 0) + 1
            except Exception:  # noqa: BLE001 - stale nodes are expected
                continue
        for tag, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            print(f"  {count:>4}  {tag}")

        # name is the accessibility identifier (what ACCESSIBILITY_ID matches),
        # label what VoiceOver reads. They are often but not always the same.
        print("\n--- name / label values on screen ---")
        seen = set()
        for element in screen.find_all((AppiumBy.XPATH, "//*[@name or @label]")):
            try:
                name = (element.get_attribute("name") or "").strip()
                label = (element.get_attribute("label") or "").strip()
                tag = element.tag_name
            except Exception:  # noqa: BLE001
                continue
            if not name and not label:
                continue
            key = (tag, name, label)
            if key in seen:
                continue
            seen.add(key)
            suffix = f"   (label: {label!r})" if label and label != name else ""
            print(f"  {tag:<34} {name!r}{suffix}")
