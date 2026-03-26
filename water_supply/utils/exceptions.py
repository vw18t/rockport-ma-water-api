"""Custom exceptions for the water supply scraper and parser."""


class ScraperError(Exception):
    """Base exception for scraper failures."""


class ScraperTimeoutError(ScraperError):
    """Raised when the source page does not respond within the timeout."""


class ScraperConnectionError(ScraperError):
    """Raised when a network connection cannot be established."""


class ParserError(Exception):
    """Raised when HTML parsing fails (missing table, malformed data)."""
