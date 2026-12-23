"""Unit tests for the async HTTP scraper."""

from unittest.mock import AsyncMock, patch, MagicMock

import pytest
import httpx

from water_supply.utils.exceptions import (
    ScraperConnectionError,
    ScraperError,
    ScraperTimeoutError,
)
from water_supply.utils.scraper import fetch_page

TEST_URL = "https://example.com/water"
TEST_TIMEOUT = 5
TEST_USER_AGENT = "TestAgent/1.0"


def _mock_client(response=None, side_effect=None):
    """Build a mock AsyncClient context manager."""
    client = AsyncMock()
    if side_effect:
        client.get.side_effect = side_effect
    else:
        client.get.return_value = response
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=client)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm, client


@pytest.mark.asyncio
@patch("water_supply.utils.scraper.httpx.AsyncClient")
async def test_fetch_page_success(mock_cls):
    """Successful 200 response returns HTML string."""
    html = "<html><body>Water Data</body></html>"
    response = httpx.Response(200, text=html, request=httpx.Request("GET", TEST_URL))
    cm, _ = _mock_client(response=response)
    mock_cls.return_value = cm

    result = await fetch_page(TEST_URL, TEST_TIMEOUT, TEST_USER_AGENT)
    assert result == html


@pytest.mark.asyncio
@patch("water_supply.utils.scraper.httpx.AsyncClient")
async def test_fetch_page_non_200_raises_scraper_error(mock_cls):
    """Non-200 status codes raise ScraperError containing the status code."""
    for status_code in [400, 403, 404, 500, 503]:
        response = httpx.Response(status_code, text="error", request=httpx.Request("GET", TEST_URL))
        cm, _ = _mock_client(response=response)
        mock_cls.return_value = cm

        with pytest.raises(ScraperError, match=str(status_code)):
            await fetch_page(TEST_URL, TEST_TIMEOUT, TEST_USER_AGENT)


@pytest.mark.asyncio
@patch("water_supply.utils.scraper.httpx.AsyncClient")
async def test_fetch_page_timeout_raises_scraper_timeout_error(mock_cls):
    """Timeout raises ScraperTimeoutError."""
    cm, _ = _mock_client(side_effect=httpx.TimeoutException("timed out"))
    mock_cls.return_value = cm

    with pytest.raises(ScraperTimeoutError, match="timed out"):
        await fetch_page(TEST_URL, TEST_TIMEOUT, TEST_USER_AGENT)


@pytest.mark.asyncio
@patch("water_supply.utils.scraper.httpx.AsyncClient")
async def test_fetch_page_connect_error_raises_scraper_connection_error(mock_cls):
    """Connection failure raises ScraperConnectionError."""
    cm, _ = _mock_client(side_effect=httpx.ConnectError("connection refused"))
    mock_cls.return_value = cm

    with pytest.raises(ScraperConnectionError, match="Failed to connect"):
        await fetch_page(TEST_URL, TEST_TIMEOUT, TEST_USER_AGENT)


@pytest.mark.asyncio
@patch("water_supply.utils.scraper.httpx.AsyncClient")
async def test_fetch_page_includes_user_agent(mock_cls):
    """Request includes the configured User-Agent header."""
    response = httpx.Response(200, text="ok", request=httpx.Request("GET", TEST_URL))
    cm, _ = _mock_client(response=response)
    mock_cls.return_value = cm

    await fetch_page(TEST_URL, TEST_TIMEOUT, TEST_USER_AGENT)

    mock_cls.assert_called_once_with(
        headers={"User-Agent": TEST_USER_AGENT}, timeout=TEST_TIMEOUT
    )


@pytest.mark.asyncio
async def test_other_http_errors_raise_scraper_error() -> None:
    """A dropped connection mid-response is a source failure, not a server error."""
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, side_effect=httpx.RemoteProtocolError("disconnected")):
        with pytest.raises(ScraperError):
            await fetch_page("https://example.com", timeout=1, user_agent="test")
