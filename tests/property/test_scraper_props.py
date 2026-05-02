"""Property-based tests for the async scraper module."""

from unittest.mock import AsyncMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from httpx import Response, Request

from water_supply.utils.exceptions import ScraperError
from water_supply.utils.scraper import fetch_page

# Feature: water-system-capacity-api, Property 1: Non-200 status codes produce ScraperError with status code

non_200_status_codes = st.integers(min_value=100, max_value=599).filter(
    lambda x: x != 200
)


@given(status_code=non_200_status_codes)
@settings(max_examples=100)
@pytest.mark.asyncio
async def test_non_200_status_codes_produce_scraper_error(status_code):
    """Non-200 status codes raise ScraperError whose message contains the code."""
    mock_response = Response(
        status_code=status_code,
        request=Request("GET", "https://example.com"),
    )
    mock_client = AsyncMock()
    mock_client.get.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("water_supply.utils.scraper.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(ScraperError, match=str(status_code)):
            await fetch_page("https://example.com", timeout=5, user_agent="test/1.0")
