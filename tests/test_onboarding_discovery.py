"""
First-run flow discovery.

Not an assertion suite — the tool that made the sign-in flow knowable. The app
gates its feed behind a first-run sequence (language, categories, mobile number,
OTP), and none of it was visible from outside: the first cloud runs simply
reported "no story cards", because the feed was several screens away.

This walks the flow with deliberately generic locators — a text field is a text
field, a button is matched on its visible Hindi label — and dumps the hierarchy
and a screenshot *before* each action. Nothing here assumes an id, so the dumps
stay useful even when a step fails; the real locators in `screens/` are written
from what these dumps show.

    pytest tests/test_onboarding_discovery.py -s

Needs TEST_MOBILE_NUMBER / TEST_OTP in .env: a real OTP cannot be received on a
cloud device, so the pair must be one the backend accepts.
"""

import time
from xml.etree import ElementTree as ET

import pytest
from appium.webdriver.common.appiumby import AppiumBy

from config.settings import ANDROID, ProfileSettings, SignInSettings, get_platform
from screens.auto_location_screen import AutoLocationScreen
from screens.base_screen import BaseScreen
from screens.category_selection_screen import CategorySelectionScreen
from screens.profile_details_screen import ProfileDetailsScreen
from screens.reading_mode_screen import ReadingModeScreen
from screens.sign_in_screen import SignInScreen

SETTLE = 3

# Anything that takes typed input, on either platform.
TEXT_FIELDS = {
    "ios": (AppiumBy.XPATH,
            "//XCUIElementTypeTextField | //XCUIElementTypeSecureTextField"),
    "android": (AppiumBy.XPATH, "//android.widget.EditText"),
}


def _label_locator(text: str):
    """Match an element by its visible label on either platform."""
    if get_platform() == ANDROID:
        return (AppiumBy.XPATH,
                f'//*[@text="{text}" or @content-desc="{text}"]')
    return (AppiumBy.XPATH, f'//*[@label="{text}" or @name="{text}"]')


def _snapshot(screen: BaseScreen, step: str) -> None:
    """
    Dump the hierarchy, a screenshot and the on-screen labels for one step.

    The inventory is parsed out of the dumped XML rather than read back off the
    device. Asking each element for its attributes costs a round trip apiece —
    around 180 of them per screen against a cloud device, which is what pushed
    the first attempt past the per-test timeout. The dump already contains every
    attribute, so this is both faster and a truer record: one atomic capture
    rather than sixty reads of a screen that may be animating underneath.
    """
    platform = get_platform()
    print(f"\n=== {step} ===")
    # Neither capture is worth losing the walk over: a dropped screenshot on a
    # cloud device once discarded three minutes of successful discovery.
    try:
        source = screen.dump_page_source(f"flow-{step}-{platform}.xml")
        print(f"    {source}")
    except Exception as exc:  # noqa: BLE001
        print(f"    (page source unavailable: {type(exc).__name__})")
        return
    try:
        print(f"    {screen.take_screenshot(f'flow-{step}-{platform}.png')}")
    except Exception as exc:  # noqa: BLE001
        print(f"    (screenshot unavailable: {type(exc).__name__})")

    name_attr = "content-desc" if platform == ANDROID else "name"
    label_attr = "text" if platform == ANDROID else "label"
    try:
        root = ET.parse(source).getroot()
    except ET.ParseError as exc:
        print(f"    (unparseable dump: {exc})")
        return

    seen = []
    for element in root.iter():
        name = (element.get(name_attr) or "").strip()
        label = (element.get(label_attr) or "").strip()
        if not (name or label):
            continue
        tag = element.tag.replace("XCUIElementType", "")
        entry = (tag, name, label)
        if entry not in seen:
            seen.append(entry)

    for tag, name, label in seen:
        extra = f"   {label_attr}={label!r}" if label and label != name else ""
        print(f"    {tag:<26} {name_attr}={name!r}{extra}")


def _tap_label(screen: BaseScreen, text: str, timeout: int = 8) -> bool:
    """Tap an element by its visible label; False when it is not there."""
    locator = _label_locator(text)
    if not screen.is_visible(locator, timeout=timeout):
        return False
    screen.click(locator)
    return True


