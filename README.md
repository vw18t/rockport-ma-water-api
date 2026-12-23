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
## API fields

`GET /api/water-system/capacity` returns the gallon figures in `entries`, plus three fields read from the town page's percentages table:

- `water_levels`: percent full now, one week ago and one year ago, per reservoir and for the total system.
- `storage_capacity`: days of storage now and one year ago, with the daily use (million gallons per day) behind each.
- `water_use_restrictions`: restriction status now, one week ago and one year ago, as worded on the page.

Any of the three is `null` if that part of the page can't be read. The gallon figures are still returned.
