"""Unit tests for the HTML parser module."""

from pathlib import Path

import pytest

from water_supply.utils.exceptions import ParserError
from water_supply.utils.parser import parse_capacity_table, parse_int


FIXTURE_PATH = Path(__file__).parent.parent / "fixtures" / "rockport_water_supply_page.html"


@pytest.fixture
def sample_html() -> str:
    """Load the sample HTML fixture."""
    return FIXTURE_PATH.read_text()


class TestParseCapacityTable:
    """Tests for parse_capacity_table function."""

    def test_extracts_correct_number_of_entries(self, sample_html: str) -> None:
        result = parse_capacity_table(sample_html)
        assert len(result.entries) == 3

    def test_extracts_cape_pond_values(self, sample_html: str) -> None:
        result = parse_capacity_table(sample_html)
        cape = result.entries[0]
        assert cape.water_system == "Cape Pond"
        assert cape.maximum_capacity_gallons == 110_000_000
        assert cape.current_volume_gallons == 91_875_000
        assert cape.last_week_volume_gallons == 85_165_000
        assert cape.change_from_last_week_gallons == 6_710_000
        assert cape.volume_last_year_gallons == 73_395_000
        assert cape.change_from_last_year_gallons == 18_480_000

    def test_extracts_carlsons_quarry_values(self, sample_html: str) -> None:
        result = parse_capacity_table(sample_html)
        quarry = result.entries[1]
        assert quarry.water_system == "Carlson's Quarry"
        assert quarry.maximum_capacity_gallons == 85_000_000
        assert quarry.current_volume_gallons == 74_407_200

    def test_extracts_total_system_values(self, sample_html: str) -> None:
        result = parse_capacity_table(sample_html)
        total = result.entries[2]
        assert total.water_system == "Total System"
        assert total.maximum_capacity_gallons == 195_000_000
        assert total.change_from_last_week_gallons == 11_884_200
        assert total.change_from_last_year_gallons == 37_791_600

    def test_extracts_current_volume_date_range(self, sample_html: str) -> None:
        result = parse_capacity_table(sample_html)
        assert result.current_volume_date_range == "(Mar. 15 - Mar. 21, 2026)"

    def test_extracts_last_week_volume_date_range(self, sample_html: str) -> None:
        result = parse_capacity_table(sample_html)
        assert result.last_week_volume_date_range == "(Mar. 8 - Mar. 14, 2026)"

    def test_raises_parser_error_when_table_missing(self) -> None:
        html = "<html><body><p>No table here</p></body></html>"
        with pytest.raises(ParserError, match="table not found"):
            parse_capacity_table(html)

    def test_raises_parser_error_for_non_numeric_values(self) -> None:
        html = """
        <table>
        <tr>
            <th>Water System Capacity in Gallons</th>
            <th>Maximum Capacity</th>
            <th>Current Volume<br>1/1/2025 - 1/7/2025</th>
            <th>Last Week's Volume<br>12/25/2024 - 12/31/2024</th>
            <th>Change</th>
            <th>Last Year</th>
            <th>Change LY</th>
        </tr>
        <tr>
            <td>Test System</td>
            <td>abc</td>
            <td>100</td>
            <td>100</td>
            <td>0</td>
            <td>100</td>
            <td>0</td>
        </tr>
        </table>
        """
        with pytest.raises(ParserError, match="Non-numeric value"):
            parse_capacity_table(html)

    def test_handles_negative_change_values(self) -> None:
        html = """
        <table>
        <tr>
            <th>Water System Capacity in Gallons</th>
            <th>Maximum Capacity</th>
            <th>Current Volume<br>1/1/2025 - 1/7/2025</th>
            <th>Last Week's Volume<br>12/25/2024 - 12/31/2024</th>
            <th>Change</th>
            <th>Last Year</th>
            <th>Change LY</th>
        </tr>
        <tr>
            <td>Test System</td>
            <td>100,000</td>
            <td>50,000</td>
            <td>55,000</td>
            <td>-5,000</td>
            <td>60,000</td>
            <td>-10,000</td>
        </tr>
        </table>
        """
        result = parse_capacity_table(html)
        assert result.entries[0].change_from_last_week_gallons == -5_000
        assert result.entries[0].change_from_last_year_gallons == -10_000


