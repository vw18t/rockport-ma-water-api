"""In-memory cache for water system capacity data."""

from datetime import UTC, datetime

from water_supply.utils.models import CapacityResponse


class CapacityCache:
    """Single-entry cache with TTL for CapacityResponse."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl_seconds = ttl_seconds
        self._data: CapacityResponse | None = None
        self._last_refreshed: datetime | None = None

    def is_valid(self) -> bool:
        """Return True if cached data exists and TTL has not expired."""
        if self._data is None or self._last_refreshed is None:
            return False
        elapsed = (datetime.now(UTC) - self._last_refreshed).total_seconds()
        return elapsed < self._ttl_seconds

    def get(self) -> CapacityResponse | None:
        """Return cached response, or None if empty."""
        return self._data

    def set(self, response: CapacityResponse) -> None:
        """Store response and record the current timestamp."""
        self._data = response
        self._last_refreshed = datetime.now(UTC)

    def clear(self) -> None:
        """Invalidate the cache."""
        self._data = None
        self._last_refreshed = None

    @property
    def last_refreshed(self) -> datetime | None:
        """Timestamp of the last successful cache set."""
        return self._last_refreshed
