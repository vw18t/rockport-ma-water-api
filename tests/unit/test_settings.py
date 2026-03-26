"""Unit tests for water_supply/config/settings.py."""

import os
from unittest.mock import patch

import pytest

from water_supply.config.settings import Settings


class TestSettingsDefaults:
    """Test Settings default values."""

    def test_default_cache_ttl_seconds(self) -> None:
        settings = Settings()
        assert settings.cache_ttl_seconds == 86400

    def test_default_source_url(self) -> None:
        settings = Settings()
        assert settings.source_url == "https://rockportma.gov/294/Water-System-Information"

    def test_default_request_timeout_seconds(self) -> None:
        settings = Settings()
        assert settings.request_timeout_seconds == 10

    def test_default_user_agent(self) -> None:
        settings = Settings()
        assert settings.user_agent == "RockportWaterAPI/1.0"


class TestSettingsEnvOverrides:
    """Test Settings environment variable overrides."""

    def test_override_cache_ttl_seconds(self) -> None:
        with patch.dict(os.environ, {"CACHE_TTL_SECONDS": "3600"}):
            settings = Settings()
        assert settings.cache_ttl_seconds == 3600

    def test_override_source_url(self) -> None:
        with patch.dict(os.environ, {"SOURCE_URL": "https://example.com"}):
            settings = Settings()
        assert settings.source_url == "https://example.com"

    def test_override_request_timeout_seconds(self) -> None:
        with patch.dict(os.environ, {"REQUEST_TIMEOUT_SECONDS": "30"}):
            settings = Settings()
        assert settings.request_timeout_seconds == 30

    def test_override_user_agent(self) -> None:
        with patch.dict(os.environ, {"USER_AGENT": "CustomAgent/2.0"}):
            settings = Settings()
        assert settings.user_agent == "CustomAgent/2.0"


class TestSettingsInvalidFallback:
    """Test Settings falls back to defaults on invalid values."""

    def test_invalid_cache_ttl_falls_back_to_default(self) -> None:
        with patch.dict(os.environ, {"CACHE_TTL_SECONDS": "not_a_number"}):
            settings = Settings()
        assert settings.cache_ttl_seconds == 86400

    def test_empty_cache_ttl_falls_back_to_default(self) -> None:
        with patch.dict(os.environ, {"CACHE_TTL_SECONDS": ""}):
            settings = Settings()
        assert settings.cache_ttl_seconds == 86400

    def test_float_cache_ttl_falls_back_to_default(self) -> None:
        with patch.dict(os.environ, {"CACHE_TTL_SECONDS": "3600.5"}):
            settings = Settings()
        assert settings.cache_ttl_seconds == 86400
