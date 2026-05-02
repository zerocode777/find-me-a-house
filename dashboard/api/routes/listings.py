"""GET /api/listings (paginated, filtered) and /api/listings/{id} (detail)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from dashboard.api.filters import apply_filter
from dashboard.api.main import get_session
from shared.db import Image, ListingSource, PriceHistory, UserAction
from shared.db import Listing as DbListing
from shared.schema import Filter

router = APIRouter()


def _filter_from_query(
    property_types: list[str] | None = None,
    price_min: int | None = None,
    price_max: int | None = None,
    area_min: float | None = None,
    area_max: float | None = None,
    lot_min: float | None = None,
    lot_max: float | None = None,
    rooms_min: float | None = None,
    rooms_max: float | None = None,
    bedrooms_min: int | None = None,
    bedrooms_max: int | None = None,
    municipalities: list[str] | None = None,
    neighborhoods: list[str] | None = None,
    year_built_min: int | None = None,
    year_built_max: int | None = None,
    conditions: list[str] | None = None,
    floor_min: int | None = None,
    floor_max: int | None = None,
    energy_classes: list[str] | None = None,
    heatings: list[str] | None = None,
    amenities_required: list[str] | None = None,
    amenities_mode: str = "AND",
    posted_within_days: int | None = None,
    price_per_m2_min: float | None = None,
    price_per_m2_max: float | None = None,
    listed_by: list[str] | None = None,
    exclude_keywords: list[str] | None = None,
    include_rejected: bool = False,
    only_favorited: bool = False,
    only_unseen: bool = False,
) -> Filter:
    return Filter(
        property_types=property_types or [],  # type: ignore[arg-type]
        price_min=price_min,
        price_max=price_max,
        area_min=area_min,
        area_max=area_max,
        lot_min=lot_min,
        lot_max=lot_max,
        rooms_min=rooms_min,
        rooms_max=rooms_max,
        bedrooms_min=bedrooms_min,
        bedrooms_max=bedrooms_max,
        municipalities=municipalities or [],
        neighborhoods=neighborhoods or [],
        year_built_min=year_built_min,
        year_built_max=year_built_max,
        conditions=conditions or [],  # type: ignore[arg-type]
        floor_min=floor_min,
        floor_max=floor_max,
        energy_classes=energy_classes or [],  # type: ignore[arg-type]
        heatings=heatings or [],  # type: ignore[arg-type]
        amenities_required=amenities_required or [],  # type: ignore[arg-type]
        amenities_mode=amenities_mode,
        posted_within_days=posted_within_days,
        price_per_m2_min=price_per_m2_min,
        price_per_m2_max=price_per_m2_max,
        listed_by=listed_by or [],  # type: ignore[arg-type]
        exclude_keywords=exclude_keywords or [],
        include_rejected=include_rejected,
        only_favorited=only_favorited,
        only_unseen=only_unseen,
    )


def _serialize_card(session: Session, listing: DbListing) -> dict:
    cutoff = datetime.now(UTC) - timedelta(days=30)
    history = (
        session.query(PriceHistory)
        .filter(PriceHistory.listing_id == listing.id, PriceHistory.observed_at >= cutoff)
        .all()
    )
    max_recent = max((p.price_eur for p in history), default=listing.price_eur)
    drop = max(0, max_recent - listing.price_eur) or None

    user_action = session.get(UserAction, listing.id)
    sources = session.query(ListingSource).filter_by(listing_id=listing.id).all()
    return {
        "id": listing.id,
        "title": listing.title,
        "price_eur": listing.price_eur,
        "price_drop_eur": drop,
        "area_m2": listing.area_m2,
        "rooms": listing.rooms,
        "property_type": listing.property_type,
        "municipality": listing.municipality,
        "neighborhood": listing.neighborhood,
        "latitude": listing.latitude,
        "longitude": listing.longitude,
        "first_seen_at": listing.first_seen_at.isoformat() if listing.first_seen_at else None,
        "amenities": listing.amenities or [],
        "listed_by": listing.listed_by,
        "agency_name": listing.agency_name,
        "source_sites": [s.source_site for s in sources],
        "is_favorited": bool(user_action and user_action.is_favorited),
        "is_contacted": bool(user_action and user_action.is_contacted),
        "is_rejected": bool(user_action and user_action.is_rejected),
        "is_seen": bool(user_action and user_action.is_seen),
    }


@router.get("/listings")
def list_listings(
    filter_: Annotated[Filter, Depends(_filter_from_query)],
    session: Annotated[Session, Depends(get_session)],
    limit: int = 50,
    offset: int = 0,
) -> dict:
    q = apply_filter(session, filter_)
    total = q.count()
    rows = q.offset(offset).limit(limit).all()
    items = [_serialize_card(session, r) for r in rows]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/listings/{listing_id}")
def get_listing_detail(
    listing_id: str,
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    listing = session.get(DbListing, listing_id)
    if listing is None:
        raise HTTPException(status_code=404, detail="listing not found")

    sources = session.query(ListingSource).filter_by(listing_id=listing_id).all()
    images = (
        session.query(Image)
        .filter_by(listing_id=listing_id)
        .order_by(Image.sequence)
        .all()
    )
    history = (
        session.query(PriceHistory)
        .filter_by(listing_id=listing_id)
        .order_by(PriceHistory.observed_at)
        .all()
    )
    user_action = session.get(UserAction, listing_id)

    card = _serialize_card(session, listing)
    card.update({
        "description": listing.description,
        "lot_m2": listing.lot_m2,
        "bedrooms": listing.bedrooms,
        "year_built": listing.year_built,
        "condition": listing.condition,
        "floor": listing.floor,
        "total_floors": listing.total_floors,
        "is_attic": listing.is_attic,
        "energy_class": listing.energy_class,
        "heating": listing.heating,
        "last_seen_at": listing.last_seen_at.isoformat() if listing.last_seen_at else None,
        "status": listing.status,
        "notes": user_action.notes if user_action else None,
        "sources": [
            {
                "id": s.id,
                "source_site": s.source_site,
                "source_url": s.source_url,
                "source_listing_id": s.source_listing_id,
                "first_seen_at": s.first_seen_at.isoformat() if s.first_seen_at else None,
            }
            for s in sources
        ],
        "images": [
            {"sequence": img.sequence, "url": f"/images/{listing_id}/{img.sequence}.jpg"}
            for img in images
        ],
        "price_history": [
            {"price_eur": p.price_eur, "observed_at": p.observed_at.isoformat()}
            for p in history
        ],
    })
    return card
