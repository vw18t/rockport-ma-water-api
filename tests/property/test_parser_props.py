"""Property-based tests for the HTML parser module."""

import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st

from water_supply.utils.exceptions import ParserError
from water_supply.utils.parser import parse_capacity_table, parse_int


def _build_capacity_html(
    rows: list[tuple[str, int, int, int, int, int, int]],
    current_date_range: str = "1/8/2025 - 1/14/2025",
    last_week_date_range: str = "1/1/2025 - 1/7/2025",
) -> str:
    """Build a valid HTML page containing a Water System Capacity table.

    Args:
        rows: List of tuples (name, max_cap, current, last_week, change_week, last_year, change_year).
        current_date_range: Date range for current volume header.
        last_week_date_range: Date range for last week volume header.

    Returns:
        HTML string with the capacity table.
    """
    row_html = ""
    for name, max_cap, current, last_week, change_week, last_year, change_year in rows:
        row_html += (
            f"<tr><td>{name}</td><td>{max_cap:,}</td><td>{current:,}</td>"
            f"<td>{last_week:,}</td><td>{change_week:+,}</td>"
            f"<td>{last_year:,}</td><td>{change_year:+,}</td></tr>\n"
        )
    return f"""<html><body>
<table>
<tr>
<th>Water System Capacity in Gallons</th>
<th>Maximum Capacity</th>
<th>Current Volume<br>{current_date_range}</th>
<th>Last Week's Volume<br>{last_week_date_range}</th>
<th>Change in Volume<br>Since 1 Week Ago</th>
<th>Volume This Week<br>Last Year</th>
<th>Change in Volume<br>Since This Week Last Year</th>
</tr>
{row_html}
</table>
</body></html>"""


# Feature: water-system-capacity-api, Property 2: Parser extracts correct entries from valid HTML

_row_strategy = st.tuples(
    st.text(min_size=1, max_size=30, alphabet=st.characters(categories=("L", "N", "Z"), whitelist_characters="'-")),
    st.integers(min_value=0, max_value=10**9),
    st.integers(min_value=0, max_value=10**9),
    st.integers(min_value=0, max_value=10**9),
    st.integers(min_value=-(10**9), max_value=10**9),
    st.integers(min_value=0, max_value=10**9),
    st.integers(min_value=-(10**9), max_value=10**9),
)


@given(rows=st.lists(_row_strategy, min_size=1, max_size=5))
@settings(max_examples=100)
def test_parser_extracts_correct_entries_from_valid_html(rows):
    """Parser extracts N entries matching source data field-by-field."""
    # Filter out rows with empty stripped names
    rows = [(n.strip(), *rest) for n, *rest in rows if n.strip()]
    assume(len(rows) >= 1)

    html = _build_capacity_html(rows)
    result = parse_capacity_table(html)

    assert len(result.entries) == len(rows)
    for entry, (name, max_cap, current, last_week, change_week, last_year, change_year) in zip(result.entries, rows):
        assert entry.water_system == name
        assert entry.maximum_capacity_gallons == max_cap
        assert entry.current_volume_gallons == current
        assert entry.last_week_volume_gallons == last_week
        assert entry.change_from_last_week_gallons == change_week
        assert entry.volume_last_year_gallons == last_year
        assert entry.change_from_last_year_gallons == change_year


# Feature: water-system-capacity-api, Property 3: Numeric string parsing round-trip


def _format_with_commas_and_sign(n: int) -> str:
    """Format an integer with commas and optional sign prefix."""
    if n >= 0:
        return f"+{n:,}" if n > 0 else "0"
    return f"{n:,}"


@given(value=st.integers(min_value=-(10**12), max_value=10**12))
@settings(max_examples=100)
def test_numeric_string_parsing_round_trip(value):
    """Formatting an integer with commas/signs then parsing back yields the original."""
    formatted = _format_with_commas_and_sign(value)
    assert parse_int(formatted, "test_row", "test_col") == value


# Feature: water-system-capacity-api, Property 4: Date range extraction from table headers


@given(
    current_range=st.from_regex(r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4} - [0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", fullmatch=True),
    last_week_range=st.from_regex(r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4} - [0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", fullmatch=True),
)
@settings(max_examples=100)
def test_date_range_extraction_from_table_headers(current_range, last_week_range):
    """Date ranges embedded in table headers are extracted correctly."""
    rows = [("Test System", 100, 80, 75, 5, 70, 10)]
    html = _build_capacity_html(rows, current_date_range=current_range, last_week_date_range=last_week_range)
    result = parse_capacity_table(html)
    assert result.current_volume_date_range == current_range
    assert result.last_week_volume_date_range == last_week_range


# Feature: water-system-capacity-api, Property 5: Missing capacity table raises ParserError


@given(body_text=st.text(min_size=0, max_size=200))
@settings(max_examples=100)
def test_missing_capacity_table_raises_parser_error(body_text):
    """HTML without the capacity table raises ParserError."""
    # Ensure generated text doesn't accidentally contain the table marker
    assume("Water System Capacity in Gallons" not in body_text)
    html = f"<html><body><p>{body_text}</p></body></html>"
    with pytest.raises(ParserError):
        parse_capacity_table(html)


# Feature: water-system-capacity-api, Property 6: Non-numeric values in numeric columns raise ParserError

_non_numeric_strategy = st.text(min_size=1, max_size=20, alphabet=st.characters(categories=("L",))).filter(
    lambda x: not x.strip().lstrip("+-").replace(",", "").isdigit()
)


@given(
    bad_value=_non_numeric_strategy,
    col_index=st.integers(min_value=1, max_value=6),
)
@settings(max_examples=100)
def test_non_numeric_values_in_numeric_columns_raise_parser_error(bad_value, col_index):
    """Injecting a non-numeric string into a numeric column raises ParserError."""
    cells = ["Test System", "100", "80", "75", "5", "70", "10"]
    cells[col_index] = bad_value
    row_html = "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    html = f"""<html><body>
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
{row_html}
</table>
</body></html>"""
    with pytest.raises(ParserError):
        parse_capacity_table(html)
