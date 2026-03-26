# Implementation Plan: Water System Capacity API

## Overview

Incrementally build the `/api/water-system/capacity` endpoint by layering: dependencies → exceptions → config → models → parser → scraper → cache → API router → app entry point. Each step builds on the previous and wires into the running application. Property-based and unit tests are placed close to the code they validate.

## Tasks

- [x] 1. Project setup and dependencies
  - [x] 1.1 Add `beautifulsoup4` to project dependencies in `pyproject.toml`
    - Add `beautifulsoup4>=4.12.0` to the `[project] dependencies` list
    - Run `uv sync` to install
    - _Requirements: 2.1_

  - [x] 1.2 Create package `__init__.py` files and custom exceptions module
    - Create `water_supply/__init__.py`, `water_supply/api/__init__.py`, `water_supply/config/__init__.py`, `water_supply/utils/__init__.py`
    - Create `water_supply/utils/exceptions.py` with `ScraperError`, `ScraperTimeoutError`, `ScraperConnectionError`, `ParserError`
    - Remove `.temp` placeholder files from `water_supply/api/`, `water_supply/config/`, `water_supply/utils/`
    - _Requirements: 1.3, 1.4, 1.5, 2.5, 2.6_

- [ ] 2. Configuration and data models
  - [x] 2.1 Implement settings module (`water_supply/config/settings.py`)
    - Create `Settings` class using `pydantic-settings` with `cache_ttl_seconds`, `source_url`, `request_timeout_seconds`, `user_agent` fields
    - Add defaults: `cache_ttl_seconds=86400`, `source_url="https://rockportma.gov/294/Water-System-Information"`, `request_timeout_seconds=10`, `user_agent="RockportWaterAPI/1.0"`
    - Load from `.env` file and environment variables
    - _Requirements: 5.2, 5.3, 5.7, 1.2_

  - [x] 2.2 Implement Pydantic models (`water_supply/utils/models.py`)
    - Create `CapacityEntry` model with all 7 fields and `field_validator` for non-negative constraints on capacity/volume fields
    - Create `CapacityResponse` model with `entries`, `retrieved_at`, `current_volume_date_range`, `last_week_volume_date_range`, `source_url`, `cached`, `cache_last_refreshed`
    - Create `ErrorResponse` model with `detail` field
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [x] 2.3 Write unit tests for settings and models (`tests/unit/test_settings.py`, `tests/unit/test_models.py`)
    - Test `Settings` default values, env var overrides, and invalid `CACHE_TTL_SECONDS` fallback
    - Test `CapacityEntry` with valid field values, negative values in non-negative fields (rejected), and negative values in change fields (accepted)
    - Test `CapacityResponse` with `cached`/`cache_last_refreshed` metadata fields
    - Test `ErrorResponse` model
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 5.2, 5.3, 5.7_

  - [ ]* 2.4 Write property test: CapacityEntry field validation constraints (Property 8)
    - **Property 8: CapacityEntry field validation constraints**
    - Test that negative values in non-negative fields raise `ValidationError`, while change fields accept any integer
    - **Validates: Requirements 4.3, 4.4**

  - [ ]* 2.5 Write property test: CapacityEntry JSON serialization round-trip (Property 7)
    - **Property 7: CapacityEntry JSON serialization round-trip**
    - Test `model_dump_json()` → `model_validate_json()` produces equal object
    - **Validates: Requirements 2.7**

