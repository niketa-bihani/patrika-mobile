"""
Home Screen Tests
Verifies the Patrika app launches, renders its news feed and responds to the
basic feed interactions.

Written against the content-desc locators in `screens/home_screen.py`, which
were verified on a real device — see that module's docstring for why the app
exposes no resource-ids to locate by.

The tab and nav labels asserted below are the app's own Hindi strings. They are
hardcoded on purpose: they are the product's user-visible contract, and a build
that renamed or dropped one should fail here rather than pass a shape-only check.

Every test here is platform-neutral: the screen object resolves the right
locator and the right label attribute per platform, so the same assertions hold
for the Android APK and the iOS IPA. That is the point of running them on both —
the two builds are one React Native codebase, and a check that only passes on
Android says nothing about whether the iOS build shipped the same product.
"""

import pytest

from config.settings import effective_app_package

# The section tabs above the feed, and the labelled bottom nav destinations.
# The section tabs are a horizontal pager, so only the first few are on screen
# at once. This is the set of known tabs, not an exact on-screen expectation.
KNOWN_SECTION_TABS = ["ताजा खबरें", "आपके लिए", "मेरा शहर"]
# The centre shorts button carries no label and so is not listed.
BOTTOM_NAV = ["होम", "वीडियो", "ई-पेपर", "प्रोफाइल"]


@pytest.mark.home
class TestHomeScreen:
    """Smoke coverage for the app's home feed."""

    @pytest.mark.smoke
    @pytest.mark.critical
    def test_app_launches(self, home_screen):
        """
        Verify the app reaches the foreground after launch.
        """
        app_id = effective_app_package()
        assert home_screen.is_app_foreground(app_id), f"{app_id!r} is not the app on screen"

    @pytest.mark.smoke
    @pytest.mark.critical
    def test_home_feed_is_displayed(self, home_screen):
        """
        Verify the scrollable news feed renders on the home screen.
        """
        assert home_screen.wait_until_loaded(), "Home feed never became visible"

    @pytest.mark.smoke
    def test_feed_shows_headlines(self, home_screen):
        """
        Verify the feed is populated with readable headline text.
        """
        headlines = home_screen.get_headlines()
        assert headlines, "No headlines rendered in the feed"
        print(f"\nTop headline: {headlines[0]}")

    @pytest.mark.smoke
    def test_feed_shows_article_cards(self, home_screen):
        """
        Verify the feed contains story cards.
        """
        assert home_screen.get_article_card_count() > 0, "Feed rendered no story cards"

    @pytest.mark.smoke
    def test_section_tabs_are_present(self, home_screen):
        """
        Verify the section tabs render, tolerant of the horizontal pager: the
        default tab leads and every visible tab is a known one.
        """
        tabs = home_screen.get_section_tabs()
        assert tabs, "No section tabs rendered"
        assert tabs[0] == "ताजा खबरें", f"Default section tab should be first; got {tabs}"
        unexpected = set(tabs) - set(KNOWN_SECTION_TABS)
        assert not unexpected, f"Unexpected section tab(s): {unexpected}"

    @pytest.mark.smoke
    def test_bottom_nav_destinations_are_present(self, home_screen):
        """
        Verify the bottom bar offers the app's four labelled destinations.
        """
        assert home_screen.get_bottom_nav_labels() == BOTTOM_NAV

    @pytest.mark.regression
    def test_switching_section_keeps_feed_populated(self, home_screen):
        """
        Verify switching to another section rebuilds the feed with stories.
        """
        try:
            assert home_screen.open_section("आपके लिए"), "Could not tap the 'आपके लिए' tab"
            assert home_screen.wait_until_loaded(), "Feed did not reload after switching section"
            assert home_screen.get_headlines(), "Section rendered no headlines"
        finally:
            # The driver is session-scoped, so leaving another tab selected
            # would silently change what every later test is looking at.
            home_screen.open_section(KNOWN_SECTION_TABS[0])

    @pytest.mark.regression
    def test_scrolling_loads_more_stories(self, home_screen):
        """
        Verify scrolling the feed brings additional stories into view.
        """
        before = set(home_screen.get_headlines())
        home_screen.scroll_feed(times=3)
        after = set(home_screen.get_headlines())

        assert after, "Feed showed no headlines after scrolling"
        assert after - before, "Scrolling surfaced no headlines that were not already visible"

    @pytest.mark.regression
    def test_pull_to_refresh_keeps_feed_alive(self, home_screen):
        """
        Verify the feed still renders after a pull-to-refresh.
        """
        home_screen.pull_to_refresh()
        assert home_screen.wait_until_loaded(), "Feed did not come back after refresh"
        assert home_screen.get_headlines(), "Feed was empty after refresh"

    @pytest.mark.regression
    def test_opening_and_leaving_an_article(self, home_screen):
        """
        Verify a story opens from the feed and back returns to the feed.
        """
        home_screen.open_article(index=0)
        home_screen.go_back()

        assert home_screen.is_app_in_foreground(), "Back navigation left the app"
        assert home_screen.wait_until_loaded(), "Did not return to the home feed"

    @pytest.mark.regression
    def test_app_survives_relaunch(self, home_screen, reset_app):
        """
        Verify the app relaunches cleanly and rebuilds the feed.
        """
        reset_app()
        home_screen.dismiss_interstitials()

        assert home_screen.wait_until_loaded(), "Feed did not load after relaunch"
        assert home_screen.is_app_in_foreground(), "App was not in the foreground after relaunch"
