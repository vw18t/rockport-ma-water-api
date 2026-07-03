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