- [ ] 3. Checkpoint - Verify models and config
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 4. HTML parser implementation
  - [ ] 4.1 Implement HTML parser (`water_supply/utils/parser.py`)
    - Create `ParseResult` dataclass with `entries`, `current_volume_date_range`, `last_week_volume_date_range`
    - Implement `parse_capacity_table(html: str) -> ParseResult` using BeautifulSoup
    - Locate the "Water System Capacity in Gallons" table, extract headers for date ranges, parse each row into `CapacityEntry`
    - Handle comma-separated numbers and sign prefixes for integer parsing
    - Raise `ParserError` when table is missing or data is malformed
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [ ] 4.2 Create HTML test fixture (`tests/fixtures/sample_page.html`)
    - Save a representative HTML snapshot containing the "Water System Capacity in Gallons" table
    - Include multiple data rows (e.g., Cape Pond, Carlson's Quarry, Total System) with realistic values
    - _Requirements: 2.1_

  - [ ] 4.3 Write unit tests for parser (`tests/unit/test_parser.py`)
    - Test correct extraction of known values from the HTML fixture (`tests/fixtures/sample_page.html`)
    - Test parsing of rows with comma-separated numbers and sign prefixes
    - Test date range extraction from table headers
    - Test `ParserError` raised when capacity table is missing
    - Test `ParserError` raised when numeric columns contain non-numeric values
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6_

  - [ ]* 4.4 Write property test: Parser extracts correct entries from valid HTML (Property 2)
    - **Property 2: Parser extracts correct entries from valid HTML**
    - Generate random table data, build valid HTML, parse and verify field-by-field match
    - **Validates: Requirements 2.1, 2.2**

  - [ ]* 4.5 Write property test: Numeric string parsing round-trip (Property 3)
    - **Property 3: Numeric string parsing round-trip**
    - Generate random integers, format with commas/signs, parse back, verify equality
    - **Validates: Requirements 2.3**

  - [ ]* 4.6 Write property test: Date range extraction from table headers (Property 4)
    - **Property 4: Date range extraction from table headers**
    - Generate random date range strings, embed in table headers, parse and verify
    - **Validates: Requirements 2.4**

  - [ ]* 4.7 Write property test: Missing capacity table raises ParserError (Property 5)
    - **Property 5: Missing capacity table raises ParserError**
    - Generate HTML without the capacity table, verify `ParserError` is raised
    - **Validates: Requirements 2.5**

  - [ ]* 4.8 Write property test: Non-numeric values in numeric columns raise ParserError (Property 6)
    - **Property 6: Non-numeric values in numeric columns raise ParserError**
    - Inject non-numeric strings into numeric columns, verify `ParserError`
    - **Validates: Requirements 2.6**

- [ ] 5. Checkpoint - Verify parser
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Scraper and cache implementation
  - [ ] 6.1 Implement async scraper (`water_supply/utils/scraper.py`)
    - Implement `async def fetch_page(url: str, timeout: int, user_agent: str) -> str`
    - Use `httpx.AsyncClient` with User-Agent header and timeout
    - Raise `ScraperConnectionError` on `httpx.ConnectError`, `ScraperTimeoutError` on `httpx.TimeoutException`, `ScraperError` on non-200 status codes (include status code in message)
    - Log HTTP status code and response time
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 7.3_

  - [ ] 6.2 Write unit tests for scraper (`tests/unit/test_scraper.py`)
    - Mock `httpx.AsyncClient` to simulate 200, 4xx, 5xx responses, timeouts, and connection failures
    - Verify correct exception types (`ScraperError`, `ScraperTimeoutError`, `ScraperConnectionError`) are raised
    - Verify successful fetch returns HTML string
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ]* 6.3 Write property test: Non-200 status codes produce ScraperError (Property 1)
    - **Property 1: Non-200 status codes produce ScraperError with status code**
    - Generate random non-200 status codes, mock httpx response, verify `ScraperError` message contains the code
    - **Validates: Requirements 1.3**

  - [ ] 6.4 Implement in-memory cache (`water_supply/utils/cache.py`)
    - Create `CapacityCache` class with `__init__(ttl_seconds)`, `is_valid()`, `get()`, `set()`, `clear()` methods
    - Store single `CapacityResponse` and `last_refreshed` timestamp
    - TTL comparison using `datetime.utcnow()`
    - _Requirements: 5.1, 5.4, 5.5, 5.6_

  - [ ] 6.5 Write unit tests for cache (`tests/unit/test_cache.py`)
    - Test cache hit/miss with controlled timestamps
    - Test `force_refresh` bypass via `clear()`
    - Test default TTL behavior
    - Test `is_valid()` returns false when no data stored
    - _Requirements: 5.1, 5.4, 5.5, 5.6_

  - [ ]* 6.6 Write property test: Cache TTL validity (Property 9)
    - **Property 9: Cache TTL validity**
    - Generate random TTL values and elapsed times, verify cache hit before TTL and miss after TTL
    - **Validates: Requirements 5.4, 5.5**

- [ ] 7. Checkpoint - Verify scraper and cache
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 8. API layer and application wiring
  - [ ] 8.1 Implement API router (`water_supply/api/capacity.py`)
    - Create FastAPI `APIRouter` with prefix `/api`
    - Implement `GET /water-system/capacity` endpoint with `force_refresh` query parameter (default `False`)
    - Wire together: check cache → fetch page → parse table → update cache → return `CapacityResponse`
    - Set `cached=True` and `cache_last_refreshed` when serving from cache; `cached=False` on fresh fetch
    - Handle `ScraperError`/`ParserError` → 502, unexpected exceptions → 500 with generic message
    - Implement `GET /health` endpoint returning `{"status": "healthy"}`
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8, 3.9, 3.10, 4.5, 4.6, 6.1, 7.1, 7.2_

  - [ ] 8.2 Create FastAPI application entry point (`main.py`)
    - Replace placeholder `main.py` with FastAPI app creation
    - Include the capacity router
    - Configure uvicorn for local development
    - _Requirements: 3.1_

  - [ ]* 8.3 Write property test: Unexpected errors return 500 without internal details (Property 10)
    - **Property 10: Unexpected errors return 500 without internal details**
    - Generate random exception messages, verify 500 response body does not contain exception class name, stack trace, or file paths
    - **Validates: Requirements 7.1**

  - [ ]* 8.4 Write unit tests for API endpoints
    - Test successful capacity response structure with FastAPI `TestClient`
    - Test 502 on scraper/parser errors
    - Test 500 on unexpected errors
    - Test `force_refresh=true` bypasses cache
    - Test health check returns `{"status": "healthy"}`
    - _Requirements: 3.1, 3.2, 3.5, 3.6, 3.8, 3.9, 6.1, 7.1_

- [ ] 9. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Property tests use `hypothesis` with `@settings(max_examples=100)`
- Checkpoints ensure incremental validation
- All code follows project Python coding standards (type hints, Google docstrings, ruff formatting)
