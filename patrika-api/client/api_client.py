"""
API Client

A thin async wrapper over Playwright's APIRequestContext. It exists to give the
tests three things the raw context does not:

* a GraphQL helper that posts `{query, variables}` and hands back the decoded
  `data`/`errors` without every test repeating that shape,
* wall-clock timing on every call, so the response-time budget can be asserted
  without a stopwatch in each test, and
* transparent auth: the Authorization header is attached from the injected auth
  provider, and a single 401 triggers a token refresh and one retry.
"""

import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

from playwright.async_api import APIRequestContext, APIResponse


@dataclass
class Result:
    """
    The outcome of one API call.

    Attributes:
        response: The raw Playwright APIResponse
        json: Decoded JSON body, or None when the body was not JSON
        elapsed_ms: Wall-clock time for the call, in milliseconds
    """

    response: APIResponse
    json: Optional[Any]
    elapsed_ms: float

    @property
    def status(self) -> int:
        """HTTP status code."""
        return self.response.status

    @property
    def ok(self) -> bool:
        """True for a 2xx response."""
        return self.response.ok

    def graphql_data(self) -> Optional[Any]:
        """Return the GraphQL `data` object, or None."""
        return self.json.get("data") if isinstance(self.json, dict) else None

    def graphql_errors(self) -> list:
        """Return the GraphQL `errors` array, empty when there were none."""
        if isinstance(self.json, dict) and self.json.get("errors"):
            return self.json["errors"]
        return []


class ApiClient:
    """Async HTTP/GraphQL client bound to one Playwright request context."""

    def __init__(
        self,
        request: APIRequestContext,
        auth: Optional["AuthProvider"] = None,
        timeout: int = 30000,
    ):
        """
        Args:
            request: A Playwright APIRequestContext
            auth: Optional provider of an Authorization header; when set, its
                header is attached to every call and refreshed on a 401
            timeout: Per-request timeout in milliseconds
        """
        self._request = request
        self._auth = auth
        self._timeout = timeout

    async def get(self, url: str, **kwargs) -> Result:
        """Send a GET. See `_send` for kwargs."""
        return await self._send("get", url, **kwargs)

    async def post(self, url: str, **kwargs) -> Result:
        """Send a POST. See `_send` for kwargs."""
        return await self._send("post", url, **kwargs)

    async def graphql(
        self,
        query: str,
        variables: Optional[Dict[str, Any]] = None,
        url: Optional[str] = None,
        operation_name: Optional[str] = None,
    ) -> Result:
        """
        Execute a GraphQL query or mutation.

        Args:
            query: The GraphQL document
            variables: Query variables
            url: GraphQL endpoint; defaults to the context's base URL when unset
            operation_name: Optional operationName for multi-operation documents

        Returns:
            Result, with `graphql_data()` / `graphql_errors()` available
        """
        body: Dict[str, Any] = {"query": query, "variables": variables or {}}
        if operation_name:
            body["operationName"] = operation_name
        return await self._send("post", url or "", data=body, authenticated=True)

    async def _send(
        self,
        method: str,
        url: str,
        *,
        data: Optional[Any] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        authenticated: bool = True,
        _retry: bool = True,
    ) -> Result:
        """
        Issue a request, time it, and refresh-and-retry once on a 401.

        Args:
            method: 'get' or 'post'
            url: Absolute URL, or a path resolved against the context base URL
            data: JSON body (POST)
            params: Query string parameters
            headers: Extra headers, merged over the auth header
            authenticated: Attach the Authorization header when an auth provider
                is present
            _retry: Internal — allows exactly one refresh-and-retry on 401

        Returns:
            Result
        """
        merged: Dict[str, str] = {}
        if authenticated and self._auth is not None:
            merged.update(self._auth.auth_header())
        if headers:
            merged.update(headers)

        options: Dict[str, Any] = {"timeout": self._timeout, "headers": merged}
        if data is not None:
            options["data"] = data
        if params is not None:
            options["params"] = params

        start = time.perf_counter()
        response = await getattr(self._request, method)(url, **options)
        elapsed_ms = (time.perf_counter() - start) * 1000

        if (
            response.status == 401
            and authenticated
            and self._auth is not None
            and _retry
        ):
            await self._auth.refresh()
            return await self._send(
                method, url, data=data, params=params, headers=headers,
                authenticated=authenticated, _retry=False,
            )

        json_body: Optional[Any] = None
        try:
            json_body = await response.json()
        except Exception:  # noqa: BLE001 - non-JSON bodies are valid (errors, HTML)
            json_body = None

        return Result(response=response, json=json_body, elapsed_ms=elapsed_ms)


class AuthProvider:
    """Structural interface an ApiClient expects from an auth provider."""

    def auth_header(self) -> Dict[str, str]:  # pragma: no cover - interface
        """Return the Authorization header, or an empty dict when unauthenticated."""
        raise NotImplementedError

    async def refresh(self) -> None:  # pragma: no cover - interface
        """Renew the access token."""
        raise NotImplementedError
