"""--repair: re-normalize stored raw_data without re-fetching."""
from __future__ import annotations

import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import structlog
from sqlalchemy.orm import Session, sessionmaker

from scraper.normalize import Normalizer
from shared.db import Listing as DbListing
from shared.db import ListingSource, init_db
from shared.schema import RawListing

log = structlog.get_logger()


def _default_session_factory() -> Callable[[], Session]:
    db_path = os.environ.get("DATABASE_PATH", "data/findmeahouse.db")
    engine = init_db(f"sqlite:///{db_path}")
    return sessionmaker(bind=engine)


def run_repair(
    session_factory: Callable[[], Session] | None = None,
    geocode_cache_path: Path | None = None,
) -> None:
    """Re-run normalization against stored raw_data for every listing_source row."""
    session_factory = session_factory or _default_session_factory()
    geocode_cache_path = geocode_cache_path or Path(
        os.environ.get("GEOCODE_CACHE_PATH", "data/geocode_cache.json")
    )
    normalizer = Normalizer(geocode_cache_path=geocode_cache_path, offline=True)

    session = session_factory()
    try:
        listings = session.query(DbListing).all()
        repaired = 0
        for listing in listings:
            sources = (
                session.query(ListingSource)
                .filter_by(listing_id=listing.id)
                .order_by(ListingSource.last_seen_at.desc())
                .all()
            )
            if not sources:
                continue
            authoritative = None
            for src in sources:
                try:
                    raw = RawListing.model_validate(src.raw_data)
                except Exception as exc:
                    log.warning("repair_raw_invalid", listing_id=listing.id, source_id=src.id, error=str(exc))
                    continue
                try:
                    authoritative = normalizer.normalize(raw)
                    break
                except Exception as exc:
                    log.warning("repair_normalize_failed", listing_id=listing.id, error=str(exc))
                    continue
            if authoritative is None:
                continue

            listing.title = authoritative.title
            listing.description = authoritative.description
            listing.price_eur = authoritative.price_eur
            listing.area_m2 = authoritative.area_m2
            listing.lot_m2 = authoritative.lot_m2
            listing.rooms = authoritative.rooms
            listing.bedrooms = authoritative.bedrooms
            listing.property_type = authoritative.property_type
            listing.municipality = authoritative.municipality
            listing.neighborhood = authoritative.neighborhood
            listing.latitude = authoritative.latitude
            listing.longitude = authoritative.longitude
            listing.year_built = authoritative.year_built
            listing.condition = authoritative.condition
            listing.floor = authoritative.floor
            listing.total_floors = authoritative.total_floors
            listing.is_attic = authoritative.is_attic
            listing.energy_class = authoritative.energy_class
            listing.heating = authoritative.heating
            listing.amenities = [a.value for a in authoritative.amenities]
            listing.listed_by = authoritative.listed_by
            listing.agency_name = authoritative.agency_name
            listing.last_seen_at = datetime.now(UTC)
            session.commit()
            repaired += 1

        log.info("repair_complete", repaired=repaired, total=len(listings))
        print(f"Repaired {repaired}/{len(listings)} listings")
    finally:
        session.close()
