# syntax=docker/dockerfile:1

# API Server Dockerfile
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    AWS_DEFAULT_REGION="us-east-1"

WORKDIR /app

# Install system dependencies and uv
RUN apt-get update \
    && apt-get install --no-install-recommends -y build-essential curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 appuser \
    && curl -LsSf https://astral.sh/uv/install.sh | sh

# Add uv to PATH
ENV PATH="/root/.local/bin:$PATH"

# Dependencies stage - cache Python packages
FROM base AS dependencies

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies with uv
RUN uv sync --frozen --no-dev

# Final stage
FROM base AS final

# Copy installed packages from dependencies stage
COPY --from=dependencies /app/.venv /app/.venv

# Set Python path for API server
ENV PYTHONPATH="/app" \
    PATH="/app/.venv/bin:$PATH"

# Copy application code
COPY README.md ./
COPY logging_config.json ./
COPY water_supply ./water_supply

# Set ownership for application directory
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose API server port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')"

# Start API server
CMD ["uvicorn", "water_supply.main:app", "--host", "0.0.0.0", "--port", "8080", "--log-config", "logging_config.json"]
