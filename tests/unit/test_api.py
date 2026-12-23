"""Unit tests for API endpoints."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch, PropertyMock

import pytest
from fastapi.testclient import TestClient

from water_supply.main import app
from water_supply.utils.exceptions import ParserError, ScraperConnectionError, ScraperError, ScraperTimeoutError
from water_supply.utils.models import CapacityEntry, CapacityResponse
from water_supply.utils.parser import ParseResult
from water_supply.utils.storage import ReadingStore

client = TestClient(app)

SAMPLE_ENTRY = CapacityEntry(
    water_system="Cape Pond",
    maximum_capacity_gallons=225000000,
    current_volume_gallons=198000000,
    last_week_volume_gallons=196000000,
    change_from_last_week_gallons=2000000,
    volume_last_year_gallons=190000000,
    change_from_last_year_gallons=8000000,
)

SAMPLE_HTML = "<html><body>water data</body></html>"

SAMPLE_PARSE_RESULT = ParseResult(
    entries=[SAMPLE_ENTRY],
    current_volume_date_range="1/8/2025 - 1/14/2025",
    last_week_volume_date_range="1/1/2025 - 1/7/2025",
)


class TestHealthCheck:
    """Tests for GET /api/health."""

    def test_health_returns_200(self):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


class TestGetCapacitySuccess:
    """Tests for successful GET /api/water-system/capacity."""

    @patch("water_supply.api.capacity.parse_capacity_table", return_value=SAMPLE_PARSE_RESULT)
    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, return_value=SAMPLE_HTML)
    def test_successful_response_structure(self, mock_fetch, mock_parse):
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 200
        data = response.json()
        assert len(data["entries"]) == 1
        assert data["entries"][0]["water_system"] == "Cape Pond"
        assert data["cached"] is False
        assert data["cache_last_refreshed"] is not None
        assert data["current_volume_date_range"] == "1/8/2025 - 1/14/2025"
        assert data["last_week_volume_date_range"] == "1/1/2025 - 1/7/2025"
        assert "retrieved_at" in data
        assert "source_url" in data

    @patch("water_supply.api.capacity.parse_capacity_table", return_value=SAMPLE_PARSE_RESULT)
    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, return_value=SAMPLE_HTML)
    def test_second_call_returns_cached(self, mock_fetch, mock_parse):
        # First call populates cache
        client.get("/api/water-system/capacity")
        # Second call should be cached
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 200
        assert response.json()["cached"] is True
        # fetch_page called only once
        mock_fetch.assert_called_once()


class TestForceRefresh:
    """Tests for force_refresh query parameter."""

    @patch("water_supply.api.capacity.parse_capacity_table", return_value=SAMPLE_PARSE_RESULT)
    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, return_value=SAMPLE_HTML)
    def test_force_refresh_bypasses_cache(self, mock_fetch, mock_parse):
        # Populate cache
        client.get("/api/water-system/capacity")
        # Force refresh
        response = client.get("/api/water-system/capacity?force_refresh=true")
        assert response.status_code == 200
        assert response.json()["cached"] is False
        assert mock_fetch.call_count == 2


class TestErrorResponses:
    """Tests for error handling in the capacity endpoint."""

    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, side_effect=ScraperError("Non-200 response: 503"))
    def test_scraper_error_returns_502(self, mock_fetch):
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 502
        assert "detail" in response.json()

    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, side_effect=ScraperTimeoutError("timed out"))
    def test_scraper_timeout_returns_502(self, mock_fetch):
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 502

    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, side_effect=ScraperConnectionError("connection refused"))
    def test_scraper_connection_error_returns_502(self, mock_fetch):
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 502

    @patch("water_supply.api.capacity.parse_capacity_table", side_effect=ParserError("table not found"))
    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, return_value=SAMPLE_HTML)
    def test_parser_error_returns_502(self, mock_fetch, mock_parse):
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 502
        assert "parse" in response.json()["detail"].lower()

    @patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, side_effect=RuntimeError("something broke"))
    def test_unexpected_error_returns_500(self, mock_fetch):
        response = client.get("/api/water-system/capacity")
        assert response.status_code == 500
        body = response.json()
        assert body["detail"] == "Internal server error"
        assert "RuntimeError" not in response.text
        assert "something broke" not in response.text


def test_new_fields_survive_the_cache() -> None:
    """Fresh and cached responses both carry the percentages table fields."""
    html = (Path(__file__).parent.parent / "fixtures" / "rockport_water_supply_page.html").read_text()
    with patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, return_value=html):
        fresh = client.get("/api/water-system/capacity").json()
        cached = client.get("/api/water-system/capacity").json()

    assert cached["cached"] is True
    for field in ("water_levels", "storage_capacity", "water_use_restrictions"):
        assert fresh[field] is not None
        assert cached[field] == fresh[field]


FIXTURE_HTML = (Path(__file__).parent.parent / "fixtures" / "rockport_water_supply_page.html").read_text()
URL = "/api/water-system/capacity"
FETCH = "water_supply.api.capacity.fetch_page"


def _fetch_once(**kwargs) -> dict:
    """Call the capacity endpoint with fetch_page mocked."""
    with patch(FETCH, new_callable=AsyncMock, **kwargs):
        return client.get(f"{URL}?force_refresh=true").json()


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        ({"side_effect": ScraperConnectionError("refused")}, "source_unavailable"),
        ({"side_effect": ScraperTimeoutError("timed out")}, "source_unavailable"),
        ({"side_effect": ScraperError("Non-200 response: 503")}, "source_unavailable"),
        ({"return_value": "<html><body>redesigned</body></html>"}, "source_unreadable"),
        # A negative volume fails model validation rather than a parser check.
        ({"return_value": FIXTURE_HTML.replace("91,875,000", "-1")}, "source_unreadable"),
    ],
)
def test_failed_fetch_returns_last_good_reading(failure: dict, reason: str) -> None:
    good = _fetch_once(return_value=FIXTURE_HTML)
    fallback = _fetch_once(**failure)

    assert good["stale"] is False
    assert fallback["stale"] is True
    assert fallback["stale_reason"] == reason
    assert fallback["cached"] is True
    for field in ("entries", "retrieved_at", "current_volume_date_range"):
        assert fallback[field] == good[field]


def test_saved_reading_is_served_after_restart(reading_store: ReadingStore, monkeypatch: pytest.MonkeyPatch) -> None:
    good = _fetch_once(return_value=FIXTURE_HTML)
    monkeypatch.setattr("water_supply.api.capacity.store", ReadingStore(reading_store._path))

    with patch(FETCH, new_callable=AsyncMock) as fetch:
        after = client.get(URL).json()

    fetch.assert_not_called()
    assert after["entries"] == good["entries"]
    assert after["cached"] is True
    assert after["stale"] is False


def test_expired_reading_is_refetched(reading_store: ReadingStore) -> None:
    _fetch_once(return_value=FIXTURE_HTML)
    saved = reading_store.latest()
    reading_store.save(saved.model_copy(update={"retrieved_at": datetime.now(UTC) - timedelta(days=2)}))

    with patch(FETCH, new_callable=AsyncMock, return_value=FIXTURE_HTML) as fetch:
        data = client.get(URL).json()

    fetch.assert_called_once()
    assert data["cached"] is False


def test_unwritable_storage_still_serves_fresh_figures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("")
    monkeypatch.setattr("water_supply.api.capacity.store", ReadingStore(blocker / "readings.db"))

    data = _fetch_once(return_value=FIXTURE_HTML)

    assert data["stale"] is False
    assert data["entries"]


def test_history_lists_saved_weeks_without_fetching() -> None:
    good = _fetch_once(return_value=FIXTURE_HTML)

    with patch(FETCH, new_callable=AsyncMock) as fetch:
        response = client.get("/api/water-system/history")

    fetch.assert_not_called()
    assert response.status_code == 200
    assert [r["current_volume_date_range"] for r in response.json()["readings"]] == [good["current_volume_date_range"]]


@pytest.mark.parametrize("limit", [0, 1001])
def test_history_rejects_out_of_range_limit(limit: int) -> None:
    assert client.get(f"/api/water-system/history?limit={limit}").status_code == 422
