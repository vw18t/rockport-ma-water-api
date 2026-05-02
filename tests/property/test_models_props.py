"""Property-based tests for CapacityEntry field validation constraints."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from water_supply.utils.models import CapacityEntry

# Feature: water-system-capacity-api, Property 8: CapacityEntry field validation constraints

NON_NEGATIVE_FIELDS = [
    "maximum_capacity_gallons",
    "current_volume_gallons",
    "last_week_volume_gallons",
    "volume_last_year_gallons",
]

CHANGE_FIELDS = [
    "change_from_last_week_gallons",
    "change_from_last_year_gallons",
]

VALID_DEFAULTS = {
    "water_system": "Test System",
    "maximum_capacity_gallons": 100,
    "current_volume_gallons": 80,
    "last_week_volume_gallons": 75,
    "change_from_last_week_gallons": 5,
    "volume_last_year_gallons": 70,
    "change_from_last_year_gallons": 10,
}


@given(
    field=st.sampled_from(NON_NEGATIVE_FIELDS),
    negative_value=st.integers(max_value=-1),
)
@settings(max_examples=100)
def test_negative_values_rejected_for_non_negative_fields(field, negative_value):
    """Negative values in non-negative fields must raise ValidationError."""
    data = {**VALID_DEFAULTS, field: negative_value}
    with pytest.raises(ValidationError):
        CapacityEntry(**data)


@given(
    field=st.sampled_from(CHANGE_FIELDS),
    value=st.integers(min_value=-(10**9), max_value=10**9),
)
@settings(max_examples=100)
def test_any_integer_accepted_for_change_fields(field, value):
    """Change fields accept any integer value including negatives."""
    data = {**VALID_DEFAULTS, field: value}
    entry = CapacityEntry(**data)
    assert getattr(entry, field) == value


# Feature: water-system-capacity-api, Property 7: CapacityEntry JSON serialization round-trip


@given(
    water_system=st.text(min_size=1, max_size=50),
    maximum_capacity_gallons=st.integers(min_value=0, max_value=10**9),
    current_volume_gallons=st.integers(min_value=0, max_value=10**9),
    last_week_volume_gallons=st.integers(min_value=0, max_value=10**9),
    change_from_last_week_gallons=st.integers(min_value=-(10**9), max_value=10**9),
    volume_last_year_gallons=st.integers(min_value=0, max_value=10**9),
    change_from_last_year_gallons=st.integers(min_value=-(10**9), max_value=10**9),
)
@settings(max_examples=100)
def test_capacity_entry_json_round_trip(
    water_system,
    maximum_capacity_gallons,
    current_volume_gallons,
    last_week_volume_gallons,
    change_from_last_week_gallons,
    volume_last_year_gallons,
    change_from_last_year_gallons,
):
    """Serializing to JSON and back produces an equal CapacityEntry."""
    entry = CapacityEntry(
        water_system=water_system,
        maximum_capacity_gallons=maximum_capacity_gallons,
        current_volume_gallons=current_volume_gallons,
        last_week_volume_gallons=last_week_volume_gallons,
        change_from_last_week_gallons=change_from_last_week_gallons,
        volume_last_year_gallons=volume_last_year_gallons,
        change_from_last_year_gallons=change_from_last_year_gallons,
    )
    json_str = entry.model_dump_json()
    restored = CapacityEntry.model_validate_json(json_str)
    assert restored == entry
