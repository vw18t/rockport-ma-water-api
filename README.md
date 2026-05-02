# Rockport Water Supply API

## Quick Start

```bash
# Setup
uv sync
cp .env.example .env  # Edit with your settings

# Activate the python virtual environment if not already active
source .venv/bin/activate

# Start API
uv run uvicorn water_supply.main:app --reload --port 8080

# Test
curl http://localhost:8080/api/health
```