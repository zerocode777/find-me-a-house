from datetime import UTC, datetime

from sqlalchemy.orm import sessionmaker

from scraper.repair import run_repair
from shared.db import Listing as DbListing
from shared.db import ListingSource, init_db
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
    SourceSite,
)


def test_repair_renormalizes_from_raw_data(tmp_path):
    engine = init_db(f"sqlite:///{tmp_path}/r.db")
    Session = sessionmaker(bind=engine)  # noqa: N806
    session = Session()
    now = datetime.now(UTC)
    listing = DbListing(
        title="Old title", price_eur=180000, area_m2=65.0, rooms=2.5,
        property_type=PropertyType.APARTMENT, municipality="Rijeka", neighborhood=None,
        condition=Condition.UNKNOWN, energy_class=EnergyClass.UNKNOWN,
        heating=Heating.UNKNOWN, amenities=[], listed_by=ListedBy.UNKNOWN,
        first_seen_at=now, last_seen_at=now,
    )
    session.add(listing)
    session.commit()
    raw = {
        "source_site": "njuskalo",
        "source_url": "https://example.com/x-1",
        "source_listing_id": "1",
        "title": "Stan Trsat 65m2",
        "price_eur": 185000,
        "area_m2": 65.0,
        "rooms_text": "2.5-soban",
        "property_type_text": "stan",
        "municipality_text": "Rijeka",
        "neighborhood_text": "Trsata",
        "heating_text": "centralno",
        "listed_by_text": "agencija",
        "raw_data": {},
        "image_urls": [],
    }
    session.add(ListingSource(
        listing_id=listing.id, source_site=SourceSite.NJUSKALO,
        source_url="https://example.com/x-1", source_listing_id="1",
        raw_data=raw, first_seen_at=now, last_seen_at=now,
    ))
    session.commit()
    listing_id = listing.id
    session.close()

    run_repair(session_factory=Session, geocode_cache_path=tmp_path / "g.json")

    verify_session = Session()
    try:
        repaired = verify_session.get(DbListing, listing_id)
        assert repaired is not None
        assert repaired.neighborhood == "Trsat"
        assert repaired.heating == Heating.CENTRAL
        assert repaired.listed_by == ListedBy.AGENCY
    finally:
        verify_session.close()
