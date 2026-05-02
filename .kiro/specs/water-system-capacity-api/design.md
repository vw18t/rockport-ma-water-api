# Design Document: Water System Capacity API

## Overview

This feature adds a `/api/water-system/capacity` endpoint to the existing FastAPI application that scrapes the Rockport MA Water System Information page, parses the "Water System Capacity in Gallons" HTML table, and returns structured JSON. The system uses in-memory caching with a configurable TTL to minimize redundant requests to the source page.

The architecture follows the existing `water-supply/` package layout with clear separation between API routing, configuration, and utility modules. The scraper uses async `httpx` for HTTP requests and `BeautifulSoup4` for HTML parsing. All request/response data flows through Pydantic v2 models for validation.

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI Endpoint
    participant Cache as In-Memory Cache
    participant Scraper
    participant Parser
    participant Source as rockportma.gov

    Client->>API: GET /api/water-system/capacity?force_refresh=false
    API->>Cache: Check cache validity
    alt Cache hit (TTL not expired)
        Cache-->>API: Cached CapacityResponse
        API-->>Client: 200 JSON (cached=true)
    else Cache miss or expired
        API->>Scraper: fetch_capacity_data()
        Scraper->>Source: GET /294/Water-System-Information
        Source-->>Scraper: HTML response
        Scraper->>Parser: parse_capacity_table(html)
        Parser-->>Scraper: List[CapacityEntry]
        Scraper-->>Cache: Store response + timestamp
        Scraper-->>API: CapacityResponse
        API-->>Client: 200 JSON (cached=false)
    end
```

## Architecture

The feature is organized into four modules within the existing `water-supply/` package:

```
water-supply/
├── api/
│   ├── __init__.py
│   └── capacity.py          # FastAPI router with /capacity and /health endpoints
├── config/
│   ├── __init__.py
│   └── settings.py           # Pydantic Settings for CACHE_TTL_SECONDS, SOURCE_URL, etc.
├── utils/
│   ├── __init__.py
│   ├── models.py             # Pydantic models: CapacityEntry, CapacityResponse, ErrorResponse
│   ├── scraper.py            # Async HTTP fetching with httpx
│   ├── parser.py             # BeautifulSoup HTML table extraction
│   └── cache.py              # In-memory cache with TTL logic
```

### Module Responsibilities

- **`api/capacity.py`**: Defines the FastAPI router. Handles the `/api/water-system/capacity` endpoint with `force_refresh` query parameter and the `/api/health` endpoint. Catches scraper/parser exceptions and maps them to appropriate HTTP status codes (502, 500).

- **`config/settings.py`**: Uses `pydantic-settings` to load configuration from environment variables. Provides `CACHE_TTL_SECONDS` (default 86400), `SOURCE_URL` (default `https://rockportma.gov/294/Water-System-Information`), `REQUEST_TIMEOUT_SECONDS` (default 10), and `USER_AGENT` string.

- **`utils/models.py`**: Pydantic v2 models for `CapacityEntry` and `CapacityResponse`. Uses `field_validator` to enforce non-negative constraints on capacity/volume fields while allowing negative values for change fields.

- **`utils/scraper.py`**: Async function that fetches HTML from the source URL using `httpx.AsyncClient`. Sets User-Agent header, enforces 10-second timeout. Raises custom `ScraperError`, `ScraperTimeoutError`, or `ScraperConnectionError` on failure.

- **`utils/parser.py`**: Stateless function that takes raw HTML string and returns a list of `CapacityEntry` objects plus date range metadata. Uses BeautifulSoup to locate the second `<table>` element, extract headers for date ranges, and parse each row. Raises `ParserError` when the table is missing or data is malformed.

- **`utils/cache.py`**: Simple in-memory cache class holding a single `CapacityResponse` and a `last_refreshed` timestamp. Exposes `get()`, `set()`, and `is_valid()` methods. TTL comparison uses `datetime.utcnow()`.

### Data Flow

1. Client sends `GET /api/water-system/capacity?force_refresh=false`
2. Router checks cache via `cache.is_valid()` (skipped if `force_refresh=true`)
3. On cache miss: calls `scraper.fetch_page()` → `parser.parse_capacity_table()` → `cache.set()`
4. Router constructs `CapacityResponse` with `cached` flag and `cache_last_refreshed` timestamp
5. Pydantic validates the response model before serialization
6. Returns 200 JSON or 502/500 on error

## Components and Interfaces

### Custom Exceptions

