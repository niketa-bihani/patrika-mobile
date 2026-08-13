"""
Sign-in screen object — mobile number then OTP.

The app gates its feed behind this: language, a feed-building progress screen,
then number + OTP. Nothing past it is reachable to a test until sign-in
completes, which is why the first cloud runs reported "no story cards" — the
feed was four screens away, not missing.

Every locator here was read off a live iPhone 14 session (12 Aug 2026), because
the build offers nothing better on this screen. Unlike the welcome screen, none
of these controls carries a screen-specific `testID`: the number field is the
shared component id `patrika-text-input`, and all three buttons are
`patrika-pressable`. The only thing distinguishing them is their visible Hindi
label, so that is what they are matched on.

Two traps this encodes so they are not rediscovered:

* **The labels contain non-breaking spaces** (U+00A0), not ordinary ones —
  `OTP\\xa0दोबारा\\xa0भेजें`.
* 
"""

from typing import Optional

from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver
from selenium.common.exceptions import WebDriverException

from config.settings import SignInSettings
from screens.base_screen import BaseScreen, label_locator, platform_locator


class SignInScreen(BaseScreen):
    """Mobile-number and OTP verification."""

    # The one control here with an id — though it is the shared component's,
    # not this screen's, so it is scoped by being the only input present.
    NUMBER_FIELD = platform_locator(
        android=(AppiumBy.XPATH, "//android.widget.EditText"),
        ios=(AppiumBy.XPATH,
             '//XCUIElementTypeTextField[@name="patrika-text-input"]'),
    )

    SEND_OTP = label_locator("OTP भेजें")
    OTP_ENTRY = label_locator("4 अंकों का OTP दर्ज करें")
    RESEND_OTP = label_locator("OTP दोबारा भेजें")
    CHANGE_NUMBER = label_locator("नंबर बदलें")

    # Shown once the backend accepts the number.
    OTP_SENT = label_locator("OTP भेजा गया")

    def __init__(self, driver: WebDriver):
        """
        Initialize the sign-in screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 15) -> bool:
        """
        Whether number entry is on screen.

        Returns:
            True when the number field is present
        """
        return self.is_visible(self.NUMBER_FIELD, timeout=timeout)

    def enter_number(self, number: str) -> None:
        """
        Type the mobile number.

        Args:
            number: 10-digit number, without the country code
        """
        field = self.find(self.NUMBER_FIELD)
        field.click()
        field.send_keys(number)
        self.hide_keyboard()

    def request_otp(self) -> bool:
        """
        Tap "OTP भेजें" and wait for the confirmation.

        Returns:
            True when the app confirms the code was sent
        """
        if not self.is_visible(self.SEND_OTP, timeout=10):
            return False
        self.click(self.SEND_OTP)
        return self.is_visible(self.OTP_SENT, timeout=30)

    # Any enabled text field that is not the (by-then disabled) phone input.
    FOCUSED_INPUT = platform_locator(
        android=(AppiumBy.XPATH, '//android.widget.EditText[@enabled="true"]'),
        ios=(AppiumBy.XPATH,
             '//XCUIElementTypeTextField[@enabled="true"]'
             ' | //XCUIElementTypeSecureTextField[@enabled="true"]'),
    )

    def enter_otp(self, code: str) -> bool:
        """
        Type the verification code into the four boxes.

        The boxes are a single accessibility element, so the code cannot simply
        be sent to a field found by search — that locator matches the phone
        input, which is disabled by this point, so the digits vanish silently.
        Tapping first is what puts a real input behind them.

        `switch_to.active_element` is not an option: XCUITest does not implement
        it and raises NoSuchElement. So this tries, in order, the input that
        appears once focused, then the tapped control itself.

        Args:
            code: The verification code, usually four digits

        Returns:
            True when the code was sent to something
        """
        # `tap`, not `click`: the control reports enabled=false while the app is
        # sending (accessibilityState busy) though it stays clickable=true, so
        # waiting for "clickable" times out on a control a finger would tap.
        if not self.tap(self.OTP_ENTRY):
            return False

        # 1. A hidden input may exist behind the boxes once they have focus —
        #    the usual React Native pattern, and the cheapest thing to try.
        for field in self.find_all(self.FOCUSED_INPUT):
            try:
                field.send_keys(code)
                if self.otp_accepted_input():
                    return True
            except WebDriverException:
                continue

        # 2. No input to address: send the digits as key events instead, which
        #    reach the focused component whatever it is made of.
        if self.type_with_keyboard(code) and self.otp_accepted_input():
            return True

        # 3. Last resort — some controls forward keys to their focused child.
        try:
            self.find(self.OTP_ENTRY).send_keys(code)
        except WebDriverException:
            return False
        return self.otp_accepted_input()

    def otp_accepted_input(self) -> bool:
        """
        Whether the boxes now hold the code.

        Checked rather than assumed, because every failed attempt so far
        succeeded at the API level and did nothing on screen: keys went to a
        disabled field, and no error was raised. The control's own label is the
        evidence — it stops inviting entry once filled.

        Returns:
            True when the entry prompt is no longer displayed
        """
        return not self.is_visible(self.OTP_ENTRY, timeout=3)

    def sign_in(self, account: Optional[SignInSettings] = None) -> bool:
        """
        Run the whole sign-in, when the screen is showing.

        Safe to call unconditionally — a session that is already signed in
        returns False without touching anything.

        Args:
            account: Credentials; defaults to TEST_MOBILE_NUMBER / TEST_OTP

        Returns:
            True when sign-in was attempted
        """
        cfg = account or SignInSettings.from_env()
        if not cfg.is_configured or not self.is_showing():
            return False

        self.enter_number(cfg.mobile)
        if not self.request_otp():
            return False
        self.enter_otp(cfg.otp)
        self.dismiss_system_alerts()
        return True
