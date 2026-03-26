"""HTML parser for the Water System Capacity table."""

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

from water_supply.utils.exceptions import ParserError
from water_supply.utils.models import CapacityEntry


@dataclass
class ParseResult:
    """Result of parsing the water system capacity table.

    Attributes:
        entries: List of CapacityEntry objects extracted from the table.
        current_volume_date_range: Date range string for the current volume column.
        last_week_volume_date_range: Date range string for the last week volume column.
    """

    entries: list[CapacityEntry]
    current_volume_date_range: str
    last_week_volume_date_range: str


def parse_int(value: str, row_name: str, column_name: str) -> int:
    """Parse a numeric string into an integer, handling commas and sign prefixes.

    Args:
        value: The string to parse (e.g., "1,234", "-500", "+1,000").
        row_name: Name of the row for error reporting.
        column_name: Name of the column for error reporting.

    Returns:
        The parsed integer value.

    Raises:
        ParserError: If the value cannot be parsed as an integer.
    """
    stripped = value.strip()
    if not stripped:
        raise ParserError(f"Empty value in row '{row_name}', column '{column_name}'")
    cleaned = stripped.replace(",", "").replace(" ", "")
    try:
        return int(cleaned)
    except ValueError:
        raise ParserError(f"Non-numeric value '{stripped}' in row '{row_name}', column '{column_name}'")


def _find_capacity_table(soup: BeautifulSoup) -> Tag:
    """Locate the Water System Capacity in Gallons table.

    Args:
        soup: Parsed BeautifulSoup document.

    Returns:
        The table Tag element.

    Raises:
        ParserError: If the capacity table is not found.
    """
    # The heading lives outside the table as a preceding <h2>, so we
    # locate the heading first and then grab the next <table> sibling.
    for heading in soup.find_all(re.compile(r"^h[1-6]$")):
        if "Water System Capacity in Gallons" in heading.get_text():
            table = heading.find_next("table")
            if table:
                return table

    # Fallback: check if the text happens to be inside a table (e.g. caption)
    for table in soup.find_all("table"):
        if "Water System Capacity in Gallons" in table.get_text():
            return table

    raise ParserError("Water System Capacity in Gallons table not found in HTML")


def _extract_date_ranges(header_row: Tag) -> tuple[str, str]:
    """Extract date range strings from the table header row.

    Args:
        header_row: The header <tr> element containing column headers.

    Returns:
        Tuple of (current_volume_date_range, last_week_volume_date_range).

    Raises:
        ParserError: If date ranges cannot be extracted from headers.
    """
    headers = header_row.find_all("th")
    current_volume_date_range = ""
    last_week_volume_date_range = ""

    for header in headers:
        header_text = header.get_text(separator="\n").strip()
        lines = [line.strip() for line in header_text.split("\n") if line.strip()]

        if len(lines) >= 2:
            label = lines[0]
            date_range = lines[1]
            if "Current Volume" in label:
                current_volume_date_range = date_range
            elif "Last Week" in label:
                last_week_volume_date_range = date_range

    if not current_volume_date_range:
        raise ParserError("Could not extract current volume date range from table headers")
    if not last_week_volume_date_range:
        raise ParserError("Could not extract last week volume date range from table headers")

    return current_volume_date_range, last_week_volume_date_range


def _parse_row(cells: list[Tag]) -> CapacityEntry:
    """Parse a single table row into a CapacityEntry.

    Args:
        cells: List of <td> Tag elements from a table row.

    Returns:
        A CapacityEntry object.

    Raises:
        ParserError: If the row has insufficient columns or contains invalid data.
    """
    if len(cells) < 7:
        raise ParserError(f"Expected at least 7 columns, got {len(cells)}")

    water_system = cells[0].get_text(strip=True)
    if not water_system:
        raise ParserError("Empty water system name in row")

    return CapacityEntry(
        water_system=water_system,
        maximum_capacity_gallons=parse_int(cells[1].get_text(strip=True), water_system, "Maximum Capacity"),
        current_volume_gallons=parse_int(cells[2].get_text(strip=True), water_system, "Current Volume"),
        last_week_volume_gallons=parse_int(cells[3].get_text(strip=True), water_system, "Last Week Volume"),
        change_from_last_week_gallons=parse_int(cells[4].get_text(strip=True), water_system, "Change from Last Week"),
        volume_last_year_gallons=parse_int(cells[5].get_text(strip=True), water_system, "Volume Last Year"),
        change_from_last_year_gallons=parse_int(cells[6].get_text(strip=True), water_system, "Change from Last Year"),
    )


def parse_capacity_table(html: str) -> ParseResult:
    """Parse the Water System Capacity table from HTML.

    Args:
        html: Raw HTML string from the source page.

    Returns:
        ParseResult containing entries and date range metadata.

    Raises:
        ParserError: If the capacity table is not found or data is malformed.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = _find_capacity_table(soup)

    rows = table.find_all("tr")
    if len(rows) < 2:
        raise ParserError("Capacity table has no data rows")

    header_row = rows[0]
    current_volume_date_range, last_week_volume_date_range = _extract_date_ranges(header_row)

    entries: list[CapacityEntry] = []
    for row in rows[1:]:
        cells = row.find_all("td")
        if not cells:
            continue
        # Skip rows where all cells are empty
        if all(not cell.get_text(strip=True) for cell in cells):
            continue
        entries.append(_parse_row(cells))

    if not entries:
        raise ParserError("No data rows found in capacity table")

    return ParseResult(
        entries=entries,
        current_volume_date_range=current_volume_date_range,
        last_week_volume_date_range=last_week_volume_date_range,
    )
