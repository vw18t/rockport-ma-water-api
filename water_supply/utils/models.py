"""Pydantic models for the Water System Capacity API."""

from datetime import datetime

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


class CapacityResponse(BaseModel):
    """Structured JSON response containing all capacity entries and metadata."""

    entries: list[CapacityEntry]
    retrieved_at: datetime
    current_volume_date_range: str
    last_week_volume_date_range: str
    source_url: str
    cached: bool
    cache_last_refreshed: datetime | None


class ErrorResponse(BaseModel):
    """Error response model."""

    detail: str
