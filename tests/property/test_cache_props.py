"""Property-based tests for cache TTL validity."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

from hypothesis import given, settings
from hypothesis import strategies as st

from water_supply.utils.cache import CapacityCache
from water_supply.utils.models import CapacityEntry, CapacityResponse

# Feature: water-system-capacity-api, Property 9: Cache TTL validity


def _make_response() -> CapacityResponse:
    """Create a minimal CapacityResponse for cache testing."""
    entry = CapacityEntry(
        water_system="Test",
        maximum_capacity_gallons=100,
        current_volume_gallons=80,
        last_week_volume_gallons=75,
        change_from_last_week_gallons=5,
        volume_last_year_gallons=70,
        change_from_last_year_gallons=10,
    )
    return CapacityResponse(
        entries=[entry],
        retrieved_at=datetime(2025, 1, 1),
        current_volume_date_range="1/1/2025 - 1/7/2025",
        last_week_volume_date_range="12/25/2024 - 12/31/2024",
        source_url="https://example.com",
        cached=False,
        cache_last_refreshed=None,
    )


@given(
    ttl=st.integers(min_value=1, max_value=86400 * 30),
    elapsed=st.floats(min_value=0.0, max_value=86400.0 * 30, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=100)
def test_cache_ttl_validity(ttl: int, elapsed: float) -> None:
    """Cache is valid before TTL expires and invalid at or after TTL."""
    cache = CapacityCache(ttl_seconds=ttl)
    response = _make_response()

    set_time = datetime(2025, 1, 1, 0, 0, 0, tzinfo=UTC)
    check_time = set_time + timedelta(seconds=elapsed)

    with patch("water_supply.utils.cache.datetime") as mock_dt:
        mock_dt.now.return_value = set_time
        mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)
        cache.set(response)

        mock_dt.now.return_value = check_time
        if elapsed < ttl:
            assert cache.is_valid() is True
            assert cache.get() == response
        else:
            assert cache.is_valid() is False