```python
class ScraperError(Exception):
    """Base exception for scraper failures."""
    pass

class ScraperTimeoutError(ScraperError):
    """Raised when the source page does not respond within the timeout."""
    pass

class ScraperConnectionError(ScraperError):
    """Raised when a network connection cannot be established."""
    pass

class ParserError(Exception):
    """Raised when HTML parsing fails (missing table, malformed data)."""
    pass
```

### Settings (config/settings.py)

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    cache_ttl_seconds: int = 86400
    source_url: str = "https://rockportma.gov/294/Water-System-Information"
    request_timeout_seconds: int = 10
    user_agent: str = "RockportWaterAPI/1.0"

    class Config:
        env_file = ".env"
```

### Scraper Interface (utils/scraper.py)

```python
async def fetch_page(url: str, timeout: int, user_agent: str) -> str:
    """Fetch HTML content from the given URL.

    Args:
        url: The URL to fetch.
        timeout: Request timeout in seconds.
        user_agent: User-Agent header value.

    Returns:
        Raw HTML string.

    Raises:
        ScraperConnectionError: If the connection cannot be established.
        ScraperTimeoutError: If the request exceeds the timeout.
        ScraperError: If the response status code is not 200.
    """
```

### Parser Interface (utils/parser.py)

```python
from utils.models import CapacityEntry

@dataclass
class ParseResult:
    entries: list[CapacityEntry]
    current_volume_date_range: str
    last_week_volume_date_range: str

def parse_capacity_table(html: str) -> ParseResult:
    """Parse the Water System Capacity table from HTML.

    Args:
        html: Raw HTML string from the source page.

    Returns:
        ParseResult containing entries and date range metadata.

    Raises:
        ParserError: If the capacity table is not found or data is malformed.
    """
```

### Cache Interface (utils/cache.py)

```python
from datetime import datetime
from utils.models import CapacityResponse

class CapacityCache:
    def __init__(self, ttl_seconds: int) -> None: ...
    def is_valid(self) -> bool: ...
    def get(self) -> CapacityResponse | None: ...
    def set(self, response: CapacityResponse) -> None: ...
    def clear(self) -> None: ...
```

### API Router (api/capacity.py)

```python
from fastapi import APIRouter, Query

router = APIRouter(prefix="/api")

@router.get("/water-system/capacity")
async def get_capacity(force_refresh: bool = Query(default=False)) -> CapacityResponse: ...

@router.get("/health")
async def health_check() -> dict: ...
```

## Data Models

### CapacityEntry

```python
from pydantic import BaseModel, field_validator

class CapacityEntry(BaseModel):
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
        if v < 0:
            raise ValueError(f"{info.field_name} must be non-negative, got {v}")
        return v
```

### CapacityResponse

```python
from datetime import datetime

class CapacityResponse(BaseModel):
    entries: list[CapacityEntry]
    retrieved_at: datetime
    current_volume_date_range: str
    last_week_volume_date_range: str
    source_url: str
    cached: bool
    cache_last_refreshed: datetime | None
```

### ErrorResponse

```python
class ErrorResponse(BaseModel):
    detail: str
```

### Example JSON Response

```json
{
  "entries": [
    {
      "water_system": "Cape Pond",
      "maximum_capacity_gallons": 225000000,
      "current_volume_gallons": 198000000,
      "last_week_volume_gallons": 196000000,
      "change_from_last_week_gallons": 2000000,
      "volume_last_year_gallons": 190000000,
      "change_from_last_year_gallons": 8000000
    },
    {
      "water_system": "Carlson's Quarry",
      "maximum_capacity_gallons": 50000000,
      "current_volume_gallons": 45000000,
      "last_week_volume_gallons": 44000000,
      "change_from_last_week_gallons": 1000000,
      "volume_last_year_gallons": 42000000,
      "change_from_last_year_gallons": 3000000
    },
    {
      "water_system": "Total System",
      "maximum_capacity_gallons": 275000000,
      "current_volume_gallons": 243000000,
      "last_week_volume_gallons": 240000000,
      "change_from_last_week_gallons": 3000000,
      "volume_last_year_gallons": 232000000,
      "change_from_last_year_gallons": 11000000
    }
  ],
  "retrieved_at": "2025-01-15T14:30:00Z",
  "current_volume_date_range": "1/8/2025 - 1/14/2025",
  "last_week_volume_date_range": "1/1/2025 - 1/7/2025",
  "source_url": "https://rockportma.gov/294/Water-System-Information",
  "cached": false,
  "cache_last_refreshed": "2025-01-15T14:30:00Z"
}
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Non-200 status codes produce ScraperError with status code

