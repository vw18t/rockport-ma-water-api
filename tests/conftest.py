"""Shared test fixtures."""

from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from water_supply.api import capacity
from water_supply.utils.storage import ReadingStore


@pytest.fixture(autouse=True)
def reading_store(monkeypatch: pytest.MonkeyPatch) -> Iterator[ReadingStore]:
    """Give every test its own empty database, so none touches data/readings.db."""
    with TemporaryDirectory() as directory:
        store = ReadingStore(Path(directory) / "readings.db")
        monkeypatch.setattr(capacity, "store", store)
        yield store
