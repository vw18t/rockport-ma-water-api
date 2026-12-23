"""Pydantic models for the Water System Capacity API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, field_validator


class CapacityEntry(BaseModel):
    """A single row from the water system capacity table."""

    water_system: str
    maximum_capacity_gallons: int
    current_volume_gallons: int
    last_week_volume_gallons: int
    change_from_last_week_gallons: int
    volume_last_year_gallons: int
    change_from_last_year_gallons: int

    @field_validator(
        "maximum_capacity_gallons",
        "current_volume_gallons",
        "last_week_volume_gallons",
        "volume_last_year_gallons",
    )
    @classmethod
    def must_be_non_negative(cls, v: int, info) -> int:
        """Validate that capacity/volume fields are non-negative."""
        if v < 0:
            raise ValueError(f"{info.field_name} must be non-negative, got {v}")
        return v


class LevelEntry(BaseModel):
    """A single reservoir row from the water system capacity percentages table."""

    water_system: str
    current_percent: float | None
    last_week_percent: float | None
    last_year_percent: float | None


class StorageCapacity(BaseModel):
    """Days of storage for the total system, with the daily use each figure assumes."""

    current_days: float | None
    current_daily_use_mgd: float | None
    last_year_days: float | None
    last_year_daily_use_mgd: float | None


class WaterUseRestrictions(BaseModel):
    """Water use restriction status, as worded on the source page (e.g. "Yes")."""

    current: str | None
    last_week: str | None
    last_year: str | None


class CapacityResponse(BaseModel):
    """Structured JSON response containing all capacity entries and metadata."""

    entries: list[CapacityEntry]
    retrieved_at: datetime
    current_volume_date_range: str
    last_week_volume_date_range: str
    source_url: str
    cached: bool
    cache_last_refreshed: datetime | None
    water_levels: list[LevelEntry] | None = None
    storage_capacity: StorageCapacity | None = None
    water_use_restrictions: WaterUseRestrictions | None = None
    stale: bool = False
    stale_reason: Literal["source_unavailable", "source_unreadable"] | None = None


class HistoryResponse(BaseModel):
    """Saved weekly readings, newest week first."""

    readings: list[CapacityResponse]


class ErrorResponse(BaseModel):
    """Error response model."""

    detail: str
