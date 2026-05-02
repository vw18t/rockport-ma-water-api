"""Unit tests for CapacityCache."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from water_supply.utils.cache import CapacityCache
from water_supply.utils.models import CapacityEntry, CapacityResponse


def _make_response(cached: bool = False) -> CapacityResponse:
    """Build a minimal CapacityResponse for testing."""
    entry = CapacityEntry(
        water_system="Cape Pond",
        maximum_capacity_gallons=100,
        current_volume_gallons=80,
        last_week_volume_gallons=75,
        change_from_last_week_gallons=5,
        volume_last_year_gallons=70,
        change_from_last_year_gallons=10,
    )
    return CapacityResponse(
        entries=[entry],
        retrieved_at=datetime(2025, 1, 1, 12, 0, 0),
        current_volume_date_range="1/1/2025 - 1/7/2025",
        last_week_volume_date_range="12/25/2024 - 12/31/2024",
        source_url="https://example.com",
        cached=cached,
        cache_last_refreshed=None,
    )


class TestCacheIsValid:
    """Tests for is_valid() behaviour."""

    def test_invalid_when_empty(self):
        cache = CapacityCache(ttl_seconds=60)
        assert cache.is_valid() is False

    def test_valid_within_ttl(self):
        cache = CapacityCache(ttl_seconds=60)
        cache.set(_make_response())
        assert cache.is_valid() is True

    def test_invalid_after_ttl_expires(self):
        cache = CapacityCache(ttl_seconds=60)
        past = datetime.now(UTC) - timedelta(seconds=120)
        cache._data = _make_response()
        cache._last_refreshed = past
        assert cache.is_valid() is False


class TestCacheHitMiss:
    """Tests for get/set cache hit and miss."""

    def test_get_returns_none_when_empty(self):
        cache = CapacityCache(ttl_seconds=60)
        assert cache.get() is None

    def test_get_returns_stored_response(self):
        cache = CapacityCache(ttl_seconds=60)
        resp = _make_response()
        cache.set(resp)
        assert cache.get() == resp

    def test_set_records_last_refreshed(self):
        cache = CapacityCache(ttl_seconds=60)
        before = datetime.now(UTC)
        cache.set(_make_response())
        after = datetime.now(UTC)
        assert before <= cache.last_refreshed <= after


class TestCacheClear:
    """Tests for clear() / force_refresh bypass."""

    def test_clear_invalidates_cache(self):
        cache = CapacityCache(ttl_seconds=60)
        cache.set(_make_response())
        assert cache.is_valid() is True

        cache.clear()
        assert cache.is_valid() is False
        assert cache.get() is None
        assert cache.last_refreshed is None


class TestDefaultTTL:
    """Tests for TTL behaviour."""

    def test_default_ttl_86400(self):
        cache = CapacityCache(ttl_seconds=86400)
        cache.set(_make_response())
        assert cache.is_valid() is True

    def test_ttl_boundary_just_before_expiry(self):
        cache = CapacityCache(ttl_seconds=100)
        cache._data = _make_response()
        cache._last_refreshed = datetime.now(UTC) - timedelta(seconds=99)
        assert cache.is_valid() is True

    def test_ttl_boundary_at_expiry(self):
        cache = CapacityCache(ttl_seconds=100)
        cache._data = _make_response()
        cache._last_refreshed = datetime.now(UTC) - timedelta(seconds=101)
        assert cache.is_valid() is False
