"""
Profile-details screen object — name, gender and date of birth.

It is also the best-instrumented screen in the app. Every control carries a real
`testID`, so nothing here is matched by Hindi cop
    profile-details-dialog
    profile-name-input      profile-dob-field / profile-dob-value
    profile-gender-{male,female,other}(-label)
    profile-save-action / profile-save-label

"""

from typing import TYPE_CHECKING, Optional

from appium.webdriver.common.appiumby import AppiumBy
from appium.webdriver.webdriver import WebDriver
from selenium.common.exceptions import WebDriverException

from screens.base_screen import BaseScreen, label_locator, platform_locator, test_id_locator

if TYPE_CHECKING:
    from config.settings import ProfileSettings

# The gender options, by the suffix their ids use.
MALE = "male"
FEMALE = "female"
OTHER = "other"

# The month wheel shows short names, not numbers, so a date has to be
# translated before it can be typed into the picker.
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


class ProfileDetailsScreen(BaseScreen):
    """The first-run profile form."""

    DIALOG = test_id_locator("profile-details-dialog")
    NAME_INPUT = test_id_locator("profile-name-input")

    GENDER_MALE = test_id_locator("profile-gender-male")
    GENDER_FEMALE = test_id_locator("profile-gender-female")
    GENDER_OTHER = test_id_locator("profile-gender-other")

    DOB_FIELD = test_id_locator("profile-dob-field")
    DOB_VALUE = test_id_locator("profile-dob-value")

    SAVE = test_id_locator("profile-save-action")

    # The date field opens the platform's own picker, not something the app
    # drew: on Android a stock DatePicker with three spinner wheels, whose ids
    # belong to the OS and are therefore stable across builds.
    PICKER_DIALOG = platform_locator(
        android=(AppiumBy.ID, "android:id/datePicker"),
        ios=(AppiumBy.XPATH,
             "//XCUIElementTypeDatePicker | //XCUIElementTypePicker"),
    )

    # The wheels, in the order the picker lays them out: month, day, year.
    PICKER_INPUTS = platform_locator(
        android=(AppiumBy.ID, "android:id/numberpicker_input"),
        ios=(AppiumBy.XPATH, "//XCUIElementTypePickerWheel"),
    )

    PICKER_CONFIRM = platform_locator(
        android=(AppiumBy.ID, "android:id/button1"),
        ios=(AppiumBy.XPATH,
             '//*[@name="Done" or @label="Done" or @name="Confirm"]'),
    )

    def __init__(self, driver: WebDriver):
        """
        Initialize the profile-details screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 20) -> bool:
        """
        Whether the profile form is on display.

        Returns:
            True when its dialog is visible
        """
        return self.is_visible(self.DIALOG, timeout=timeout)

    def enter_name(self, name: str) -> bool:
        """
        Type the reader's name.

        Args:
            name: Full name

        Returns:
            True when the field was found and filled
        """
        if not self.is_visible(self.NAME_INPUT, timeout=10):
            return False
        self.fill_input(self.NAME_INPUT, name)
        self.hide_keyboard()
        return True

    def choose_gender(self, gender: str = MALE) -> bool:
        """
        Select a gender option.

        Args:
            gender: 'male', 'female' or 'other'

        Returns:
            True when the option was found and tapped
        """
        locator = {
            MALE: self.GENDER_MALE,
            FEMALE: self.GENDER_FEMALE,
            OTHER: self.GENDER_OTHER,
        }.get(gender, self.GENDER_MALE)
        return self.tap(locator)

    def open_date_picker(self) -> bool:
        """
        Open the date-of-birth picker.

        The picker itself is not modelled here: no session has opened it, so its
        contents are unknown, and guessing at a date-picker's structure is how
        the iOS locators went wrong the first time.

        Returns:
            True when the field was tapped
        """
        return self.tap(self.DOB_FIELD)

    def get_date_of_birth(self) -> str:
        """
        Return the date currently shown, or the placeholder.

        Read from `text`, not through `get_all_labels`: this node carries an
        empty `content-desc` and puts its value in the text, so the usual label
        path returns nothing. That mattered — it made a wrong date look like an
        unset one, and hid that the picker had kept its default year.

        Returns:
            The field's displayed value, e.g. '01 / 01 / 1980'
        """
        elements = self.find_all(self.DOB_VALUE)
        if not elements:
            return ""
        try:
            return (elements[0].text or "").strip()
        except WebDriverException:
            return ""

    def is_save_enabled(self) -> bool:
        """
        Whether the app considers the form complete.

        Returns:
            True once saving is permitted
        """
        elements = self.find_all(self.SAVE)
        if not elements:
            return False
        return (elements[0].get_attribute("enabled") or "").lower() == "true"

    def save(self) -> bool:
        """
        Save the profile.

        Returns:
            True when the save control was tapped
        """
        return self.tap(self.SAVE)

    def set_date_of_birth(self, date_of_birth: str) -> bool:
        """
        Set the date of birth through whatever picker the field opens.

        The picker has not been observed, so this does not assume its shape. It
        opens the field and then tries, in order: a native Android
        `DatePicker`'s own confirm button, and any text inputs the dialog offers
        (day, month, year in field order). If neither fits, it leaves the picker
        open — a later run's hierarchy dump then shows exactly what is there,
        which is cheaper than guessing wrong twice.

        Args:
            date_of_birth: A date as d/m/yyyy

        Returns:
            True when the field ended up holding a value
        """
        from config.settings import ProfileSettings  # noqa: E402 - avoid a cycle

        parts = ProfileSettings("", "", date_of_birth).dob_parts
        if not parts["year"]:
            return False

        before = self.get_date_of_birth()
        # Idempotent: the picker may already be open, and re-tapping the field
        # then waits for a control the dialog has covered.
        if not self.is_picker_open() and not self.open_date_picker():
            return False
        if not self.is_picker_open(timeout=10):
            return False

        try:
            month = MONTHS[int(parts["month"]) - 1]
        except (ValueError, IndexError):
            return False

        # Wheel order is month, day, year — the picker's layout, not the order
        # the date is written in.
        wheels = self.find_all(self.PICKER_INPUTS)
        for wheel, value in zip(wheels, (month, parts["day"].zfill(2), parts["year"])):
            self._set_wheel(wheel, value)

        if self.is_visible(self.PICKER_CONFIRM, timeout=5):
            self.tap(self.PICKER_CONFIRM)

        shown = self.get_date_of_birth()
        # Confirm the year actually landed rather than trusting that the dialog
        # closed: the picker keeps its own default when a wheel refuses input,
        # and the app happily accepts that date — a silent wrong-value pass.
        return bool(shown) and shown != before and parts["year"] in shown

    def _set_wheel(self, wheel, value: str, max_steps: int = 80) -> bool:
        """
        Scroll one spinner wheel to a value.

        Typing was the wrong instinct here. A NumberPicker's inner field ignores
        `send_keys` unless focused, raises nothing when it ignores it, and
        tapping it to focus disturbs the dialog — one attempt left the picker
        showing its default year while the app cheerfully accepted the date, and
        the next dismissed the picker entirely. Scrolling is what the control is
        for, and each nudge can be verified.

        Args:
            wheel: The wheel element
            value: The value to land on, e.g. 'Jan' or '1980'
            max_steps: Give up after this many nudges

        Returns:
            True when the wheel shows the value
        """
        def current() -> str:
            try:
                return (wheel.text or "").strip()
            except WebDriverException:
                return ""

        def rank(text: str) -> Optional[int]:
            """Order a wheel value so a direction can be chosen."""
            if text.isdigit():
                return int(text)
            return MONTHS.index(text) if text in MONTHS else None

        target = rank(value)
        for _ in range(max_steps):
            now = current()
            if now == value:
                return True
            here = rank(now)
            if here is None or target is None:
                return False
            # A wheel scrolled up shows later values, so travel accordingly.
            self._nudge_wheel(wheel, up=target > here)
        return current() == value

    def _nudge_wheel(self, wheel, up: bool) -> None:
        """
        Move a spinner wheel by one value.

        Args:
            wheel: The wheel element
            up: True to move toward later values
        """
        try:
            rect = wheel.rect
        except WebDriverException:
            return

        x = rect["x"] + rect["width"] // 2
        middle = rect["y"] + rect["height"] // 2
        # One row is roughly the visible height: the wheel shows a single value
        # with its neighbours drawn outside this element's own bounds.
        step = max(rect["height"], 20)
        start_y, end_y = (middle + step, middle - step) if up else (middle - step, middle + step)
        self.swipe(x, start_y, x, end_y, duration_ms=300)

    def is_picker_open(self, timeout: int = 3) -> bool:
        """
        Whether the date picker is currently on screen.

        Returns:
            True when the picker dialog is displayed
        """
        return self.is_visible(self.PICKER_DIALOG, timeout=timeout)

    def complete(self, profile: Optional["ProfileSettings"] = None) -> bool:
        """
        Fill the form and save, when the screen is showing.

        Safe to call unconditionally, so first-run steps can be chained.

        Args:
            profile: The profile to enter; defaults to PROFILE_* from .env

        Returns:
            True when the form was completed and saved
        """
        from config.settings import ProfileSettings  # noqa: E402 - avoid a cycle

        cfg = profile or ProfileSettings.from_env()
        if not self.is_showing(timeout=15):
            return False

        self.enter_name(cfg.name)
        self.choose_gender(cfg.gender)
        if not self.is_save_enabled():
            self.set_date_of_birth(cfg.date_of_birth)
        return self.save() if self.is_save_enabled() else False

    def skip_if_optional(self) -> Optional[bool]:
        """
        Whether the screen can be left without completing it.

        Returns:
            True when saving is already permitted, False when the form still
            gates progress, None when the screen is not showing
        """
        if not self.is_showing(timeout=5):
            return None
        return self.is_save_enabled()
