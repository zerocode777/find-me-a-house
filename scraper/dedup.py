"""Soft deduplication of canonical listings via fingerprint matching."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from shared.db import Listing as DbListing
from shared.db import ListingSource, PriceHistory
from shared.schema import Listing, RawListing

PRICE_TOLERANCE = 0.05
AREA_TOLERANCE = 0.05
COORD_CLUSTER_RADIUS_DEG = 0.005


@dataclass
class AttachResult:
    db_listing: DbListing
    was_new: bool


def fingerprint_key(listing: Listing) -> str:
    """A coarse cluster key suitable for indexing potential duplicates."""
    if listing.latitude is not None and listing.longitude is not None:
        return f"geo|{listing.latitude:.3f}|{listing.longitude:.3f}|{listing.rooms}"
    return f"txt|{listing.municipality}|{listing.neighborhood or ''}|{listing.rooms}"


def _within_tolerance(a: float, b: float, tol: float) -> bool:
    if a == b:
        return True
    denom = max(abs(a), abs(b))
    if denom == 0:
        return True
    return abs(a - b) / denom <= tol


def find_duplicate(session: Session, candidate: Listing) -> DbListing | None:
    """Return an existing DbListing that fingerprints as the same property, else None."""
    q = session.query(DbListing).filter(
        DbListing.municipality == candidate.municipality,
        DbListing.rooms == candidate.rooms,
    )
    for row in q.all():
        if not _within_tolerance(row.price_eur, candidate.price_eur, PRICE_TOLERANCE):
            continue
        if not _within_tolerance(row.area_m2, candidate.area_m2, AREA_TOLERANCE):
            continue
        if (
            candidate.latitude is not None and candidate.longitude is not None
            and row.latitude is not None and row.longitude is not None
            and (
                abs(candidate.latitude - row.latitude) > COORD_CLUSTER_RADIUS_DEG
                or abs(candidate.longitude - row.longitude) > COORD_CLUSTER_RADIUS_DEG
            )
        ):
            continue
        return row
    return None


def attach_or_create(session: Session, canon: Listing, raw: RawListing) -> AttachResult:
    """Attach raw to an existing canonical via fingerprint match, or create a new canonical."""
    existing = find_duplicate(session, canon)
    now = datetime.now(UTC)

    if existing is not None:
        session.add(ListingSource(
            listing_id=existing.id,
            source_site=raw.source_site,
            source_url=raw.source_url,
            source_listing_id=raw.source_listing_id,
            raw_data=raw.raw_data,
            first_seen_at=now,
            last_seen_at=now,
        ))
        existing.last_seen_at = now
        if existing.price_eur != canon.price_eur:
            session.add(PriceHistory(
                listing_id=existing.id,
                price_eur=canon.price_eur,
                observed_at=now,
            ))
        return AttachResult(db_listing=existing, was_new=False)

    new_db = DbListing(
        title=canon.title,
        description=canon.description,
        price_eur=canon.price_eur,
        area_m2=canon.area_m2,
        lot_m2=canon.lot_m2,
        rooms=canon.rooms,
        bedrooms=canon.bedrooms,
        property_type=canon.property_type,
        municipality=canon.municipality,
        neighborhood=canon.neighborhood,
        latitude=canon.latitude,
        longitude=canon.longitude,
        year_built=canon.year_built,
        condition=canon.condition,
        floor=canon.floor,
        total_floors=canon.total_floors,
        is_attic=canon.is_attic,
        energy_class=canon.energy_class,
        heating=canon.heating,
        amenities=[a.value for a in canon.amenities],
        listed_by=canon.listed_by,
        agency_name=canon.agency_name,
        first_seen_at=canon.first_seen_at,
        last_seen_at=canon.last_seen_at,
        status=canon.status,
    )
    session.add(new_db)
    session.flush()

    session.add(ListingSource(
        listing_id=new_db.id,
        source_site=raw.source_site,
        source_url=raw.source_url,
        source_listing_id=raw.source_listing_id,
        raw_data=raw.raw_data,
        first_seen_at=now,
        last_seen_at=now,
    ))
    session.add(PriceHistory(
        listing_id=new_db.id,
        price_eur=canon.price_eur,
        observed_at=now,
    ))
    return AttachResult(db_listing=new_db, was_new=True)
