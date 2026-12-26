"""Tests for the daily check that runs beside the app in production."""

import importlib.util
import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest

spec = importlib.util.spec_from_file_location("daily_check", Path(__file__).parents[2] / "deploy" / "daily_check.py")
daily_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daily_check)


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"stale": False, "current_volume_date_range": "week"}, True),
        ({"stale": True, "stale_reason": "source_unavailable"}, False),
    ],
)
def test_check_reports_whether_reading_is_current(body, expected):
    with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())):
        assert daily_check.check() is expected


def test_check_survives_a_failed_request():
    with patch("urllib.request.urlopen", side_effect=OSError("down")):
        assert daily_check.check() is False
