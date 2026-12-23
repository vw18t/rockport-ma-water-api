# syntax=docker/dockerfile:1

# API Server Dockerfile
FROM python:3.14-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    AWS_DEFAULT_REGION="us-east-1"

WORKDIR /app

# Run as a non-root user
RUN useradd -m -u 1000 appuser

# Dependencies stage - cache Python packages
FROM base AS dependencies

# uv comes from PyPI, pinned; it must use the image's Python so the .venv still works in the final stage
RUN pip install uv==0.11.32
ENV UV_PYTHON_DOWNLOADS=never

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

# Writable directory for saved data; mount a volume here to keep it across containers
RUN mkdir -p /app/data

# Set ownership for application directory
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser
VOLUME ["/app/data"]

# Expose API server port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/api/health')"

# Start API server
CMD ["uvicorn", "water_supply.main:app", "--host", "0.0.0.0", "--port", "8080", "--log-config", "logging_config.json"]