*For any* HTTP status code that is not 200, when the scraper receives that status code from the source page, it shall raise a `ScraperError` whose message contains the numeric status code.

**Validates: Requirements 1.3**

### Property 2: Parser extracts correct entries from valid HTML

*For any* valid HTML string containing a "Water System Capacity in Gallons" table with N data rows, each having 7 columns of known values, the parser shall return exactly N `CapacityEntry` objects where each entry's `water_system`, `maximum_capacity_gallons`, `current_volume_gallons`, `last_week_volume_gallons`, `change_from_last_week_gallons`, `volume_last_year_gallons`, and `change_from_last_year_gallons` fields match the corresponding source values.

**Validates: Requirements 2.1, 2.2**

### Property 3: Numeric string parsing round-trip

*For any* integer value (positive, negative, or zero), formatting it with comma separators and an optional sign prefix, then parsing it with the parser's numeric extraction logic, shall produce the original integer value.

**Validates: Requirements 2.3**

### Property 4: Date range extraction from table headers

*For any* valid HTML table containing "Current Volume" and "Last Week's Volume" column headers with date range subtext, the parser shall extract both date range strings matching the source header content.

**Validates: Requirements 2.4**

### Property 5: Missing capacity table raises ParserError

*For any* HTML string that does not contain a table identifiable as the "Water System Capacity in Gallons" table, the parser shall raise a `ParserError`.

**Validates: Requirements 2.5**

### Property 6: Non-numeric values in numeric columns raise ParserError

*For any* HTML table row where at least one numeric column contains a non-numeric string, the parser shall raise a `ParserError` identifying the problematic row and column.

**Validates: Requirements 2.6**

### Property 7: CapacityEntry JSON serialization round-trip

*For any* valid `CapacityEntry` object, serializing it to JSON (via `model_dump_json()`) and deserializing back (via `model_validate_json()`) shall produce an object equal to the original.

**Validates: Requirements 2.7**

### Property 8: CapacityEntry field validation constraints

*For any* integer values, constructing a `CapacityEntry` with a negative value in `maximum_capacity_gallons`, `current_volume_gallons`, `last_week_volume_gallons`, or `volume_last_year_gallons` shall raise a `ValidationError`, while any integer value (including negative) in `change_from_last_week_gallons` or `change_from_last_year_gallons` shall be accepted.

**Validates: Requirements 4.3, 4.4**

### Property 9: Cache TTL validity

*For any* cache with a configured TTL and a stored response, querying the cache at a time less than TTL seconds after storage shall return the cached response (cache hit), and querying at a time greater than or equal to TTL seconds after storage shall signal a cache miss.

**Validates: Requirements 5.4, 5.5**

### Property 10: Unexpected errors return 500 without internal details

*For any* unexpected exception raised during request processing, the API shall return a 500 status code with a response body that does not contain the exception class name, stack trace, or file paths.

**Validates: Requirements 7.1**

## Error Handling

### Exception Hierarchy

```
Exception
├── ScraperError                  → 502 Bad Gateway
│   ├── ScraperTimeoutError       → 502 Bad Gateway ("upstream source timed out")
│   └── ScraperConnectionError    → 502 Bad Gateway ("upstream source unavailable")
├── ParserError                   → 502 Bad Gateway ("page structure could not be parsed")
└── (any other Exception)         → 500 Internal Server Error (generic message)
```

### Error Mapping in API Layer

The FastAPI router uses exception handlers to map domain exceptions to HTTP responses:

| Exception Type | HTTP Status | Response Body |
|---|---|---|
| `ScraperTimeoutError` | 502 | `{"detail": "Upstream source timed out"}` |
| `ScraperConnectionError` | 502 | `{"detail": "Upstream source unavailable"}` |
| `ScraperError` (non-200) | 502 | `{"detail": "Upstream source returned error: {status_code}"}` |
| `ParserError` | 502 | `{"detail": "Failed to parse water system data from source page"}` |
| `Exception` (unexpected) | 500 | `{"detail": "Internal server error"}` |

### Error Handling Strategy

