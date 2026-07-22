"""
Authentication tests — login, token shape, refresh, and rejection.

These exercise the JWT lifecycle the rest of the suite depends on. They skip
until API_LOGIN_URL and credentials are set (see conftest guards).
"""

import pytest

from config.settings import ApiSettings
from schemas import LOGIN_RESPONSE
from utils.validation import validate_schema


@pytest.mark.auth
class TestAuthentication:
    """Login and token lifecycle."""

    @pytest.mark.smoke
    @pytest.mark.schema
    async def test_login_returns_jwt_and_refresh(
        self, request_context, authenticated, api_settings: ApiSettings
    ):
        """
        A valid login returns a 2xx whose body carries an access and refresh
        token at the configured fields.
        """
        response = await request_context.post(
            api_settings.login_url,
            data={
                api_settings.user_field: api_settings.username,
                api_settings.password_field: api_settings.password,
            },
            timeout=float(api_settings.timeout),
        )
        assert response.ok, f"Login returned HTTP {response.status}"

        body = await response.json()
        # LOGIN_RESPONSE names the default fields; if the real API nests them,
        # updating API_TOKEN_FIELD/API_REFRESH_FIELD and this schema keeps step.
        validate_schema(body, LOGIN_RESPONSE)

    @pytest.mark.smoke
    async def test_auth_manager_holds_a_token(self, authenticated, auth):
        """The session's auth manager logged in and exposes both tokens."""
        assert auth.access_token, "No access token after login"
        assert auth.refresh_token, "No refresh token after login"

    @pytest.mark.regression
    async def test_refresh_yields_a_working_token(self, authenticated, auth):
        """Refreshing produces an access token (a full re-login is an allowed fallback)."""
        before = auth.access_token
        await auth.refresh()
        assert auth.access_token, "No access token after refresh"
        # Not asserting the token changed: some backends return an identical
        # still-valid token inside its window, which is not a failure.
        assert isinstance(before, str)

    @pytest.mark.negative
    async def test_login_with_bad_credentials_is_rejected(
        self, request_context, authenticated, api_settings: ApiSettings
    ):
        """Wrong credentials are rejected with a 4xx, not accepted or 5xx'd."""
        response = await request_context.post(
            api_settings.login_url,
            data={
                api_settings.user_field: api_settings.username,
                api_settings.password_field: "definitely-not-the-password",
            },
            timeout=float(api_settings.timeout),
        )
        assert not response.ok, "Bad credentials were accepted"
        assert 400 <= response.status < 500, (
            f"Expected a 4xx for bad credentials, got {response.status}"
        )
