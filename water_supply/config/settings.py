"""Application settings loaded from environment variables and .env file."""

import logging
from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings for the Water System Capacity API.

    Args:
        cache_ttl_seconds: Cache time-to-live in seconds (default: 86400 / 24 hours).
        source_url: URL of the Rockport MA Water System Information page.
        request_timeout_seconds: HTTP request timeout in seconds.
        user_agent: User-Agent header for outgoing HTTP requests.
    """

    cache_ttl_seconds: int = 86400
    source_url: str = "https://rockportma.gov/294/Water-System-Information"
    request_timeout_seconds: int = 10
    user_agent: str = "RockportWaterAPI/1.0"

    @field_validator("cache_ttl_seconds", mode="before")
    @classmethod
    def validate_cache_ttl(cls, v: Any) -> int:
        """Validate that the cache TTL is a valid integer.

        Args:
            v: The value to validate.

        Returns:
            The validated integer value or the default (86400).
        """

        try:
            return int(v)
        except (ValueError, TypeError):
            logger.warning(f"Invalid CACHE_TTL_SECONDS value '{v}', falling back to default 86400")
            return 86400

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}