- **Scraper layer**: Catches `httpx.TimeoutException`, `httpx.ConnectError`, and non-200 responses. Wraps each in the appropriate custom exception with context. Logs HTTP status code and response time.
- **Parser layer**: Catches `IndexError`, `ValueError`, `AttributeError` during table extraction. Wraps in `ParserError` with row/column context for malformed data.
- **API layer**: Uses a try/except block in the endpoint handler. Catches `ScraperError` and `ParserError` for 502 responses. Catches all other exceptions for 500 responses. Logs all errors with `exc_info=True`.
- **Configuration layer**: Uses Pydantic Settings validation. If `CACHE_TTL_SECONDS` is non-integer, falls back to default 86400 and logs a warning via a `@field_validator`.

## Testing Strategy

### Testing Framework

- **Unit tests**: `pytest` with `pytest-asyncio` for async test support
- **Property-based tests**: `hypothesis` (already in project dependencies)
- **HTTP mocking**: `httpx` mock transport or `pytest` fixtures with mock responses
- **Coverage**: `pytest-cov` targeting >90% coverage

### Unit Tests

Unit tests cover specific examples, edge cases, and integration points:

- **Parser tests**: Test with real-world HTML snapshots saved as fixtures. Verify correct extraction of known values from the Rockport page structure.
- **Scraper tests**: Mock `httpx.AsyncClient` to simulate 200, 4xx, 5xx responses, timeouts, and connection failures. Verify correct exception types are raised.
- **Cache tests**: Test cache hit/miss with controlled timestamps. Test `force_refresh` bypass. Test default TTL and env var override.
- **API endpoint tests**: Use FastAPI `TestClient`. Test successful response structure, 502 on scraper/parser errors, 500 on unexpected errors, health check endpoint.
- **Model tests**: Test Pydantic validation with valid and invalid field values. Test `cached` and `cache_last_refreshed` metadata fields.
- **Configuration tests**: Test default values, env var overrides, invalid env var fallback.

### Property-Based Tests

Each property test uses `hypothesis` with a minimum of 100 examples per test. Each test is tagged with a comment referencing the design property.

| Property | Test Description | Hypothesis Strategy |
|---|---|---|
| Property 1 | Generate random non-200 HTTP status codes, verify ScraperError contains the code | `st.integers(min_value=100, max_value=599).filter(lambda x: x != 200)` |
| Property 2 | Generate random table data (names, integers), build valid HTML, parse and verify | Custom strategy generating lists of row tuples with string names and integer values |
| Property 3 | Generate random integers, format with commas/signs, parse back | `st.integers()` with formatting helper |
| Property 4 | Generate random date range strings, embed in table headers, parse and verify | `st.text()` for date range strings |
| Property 5 | Generate random HTML without the capacity table, verify ParserError | `st.text()` filtered to exclude capacity table markers |
| Property 6 | Generate valid table HTML but inject non-numeric strings in numeric columns | Custom strategy with `st.text().filter(lambda x: not x.strip().lstrip('+-').replace(',', '').isdigit())` |
| Property 7 | Generate valid CapacityEntry objects, round-trip through JSON | `st.builds(CapacityEntry, ...)` with appropriate integer strategies |
| Property 8 | Generate negative integers for non-negative fields, any integers for change fields | `st.integers(max_value=-1)` for negative, `st.integers()` for change fields |
| Property 9 | Generate random TTL values and elapsed times, verify cache hit/miss | `st.integers(min_value=1)` for TTL, `st.floats(min_value=0)` for elapsed time |
| Property 10 | Generate random exception messages, verify 500 response excludes internal details | `st.text()` for exception messages |

### Test Tag Format

Each property-based test includes a comment tag:

```python
# Feature: water-system-capacity-api, Property 7: CapacityEntry JSON serialization round-trip
@given(entry=st.builds(CapacityEntry, ...))
@settings(max_examples=100)
def test_capacity_entry_json_round_trip(entry: CapacityEntry):
    ...
```

### Test Organization

```
tests/
├── unit/
│   ├── test_parser.py          # Parser unit tests with HTML fixtures
│   ├── test_scraper.py         # Scraper unit tests with mocked HTTP
│   ├── test_cache.py           # Cache unit tests
│   ├── test_models.py          # Pydantic model unit tests
│   ├── test_settings.py        # Configuration unit tests
│   └── test_api.py             # API endpoint unit tests with TestClient
├── property/
│   ├── test_parser_props.py    # Properties 2, 3, 4, 5, 6
│   ├── test_models_props.py    # Properties 7, 8
│   ├── test_scraper_props.py   # Property 1
│   ├── test_cache_props.py     # Property 9
│   └── test_api_props.py       # Property 10
└── fixtures/
    └── rockport_water_supply_page.html        # Saved HTML snapshot for parser tests
```
