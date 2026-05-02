"""Manual merge / unmerge endpoints for canonical Listing deduplication."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dashboard.api.main import get_session
from shared.db import Image, ListingSource, PriceHistory
from shared.db import Listing as DbListing


class MergeBody(BaseModel):
    other_id: str


class UnmergeBody(BaseModel):
    listing_source_id: str


router = APIRouter()


@router.post("/listings/{listing_id}/merge")
def merge(
    listing_id: str,
    body: MergeBody,
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, object]:
    """Move all sources / images / price-history from other into target, then delete other."""
    if body.other_id == listing_id:
        raise HTTPException(400, "cannot merge a listing into itself")

    target = session.get(DbListing, listing_id)
    other = session.get(DbListing, body.other_id)

    if target is None or other is None:
        raise HTTPException(404, "listing not found")

    moved_sources = (
        session.query(ListingSource)
        .filter_by(listing_id=other.id)
        .update({"listing_id": target.id})
    )
    moved_images = (
        session.query(Image)
        .filter_by(listing_id=other.id)
        .update({"listing_id": target.id})
    )
    moved_history = (
        session.query(PriceHistory)
        .filter_by(listing_id=other.id)
        .update({"listing_id": target.id})
    )

    # flush so the FK re-parents are written before the cascade fires
    session.flush()
    session.delete(other)
    session.commit()

    return {
        "ok": True,
        "moved_sources": moved_sources,
        "moved_images": moved_images,
        "moved_price_history": moved_history,
    }


@router.post("/listings/{listing_id}/unmerge")
def unmerge(
    listing_id: str,
    body: UnmergeBody,
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, object]:
    """Split one ListingSource off into its own new canonical Listing."""
    listing = session.get(DbListing, listing_id)
    if listing is None:
        raise HTTPException(404, "listing not found")

    src = session.get(ListingSource, body.listing_source_id)
    if src is None or src.listing_id != listing_id:
        raise HTTPException(404, "listing_source not found on this listing")

    new_listing = DbListing(
        id=str(uuid.uuid4()),
        title=listing.title,
        description=listing.description,
        price_eur=listing.price_eur,
        area_m2=listing.area_m2,
        lot_m2=listing.lot_m2,
        rooms=listing.rooms,
        bedrooms=listing.bedrooms,
        property_type=listing.property_type,
        municipality=listing.municipality,
        neighborhood=listing.neighborhood,
        latitude=listing.latitude,
        longitude=listing.longitude,
        year_built=listing.year_built,
        condition=listing.condition,
        floor=listing.floor,
        total_floors=listing.total_floors,
        is_attic=listing.is_attic,
        energy_class=listing.energy_class,
        heating=listing.heating,
        amenities=list(listing.amenities or []),
        listed_by=listing.listed_by,
        agency_name=listing.agency_name,
        first_seen_at=datetime.now(UTC),
        last_seen_at=datetime.now(UTC),
        status=listing.status,
    )
    session.add(new_listing)
    session.flush()

    src.listing_id = new_listing.id
    session.commit()

    return {"ok": True, "new_listing_id": new_listing.id}
