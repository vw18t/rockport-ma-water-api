---
inclusion: always
---
<!------------------------------------------------------------------------------------
   Add rules to this file or a short description and have Kiro refine them for you.
   
   Learn about inclusion modes: https://kiro.dev/docs/steering/#inclusion-modes
-------------------------------------------------------------------------------------> 

## Project Structure

```
water_supply/
├── api/             # FastAPI application
├── config/          # Configuration and Logging
└── utils/           # Shared utilities

tests/
├── unit/            # Unit tests (mocked)
└── integration/     # Integration tests
```

## Technology Stack

- **Python 3.12+** with FastAPI, Uvicorn, Pydantic v2
- **AWS**: Boto3, OpenSearch, ECS/Fargate, CloudFormation
- **Dev Tools**: pytest, uv (package manager), ruff (linting & formatting)

## Quick Start

```bash
# Setup
uv sync
cp .env.example .env  # Edit with your settings

# Activate the python virtual environment if not already active
source .venv/bin/activate

# Start API
uv run uvicorn water_supply.app:app --reload

# Test
curl http://localhost:8080/api/health
```