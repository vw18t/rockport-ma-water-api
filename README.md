# Rockport Water Supply API

## Quick Start

```bash
# Setup
uv sync
cp .env.example .env  # Edit with your settings

# Activate the python virtual environment if not already active
(MacOS)   source .venv/bin/activate
(Windows) source .venv/Scripts/activate

# Start API
uv run uvicorn water_supply.main:app --reload --port 8080

# Swagger
http://localhost:8080/api/swagger

# Health Check
curl http://localhost:8080/api/health
```
## Web app

The API also serves a web app at `http://localhost:8080/`, from `water_supply/static/` (plain HTML, CSS and JavaScript, no build step). It can be installed on a phone or computer and shows the last figures it loaded when offline.

Browsers only allow installing and offline use over HTTPS, or on `localhost`. A phone opening `http://<your computer's address>:8080` gets the page but can't install it as an app.

## API fields

`GET /api/water-system/capacity` returns the gallon figures in `entries`, plus three fields read from the town page's percentages table:

- `water_levels`: percent full now, one week ago and one year ago, per reservoir and for the total system.
- `storage_capacity`: days of storage now and one year ago, with the daily use (million gallons per day) behind each.
- `water_use_restrictions`: restriction status now, one week ago and one year ago, as worded on the page.

Any of the three is `null` if that part of the page can't be read. The gallon figures are still returned.

## Saved readings

Each successful fetch is saved to a SQLite file (`DATABASE_PATH`, default `data/readings.db`), one row per reporting week.

- A saved reading younger than `CACHE_TTL_SECONDS` is served without fetching, including after a restart.
- If the town page can't be fetched or read, the last saved reading is returned with `stale: true` and a `stale_reason` of `source_unavailable` or `source_unreadable`. `retrieved_at` says when it was fetched and `current_volume_date_range` which week it covers. With nothing saved yet, the request returns 502.
- `GET /api/water-system/history?limit=52` returns the saved weeks, newest first. History starts from the first fetch; weeks are only recorded if the API is called while the page shows them.
- The file must be on a disk that persists. A container without a mounted volume loses it when replaced, and separate instances don't share it.

## Deploying

[deploy/README.md](deploy/README.md) is a step-by-step guide to running the app with HTTPS on an Amazon Lightsail server.
