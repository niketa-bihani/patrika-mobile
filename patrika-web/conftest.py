"""
Pytest configuration and fixtures — web (Playwright) layer.

Reads the shared root `.env` through `config.settings.WebSettings`, the same
source the mobile and api layers use, so the whole framework is configured from
one file. There is no `.env` or settings of its own in this folder.
"""

import sys
from pathlib import Path

import pytest
from playwright.async_api import async_playwright, Browser, BrowserContext, Page

# Make the shared `config` package (repo root) importable from this layer.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from config.settings import WebSettings  # noqa: E402


@pytest.fixture(scope="session")
def web_settings() -> WebSettings:
    """Web configuration, read from the shared root .env."""
    return WebSettings.from_env()


@pytest.fixture(scope="session")
async def browser(web_settings: WebSettings):
    """
    A browser instance for the session.

    Yields:
        Playwright Browser object
    """
    async with async_playwright() as p:
        # BROWSER in .env selects the engine; anything unexpected falls back to
        # chromium rather than erroring the whole run.
        launcher = getattr(p, web_settings.browser, p.chromium)
        browser = await launcher.launch(
            headless=web_settings.headless, slow_mo=web_settings.slow_mo
        )
        yield browser
        await browser.close()


@pytest.fixture
async def context(browser: Browser, web_settings: WebSettings) -> BrowserContext:
    """
    A fresh browser context per test.

    Yields:
        Playwright BrowserContext object
    """
    context = await browser.new_context(base_url=web_settings.base_url)
    yield context
    await context.close()


@pytest.fixture
async def page(context: BrowserContext) -> Page:
    """
    A fresh page per test.

    Yields:
        Playwright Page object
    """
    page = await context.new_page()
    yield page
    await page.close()


@pytest.fixture
def base_url(web_settings: WebSettings) -> str:
    """The site base URL."""
    return web_settings.base_url


@pytest.fixture
def test_timeout(web_settings: WebSettings) -> int:
    """Default timeout in milliseconds."""
    return web_settings.timeout


@pytest.fixture
def headless(web_settings: WebSettings) -> bool:
    """Whether the browser runs headless."""
    return web_settings.headless


@pytest.fixture(autouse=False)
async def setup_teardown(page: Page):
    """Per-test setup/teardown: clears cookies after the test."""
    yield
    await page.context.clear_cookies()


def pytest_configure(config):
    """Register the web-layer markers."""
    config.addinivalue_line("markers", "smoke: mark test as smoke test")
    config.addinivalue_line("markers", "regression: mark test as regression test")
    config.addinivalue_line("markers", "critical: mark test as critical test")
    config.addinivalue_line("markers", "slow: mark test as slow running")
    config.addinivalue_line("markers", "integration: mark test as integration test")
    config.addinivalue_line("markers", "login: mark test as login-related")
    config.addinivalue_line("markers", "home: mark test as homepage-related")
