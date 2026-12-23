"""SQLite storage for weekly water system readings."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from water_supply.utils.models import CapacityResponse

_SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    week TEXT PRIMARY KEY,
    first_saved_at TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    payload TEXT NOT NULL
)
"""


class ReadingStore:
    """One row per reporting week, keyed by the source page's current date range.

    Fetching the same week again updates its row, so corrections on the page are kept.
    The database file is created on first use.
    """

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Open the database for one transaction and close it afterwards."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as connection, connection:
            connection.execute(_SCHEMA)
            yield connection

    def save(self, reading: CapacityResponse) -> None:
        """Insert the reading, or update the row for its week."""
        fetched_at = reading.retrieved_at.astimezone(UTC).isoformat()
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO readings (week, first_saved_at, fetched_at, payload) VALUES (?, ?, ?, ?)
                ON CONFLICT (week) DO UPDATE SET fetched_at = excluded.fetched_at, payload = excluded.payload
                """,
                (reading.current_volume_date_range, fetched_at, fetched_at, reading.model_dump_json()),
            )

    def latest(self) -> CapacityResponse | None:
        """Return the most recently fetched reading, or None if nothing is saved."""
        with self._connect() as connection:
            row = connection.execute("SELECT payload FROM readings ORDER BY fetched_at DESC LIMIT 1").fetchone()
        return CapacityResponse.model_validate_json(row[0]) if row else None

    def history(self, limit: int) -> list[CapacityResponse]:
        """Return up to limit readings, one per week, most recently first-seen week first."""
        with self._connect() as connection:
            rows = connection.execute("SELECT payload FROM readings ORDER BY first_saved_at DESC LIMIT ?", (limit,)).fetchall()
        return [CapacityResponse.model_validate_json(row[0]) for row in rows]


def is_fresh(reading: CapacityResponse, ttl_seconds: int) -> bool:
    """Return True if the reading was fetched less than ttl_seconds ago."""
    return (datetime.now(UTC) - reading.retrieved_at).total_seconds() < ttl_seconds
