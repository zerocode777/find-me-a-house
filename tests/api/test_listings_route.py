from datetime import UTC, datetime

from fastapi.testclient import TestClient

from dashboard.api.main import app, get_session
from shared.db import Image, ListingSource, PriceHistory
from shared.db import Listing as DbListing
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
    SourceSite,
)


def _override(db_session):
    def _g():
        yield db_session
    app.dependency_overrides[get_session] = _g


def _seed(db_session, **overrides) -> DbListing:
    base = {
        "title": "Stan Trsat", "price_eur": 185000, "area_m2": 65.0, "rooms": 2.5,
        "property_type": PropertyType.APARTMENT,
        "municipality": "Rijeka", "neighborhood": "Trsat",
        "condition": Condition.GOOD, "energy_class": EnergyClass.C, "heating": Heating.CENTRAL,
        "amenities": [], "listed_by": ListedBy.AGENCY,
        "first_seen_at": datetime.now(UTC), "last_seen_at": datetime.now(UTC), "status": "active",
    }
    base.update(overrides)
    listing = DbListing(**base)
    db_session.add(listing)
    db_session.commit()
    return listing


def test_listings_list_returns_paginated(db_session):
    _override(db_session)
    for i in range(5):
        _seed(db_session, title=f"L{i}", price_eur=100000 + i * 10000)
    client = TestClient(app)
    r = client.get("/api/listings", params={"limit": 3})
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 3
    assert body["total"] == 5


def test_listings_filter_by_price(db_session):
    _override(db_session)
    _seed(db_session, price_eur=100000)
    _seed(db_session, price_eur=200000)
    client = TestClient(app)
    r = client.get("/api/listings", params={"price_min": 150000})
    assert r.status_code == 200
    assert len(r.json()["items"]) == 1


def test_listings_detail_includes_sources_and_images(db_session):
    _override(db_session)
    listing = _seed(db_session)
    db_session.add(ListingSource(
        listing_id=listing.id, source_site=SourceSite.NJUSKALO,
        source_url="https://example.com/x", source_listing_id="x",
        raw_data={}, first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    ))
    db_session.add(Image(
        listing_id=listing.id, source_url="https://example.com/img.jpg",
        local_path="data/images/x/1.jpg", sequence=1, downloaded_at=datetime.now(UTC),
    ))
    db_session.add(PriceHistory(
        listing_id=listing.id, price_eur=185000, observed_at=datetime.now(UTC),
    ))
    db_session.commit()
    client = TestClient(app)
    r = client.get(f"/api/listings/{listing.id}")
    assert r.status_code == 200
    body = r.json()
    assert len(body["sources"]) == 1
    assert len(body["images"]) == 1
    assert len(body["price_history"]) == 1


def test_price_drop_detected(db_session):
    _override(db_session)
    listing = _seed(db_session, price_eur=180000,
                    first_seen_at=datetime(2026, 4, 25, tzinfo=UTC))
    # historical higher price
    db_session.add(PriceHistory(
        listing_id=listing.id, price_eur=200000,
        observed_at=datetime(2026, 4, 26, tzinfo=UTC),
    ))
    db_session.commit()
    client = TestClient(app)
    r = client.get("/api/listings")
    items = r.json()["items"]
    assert items[0]["price_drop_eur"] == 20000
