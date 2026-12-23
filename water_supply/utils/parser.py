"""HTML parser for the Water System Capacity table."""

import logging
import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

from water_supply.utils.exceptions import ParserError
from water_supply.utils.models import CapacityEntry, LevelEntry, StorageCapacity, WaterUseRestrictions

logger = logging.getLogger(__name__)


@dataclass
class ParseResult:
    """Result of parsing the water system capacity table.

    Attributes:
        entries: List of CapacityEntry objects extracted from the table.
        current_volume_date_range: Date range string for the current volume column.
        last_week_volume_date_range: Date range string for the last week volume column.
        water_levels: Percent full per reservoir, or None if unavailable.
        storage_capacity: Days of storage for the total system, or None if unavailable.
        water_use_restrictions: Restriction status, or None if unavailable.
    """

    entries: list[CapacityEntry]
    current_volume_date_range: str
    last_week_volume_date_range: str
    water_levels: list[LevelEntry] | None = None
    storage_capacity: StorageCapacity | None = None
    water_use_restrictions: WaterUseRestrictions | None = None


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


def _cell_text(cell: Tag) -> str:
    """Return a cell's text with runs of whitespace (including non-breaking) collapsed."""
    return " ".join(cell.get_text(" ").split())


def _is_blank(value: str) -> bool:
    """Return True if a cell holds no figure."""
    return value in ("", "N/A")


def _parse_percent(value: str) -> float | None:
    """Parse a cell such as "83.5%" into 83.5.

    Raises:
        ParserError: If the value is neither blank nor a percentage.
    """
    if _is_blank(value):
        return None
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%", value)
    if not match:
        raise ParserError(f"Invalid percentage '{value}'")
    return float(match.group(1))


def _parse_storage(value: str) -> tuple[float | None, float | None]:
    """Parse a cell such as "244.5 at 0.68 Million Gallons Per Day (MGD)".

    Returns:
        Tuple of (days of storage, daily use in million gallons).

    Raises:
        ParserError: If the value is neither blank nor in the expected form.
    """
    if _is_blank(value):
        return None, None
    match = re.match(r"(\d+(?:\.\d+)?)(?:\s+at\s+(\d*\.?\d+)\s+Million Gallons|$)", value, re.IGNORECASE)
    if not match:
        raise ParserError(f"Invalid storage capacity '{value}'")
    daily_use = match.group(2)
    return float(match.group(1)), float(daily_use) if daily_use else None


def _read_percentages_table(soup: BeautifulSoup) -> tuple[list[str], list[list[str]]]:
    """Return the header and data row texts of the capacity percentages table.

    Raises:
        ParserError: If the table is not found or has no rows.
    """
    for heading in soup.find_all(re.compile(r"^h[1-6]$")):
        if "Water System Capacity Percentages" in _cell_text(heading):
            table = heading.find_next("table")
            if table:
                rows = [[_cell_text(c) for c in row.find_all(["th", "td"])] for row in table.find_all("tr")]
                if len(rows) >= 2:
                    return rows[0], rows[1:]
    raise ParserError("Water System Capacity Percentages table not found in HTML")


def _column(header: list[str], label: str) -> int:
    """Return the index of the first header starting with label.

    Raises:
        ParserError: If no header matches.
    """
    for index, text in enumerate(header):
        if text.startswith(label):
            return index
    raise ParserError(f"Column '{label}' not found in percentages table")


def _value(row: list[str], index: int) -> str:
    """Return a row's cell, raising ParserError if the row is too short."""
    if index >= len(row):
        raise ParserError(f"Row '{row[0]}' is missing columns")
    return row[index]


def _parse_water_levels(header: list[str], rows: list[list[str]]) -> list[LevelEntry]:
    """Parse the percent full of each reservoir and the total system."""
    current = _column(header, "Current Level")
    last_week = _column(header, "Level 1 Week Ago")
    last_year = _column(header, "Level 1 Year Ago")
    levels = [
        LevelEntry(
            # Drop the "(110 Million Gallons Max)" suffix from the name.
            water_system=row[0].split("(")[0].strip(),
            current_percent=_parse_percent(_value(row, current)),
            last_week_percent=_parse_percent(_value(row, last_week)),
            last_year_percent=_parse_percent(_value(row, last_year)),
        )
        for row in rows
        if row and row[0] and not row[0].startswith("Water Use Restrictions")
    ]
    if not levels:
        raise ParserError("No reservoir rows found in percentages table")
    return levels


def _parse_storage_capacity(header: list[str], rows: list[list[str]]) -> StorageCapacity:
    """Parse days of storage from the total system row."""
    current = _column(header, "Current Storage Capacity")
    last_year = _column(header, "Storage Capacity 1 Year Ago")
    for row in rows:
        if row and row[0].startswith("Total"):
            current_days, current_use = _parse_storage(_value(row, current))
            last_year_days, last_year_use = _parse_storage(_value(row, last_year))
            return StorageCapacity(
                current_days=current_days,
                current_daily_use_mgd=current_use,
                last_year_days=last_year_days,
                last_year_daily_use_mgd=last_year_use,
            )
    raise ParserError("Total system row not found in percentages table")


def _parse_restrictions(header: list[str], rows: list[list[str]]) -> WaterUseRestrictions:
    """Parse the water use restrictions row."""
    current = _column(header, "Current Level")
    last_week = _column(header, "Level 1 Week Ago")
    last_year = _column(header, "Level 1 Year Ago")
    for row in rows:
        if row and row[0].startswith("Water Use Restrictions"):
            values = [_value(row, index) for index in (current, last_week, last_year)]
            current_value, last_week_value, last_year_value = (None if _is_blank(v) else v for v in values)
            return WaterUseRestrictions(current=current_value, last_week=last_week_value, last_year=last_year_value)
    raise ParserError("Water Use Restrictions row not found in percentages table")


def _parse_percentages_table(
    soup: BeautifulSoup,
) -> tuple[list[LevelEntry] | None, StorageCapacity | None, WaterUseRestrictions | None]:
    """Parse levels, storage and restrictions, each independently.

    A part that cannot be read is logged and returned as None, so that a change
    to this table does not stop the gallon figures from being served.
    """
    try:
        header, rows = _read_percentages_table(soup)
    except ParserError as exc:
        logger.warning("%s", exc)
        return None, None, None

    results = []
    for parse in (_parse_water_levels, _parse_storage_capacity, _parse_restrictions):
        try:
            results.append(parse(header, rows))
        except ParserError as exc:
            logger.warning("%s", exc)
            results.append(None)
    return results[0], results[1], results[2]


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

    water_levels, storage_capacity, water_use_restrictions = _parse_percentages_table(soup)

    return ParseResult(
        entries=entries,
        current_volume_date_range=current_volume_date_range,
        last_week_volume_date_range=last_week_volume_date_range,
        water_levels=water_levels,
        storage_capacity=storage_capacity,
        water_use_restrictions=water_use_restrictions,
    )