@pytest.mark.discovery
class TestOnboardingDiscovery:
    """Walks first-run sign-in, recording every screen on the way."""

    def test_walk_first_run_flow(self, driver):
        """
        Drive language -> categories -> number -> OTP, dumping each screen.
        """
        account = SignInSettings.from_env()
        if not account.is_configured:
            pytest.skip("Set TEST_MOBILE_NUMBER and TEST_OTP in .env")

        screen = BaseScreen(driver)
        time.sleep(SETTLE)
        screen.dismiss_system_alerts()

        # ---- 1. language / welcome ----
        _snapshot(screen, "1-welcome")
        _tap_label(screen, "हिंदी")
        if not _tap_label(screen, "चलिए शुरू करें"):
            screen.click((AppiumBy.ACCESSIBILITY_ID, "welcome-cta"))
        time.sleep(SETTLE)
        screen.dismiss_system_alerts()

        # ---- 2. categories ----
        _snapshot(screen, "2-categories")
        for candidate in ("आगे बढ़ें", "जारी रखें", "स्किप", "Skip", "चलिए शुरू करें"):
            if _tap_label(screen, candidate, timeout=4):
                break
        time.sleep(SETTLE)
        screen.dismiss_system_alerts()

        # ---- 3. mobile number ----
        _snapshot(screen, "3-number")
        fields = screen.find_all(TEXT_FIELDS["android" if get_platform() == ANDROID else "ios"])
        print(f"\n    text fields found: {len(fields)}")
        if fields:
            fields[0].send_keys(account.mobile)
            print(f"    typed number: {account.mobile}")
            screen.hide_keyboard()
        _snapshot(screen, "4-number-filled")

        for candidate in ("OTP भेजें", "OTP भेजे", "भेजें"):
            if _tap_label(screen, candidate, timeout=4):
                print(f"    tapped: {candidate}")
                break
        time.sleep(SETTLE + 2)

        # ---- 4. OTP ----
        # The four boxes are one accessibility element, so this taps them and
        # types into whatever gains focus. Searching for a text field here finds
        # the *phone* field instead — which by now is disabled, so the code goes
        # nowhere and the boxes stay empty without any error.
        _snapshot(screen, "5-otp")
        sign_in = SignInScreen(driver)
        if sign_in.is_visible(sign_in.OTP_ENTRY, timeout=10):
            # Tap and record what focus produces *before* typing: the input the
            # boxes hide only exists once tapped, and guessing at it is what
            # cost the previous two attempts.
            sign_in.tap(sign_in.OTP_ENTRY)
            time.sleep(2)
            _snapshot(screen, "5b-otp-focused")

            print(f"\n    enabled inputs after tap: "
                  f"{len(sign_in.find_all(sign_in.FOCUSED_INPUT))}")
            # Exercise the real page-object path, so this run tests what the
            # suite will actually use rather than a parallel implementation.
            delivered = sign_in.enter_otp(account.otp)
            print(f"    typed otp: {account.otp} (delivered={delivered})")
        else:
            print("    OTP entry control not on screen")
        _snapshot(screen, "6-otp-filled")

        for candidate in ("वेरीफाई करें", "सबमिट", "आगे बढ़ें", "जारी रखें"):
            if _tap_label(screen, candidate, timeout=4):
                print(f"    tapped: {candidate}")
                break
        time.sleep(SETTLE + 5)

        # ---- 5. wherever we landed ----
        _snapshot(screen, "7-after-otp")

        # ---- 6. categories ----
        categories = CategorySelectionScreen(driver)
        if categories.is_showing(timeout=20):
            print(f"\n    categories offered: {len(categories.get_categories())}")
            print(f"    selected: {categories.select_minimum()}")
            print(f"    continue enabled: {categories.is_continue_enabled()}")
            _snapshot(screen, "8-categories-chosen")
            categories.continue_onwards()
            time.sleep(SETTLE + 3)

        # ---- 6b. profile details ----
        profile = ProfileDetailsScreen(driver)
        if profile.is_showing(timeout=20):
            cfg = ProfileSettings.from_env()
            print(f"\n    profile: {cfg.name} / {cfg.gender} / {cfg.date_of_birth}")
            print(f"    name entered:   {profile.enter_name(cfg.name)}")
            print(f"    gender chosen:  {profile.choose_gender(cfg.gender)}")
            print(f"    save enabled:   {profile.is_save_enabled()}")

            # Dump the picker before driving it — set_date_of_birth reopens
            # it only if needed, so this stays a pure observation.
            profile.open_date_picker()
            time.sleep(2)
            _snapshot(screen, "8b-date-picker")

            print(f"    dob set:        {profile.set_date_of_birth(cfg.date_of_birth)}")
            print(f"    dob shows:      {profile.get_date_of_birth()!r}")
            print(f"    save enabled:   {profile.is_save_enabled()}")
            _snapshot(screen, "8c-profile-filled")
            profile.save()
            time.sleep(SETTLE + 3)

        # ---- 7. reading mode ----
        _snapshot(screen, "9-reading-mode")
        reading = ReadingModeScreen(driver)
        if reading.is_showing(timeout=15):
            print(f"\n    reading mode chosen: {reading.choose_and_save()}")
            time.sleep(SETTLE + 3)

        # ---- 8. location, then wherever the app finally lands ----
        _snapshot(screen, "10-location")
        location = AutoLocationScreen(driver)
        if location.is_showing(timeout=10):
            print(f"\n    location permission: {location.grant_permission()}")
            location.wait_until_finished(timeout=60)
        screen.dismiss_system_alerts()
        time.sleep(SETTLE + 5)

        _snapshot(screen, "11-final")
        assert True, "Discovery run — see reports/page-source/flow-*.xml"
