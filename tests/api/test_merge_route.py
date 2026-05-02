"""Tests for POST /api/listings/{id}/merge and /api/listings/{id}/unmerge."""
from __future__ import annotations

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


def _override(db_session) -> None:
    def _g():
        yield db_session

    app.dependency_overrides[get_session] = _g


def _listing(db_session, **overrides) -> DbListing:
    base: dict[str, object] = {
        "title": "Test Listing",
        "price_eur": 150000,
        "area_m2": 60.0,
        "rooms": 2.0,
        "property_type": PropertyType.APARTMENT,
        "municipality": "Rijeka",
        "condition": Condition.GOOD,
        "energy_class": EnergyClass.C,
        "heating": Heating.CENTRAL,
        "amenities": [],
        "listed_by": ListedBy.AGENCY,
        "first_seen_at": datetime.now(UTC),
        "last_seen_at": datetime.now(UTC),
        "status": "active",
    }
    base.update(overrides)
    listing = DbListing(**base)
    db_session.add(listing)
    db_session.commit()
    return listing


def _source(db_session, listing_id: str, url: str = "https://example.com/a") -> ListingSource:
    src = ListingSource(
        listing_id=listing_id,
        source_site=SourceSite.NJUSKALO,
        source_url=url,
        source_listing_id="x1",
        raw_data={},
        first_seen_at=datetime.now(UTC),
        last_seen_at=datetime.now(UTC),
    )
    db_session.add(src)
    db_session.commit()
    return src


# ---------------------------------------------------------------------------
# Merge tests
# ---------------------------------------------------------------------------


def test_merge_moves_sources_and_deletes_other(db_session) -> None:
    _override(db_session)
    target = _listing(db_session, title="Target")
    other = _listing(db_session, title="Other")
    src = _source(db_session, other.id, url="https://example.com/other")
    db_session.add(Image(
        listing_id=other.id,
        source_url="https://example.com/img.jpg",
        local_path="data/images/x/1.jpg",
        sequence=1,
        downloaded_at=datetime.now(UTC),
    ))
    db_session.add(PriceHistory(
        listing_id=other.id, price_eur=150000, observed_at=datetime.now(UTC),
    ))
    db_session.commit()

    client = TestClient(app)
    r = client.post(f"/api/listings/{target.id}/merge", json={"other_id": other.id})

    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["moved_sources"] == 1
    assert body["moved_images"] == 1
    assert body["moved_price_history"] == 1

    # other Listing should be gone
    db_session.expire_all()
    assert db_session.get(DbListing, other.id) is None

    # source should now belong to target
    db_session.expire_all()
    moved_src = db_session.get(ListingSource, src.id)
    assert moved_src is not None
    assert moved_src.listing_id == target.id


def test_merge_self_returns_400(db_session) -> None:
    _override(db_session)
    listing = _listing(db_session)
    client = TestClient(app)
    r = client.post(f"/api/listings/{listing.id}/merge", json={"other_id": listing.id})
    assert r.status_code == 400


def test_merge_nonexistent_other_returns_404(db_session) -> None:
    _override(db_session)
    listing = _listing(db_session)
    client = TestClient(app)
    r = client.post(
        f"/api/listings/{listing.id}/merge",
        json={"other_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert r.status_code == 404


# ---------------------------------------------------------------------------
# Unmerge tests
# ---------------------------------------------------------------------------


def test_unmerge_creates_new_listing_and_reparents_source(db_session) -> None:
    _override(db_session)
    listing = _listing(db_session)
    src = _source(db_session, listing.id, url="https://example.com/b")
    original_id = listing.id

    client = TestClient(app)
    r = client.post(
        f"/api/listings/{listing.id}/unmerge",
        json={"listing_source_id": src.id},
    )

    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    new_id = body["new_listing_id"]
    assert new_id != original_id

    db_session.expire_all()

    # new Listing must exist
    new_listing = db_session.get(DbListing, new_id)
    assert new_listing is not None
    assert new_listing.title == listing.title

    # source must now belong to the new Listing
    refreshed_src = db_session.get(ListingSource, src.id)
    assert refreshed_src is not None
    assert refreshed_src.listing_id == new_id

    # original Listing must still exist
    assert db_session.get(DbListing, original_id) is not None


def test_unmerge_nonexistent_source_returns_404(db_session) -> None:
    _override(db_session)
    listing = _listing(db_session)
    client = TestClient(app)
    r = client.post(
        f"/api/listings/{listing.id}/unmerge",
        json={"listing_source_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert r.status_code == 404
