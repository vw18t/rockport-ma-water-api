"""Unit tests for water_supply/utils/models.py."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from water_supply.utils.models import CapacityEntry, CapacityResponse, ErrorResponse

# --- Helpers ---

VALID_ENTRY_DATA = {
    "water_system": "Cape Pond",
    "maximum_capacity_gallons": 225_000_000,
    "current_volume_gallons": 198_000_000,
    "last_week_volume_gallons": 196_000_000,
    "change_from_last_week_gallons": 2_000_000,
    "volume_last_year_gallons": 190_000_000,
    "change_from_last_year_gallons": 8_000_000,
}


# --- CapacityEntry ---


class TestCapacityEntryValid:
    """Test CapacityEntry with valid field values."""

    def test_creates_with_valid_data(self) -> None:
        entry = CapacityEntry(**VALID_ENTRY_DATA)
        assert entry.water_system == "Cape Pond"
        assert entry.maximum_capacity_gallons == 225_000_000

    def test_allows_zero_for_non_negative_fields(self) -> None:
        data = {**VALID_ENTRY_DATA, "maximum_capacity_gallons": 0, "current_volume_gallons": 0}
        entry = CapacityEntry(**data)
        assert entry.maximum_capacity_gallons == 0
        assert entry.current_volume_gallons == 0

    def test_allows_negative_change_from_last_week(self) -> None:
        data = {**VALID_ENTRY_DATA, "change_from_last_week_gallons": -500_000}
        entry = CapacityEntry(**data)
        assert entry.change_from_last_week_gallons == -500_000

    def test_allows_negative_change_from_last_year(self) -> None:
        data = {**VALID_ENTRY_DATA, "change_from_last_year_gallons": -1_000_000}
        entry = CapacityEntry(**data)
        assert entry.change_from_last_year_gallons == -1_000_000


class TestCapacityEntryNonNegativeRejection:
    """Test CapacityEntry rejects negative values in non-negative fields."""

    @pytest.mark.parametrize(
        "field",
        [
            "maximum_capacity_gallons",
            "current_volume_gallons",
            "last_week_volume_gallons",
            "volume_last_year_gallons",
        ],
    )
    def test_rejects_negative_non_negative_field(self, field: str) -> None:
        data = {**VALID_ENTRY_DATA, field: -1}
        with pytest.raises(ValidationError, match="must be non-negative"):
            CapacityEntry(**data)


# --- CapacityResponse ---


class TestCapacityResponse:
    """Test CapacityResponse model with metadata fields."""

    def _make_response(self, cached: bool = False, cache_last_refreshed: datetime | None = None) -> CapacityResponse:
        return CapacityResponse(
            entries=[CapacityEntry(**VALID_ENTRY_DATA)],
            retrieved_at=datetime(2025, 1, 15, 14, 30, 0, tzinfo=timezone.utc),
            current_volume_date_range="1/8/2025 - 1/14/2025",
            last_week_volume_date_range="1/1/2025 - 1/7/2025",
            source_url="https://rockportma.gov/294/Water-System-Information",
            cached=cached,
            cache_last_refreshed=cache_last_refreshed,
        )

    def test_fresh_fetch_response(self) -> None:
        now = datetime(2025, 1, 15, 14, 30, 0, tzinfo=timezone.utc)
        resp = self._make_response(cached=False, cache_last_refreshed=now)
        assert resp.cached is False
        assert resp.cache_last_refreshed == now

    def test_cached_response(self) -> None:
        ts = datetime(2025, 1, 15, 10, 0, 0, tzinfo=timezone.utc)
        resp = self._make_response(cached=True, cache_last_refreshed=ts)
        assert resp.cached is True
        assert resp.cache_last_refreshed == ts

    def test_cache_last_refreshed_nullable(self) -> None:
        resp = self._make_response(cached=False, cache_last_refreshed=None)
        assert resp.cache_last_refreshed is None

    def test_entries_list(self) -> None:
        resp = self._make_response()
        assert len(resp.entries) == 1
        assert resp.entries[0].water_system == "Cape Pond"

    def test_metadata_fields(self) -> None:
        resp = self._make_response()
        assert resp.current_volume_date_range == "1/8/2025 - 1/14/2025"
        assert resp.last_week_volume_date_range == "1/1/2025 - 1/7/2025"
        assert resp.source_url == "https://rockportma.gov/294/Water-System-Information"


# --- ErrorResponse ---


class TestErrorResponse:
    """Test ErrorResponse model."""

    def test_creates_with_detail(self) -> None:
        err = ErrorResponse(detail="Something went wrong")
        assert err.detail == "Something went wrong"

    def test_serializes_to_dict(self) -> None:
        err = ErrorResponse(detail="Not found")
        assert err.model_dump() == {"detail": "Not found"}
