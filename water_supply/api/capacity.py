"""FastAPI router for water system capacity endpoints."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from water_supply.config.settings import Settings
from water_supply.utils.cache import CapacityCache
from water_supply.utils.exceptions import ParserError, ScraperError
from water_supply.utils.models import CapacityResponse, ErrorResponse
from water_supply.utils.parser import parse_capacity_table
from water_supply.utils.scraper import fetch_page

logger = logging.getLogger(__name__)

settings = Settings()
cache = CapacityCache(ttl_seconds=settings.cache_ttl_seconds)

router = APIRouter(prefix="/api")


@router.get(
    "/water-system/capacity",
    response_model=CapacityResponse,
    responses={502: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def get_capacity(force_refresh: bool = Query(default=False)) -> CapacityResponse:
    """Return water system capacity data, using cache when available.

    Args:
        force_refresh: If True, bypass cache and fetch fresh data.

    Returns:
        CapacityResponse with entries and metadata.
    """
    try:
        if force_refresh:
            cache.clear()

        if cache.is_valid():
            cached_response = cache.get()
            if cached_response is not None:
                return CapacityResponse(
                    entries=cached_response.entries,
                    retrieved_at=cached_response.retrieved_at,
                    current_volume_date_range=cached_response.current_volume_date_range,
                    last_week_volume_date_range=cached_response.last_week_volume_date_range,
                    source_url=cached_response.source_url,
                    cached=True,
                    cache_last_refreshed=cache.last_refreshed,
                )

        html = await fetch_page(
            url=settings.source_url,
            timeout=settings.request_timeout_seconds,
            user_agent=settings.user_agent,
        )
        result = parse_capacity_table(html)
        now = datetime.now(UTC)

        response = CapacityResponse(
            entries=result.entries,
            retrieved_at=now,
            current_volume_date_range=result.current_volume_date_range,
            last_week_volume_date_range=result.last_week_volume_date_range,
            source_url=settings.source_url,
            cached=False,
            cache_last_refreshed=now,
        )
        cache.set(response)
        return response

    except ScraperError as exc:
        logger.error("Scraper error: %s", exc, exc_info=True)
        return JSONResponse(status_code=502, content={"detail": f"Upstream source error: {exc}"})
    except ParserError as exc:
        logger.error("Parser error: %s", exc, exc_info=True)
        return JSONResponse(status_code=502, content={"detail": "Failed to parse water system data from source page"})
    except Exception as exc:
        logger.error("Unexpected error: %s", exc, exc_info=True)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@router.get("/health")
async def health_check() -> dict:
    """Return service health status.

    Returns:
        Dictionary with status field.
    """
    return {"status": "healthy"}
