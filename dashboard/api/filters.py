"""Filter JSON -> SQLAlchemy query translator."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import String, case, func, or_
from sqlalchemy.orm import Query, Session

from shared.db import Listing as DbListing
from shared.db import UserAction
from shared.schema import Filter


def apply_filter(session: Session, f: Filter) -> Query:
    q = session.query(DbListing).outerjoin(UserAction, DbListing.id == UserAction.listing_id)

    if f.property_types:
        q = q.filter(DbListing.property_type.in_([p.value for p in f.property_types]))
    if f.price_min is not None:
        q = q.filter(DbListing.price_eur >= f.price_min)
    if f.price_max is not None:
        q = q.filter(DbListing.price_eur <= f.price_max)
    if f.area_min is not None:
        q = q.filter(DbListing.area_m2 >= f.area_min)
    if f.area_max is not None:
        q = q.filter(DbListing.area_m2 <= f.area_max)
    if f.lot_min is not None:
        q = q.filter(DbListing.lot_m2 >= f.lot_min)
    if f.lot_max is not None:
        q = q.filter(DbListing.lot_m2 <= f.lot_max)
    if f.rooms_min is not None:
        q = q.filter(DbListing.rooms >= f.rooms_min)
    if f.rooms_max is not None:
        q = q.filter(DbListing.rooms <= f.rooms_max)
    if f.bedrooms_min is not None:
        q = q.filter(DbListing.bedrooms >= f.bedrooms_min)
    if f.bedrooms_max is not None:
        q = q.filter(DbListing.bedrooms <= f.bedrooms_max)
    if f.municipalities:
        q = q.filter(DbListing.municipality.in_(f.municipalities))
    if f.neighborhoods:
        q = q.filter(DbListing.neighborhood.in_(f.neighborhoods))
    if f.year_built_min is not None:
        q = q.filter(DbListing.year_built >= f.year_built_min)
    if f.year_built_max is not None:
        q = q.filter(DbListing.year_built <= f.year_built_max)
    if f.conditions:
        q = q.filter(DbListing.condition.in_([c.value for c in f.conditions]))
    if f.floor_min is not None:
        q = q.filter(DbListing.floor >= f.floor_min)
    if f.floor_max is not None:
        q = q.filter(DbListing.floor <= f.floor_max)
    if f.energy_classes:
        q = q.filter(DbListing.energy_class.in_([e.value for e in f.energy_classes]))
    if f.heatings:
        q = q.filter(DbListing.heating.in_([h.value for h in f.heatings]))
    if f.amenities_required:
        # `a.value` is a closed Amenity StrEnum (Pydantic-validated upstream),
        # so f-string interpolation is safe — not user input.
        if f.amenities_mode == "AND":
            for a in f.amenities_required:
                q = q.filter(
                    func.instr(func.cast(DbListing.amenities, String), f'"{a.value}"') > 0
                )
        else:
            ors = [
                func.instr(func.cast(DbListing.amenities, String), f'"{a.value}"') > 0
                for a in f.amenities_required
            ]
            q = q.filter(or_(*ors))
    if f.posted_within_days is not None:
        cutoff = datetime.now(UTC) - timedelta(days=f.posted_within_days)
        q = q.filter(DbListing.first_seen_at >= cutoff)
    if f.price_per_m2_min is not None:
        q = q.filter(DbListing.price_eur / DbListing.area_m2 >= f.price_per_m2_min)
    if f.price_per_m2_max is not None:
        q = q.filter(DbListing.price_eur / DbListing.area_m2 <= f.price_per_m2_max)
    if f.listed_by:
        q = q.filter(DbListing.listed_by.in_([lb.value for lb in f.listed_by]))
    for kw in f.exclude_keywords:
        like = f"%{kw.lower()}%"
        title_lc = func.lower(func.coalesce(DbListing.title, ""))
        desc_lc = func.lower(func.coalesce(DbListing.description, ""))
        q = q.filter(~(title_lc.like(like) | desc_lc.like(like)))

    if not f.include_rejected:
        q = q.filter(or_(UserAction.is_rejected.is_(None), UserAction.is_rejected.is_(False)))
    if f.only_favorited:
        q = q.filter(UserAction.is_favorited.is_(True))
    if f.only_unseen:
        q = q.filter(or_(UserAction.is_seen.is_(None), UserAction.is_seen.is_(False)))

    rijeka_priority = case((DbListing.municipality == "Rijeka", 0), else_=1)
    q = q.order_by(rijeka_priority.asc(), DbListing.first_seen_at.desc())

    return q
