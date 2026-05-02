"""Pure logic for stats endpoints: neighborhood stats and scrape status."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.db import Listing, ScrapeRun
from shared.schema import ScrapeStatus

# Module-level cache: (cached_at, payload) or None
_neighborhood_cache: tuple[datetime, dict[str, Any]] | None = None
_CACHE_TTL = timedelta(hours=1)


def _clear_neighborhood_cache() -> None:
    """Clear the in-memory neighborhood stats cache (test helper)."""
    global _neighborhood_cache
    _neighborhood_cache = None


def _median(values: list[float]) -> float:
    """Compute median of a non-empty sorted or unsorted list."""
    sorted_vals = sorted(values)
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 1:
        return sorted_vals[mid]
    return (sorted_vals[mid - 1] + sorted_vals[mid]) / 2.0


def _group_by_field(
    rows: list[tuple[str, int, float]],
) -> list[dict[str, Any]]:
    """
    Group raw (group_key, price_eur, area_m2) rows into stat dicts.

    Returns list sorted by count descending.
    """
    groups: dict[str, list[float]] = {}
    for group_key, price_eur, area_m2 in rows:
        if area_m2 <= 0:
            continue
        ppm2 = price_eur / area_m2
        groups.setdefault(group_key, []).append(ppm2)

    result = [
        {
            "name": name,
            "median_price_per_m2": round(_median(prices), 2),
            "count": len(prices),
        }
        for name, prices in groups.items()
    ]
    result.sort(key=lambda x: x["count"], reverse=True)
    return result


def compute_neighborhood_stats(
    session: Session, *, force: bool = False
) -> dict[str, Any]:
    """
    Compute neighborhood stats with 1-hour in-memory cache.

    Args:
        session: SQLAlchemy session.
        force: Skip cache and recompute.

    Returns:
        Dict with keys 'kvarts' and 'municipalities'.
    """
    global _neighborhood_cache

    now = datetime.now(UTC)
    if not force and _neighborhood_cache is not None:
        cached_at, payload = _neighborhood_cache
        if now - cached_at < _CACHE_TTL:
            return payload

    # Fetch Rijeka listings with non-null neighborhood for kvarts
    kvart_rows = session.execute(
        select(Listing.neighborhood, Listing.price_eur, Listing.area_m2)
        .where(Listing.municipality == "Rijeka")
        .where(Listing.neighborhood.is_not(None))
    ).all()

    # Fetch all listings grouped by municipality
    muni_rows = session.execute(
        select(Listing.municipality, Listing.price_eur, Listing.area_m2)
        .where(Listing.municipality.is_not(None))
    ).all()

    kvarts = _group_by_field(
        [(row.neighborhood or "", row.price_eur, row.area_m2) for row in kvart_rows]
    )
    municipalities = _group_by_field(
        [(row.municipality, row.price_eur, row.area_m2) for row in muni_rows]
    )

    payload: dict[str, Any] = {"kvarts": kvarts, "municipalities": municipalities}
    _neighborhood_cache = (now, payload)
    return payload


def _scrape_run_to_dict(run: ScrapeRun) -> dict[str, Any]:
    """Serialize a ScrapeRun ORM row to a plain dict."""
    return {
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "status": str(run.status),
        "listings_found": run.listings_found,
        "listings_new": run.listings_new,
        "error_message": run.error_message,
    }


def compute_scrape_status(session: Session) -> dict[str, Any]:
    """
    Compute scrape status: by_source, running, and recent.

    Returns:
        Dict with keys 'by_source', 'running', and 'recent'.
    """
    all_runs = session.execute(
        select(ScrapeRun).order_by(ScrapeRun.started_at.desc())
    ).scalars().all()

    # by_source: most recent run per source_site
    seen_sources: set[str] = set()
    by_source: list[dict[str, Any]] = []
    for run in all_runs:
        site = str(run.source_site)
        if site not in seen_sources:
            seen_sources.add(site)
            by_source.append({
                "source_site": site,
                "last_run": _scrape_run_to_dict(run),
            })

    # running: any runs with RUNNING status
    running = [
        _scrape_run_to_dict(r)
        for r in all_runs
        if r.status == ScrapeStatus.RUNNING
    ]

    # recent: 3 most recently completed, ordered by completed_at desc
    completed = [r for r in all_runs if r.completed_at is not None]
    completed.sort(key=lambda r: r.completed_at or datetime(1970, 1, 1, tzinfo=UTC), reverse=True)
    recent = [_scrape_run_to_dict(r) for r in completed[:3]]

    return {"by_source": by_source, "running": running, "recent": recent}
