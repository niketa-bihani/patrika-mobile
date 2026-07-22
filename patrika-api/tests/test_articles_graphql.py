"""
Single-article GraphQL tests — the primary API surface.

Targets `mobileStoryById_v1`, the resolver the mobile app uses. Covers the four
focus areas: status + schema, the fields the app contracts on, negative input,
and a response-time budget. Fetching a story needs no auth, so these depend only
on `configured` (a GraphQL endpoint) and a real `sample_article_id`.
"""

import pytest

from config.settings import ApiSettings
from queries.articles import (
    ARTICLE_DATA_KEY,
    INVALID_ARTICLE_ID,
    NONEXISTENT_ARTICLE_ID,
    SINGLE_ARTICLE,
)
from schemas import ARTICLE
from utils.validation import validate_schema


@pytest.mark.graphql
class TestSingleArticle:
    """Fetching one story by id over GraphQL."""

    @pytest.mark.smoke
    async def test_returns_ok_without_graphql_errors(
        self, configured, api, api_settings: ApiSettings, sample_article_id
    ):
        """A known id returns HTTP 200 with a populated story and no GraphQL errors."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        assert result.status == 200, f"GraphQL transport returned HTTP {result.status}"
        assert not result.graphql_errors(), f"GraphQL errors: {result.graphql_errors()}"
        story = (result.graphql_data() or {}).get(ARTICLE_DATA_KEY)
        assert story and story.get("id"), "No story returned for a known id"

    @pytest.mark.smoke
    @pytest.mark.schema
    async def test_article_matches_schema(
        self, configured, api, api_settings: ApiSettings, sample_article_id
    ):
        """The returned story matches the expected shape and types."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        story = result.graphql_data()[ARTICLE_DATA_KEY]
        validate_schema(story, ARTICLE)

    @pytest.mark.contract
    async def test_article_carries_fields_the_app_renders(
        self, configured, api, api_settings: ApiSettings, sample_article_id
    ):
        """
        The app's feed renders a headline and a published time, so `title` and
        `date` must come back non-empty — a shape check alone would pass on "".
        """
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        story = result.graphql_data()[ARTICLE_DATA_KEY]
        assert story["title"].strip(), "Story title (the app's headline) is empty"
        assert story["date"].strip(), "Story date (published time) is empty"

    @pytest.mark.negative
    async def test_nonexistent_id_returns_a_null_story_not_an_error(
        self, configured, api, api_settings: ApiSettings
    ):
        """
        An unknown id yields the story object with null fields — a 200, no
        server error, and nothing masquerading as a real article.
        """
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": NONEXISTENT_ARTICLE_ID}, url=api_settings.graphql_url
        )
        assert result.status < 500, f"Server error on a missing id: HTTP {result.status}"
        story = (result.graphql_data() or {}).get(ARTICLE_DATA_KEY) or {}
        assert story.get("id") is None, "A non-existent id returned a real story id"
        assert story.get("title") is None, "A non-existent id returned a title"

    @pytest.mark.negative
    async def test_non_integer_id_is_rejected(
        self, configured, api, api_settings: ApiSettings
    ):
        """A non-integer id is rejected by input validation, not 5xx'd."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": INVALID_ARTICLE_ID}, url=api_settings.graphql_url
        )
        assert result.status < 500, f"Server error on bad input: HTTP {result.status}"
        assert result.graphql_errors(), "A non-integer id was not rejected with an error"

    @pytest.mark.perf
    async def test_responds_within_budget(
        self, configured, api, api_settings: ApiSettings, sample_article_id
    ):
        """The single-story fetch stays within the configured time budget."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        assert result.elapsed_ms <= api_settings.perf_budget_ms, (
            f"Story fetch took {result.elapsed_ms:.0f}ms, "
            f"budget is {api_settings.perf_budget_ms}ms"
        )
