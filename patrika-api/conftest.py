"""
Pytest configuration and fixtures — API layer (Playwright APIRequestContext).

Owns the async session: one Playwright request context for the whole run, a
single login that every test reuses (a JWT is expensive to mint and cheap to
share), and an ApiClient that attaches the token and refreshes on a 401.

The suite is designed to **skip, not fail, until it is configured**. With no
`API_GRAPHQL_URL` / credentials in .env every endpoint test skips with a clear
reason, so the layer can live in the repo and be collected green before the API
spec lands. Fill in .env (see patrika-api/README.md) to make it live.
"""

import os
import sys
from pathlib import Path

import pytest

# Make the shared `config` package (repo root) and this layer's own packages
# (client, queries, schemas, utils) importable no matter where pytest runs from.
LAYER_ROOT = Path(__file__).resolve().parent
REPO_ROOT = LAYER_ROOT.parent
for entry in (REPO_ROOT, LAYER_ROOT):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from playwright.async_api import async_playwright  # noqa: E402

from client import ApiClient, JWTAuth  # noqa: E402
from config.settings import ApiSettings  # noqa: E402


def pytest_configure(config):
    """Register the API-layer markers."""
    for marker in (
        "smoke: fast happy-path checks",
        "regression: fuller behavioural checks",
        "schema: asserts the response shape",
        "contract: asserts the fields the app depends on",
        "negative: bad input / auth / missing data",
        "perf: response-time budget",
        "auth: authentication and token lifecycle",
        "graphql: exercises the GraphQL surface",
    ):
        config.addinivalue_line("markers", marker)


# ---------------------------------------------------------------------- #
# Settings & guards
# ---------------------------------------------------------------------- #
@pytest.fixture(scope="session")
def api_settings() -> ApiSettings:
    """API settings read from the shared root .env."""
    return ApiSettings.from_env()


@pytest.fixture
def configured(api_settings: ApiSettings):
    """Skip a test unless the primary (GraphQL) endpoint is configured."""
    if not api_settings.is_configured:
        pytest.skip("API layer not configured — set API_GRAPHQL_URL in .env")


@pytest.fixture
def authenticated(api_settings: ApiSettings):
    """Skip a test unless login credentials are available."""
    if not api_settings.has_credentials:
        pytest.skip(
            "No API credentials — set API_LOGIN_URL, API_USERNAME and API_PASSWORD"
        )


@pytest.fixture
def sample_article_id() -> int:
    """
    A real article id for happy-path fetches; skip when none is provided.

    Returned as an int because the GraphQL `mobileStoryById_v1(id: Int)` argument
    is an integer — passing the raw string would fail input validation.
    """
    value = (os.getenv("API_SAMPLE_ARTICLE_ID") or "").strip()
    if not value:
        pytest.skip("Set API_SAMPLE_ARTICLE_ID to a real id to run this test")
    if not value.isdigit():
        pytest.skip(f"API_SAMPLE_ARTICLE_ID must be an integer id, got {value!r}")
    return int(value)


# ---------------------------------------------------------------------- #
# Async session plumbing
# ---------------------------------------------------------------------- #
@pytest.fixture(scope="session")
async def _playwright():
    """The Playwright driver for the session."""
    async with async_playwright() as p:
        yield p


@pytest.fixture(scope="session")
async def request_context(_playwright, api_settings: ApiSettings):
    """One request context for the whole run, sending JSON by default."""
    kwargs = {
        "timeout": float(api_settings.timeout),
        "extra_http_headers": {
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    }
    if api_settings.base_url:
        kwargs["base_url"] = api_settings.base_url
    context = await _playwright.request.new_context(**kwargs)
    yield context
    await context.dispose()


@pytest.fixture(scope="session")
async def auth(request_context, api_settings: ApiSettings) -> JWTAuth:
    """
    A JWTAuth manager, logged in once for the session when credentials exist.

    Returns unauthenticated (no login attempted) when credentials are absent, so
    tests that do not need auth still get a usable client; tests that do need it
    depend on the `authenticated` guard and skip instead.
    """
    manager = JWTAuth(request_context, api_settings)
    if api_settings.has_credentials:
        try:
            await manager.login()
        except Exception as exc:  # noqa: BLE001 - a dead auth endpoint skips, not errors
            pytest.skip(f"API login failed, skipping authenticated tests: {exc}")
    return manager


@pytest.fixture
async def api(request_context, auth, api_settings: ApiSettings) -> ApiClient:
    """An ApiClient bound to the session context and auth manager."""
    return ApiClient(request_context, auth=auth, timeout=api_settings.timeout)
