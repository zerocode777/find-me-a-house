from datetime import UTC, datetime

from fastapi.testclient import TestClient

from dashboard.api.main import app, get_session
from shared.db import Listing as DbListing
from shared.db import UserAction
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
)


def _override(db_session):
    def _g():
        yield db_session
    app.dependency_overrides[get_session] = _g


def _seed(db_session, **overrides) -> DbListing:
    base = {
        "title": "Test Listing",
        "price_eur": 150000,
        "area_m2": 60.0,
        "rooms": 2.0,
        "property_type": PropertyType.APARTMENT,
        "municipality": "Rijeka",
        "neighborhood": "Centar",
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


def test_post_action_creates_favorited(db_session):
    """POST /action with is_favorited=true creates a UserAction row."""
    _override(db_session)
    listing = _seed(db_session)
    client = TestClient(app)

    r = client.post(f"/api/listings/{listing.id}/action", json={"is_favorited": True})

    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["is_favorited"] is True

    action = db_session.get(UserAction, listing.id)
    assert action is not None
    assert action.is_favorited is True


def test_subsequent_action_preserves_existing_fields(db_session):
    """Second POST with is_contacted=true keeps is_favorited from the first call."""
    _override(db_session)
    listing = _seed(db_session)
    client = TestClient(app)

    client.post(f"/api/listings/{listing.id}/action", json={"is_favorited": True})
    r = client.post(f"/api/listings/{listing.id}/action", json={"is_contacted": True})

    assert r.status_code == 200
    body = r.json()
    assert body["is_favorited"] is True
    assert body["is_contacted"] is True


def test_post_action_saves_notes(db_session):
    """POST /action with notes saves the notes field."""
    _override(db_session)
    listing = _seed(db_session)
    client = TestClient(app)

    r = client.post(
        f"/api/listings/{listing.id}/action",
        json={"notes": "called Tuesday"},
    )

    assert r.status_code == 200
    assert r.json()["notes"] == "called Tuesday"

    action = db_session.get(UserAction, listing.id)
    assert action is not None
    assert action.notes == "called Tuesday"


def test_post_seen_marks_is_seen_and_last_viewed_at(db_session):
    """POST /seen sets is_seen=True and populates last_viewed_at."""
    _override(db_session)
    listing = _seed(db_session)
    client = TestClient(app)

    r = client.post(f"/api/listings/{listing.id}/seen")

    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["is_seen"] is True
    assert body["last_viewed_at"] is not None

    action = db_session.get(UserAction, listing.id)
    assert action is not None
    assert action.is_seen is True
    assert action.last_viewed_at is not None


def test_post_seen_idempotent(db_session):
    """POST /seen twice on the same listing does not raise an error."""
    _override(db_session)
    listing = _seed(db_session)
    client = TestClient(app)

    r1 = client.post(f"/api/listings/{listing.id}/seen")
    r2 = client.post(f"/api/listings/{listing.id}/seen")

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["is_seen"] is True
