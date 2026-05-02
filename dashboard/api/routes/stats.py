"""Stats routes: neighborhood price stats and scrape run status."""
from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dashboard.api.main import get_session
from dashboard.api.stats import compute_neighborhood_stats, compute_scrape_status

router = APIRouter()


@router.get("/stats/neighborhoods")
def neighborhoods(session: Annotated[Session, Depends(get_session)]) -> dict[str, Any]:
    """Return median price-per-m2 grouped by kvart and municipality."""
    return compute_neighborhood_stats(session)


@router.get("/scrape-status")
def scrape_status(session: Annotated[Session, Depends(get_session)]) -> dict[str, Any]:
    """Return scrape run status: by_source, running, and recent."""
    return compute_scrape_status(session)

