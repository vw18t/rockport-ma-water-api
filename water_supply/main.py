"""FastAPI application entry point for the Water System Capacity API."""

import uvicorn
from fastapi import FastAPI

from water_supply.api.capacity import router

app = FastAPI(
    title="Rockport MA Water System API",
    version="0.1.0",
    docs_url="/api/swagger",
    openapi_url="/api/swagger.json",
    redoc_url="/api/redoc",
    description="An API for querying Rockport's water system capacity.",
)
app.include_router(router)

if __name__ == "__main__":
    uvicorn.run("water_supply.main:app", host="0.0.0.0", port=8080, reload=True)
