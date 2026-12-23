"""Unit tests for ReadingStore."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from water_supply.utils.models import CapacityEntry, CapacityResponse
from water_supply.utils.storage import ReadingStore, is_fresh

WEEK_1 = "(Mar. 1 - Mar. 7, 2026)"
WEEK_2 = "(Mar. 8 - Mar. 14, 2026)"


def _reading(week: str, retrieved_at: datetime, volume: int = 80) -> CapacityResponse:
    """Build a minimal reading for the given week."""
    entry = CapacityEntry(
        water_system="Cape Pond",
        maximum_capacity_gallons=100,
        current_volume_gallons=volume,
        last_week_volume_gallons=75,
        change_from_last_week_gallons=5,
        volume_last_year_gallons=70,
        change_from_last_year_gallons=10,
    )
    return CapacityResponse(
        entries=[entry],
        retrieved_at=retrieved_at,
        current_volume_date_range=week,
        last_week_volume_date_range="(Feb. 22 - Feb. 28, 2026)",
        source_url="https://example.com",
        cached=False,
        cache_last_refreshed=retrieved_at,
    )


def test_empty_store(tmp_path: Path) -> None:
    store = ReadingStore(tmp_path / "readings.db")
    assert store.latest() is None
    assert store.history(10) == []


def test_readings_survive_a_new_store_on_the_same_file(tmp_path: Path) -> None:
    path = tmp_path / "missing" / "readings.db"
    reading = _reading(WEEK_1, datetime(2026, 3, 8, tzinfo=UTC))
    ReadingStore(path).save(reading)

    assert ReadingStore(path).latest() == reading


def test_same_week_is_updated_not_duplicated(tmp_path: Path) -> None:
    store = ReadingStore(tmp_path / "readings.db")
    store.save(_reading(WEEK_1, datetime(2026, 3, 8, tzinfo=UTC), volume=80))
    corrected = _reading(WEEK_1, datetime(2026, 3, 9, tzinfo=UTC), volume=81)
    store.save(corrected)

    assert store.history(10) == [corrected]


def test_history_is_newest_week_first_and_limited(tmp_path: Path) -> None:
    store = ReadingStore(tmp_path / "readings.db")
    first = _reading(WEEK_1, datetime(2026, 3, 8, tzinfo=UTC))
    second = _reading(WEEK_2, datetime(2026, 3, 15, tzinfo=UTC))
    store.save(first)
    store.save(second)

    assert store.history(10) == [second, first]
    assert store.history(1) == [second]


def test_latest_is_the_most_recently_fetched(tmp_path: Path) -> None:
    """If the page goes back to an earlier week, that is what gets served."""
    store = ReadingStore(tmp_path / "readings.db")
    store.save(_reading(WEEK_1, datetime(2026, 3, 8, tzinfo=UTC)))
    store.save(_reading(WEEK_2, datetime(2026, 3, 15, tzinfo=UTC)))
    reverted = _reading(WEEK_1, datetime(2026, 3, 16, tzinfo=UTC))
    store.save(reverted)

    assert store.latest() == reverted


@pytest.mark.parametrize(("age_seconds", "fresh"), [(0, True), (99, True), (101, False)])
def test_is_fresh(age_seconds: int, fresh: bool) -> None:
    reading = _reading(WEEK_1, datetime.now(UTC) - timedelta(seconds=age_seconds))
    assert is_fresh(reading, ttl_seconds=100) is fresh
