"""
Screen Objects Module

One screen object per screen of the Patrika mobile app, in the order a first-run
user meets them:

    SplashScreen -> WelcomeScreen -> OnboardingProcessingScreen -> SignInScreen
        -> CategorySelectionScreen -> ProfileDetailsScreen
        -> ReadingModeScreen -> AutoLocationScreen
        -> HomeScreen

They mirror the manual test-case pack a screen apiece, so a case in
`Patrika_App2.0_ReadingMode_TestCases.xlsx` has one obvious home in
`reading_mode_screen.py`.

Every locator is derived from the builds in `builds/` — the `testID`s in each
bundle, and live hierarchy dumps of those builds — never from what a framework
usually emits. Each module's docstring says which of the two its locators came
from, and flags the ones no session has confirmed yet.
"""

from screens.auto_location_screen import AutoLocationScreen
from screens.base_screen import (
    BaseScreen,
    Locator,
    label_locator,
    platform_locator,
    test_id_locator,
)
from screens.category_selection_screen import CategorySelectionScreen
from screens.home_screen import HomeScreen
from screens.onboarding_processing_screen import OnboardingProcessingScreen
from screens.profile_details_screen import ProfileDetailsScreen
from screens.reading_mode_screen import ReadingModeScreen
from screens.sign_in_screen import SignInScreen
from screens.splash_screen import SplashScreen
from screens.welcome_screen import WelcomeScreen

__all__ = [
    "AutoLocationScreen",
    "BaseScreen",
    "CategorySelectionScreen",
    "HomeScreen",
    "Locator",
    "OnboardingProcessingScreen",
    "ProfileDetailsScreen",
    "ReadingModeScreen",
    "SignInScreen",
    "SplashScreen",
    "WelcomeScreen",
    "label_locator",
    "platform_locator",
    "test_id_locator",
]
