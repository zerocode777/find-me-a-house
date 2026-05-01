"""HTTP server exposing the scraper to the dashboard for on-demand refreshes."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from fastapi import FastAPI
from pydantic import BaseModel

if TYPE_CHECKING:
    from scraper.pipeline import ScraperPipeline


_running = asyncio.Lock()
_current_task: asyncio.Task[None] | None = None
_pipeline_factory: Callable[[], ScraperPipeline] | None = None


def set_pipeline_factory(factory: Callable[[], ScraperPipeline]) -> None:
    """Wire a pipeline factory before starting the server."""
    global _pipeline_factory
    _pipeline_factory = factory


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield


app = FastAPI(lifespan=_lifespan)


class StatusResponse(BaseModel):
    running: bool
    triggered: bool


@app.post("/refresh", response_model=StatusResponse)
async def refresh() -> StatusResponse:
    global _current_task
    if _running.locked():
        return StatusResponse(running=True, triggered=False)
    if _pipeline_factory is None:
        return StatusResponse(running=False, triggered=False)

    async def _do() -> None:
        async with _running:
            pipeline = _pipeline_factory()  # type: ignore[misc]
            await pipeline.run_all()

    _current_task = asyncio.create_task(_do())
    return StatusResponse(running=True, triggered=True)


@app.post("/cancel", response_model=StatusResponse)
async def cancel() -> StatusResponse:
    global _current_task
    if _current_task is not None and not _current_task.done():
        _current_task.cancel()
        return StatusResponse(running=False, triggered=True)
    return StatusResponse(running=False, triggered=False)


@app.get("/status", response_model=StatusResponse)
async def status() -> StatusResponse:
    return StatusResponse(running=_running.locked(), triggered=False)
