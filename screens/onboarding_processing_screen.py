"""
Onboarding-processing screen object — the feed-building progress list.

This is the screen between the welcome screen and sign-in. It was mistaken for a
category picker at first: it *mentions* categories, but only as one line in a
checklist of steps it works through while preparing the feed.

Every step label below was read off live hierarchy dumps of both builds
(12 Aug 2026) — `reports/page-source/flow-2-categories-*.xml`. They matter
beyond identification: the list is what tells you which screens follow, and in
what order. `nyaya`-style guesswork about the flow is unnecessary when the app
announces it.

No step carries a `testID` — every node is the shared `patrika-text` component —
so they are matched by their Hindi copy, via `label_locator`, which also absorbs
the non-breaking spaces and Android's appended state.
"""

from typing import List

from appium.webdriver.webdriver import WebDriver

from screens.base_screen import BaseScreen, label_locator, test_id_locator

# The steps in the order the screen lists them. Each is a real UI string, and
# together they document the first-run journey the suite has to survive.
STEPS = (
    "फ़ीड बनना शुरू हुआ",
    "नंबर वेरिफ़ाई हो रहा है",
    "अपनी कैटेगरी चुनिए",
    "फ़ीड फ़ाइनल हो रही है",
    "पढ़ने का तरीक़ा चुनिए",
    "डुप्लिकेट हट रहे हैं",
    "फ़ीड पर्सनलाइज़ हो रही है",
    "प्रासंगिकता से रैंकिंग",
    "लोकेशन पहचानी जा रही है",
)


class OnboardingProcessingScreen(BaseScreen):
    """The progress checklist shown while the feed is prepared."""

    HEADING = label_locator("पत्रिका में आपका स्वागत है")
    CONTAINER = test_id_locator("patrika-safe-area-view")

    # Individual steps, for asserting one is reached or complete.
    STEP_VERIFYING_NUMBER = label_locator("नंबर वेरिफ़ाई हो रहा है")
    STEP_CHOOSE_CATEGORY = label_locator("अपनी कैटेगरी चुनिए")
    STEP_CHOOSE_READING_MODE = label_locator("पढ़ने का तरीक़ा चुनिए")
    STEP_DETECTING_LOCATION = label_locator("लोकेशन पहचानी जा रही है")

    def __init__(self, driver: WebDriver):
        """
        Initialize the onboarding-processing screen object.

        Args:
            driver: Appium WebDriver instance
        """
        super().__init__(driver)

    def is_showing(self, timeout: int = 20) -> bool:
        """
        Whether the processing screen is on display.

        Returns:
            True when its heading is visible
        """
        return self.is_visible(self.HEADING, timeout=timeout)

    def get_steps(self) -> List[str]:
        """
        Return the step labels currently rendered.

        Returns:
            The steps in screen order; empty when the screen is not showing
        """
        rendered = self.get_all_labels(
            label_locator(STEPS[0])) if self.is_present(self.HEADING) else []
        if not rendered:
            # The steps share no container id, so each is checked individually
            # rather than scraped from one parent.
            return [step for step in STEPS if self.is_present(label_locator(step))]
        return rendered

    def wait_for_step(self, step: str, timeout: int = 60) -> bool:
        """
        Wait for one step to appear.

        Args:
            step: A label from STEPS
            timeout: Maximum time to wait, in seconds

        Returns:
            True when the step is visible
        """
        return self.is_visible(label_locator(step), timeout=timeout)

    def wait_until_finished(self, timeout: int = 120) -> bool:
        """
        Wait for the screen to hand over to whatever follows.

        Args:
            timeout: Maximum time to wait, in seconds

        Returns:
            True once the processing screen is gone
        """
        return self.wait_for_element_gone(self.HEADING, timeout=timeout)
