"""
Single-article GraphQL tests — the primary API surface.

Covers the four focus areas for the layer: status + schema, the fields the app
contracts on, negative input, and a response-time budget. Skips until
API_GRAPHQL_URL is set and API_SAMPLE_ARTICLE_ID names a real article.
"""

import pytest

from config.settings import ApiSettings
from queries.articles import NONEXISTENT_ARTICLE_ID, SINGLE_ARTICLE
from schemas import ARTICLE
from utils.validation import validate_schema


@pytest.mark.graphql
class TestSingleArticle:
    """Fetching one article by id over GraphQL."""

    @pytest.mark.smoke
    async def test_returns_ok_without_graphql_errors(
        self, configured, authenticated, api, api_settings: ApiSettings, sample_article_id
    ):
        """A known article id returns HTTP 200 with an `article` and no GraphQL errors."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        assert result.status == 200, f"GraphQL transport returned HTTP {result.status}"
        assert not result.graphql_errors(), f"GraphQL errors: {result.graphql_errors()}"
        data = result.graphql_data()
        assert data and data.get("article"), "No article in the response"

    @pytest.mark.smoke
    @pytest.mark.schema
    async def test_article_matches_schema(
        self, configured, authenticated, api, api_settings: ApiSettings, sample_article_id
    ):
        """The returned article matches the expected shape and types."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        article = result.graphql_data()["article"]
        validate_schema(article, ARTICLE)

    @pytest.mark.contract
    async def test_article_carries_fields_the_app_renders(
        self, configured, authenticated, api, api_settings: ApiSettings, sample_article_id
    ):
        """
        The app's home feed renders a headline and a published time, so both must
        come back non-empty — a shape check alone would pass on an empty string.
        """
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        article = result.graphql_data()["article"]
        assert article["title"].strip(), "Article title (the app's headline) is empty"
        assert article["publishedAt"].strip(), "Article publishedAt is empty"

    @pytest.mark.negative
    async def test_nonexistent_article_is_handled_gracefully(
        self, configured, authenticated, api, api_settings: ApiSettings
    ):
        """
        An unknown id yields a null article or a GraphQL error — never a 5xx.
        GraphQL conventionally answers 200 even for a logical miss, so the
        transport status is checked separately from the payload.
        """
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": NONEXISTENT_ARTICLE_ID}, url=api_settings.graphql_url
        )
        assert result.status < 500, f"Server error on a missing id: HTTP {result.status}"
        data = result.graphql_data() or {}
        missing = data.get("article") in (None, {})
        assert missing or result.graphql_errors(), (
            "A non-existent id returned an article and no error"
        )

    @pytest.mark.perf
    async def test_responds_within_budget(
        self, configured, authenticated, api, api_settings: ApiSettings, sample_article_id
    ):
        """The single-article fetch stays within the configured time budget."""
        result = await api.graphql(
            SINGLE_ARTICLE, {"id": sample_article_id}, url=api_settings.graphql_url
        )
        assert result.elapsed_ms <= api_settings.perf_budget_ms, (
            f"Article fetch took {result.elapsed_ms:.0f}ms, "
            f"budget is {api_settings.perf_budget_ms}ms"
        )
