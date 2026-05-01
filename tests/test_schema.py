from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from shared.schema import (
    Amenity,
    Condition,
    EnergyClass,
    Filter,
    Heating,
    ListedBy,
    Listing,
    PropertyType,
    RawListing,
    SourceSite,
)


def test_raw_listing_minimal_valid():
    raw = RawListing(
        source_site=SourceSite.NJUSKALO,
        source_url="https://www.njuskalo.hr/nekretnine/stan-rijeka-65m2-12345",
        source_listing_id="12345",
        title="Stan Rijeka Trsat 65m2",
        price_eur=185000,
        area_m2=65.0,
        rooms_text="2-soban",
        municipality_text="Rijeka",
        raw_data={"any": "json"},
    )
    assert raw.source_site == SourceSite.NJUSKALO
    assert raw.price_eur == 185000


def test_raw_listing_url_required():
    with pytest.raises(ValidationError):
        RawListing(  # pyright: ignore[reportCallIssue]
            source_site=SourceSite.NJUSKALO,
            source_listing_id="x",
            title="x",
            raw_data={},
        )  # missing source_url is the point of this test


def test_listing_amenities_jsonable():
    listing = Listing(
        title="Stan",
        price_eur=100000,
        area_m2=50.0,
        rooms=2.0,
        property_type=PropertyType.APARTMENT,
        municipality="Rijeka",
        condition=Condition.GOOD,
        energy_class=EnergyClass.C,
        heating=Heating.CENTRAL,
        amenities=[Amenity.BALCONY, Amenity.SEA_VIEW],
        listed_by=ListedBy.AGENCY,
        first_seen_at=datetime.now(UTC),
        last_seen_at=datetime.now(UTC),
        status="active",
    )
    dumped = listing.model_dump()
    assert dumped["amenities"] == ["balcony", "sea_view"]


def test_filter_default_is_empty_match_all():
    f = Filter()
    assert f.price_min is None
    assert f.municipalities == []
    assert f.amenities_required == []


def test_filter_validates_min_max_swap():
    with pytest.raises(ValidationError):
        Filter(price_min=200000, price_max=100000)
