"""FastAPI application entry point for the Water System Capacity API."""

import uvicorn
from fastapi import FastAPI

from water_supply.api.capacity import router

app = FastAPI(title="Rockport MA Water System API", version="0.1.0")
app.include_router(router)

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)
