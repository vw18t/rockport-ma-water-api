"""Async HTTP scraper for fetching water system web pages."""

import logging
import time

import httpx

from water_supply.utils.exceptions import (
    ScraperConnectionError,
    ScraperError,
    ScraperTimeoutError,
)

logger = logging.getLogger(__name__)


async def fetch_page(url: str, timeout: int, user_agent: str) -> str:
    """Fetch HTML content from the given URL.

    Args:
        url: The URL to fetch.
        timeout: Request timeout in seconds.
        user_agent: User-Agent header value.

    Returns:
        Raw HTML string.

    Raises:
        ScraperConnectionError: If the connection cannot be established.
        ScraperTimeoutError: If the request exceeds the timeout.
        ScraperError: If the request otherwise fails or the response status code is not 200.
    """
    headers = {"User-Agent": user_agent}
    start = time.monotonic()
    try:
        async with httpx.AsyncClient(headers=headers, timeout=timeout) as client:
            response = await client.get(url)
    except httpx.ConnectError as exc:
        elapsed = time.monotonic() - start
        logger.error("Connection failed to %s after %.2fs: %s", url, elapsed, exc)
        raise ScraperConnectionError(
            f"Failed to connect to {url}: {exc}"
        ) from exc
    except httpx.TimeoutException as exc:
        elapsed = time.monotonic() - start
        logger.error("Request to %s timed out after %.2fs", url, elapsed)
        raise ScraperTimeoutError(
            f"Request to {url} timed out after {timeout}s"
        ) from exc
    except httpx.HTTPError as exc:
        logger.error("Request to %s failed: %s", url, exc)
        raise ScraperError(f"Request to {url} failed: {exc}") from exc

    elapsed = time.monotonic() - start
    logger.info("GET %s → %d (%.2fs)", url, response.status_code, elapsed)

    if response.status_code != 200:
        raise ScraperError(
            f"Non-200 response from {url}: {response.status_code}"
        )

    return response.text
