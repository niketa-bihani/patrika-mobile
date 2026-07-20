"""
Home Screen Tests
Verifies the Patrika app launches, renders its news feed and responds to the
basic feed interactions.

These are launch/feed smoke tests written against the structural locators in
`screens/home_screen.py`. Once `tests/test_locator_discovery.py` has been run
on a real device and the exact resource-ids are known, the assertions here can
be tightened (specific section names, headline containers, tab labels).
"""

import pytest

from config.settings import AndroidSettings


@pytest.mark.home
class TestHomeScreen:
    """Smoke coverage for the app's home feed."""

    @pytest.mark.smoke
    @pytest.mark.critical
    def test_app_launches(self, home_screen):
        """
        Verify the app reaches the foreground after launch.
        """
        expected = AndroidSettings.from_env().app_package
        actual = home_screen.get_current_package()
        assert actual == expected, f"Expected {expected!r} in the foreground, got {actual!r}"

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
