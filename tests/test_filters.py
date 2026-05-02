from datetime import UTC, datetime, timedelta

from dashboard.api.filters import apply_filter
from shared.db import Listing as DbListing
from shared.db import UserAction
from shared.schema import (
    Amenity,
    Condition,
    EnergyClass,
    Filter,
    Heating,
    ListedBy,
    PropertyType,
)


def _seed(db_session, **overrides) -> DbListing:
    base = {
        "title": "x", "price_eur": 185000, "area_m2": 65.0, "rooms": 2.5,
        "property_type": PropertyType.APARTMENT,
        "municipality": "Rijeka", "neighborhood": "Trsat",
        "condition": Condition.GOOD,
        "energy_class": EnergyClass.C,
        "heating": Heating.CENTRAL,
        "amenities": [Amenity.BALCONY.value, Amenity.SEA_VIEW.value],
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


def test_price_min_max(db_session):
    _seed(db_session, price_eur=100000)
    _seed(db_session, price_eur=200000)
    _seed(db_session, price_eur=300000)
    q = apply_filter(db_session, Filter(price_min=150000, price_max=250000))
    assert q.count() == 1


def test_municipalities(db_session):
    _seed(db_session, municipality="Rijeka")
    _seed(db_session, municipality="Opatija")
    q = apply_filter(db_session, Filter(municipalities=["Rijeka"]))
    assert q.count() == 1


def test_amenities_and(db_session):
    _seed(db_session, amenities=[Amenity.BALCONY.value])
    _seed(db_session, amenities=[Amenity.BALCONY.value, Amenity.SEA_VIEW.value])
    q = apply_filter(
        db_session,
        Filter(amenities_required=[Amenity.BALCONY, Amenity.SEA_VIEW], amenities_mode="AND"),
    )
    assert q.count() == 1


def test_amenities_or(db_session):
    _seed(db_session, amenities=[Amenity.BALCONY.value])
    _seed(db_session, amenities=[Amenity.SEA_VIEW.value])
    _seed(db_session, amenities=[])
    q = apply_filter(
        db_session,
        Filter(amenities_required=[Amenity.BALCONY, Amenity.SEA_VIEW], amenities_mode="OR"),
    )
    assert q.count() == 2


def test_exclude_keywords(db_session):
    _seed(db_session, title="Stan Trsat")
    _seed(db_session, title="Stan za adaptaciju")
    q = apply_filter(db_session, Filter(exclude_keywords=["adaptaciju"]))
    assert q.count() == 1


def test_only_unseen_filters_seen_listings(db_session):
    seen = _seed(db_session, title="seen one")
    db_session.add(UserAction(listing_id=seen.id, is_seen=True))
    _seed(db_session, title="unseen one")
    db_session.commit()
    q = apply_filter(db_session, Filter(only_unseen=True))
    titles = [r.title for r in q.all()]
    assert "unseen one" in titles
    assert "seen one" not in titles


def test_excludes_rejected_by_default(db_session):
    rejected = _seed(db_session, title="rejected")
    db_session.add(UserAction(listing_id=rejected.id, is_rejected=True))
    _seed(db_session, title="kept")
    db_session.commit()
    q = apply_filter(db_session, Filter())
    titles = [r.title for r in q.all()]
    assert "kept" in titles
    assert "rejected" not in titles


def test_rijeka_priority_default_sort(db_session):
    _seed(db_session, municipality="Opatija", first_seen_at=datetime.now(UTC))
    _seed(db_session, municipality="Rijeka", first_seen_at=datetime.now(UTC) - timedelta(days=1))
    q = apply_filter(db_session, Filter())
    rows = q.all()
    assert rows[0].municipality == "Rijeka"
