from datetime import UTC, datetime

from scraper.dedup import attach_or_create, find_duplicate, fingerprint_key
from shared.db import Listing as DbListing
from shared.db import ListingSource
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    Listing,
    PropertyType,
    RawListing,
    SourceSite,
)


def _mk_listing(price=185000, area=65.0, rooms=2.5, lat=45.328, lon=14.451, neighborhood="Trsat") -> Listing:
    now = datetime.now(UTC)
    return Listing(
        title="x", price_eur=price, area_m2=area, rooms=rooms,
        property_type=PropertyType.APARTMENT, municipality="Rijeka", neighborhood=neighborhood,
        latitude=lat, longitude=lon, condition=Condition.GOOD,
        energy_class=EnergyClass.UNKNOWN, heating=Heating.UNKNOWN, listed_by=ListedBy.UNKNOWN,
        first_seen_at=now, last_seen_at=now,
    )


def _add_db_listing(db_session, canon: Listing) -> DbListing:
    row = DbListing(
        title=canon.title, price_eur=canon.price_eur, area_m2=canon.area_m2,
        rooms=canon.rooms, property_type=canon.property_type,
        municipality=canon.municipality, neighborhood=canon.neighborhood,
        latitude=canon.latitude, longitude=canon.longitude,
        condition=canon.condition, energy_class=canon.energy_class,
        heating=canon.heating, amenities=[], listed_by=canon.listed_by,
        first_seen_at=canon.first_seen_at, last_seen_at=canon.last_seen_at,
    )
    db_session.add(row)
    db_session.commit()
    return row


def test_fingerprint_key_uses_coords_when_present():
    listing = _mk_listing()
    assert fingerprint_key(listing).startswith("geo|")


def test_fingerprint_key_falls_back_to_text():
    listing = _mk_listing()
    listing.latitude = None
    listing.longitude = None
    assert fingerprint_key(listing).startswith("txt|")


def test_find_duplicate_matches_within_tolerance(db_session):
    seed = _add_db_listing(db_session, _mk_listing())
    candidate = _mk_listing(price=187000, area=66.0)
    found = find_duplicate(db_session, candidate)
    assert found is not None
    assert found.id == seed.id


def test_find_duplicate_returns_none_outside_tolerance(db_session):
    _add_db_listing(db_session, _mk_listing())
    far = _mk_listing(price=300000, area=120.0)
    assert find_duplicate(db_session, far) is None


def test_attach_or_create_creates_when_no_match(db_session):
    raw = RawListing(
        source_site=SourceSite.NJUSKALO,
        source_url="https://example.com/1",
        source_listing_id="1", title="Stan", price_eur=185000, area_m2=65.0,
        raw_data={},
    )
    canon = _mk_listing()
    result = attach_or_create(db_session, canon, raw)
    db_session.commit()
    assert db_session.query(DbListing).count() == 1
    assert db_session.query(ListingSource).count() == 1
    assert result.was_new is True


def test_attach_or_create_attaches_when_match(db_session):
    raw1 = RawListing(
        source_site=SourceSite.NJUSKALO, source_url="https://example.com/1",
        source_listing_id="1", title="x", price_eur=185000, area_m2=65.0, raw_data={},
    )
    canon1 = _mk_listing()
    attach_or_create(db_session, canon1, raw1)
    db_session.commit()

    raw2 = RawListing(
        source_site=SourceSite.DOGMA, source_url="https://other.com/2",
        source_listing_id="2", title="y", price_eur=187000, area_m2=66.0, raw_data={},
    )
    canon2 = _mk_listing(price=187000, area=66.0)
    result = attach_or_create(db_session, canon2, raw2)
    db_session.commit()
    assert db_session.query(DbListing).count() == 1
    assert db_session.query(ListingSource).count() == 2
    assert result.was_new is False