class TestParseInt:
    """Tests for parse_int helper function."""

    def test_plain_integer(self) -> None:
        assert parse_int("42", "row", "col") == 42

    def test_comma_separated(self) -> None:
        assert parse_int("1,234,567", "row", "col") == 1_234_567

    def test_positive_sign_prefix(self) -> None:
        assert parse_int("+500", "row", "col") == 500

    def test_negative_sign_prefix(self) -> None:
        assert parse_int("-500", "row", "col") == -500

    def test_comma_with_sign(self) -> None:
        assert parse_int("+1,000,000", "row", "col") == 1_000_000
        assert parse_int("-2,500", "row", "col") == -2_500

    def test_comma_with_sign_and_space(self) -> None:
        assert parse_int("+ 1,000,000", "row", "col") == 1_000_000
        assert parse_int("- 2,500", "row", "col") == -2_500

    def test_whitespace_stripped(self) -> None:
        assert parse_int("  100  ", "row", "col") == 100

    def test_raises_on_non_numeric(self) -> None:
        with pytest.raises(ParserError, match="Non-numeric value"):
            parse_int("abc", "row", "col")

    def test_raises_on_empty(self) -> None:
        with pytest.raises(ParserError, match="Empty value"):
            parse_int("", "row", "col")


class TestPercentagesTable:
    """Test percent full, days of storage and restrictions from the saved page."""

    def test_extracts_water_levels(self, sample_html: str) -> None:
        levels = parse_capacity_table(sample_html).water_levels
        assert [level.model_dump() for level in levels] == [
            {"water_system": "Cape Pond Reservoir", "current_percent": 83.5, "last_week_percent": 77.4, "last_year_percent": 66.7},
            {"water_system": "Carlson's Quarry", "current_percent": 87.5, "last_week_percent": 81.5, "last_year_percent": 64.8},
            {"water_system": "Total Reservoir System", "current_percent": 85.3, "last_week_percent": 79.2, "last_year_percent": 65.9},
        ]

    def test_extracts_storage_capacity(self, sample_html: str) -> None:
        assert parse_capacity_table(sample_html).storage_capacity.model_dump() == {
            "current_days": 244.5,
            "current_daily_use_mgd": 0.68,
            "last_year_days": 189.0,
            "last_year_daily_use_mgd": 0.68,
        }

    def test_extracts_restrictions(self, sample_html: str) -> None:
        assert parse_capacity_table(sample_html).water_use_restrictions.model_dump() == {
            "current": "Yes",
            "last_week": "Yes",
            "last_year": "Yes",
        }

    def test_missing_table_keeps_gallons(self, sample_html: str) -> None:
        html = sample_html.replace("Water System Capacity Percentages", "Something Else")
        result = parse_capacity_table(html)
        assert len(result.entries) == 3
        assert result.water_levels is None
        assert result.storage_capacity is None
        assert result.water_use_restrictions is None

    @pytest.mark.parametrize(
        ("old", "new", "broken"),
        [
            ("83.5%", "unknown", "water_levels"),
            ("244.5 at", "about 244 at", "storage_capacity"),
            ("Water Use Restrictions", "Watering Rules", "water_use_restrictions"),
        ],
    )
    def test_unreadable_part_is_none(self, sample_html: str, old: str, new: str, broken: str) -> None:
        assert old in sample_html
        result = parse_capacity_table(sample_html.replace(old, new))
        assert getattr(result, broken) is None
        assert len(result.entries) == 3
        if broken != "water_use_restrictions":
            assert result.water_use_restrictions is not None
