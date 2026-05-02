"""POST /api/scrape/refresh and POST /api/scrape/cancel — proxy to scraper service."""
from __future__ import annotations

import os

import httpx
from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter()

_SCRAPER_PORT = int(os.environ.get("SCRAPER_REFRESH_PORT", "4568"))
_SCRAPER_BASE = f"http://127.0.0.1:{_SCRAPER_PORT}"

_UNREACHABLE_BODY = {"error": "scraper not running", "running": False, "triggered": False}


@router.post("/scrape/refresh")
async def scrape_refresh() -> JSONResponse:
    """Proxy POST /refresh to the scraper service."""
    return await _proxy_to_scraper("/refresh")


@router.post("/scrape/cancel")
async def scrape_cancel() -> JSONResponse:
    """Proxy POST /cancel to the scraper service."""
    return await _proxy_to_scraper("/cancel")


async def _proxy_to_scraper(path: str) -> JSONResponse:
    """Forward a POST request to the scraper and return the JSON response.

    Returns 503 with a standard error body when the scraper is unreachable.
    """
    url = f"{_SCRAPER_BASE}{path}"
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url)
        return JSONResponse(status_code=response.status_code, content=response.json())
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content=_UNREACHABLE_BODY)
