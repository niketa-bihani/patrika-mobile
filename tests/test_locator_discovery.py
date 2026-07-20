"""
Locator Discovery Helper

Not an assertion suite — a tool. Run it against a connected device to dump the
live view hierarchy so the placeholder locators in `screens/home_screen.py` can
be replaced with real resource-ids:

    pytest tests/test_locator_discovery.py -s

Output lands in reports/page-source/ and reports/screenshots/.
"""

import pytest
from appium.webdriver.common.appiumby import AppiumBy

from screens.home_screen import HomeScreen


@pytest.mark.discovery
class TestLocatorDiscovery:
    """Dumps the app's view hierarchy for manual locator authoring."""

    def test_dump_home_hierarchy(self, driver):
        """
        Dump the home screen hierarchy and print the elements worth locating.
        """
        screen = HomeScreen(driver)
        screen.dismiss_interstitials()
        screen.wait_until_loaded()

        source_path = screen.dump_page_source("home-screen.xml")
        shot_path = screen.take_screenshot("home-screen.png")

        print(f"\n📄 Hierarchy : {source_path}")
        print(f"🖼️  Screenshot: {shot_path}")
        print(f"📦 Package   : {screen.get_current_package()}")
        print(f"🎬 Activity  : {screen.get_current_activity()}")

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
                print(f"  {resource_id}" + (f"   ← {text[:60]!r}" if text else ""))

        print("\n--- content-desc values on screen ---")
        for element in screen.find_all((AppiumBy.XPATH, "//*[@content-desc]")):
            try:
                desc = element.get_attribute("content-desc")
            except Exception:  # noqa: BLE001
                continue
            if desc:
                print(f"  {desc}")

        assert source_path, "Failed to write the page source dump"
