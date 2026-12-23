"""Unit tests for API endpoints."""

from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch, PropertyMock

import pytest
from fastapi.testclient import TestClient

from water_supply.api.capacity import cache
from water_supply.main import app
from water_supply.utils.exceptions import ParserError, ScraperConnectionError, ScraperError, ScraperTimeoutError
from water_supply.utils.models import CapacityEntry, CapacityResponse
from water_supply.utils.parser import ParseResult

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


def _reset_cache():
    """Clear the module-level cache between tests."""
    from water_supply.api.capacity import cache
    cache.clear()


class TestHealthCheck:
    """Tests for GET /api/health."""

    def test_health_returns_200(self):
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy"}


class TestGetCapacitySuccess:
    """Tests for successful GET /api/water-system/capacity."""

    def setup_method(self):
        _reset_cache()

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

    def setup_method(self):
        _reset_cache()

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

    def setup_method(self):
        _reset_cache()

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
    cache.clear()
    with patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, return_value=html):
        fresh = client.get("/api/water-system/capacity").json()
        cached = client.get("/api/water-system/capacity").json()
    cache.clear()

    assert cached["cached"] is True
    for field in ("water_levels", "storage_capacity", "water_use_restrictions"):
        assert fresh[field] is not None
        assert cached[field] == fresh[field]
