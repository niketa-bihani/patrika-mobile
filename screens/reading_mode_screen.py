"""
Reading-mode screen object — classic feed or shorts.

The best-instrumented screen after the welcome screen: every control here has a
real `testID`, and all five are present in **both** builds' bundles, so they are
not artefacts of the packed string table:

    header-reading-mode   dialog-reading-mode
    btn-classic-mode      btn-shorts-mode      btn-save-reading-mode

That `dialog-` prefix is worth noting — it suggests this is presented as a modal
over whatever is behind it, not as a full screen of its own, so a test should
not expect the previous screen to have gone.

Read from the builds, not yet from a live session: reading mode sits behind
sign-in, which is still blocked at OTP. Confirm with
`pytest tests/test_onboarding_discovery.py -s` once a session gets through.
"""

from appium.webdriver.webdriver import WebDriver

from screens.base_screen import BaseScreen, label_locator, test_id_locator

# The two modes the app offers, as the ids name them.
CLASSIC = "classic"
SHORTS = "shorts"


class ReadingModeScreen(BaseScreen):
    """Choosing how the feed is read."""

    HEADER = test_id_locator("header-reading-mode")
    DIALOG = test_id_locator("dialog-reading-mode")

    CLASSIC_MODE = test_id_locator("btn-classic-mode")
    SHORTS_MODE = test_id_locator("btn-shorts-mode")
    SAVE = test_id_locator("btn-save-reading-mode")

    # The heading the processing screen announces this step by.
    HEADING = label_locator("पढ़ने का तरीक़ा चुनिए")

    def __init__(self, driver: WebDriver):
        """
        Initialize the reading-mode screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 20) -> bool:
        """
        Whether the reading-mode chooser is on display.

        Returns:
            True when its dialog or header is visible
        """
        return (self.is_visible(self.DIALOG, timeout=timeout)
                or self.is_visible(self.HEADER, timeout=5))

    def choose(self, mode: str = CLASSIC) -> bool:
        """
        Select a reading mode.

        Args:
            mode: 'classic' or 'shorts'

        Returns:
            True when the mode's control was found and tapped
        """
        locator = self.SHORTS_MODE if mode == SHORTS else self.CLASSIC_MODE
        if not self.is_visible(locator, timeout=10):
            return False
        self.click(locator)
        return True

    def save(self) -> bool:
        """
        Confirm the chosen mode.

        Returns:
            True when the save control was found and tapped
        """
        if not self.is_visible(self.SAVE, timeout=10):
            return False
        self.click(self.SAVE)
        return True

    def choose_and_save(self, mode: str = CLASSIC) -> bool:
        """
        Pick a mode and confirm it, when the screen is showing.

        Safe to call unconditionally — returns False without acting when the
        chooser is not present, so a caller need not test for it first.

        Args:
            mode: 'classic' or 'shorts'

        Returns:
            True when a mode was chosen and saved
        """
        if not self.is_showing(timeout=10):
            return False
        return self.choose(mode) and self.save()
