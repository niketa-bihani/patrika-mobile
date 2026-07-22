"""
JWT Authentication

Logs in once against the REST auth endpoint, holds the resulting access and
refresh tokens, and hands out the Authorization header the ApiClient attaches to
every call. When the access token expires the client calls `refresh`, which
trades the refresh token for a new access token without a second login.

Where the tokens live in the login response is not hardcoded: `token_field` and
`refresh_field` (from .env) are read as dotted paths, so `accessToken`,
`data.accessToken` and `data.tokens.access` all work without a code change.
"""

from typing import Any, Dict, Optional

from playwright.async_api import APIRequestContext

from config.settings import ApiSettings


def _dig(payload: Any, dotted_path: str) -> Optional[Any]:
    """
    Follow a dotted path into a nested dict.

    Args:
        payload: Decoded JSON, usually a dict
        dotted_path: e.g. 'data.tokens.accessToken'

    Returns:
        The value at that path, or None if any segment is missing
    """
    current = payload
    for segment in dotted_path.split("."):
        if not isinstance(current, dict) or segment not in current:
            return None
        current = current[segment]
    return current


class AuthError(RuntimeError):
    """Raised when login or token refresh fails, or a token cannot be found."""


class JWTAuth:
    """Manages the JWT access/refresh token pair for the API layer."""

    def __init__(self, request: APIRequestContext, settings: Optional[ApiSettings] = None):
        """
        Args:
            request: Playwright request context used for the auth calls
            settings: API settings; defaults to values from .env
        """
        self._request = request
        self._settings = settings or ApiSettings.from_env()
        self._access_token: Optional[str] = None
        self._refresh_token: Optional[str] = None

    @property
    def access_token(self) -> Optional[str]:
        """The current access token, or None before login."""
        return self._access_token

    @property
    def refresh_token(self) -> Optional[str]:
        """The current refresh token, or None before login."""
        return self._refresh_token

    def auth_header(self) -> Dict[str, str]:
        """
        Return the Authorization header.

        Returns:
            {'Authorization': '<scheme> <token>'}, or {} when not logged in
        """
        if not self._access_token:
            return {}
        return {"Authorization": f"{self._settings.auth_scheme} {self._access_token}".strip()}

    async def login(self) -> "JWTAuth":
        """
        Authenticate and store the access and refresh tokens.

        Returns:
            self, so the call can be chained

        Raises:
            AuthError: On a non-2xx response, or when the access token is absent
        """
        cfg = self._settings
        response = await self._request.post(
            cfg.login_url,
            data={cfg.user_field: cfg.username, cfg.password_field: cfg.password},
            timeout=cfg.timeout,
        )
        if not response.ok:
            body = await _safe_text(response)
            raise AuthError(f"Login failed: HTTP {response.status} — {body[:200]}")

        payload = await response.json()
        self._access_token = _dig(payload, cfg.token_field)
        self._refresh_token = _dig(payload, cfg.refresh_field)

        if not self._access_token:
            raise AuthError(
                f"Login succeeded but no token at {cfg.token_field!r}. "
                f"Set API_TOKEN_FIELD to its path in the response."
            )
        return self

    async def refresh(self) -> "JWTAuth":
        """
        Exchange the refresh token for a new access token.

        Falls back to a full login when no refresh token or refresh URL is
        available, so a caller can always just `await auth.refresh()`.

        Returns:
            self

        Raises:
            AuthError: On a non-2xx response, or when no new token comes back
        """
        cfg = self._settings
        if not self._refresh_token or not cfg.refresh_url:
            return await self.login()

        response = await self._request.post(
            cfg.refresh_url,
            data={cfg.refresh_request_field: self._refresh_token},
            timeout=cfg.timeout,
        )
        if not response.ok:
            body = await _safe_text(response)
            raise AuthError(f"Token refresh failed: HTTP {response.status} — {body[:200]}")

        payload = await response.json()
        new_access = _dig(payload, cfg.token_field)
        if not new_access:
            raise AuthError(f"Refresh succeeded but no token at {cfg.token_field!r}.")
        self._access_token = new_access
        # Some APIs rotate the refresh token on every use; adopt it when present.
        rotated = _dig(payload, cfg.refresh_field)
        if rotated:
            self._refresh_token = rotated
        return self


async def _safe_text(response) -> str:
    """Return a response body as text, never raising."""
    try:
        return await response.text()
    except Exception:  # noqa: BLE001
        return "<unreadable body>"
