# Requirements Document

## Introduction

This feature adds an API endpoint that scrapes the Rockport MA Water System Information web page, extracts the "Water System Capacity in Gallons" table, and returns the data as a structured JSON response. The API uses FastAPI with Pydantic models for response validation and BeautifulSoup for HTML parsing.

## Glossary

- **API_Server**: The FastAPI application that serves the water system capacity data
- **Scraper**: The module responsible for fetching and parsing the Rockport MA water system web page
- **Parser**: The component that extracts the "Water System Capacity in Gallons" table from raw HTML
- **Capacity_Entry**: A single row from the water system capacity table representing one water source (e.g., Cape Pond, Carlson's Quarry) or the total system
- **Capacity_Response**: The structured JSON response containing all capacity entries and metadata
- **Source_Page**: The Rockport MA Water System Information web page at https://rockportma.gov/294/Water-System-Information
- **Cache**: The in-memory store that holds the most recently fetched Capacity_Response to avoid redundant requests to the Source_Page
- **Cache_TTL**: The time-to-live duration in seconds that determines how long cached data remains valid before requiring a fresh fetch
- **CACHE_TTL_SECONDS**: The environment variable used to configure the Cache_TTL value, defaulting to 86400 seconds (24 hours)

## Requirements

### Requirement 1: Fetch Water System Web Page

**User Story:** As an API consumer, I want the system to retrieve the latest water system data from the Rockport MA website, so that I always get current information.

#### Acceptance Criteria

1. WHEN a request is made to the capacity endpoint, THE Scraper SHALL fetch the HTML content from the Source_Page using an HTTP GET request
2. THE Scraper SHALL include a User-Agent header identifying the application in all HTTP requests to the Source_Page
3. WHEN the Source_Page responds with a non-200 HTTP status code, THE Scraper SHALL raise an error containing the HTTP status code
4. WHEN the Source_Page does not respond within 10 seconds, THE Scraper SHALL raise a timeout error
5. IF a network connection to the Source_Page cannot be established, THEN THE Scraper SHALL raise a connection error with a descriptive message

### Requirement 2: Parse Water System Capacity Table

**User Story:** As an API consumer, I want the capacity table data extracted accurately from the HTML, so that I can rely on the data for reporting.

#### Acceptance Criteria

1. WHEN valid HTML containing the "Water System Capacity in Gallons" table is provided, THE Parser SHALL extract all rows from the table into Capacity_Entry objects
2. THE Parser SHALL extract the following fields from each row: water system name, maximum capacity, current volume, last week volume, change in volume since one week ago, volume this week last year, and change in volume since this week last year
3. THE Parser SHALL parse all numeric volume values as integers, removing commas and handling positive/negative sign prefixes
4. THE Parser SHALL extract the date range labels for "Current Volume" and "Last Week's Volume" columns from the table header
5. WHEN the "Water System Capacity in Gallons" table is not found in the HTML, THE Parser SHALL raise a parsing error indicating the table is missing
6. WHEN a row contains non-numeric values in numeric columns, THE Parser SHALL raise a parsing error identifying the problematic row and column
7. FOR ALL valid Capacity_Entry objects, parsing the entry to JSON and back SHALL produce an equivalent Capacity_Entry object (round-trip property)

### Requirement 3: Serve Capacity Data via API Endpoint

**User Story:** As an API consumer, I want a REST endpoint that returns the water system capacity data as JSON, so that I can integrate it into my applications.

#### Acceptance Criteria

1. THE API_Server SHALL expose a GET endpoint at `/api/water-system/capacity` that returns the Capacity_Response
2. WHEN the endpoint is called successfully, THE API_Server SHALL return a 200 status code with a JSON body containing an array of Capacity_Entry objects and metadata
3. THE Capacity_Response SHALL include a `retrieved_at` timestamp in ISO 8601 format indicating when the data was fetched
4. THE Capacity_Response SHALL include `current_volume_date_range` and `last_week_volume_date_range` string fields extracted from the table headers
5. WHEN the Scraper raises a connection or timeout error, THE API_Server SHALL return a 502 status code with an error message indicating the upstream source is unavailable
6. WHEN the Parser raises a parsing error, THE API_Server SHALL return a 502 status code with an error message indicating the page structure could not be parsed
7. THE API_Server SHALL validate the response using a Pydantic model before returning it to the client
8. THE API_Server SHALL accept an optional `force_refresh` boolean query parameter on the capacity endpoint, defaulting to false
9. WHEN `force_refresh` is set to true, THE API_Server SHALL bypass the Cache and instruct the Scraper to fetch fresh data from the Source_Page
10. WHEN `force_refresh` is set to true and fresh data is fetched successfully, THE Cache SHALL be updated with the new data and a reset Cache_TTL

### Requirement 4: Pydantic Response Models

**User Story:** As a developer, I want well-defined Pydantic models for the API response, so that the data contract is clear and validated.

#### Acceptance Criteria

1. THE Capacity_Entry model SHALL contain fields: `water_system` (string), `maximum_capacity_gallons` (integer), `current_volume_gallons` (integer), `last_week_volume_gallons` (integer), `change_from_last_week_gallons` (integer), `volume_last_year_gallons` (integer), `change_from_last_year_gallons` (integer)
2. THE Capacity_Response model SHALL contain fields: `entries` (list of Capacity_Entry), `retrieved_at` (datetime), `current_volume_date_range` (string), `last_week_volume_date_range` (string), `source_url` (string), `cached` (boolean), `cache_last_refreshed` (datetime or null)
3. THE Capacity_Entry model SHALL reject negative values for `maximum_capacity_gallons`, `current_volume_gallons`, `last_week_volume_gallons`, and `volume_last_year_gallons`
4. THE Capacity_Entry model SHALL allow negative values for `change_from_last_week_gallons` and `change_from_last_year_gallons`
5. WHEN the response is served from the Cache, THE Capacity_Response `cached` field SHALL be set to true and `cache_last_refreshed` SHALL contain the timestamp of the last successful fetch
6. WHEN the response is served from a fresh fetch, THE Capacity_Response `cached` field SHALL be set to false and `cache_last_refreshed` SHALL contain the current fetch timestamp

### Requirement 5: Response Caching

**User Story:** As an API consumer, I want the scraper to cache fetched data, so that redundant requests to the source page are avoided since the data only changes once per day.

#### Acceptance Criteria

1. THE Scraper SHALL store the most recently fetched Capacity_Response in an in-memory Cache
2. THE Cache_TTL SHALL default to 86400 seconds (24 hours)
3. THE Cache_TTL SHALL be configurable via the CACHE_TTL_SECONDS environment variable
4. WHEN cached data exists and the Cache_TTL has not expired, THE Scraper SHALL return the cached Capacity_Response without making an HTTP request to the Source_Page
5. WHEN cached data does not exist or the Cache_TTL has expired, THE Scraper SHALL fetch fresh data from the Source_Page and store the result in the Cache
6. WHEN fresh data is fetched and stored in the Cache, THE Cache SHALL record the timestamp of the fetch for Cache_TTL expiration tracking
7. WHEN the CACHE_TTL_SECONDS environment variable contains a non-integer value, THE API_Server SHALL fall back to the default Cache_TTL of 86400 seconds and log a warning

### Requirement 6: Health Check Endpoint

**User Story:** As an operations engineer, I want a health check endpoint, so that I can monitor the API service availability.

#### Acceptance Criteria

1. THE API_Server SHALL expose a GET endpoint at `/api/health` that returns a 200 status code with a JSON body containing `{"status": "healthy"}`

### Requirement 7: Error Handling and Logging

**User Story:** As a developer, I want comprehensive error handling and logging, so that I can diagnose issues in production.

#### Acceptance Criteria

1. WHEN an unexpected error occurs during request processing, THE API_Server SHALL return a 500 status code with a generic error message that does not expose internal details
2. THE API_Server SHALL log all errors with context including the error type, message, and stack trace
3. THE Scraper SHALL log the HTTP status code and response time for each request to the Source_Page
