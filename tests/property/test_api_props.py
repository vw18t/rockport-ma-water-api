"""Property-based tests for API error handling."""

import re
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st

from water_supply.main import app

# Feature: water-system-capacity-api, Property 10: Unexpected errors return 500 without internal details

client = TestClient(app)

# Patterns that indicate leaked internals
TRACEBACK_PATTERN = re.compile(r"Traceback \(most recent call last\)")
FILE_PATH_PATTERN = re.compile(r"(/[a-zA-Z0-9_.]+)+\.py")


@given(
    exc_msg=st.text(min_size=10, max_size=200).filter(lambda s: s.strip()),
)
@settings(max_examples=100)
def test_unexpected_errors_return_500_without_internal_details(exc_msg: str) -> None:
    """500 responses must not leak exception class names, tracebacks, or file paths."""
    exc = RuntimeError(exc_msg)

    with patch("water_supply.api.capacity.fetch_page", new_callable=AsyncMock, side_effect=exc):
        response = client.get("/api/water-system/capacity")

    assert response.status_code == 500
    body = response.text

    # Must not contain the exception class name
    assert "RuntimeError" not in body
    # Must not contain traceback markers
    assert not TRACEBACK_PATTERN.search(body)
    # Must not contain file paths
    assert not FILE_PATH_PATTERN.search(body)
    # Must not contain the raw exception message
    assert exc_msg not in body or exc_msg == "Internal server error"
