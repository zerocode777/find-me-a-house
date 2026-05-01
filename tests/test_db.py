import uuid
from datetime import UTC, datetime

import pytest
import sqlalchemy.exc

from shared.db import (
    FilterPreset,  # noqa: F401 — verifies public API export
    Image,  # noqa: F401 — verifies public API export
    ListingSource,
    PriceHistory,  # noqa: F401 — verifies public API export
    ScrapeRun,  # noqa: F401 — verifies public API export
    UserAction,  # noqa: F401 — verifies public API export
    init_db,
)
from shared.db import (
    Listing as DbListing,
)
from shared.schema import (
    Amenity,
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
    ScrapeStatus,  # noqa: F401 — verifies public API export
    SourceSite,
)


def test_init_db_creates_all_tables(tmp_path):
    db_path = tmp_path / "test.db"
    engine = init_db(f"sqlite:///{db_path}")
    from sqlalchemy import inspect
    insp = inspect(engine)
    expected = {"listing", "listing_source", "price_history", "image",
                "user_action", "filter_preset", "scrape_run"}
    assert expected.issubset(set(insp.get_table_names()))


def test_listing_persists_with_amenities_json(db_session):
    listing = DbListing(
        id=str(uuid.uuid4()),
        title="Stan Trsat",
        price_eur=185000,
        area_m2=65.0,
        rooms=2.5,
        property_type=PropertyType.APARTMENT,
        municipality="Rijeka",
        neighborhood="Trsat",
        condition=Condition.GOOD,
        energy_class=EnergyClass.C,
        heating=Heating.CENTRAL,
        amenities=[Amenity.BALCONY.value, Amenity.SEA_VIEW.value],
        listed_by=ListedBy.AGENCY,
        first_seen_at=datetime.now(UTC),
        last_seen_at=datetime.now(UTC),
    )
    db_session.add(listing)
    db_session.commit()
    fetched = db_session.get(DbListing, listing.id)
    assert fetched is not None
    assert fetched.amenities == ["balcony", "sea_view"]


def test_listing_source_unique_url(db_session):
    listing_id = str(uuid.uuid4())
    db_session.add(DbListing(
        id=listing_id, title="x", price_eur=1, area_m2=1.0, rooms=1.0,
        property_type=PropertyType.APARTMENT, municipality="Rijeka",
        condition=Condition.UNKNOWN, energy_class=EnergyClass.UNKNOWN,
        heating=Heating.UNKNOWN, amenities=[], listed_by=ListedBy.UNKNOWN,
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    ))
    db_session.add(ListingSource(
        id=str(uuid.uuid4()), listing_id=listing_id,
        source_site=SourceSite.NJUSKALO, source_url="https://example.com/1",
        source_listing_id="1", raw_data={},
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    ))
    db_session.commit()
    db_session.add(ListingSource(
        id=str(uuid.uuid4()), listing_id=listing_id,
        source_site=SourceSite.NJUSKALO, source_url="https://example.com/1",
        source_listing_id="2", raw_data={},
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    ))
    with pytest.raises(sqlalchemy.exc.IntegrityError):
        db_session.commit()
