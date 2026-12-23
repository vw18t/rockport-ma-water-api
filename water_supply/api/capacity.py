"""FastAPI router for water system capacity endpoints."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from water_supply.config.settings import Settings
from water_supply.utils.exceptions import ParserError, ScraperError
from water_supply.utils.models import CapacityResponse, ErrorResponse, HistoryResponse
from water_supply.utils.parser import parse_capacity_table
from water_supply.utils.scraper import fetch_page
from water_supply.utils.storage import ReadingStore, is_fresh

logger = logging.getLogger(__name__)

settings = Settings()
store = ReadingStore(settings.database_path)

router = APIRouter(prefix="/api")


def _latest_saved() -> CapacityResponse | None:
    """Return the last saved reading, or None if there is none or storage is unreadable."""
    try:
        return store.latest()
    except Exception as exc:
        logger.error("Could not read saved readings: %s", exc, exc_info=True)
        return None


def _as_saved(reading: CapacityResponse, **updates: object) -> CapacityResponse:
    """Mark a saved reading as served from storage rather than freshly fetched."""
    return reading.model_copy(update={"cached": True, "cache_last_refreshed": reading.retrieved_at, **updates})


async def _fetch_reading() -> CapacityResponse:
    """Fetch and parse the source page.

    Raises:
        ScraperError: If the page cannot be fetched.
        ParserError: If the page cannot be read, for example after a layout change.
    """
    html = await fetch_page(
        url=settings.source_url,
        timeout=settings.request_timeout_seconds,
        user_agent=settings.user_agent,
    )
    try:
        result = parse_capacity_table(html)
        now = datetime.now(UTC)
        return CapacityResponse(
            entries=result.entries,
            retrieved_at=now,
            current_volume_date_range=result.current_volume_date_range,
            last_week_volume_date_range=result.last_week_volume_date_range,
            source_url=settings.source_url,
            cached=False,
            cache_last_refreshed=now,
            water_levels=result.water_levels,
            storage_capacity=result.storage_capacity,
            water_use_restrictions=result.water_use_restrictions,
        )
    except ParserError:
        raise
    except Exception as exc:
        # An unexpected layout can fail outside the parser's own checks, e.g. model validation.
        raise ParserError(f"Could not read source page: {exc}") from exc


@router.get(
    "/water-system/capacity",
    response_model=CapacityResponse,
    responses={502: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
async def get_capacity(force_refresh: bool = Query(default=False)) -> CapacityResponse:
    """Return water system capacity data.

    A saved reading younger than the cache TTL is served without fetching. If a
    fetch fails, the last saved reading is returned with stale set to true and
    retrieved_at showing when it was fetched.

    Args:
        force_refresh: If True, fetch even if the saved reading is still fresh.

    Returns:
        CapacityResponse with entries and metadata.
    """
    try:
        saved = _latest_saved()
        if not force_refresh and saved is not None and is_fresh(saved, settings.cache_ttl_seconds):
            return _as_saved(saved)

        try:
            response = await _fetch_reading()
        except ScraperError as exc:
            logger.error("Scraper error: %s", exc, exc_info=True)
            if saved is not None:
                return _as_saved(saved, stale=True, stale_reason="source_unavailable")
            return JSONResponse(status_code=502, content={"detail": f"Upstream source error: {exc}"})
        except ParserError as exc:
            logger.error("Parser error: %s", exc, exc_info=True)
            if saved is not None:
                return _as_saved(saved, stale=True, stale_reason="source_unreadable")
            return JSONResponse(status_code=502, content={"detail": "Failed to parse water system data from source page"})

        try:
            store.save(response)
        except Exception as exc:
            # Still serve the fresh figures if the disk is full or read-only.
            logger.error("Could not save reading: %s", exc, exc_info=True)
        return response

    except Exception as exc:
        logger.error("Unexpected error: %s", exc, exc_info=True)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@router.get(
    "/water-system/history",
    response_model=HistoryResponse,
    responses={500: {"model": ErrorResponse}},
)
async def get_history(limit: int = Query(default=52, ge=1, le=1000)) -> HistoryResponse:
    """Return saved weekly readings, newest week first. Does not fetch the source page.

    Args:
        limit: Maximum number of weeks to return.

    Returns:
        HistoryResponse with one reading per saved week.
    """
    try:
        return HistoryResponse(readings=store.history(limit))
    except Exception as exc:
        logger.error("Could not read history: %s", exc, exc_info=True)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@router.get("/health")
async def health_check() -> dict:
    """Return service health status.

    Returns:
        Dictionary with status field.
    """
    return {"status": "healthy"}
