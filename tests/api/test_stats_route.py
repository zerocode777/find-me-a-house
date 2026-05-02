"""Tests for /api/stats/neighborhoods and /api/scrape-status endpoints."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

import dashboard.api.stats as stats_module
from dashboard.api.main import app, get_session
from dashboard.api.stats import compute_neighborhood_stats
from shared.db import Listing as DbListing
from shared.db import ScrapeRun
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
    ScrapeStatus,
    SourceSite,
)


def _override(db_session):
    def _g():
        yield db_session

    app.dependency_overrides[get_session] = _g


def _seed_listing(db_session, **overrides) -> DbListing:
    base = {
        "title": "Stan Trsat",
        "price_eur": 185000,
        "area_m2": 65.0,
        "rooms": 2.5,
        "property_type": PropertyType.APARTMENT,
        "municipality": "Rijeka",
        "neighborhood": "Trsat",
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


def _seed_scrape_run(db_session, **overrides) -> ScrapeRun:
    base = {
        "source_site": SourceSite.NJUSKALO,
        "started_at": datetime.now(UTC),
        "completed_at": None,
        "status": ScrapeStatus.RUNNING,
        "listings_found": 0,
        "listings_new": 0,
        "error_message": None,
    }
    base.update(overrides)
    run = ScrapeRun(**base)
    db_session.add(run)
    db_session.commit()
    return run


@pytest.fixture(autouse=True)
def clear_cache():
    """Clear the neighborhood stats cache before every test."""
    stats_module._clear_neighborhood_cache()
    yield
    stats_module._clear_neighborhood_cache()


# ---------------------------------------------------------------------------
# Test 1: empty DB returns empty lists
# ---------------------------------------------------------------------------

def test_neighborhoods_empty_db(db_session):
    _override(db_session)
    client = TestClient(app)
    r = client.get("/api/stats/neighborhoods")
    assert r.status_code == 200
    body = r.json()
    assert body == {"kvarts": [], "municipalities": []}


# ---------------------------------------------------------------------------
# Test 2: 3 listings in Rijeka/Trsat → median is the middle value
# ---------------------------------------------------------------------------

def test_neighborhoods_median_of_three(db_session):
    _override(db_session)
    # price_per_m2: 100000/50=2000, 150000/50=3000, 200000/50=4000 → median=3000
    _seed_listing(db_session, price_eur=100_000, area_m2=50.0)
    _seed_listing(db_session, price_eur=150_000, area_m2=50.0)
    _seed_listing(db_session, price_eur=200_000, area_m2=50.0)

    client = TestClient(app)
    r = client.get("/api/stats/neighborhoods")
    assert r.status_code == 200
    body = r.json()

    assert len(body["kvarts"]) == 1
    kvart = body["kvarts"][0]
    assert kvart["name"] == "Trsat"
    assert kvart["count"] == 3
    assert kvart["median_price_per_m2"] == pytest.approx(3000.0)

    assert len(body["municipalities"]) == 1
    muni = body["municipalities"][0]
    assert muni["name"] == "Rijeka"
    assert muni["count"] == 3
    assert muni["median_price_per_m2"] == pytest.approx(3000.0)


# ---------------------------------------------------------------------------
# Test 3: cache is used — 4th listing seeded but response still shows count=3
# ---------------------------------------------------------------------------

def test_neighborhoods_cache_returns_stale_data(db_session):
    _override(db_session)
    _seed_listing(db_session, price_eur=100_000, area_m2=50.0)
    _seed_listing(db_session, price_eur=150_000, area_m2=50.0)
    _seed_listing(db_session, price_eur=200_000, area_m2=50.0)

    client = TestClient(app)
    # First call populates the cache
    r1 = client.get("/api/stats/neighborhoods")
    assert r1.status_code == 200
    assert r1.json()["kvarts"][0]["count"] == 3

    # Seed a 4th listing directly (bypassing the endpoint)
    _seed_listing(db_session, price_eur=300_000, area_m2=50.0)

    # Second call within TTL should return cached result (still count=3)
    r2 = client.get("/api/stats/neighborhoods")
    assert r2.status_code == 200
    assert r2.json()["kvarts"][0]["count"] == 3


# ---------------------------------------------------------------------------
# Test 3b: force=True bypasses cache and returns updated data
# ---------------------------------------------------------------------------

def test_neighborhoods_force_bypasses_cache(db_session):
    _override(db_session)
    _seed_listing(db_session, price_eur=100_000, area_m2=50.0)
    _seed_listing(db_session, price_eur=150_000, area_m2=50.0)
    _seed_listing(db_session, price_eur=200_000, area_m2=50.0)

    # Warm the cache
    compute_neighborhood_stats(db_session)
    _seed_listing(db_session, price_eur=300_000, area_m2=50.0)

    # force=True should see the 4th listing
    result = compute_neighborhood_stats(db_session, force=True)
    assert result["kvarts"][0]["count"] == 4


# ---------------------------------------------------------------------------
# Test 4: scrape-status reflects newly created ScrapeRun rows
# ---------------------------------------------------------------------------

def test_scrape_status_reflects_runs(db_session):
    _override(db_session)
    now = datetime.now(UTC)

    # One SUCCESS run for njuskalo
    _seed_scrape_run(
        db_session,
        source_site=SourceSite.NJUSKALO,
        started_at=now,
        completed_at=now,
        status=ScrapeStatus.SUCCESS,
        listings_found=12,
        listings_new=3,
    )
    # One RUNNING run for crozilla
    _seed_scrape_run(
        db_session,
        source_site=SourceSite.CROZILLA,
        started_at=now,
        completed_at=None,
        status=ScrapeStatus.RUNNING,
        listings_found=0,
        listings_new=0,
    )

    client = TestClient(app)
    r = client.get("/api/scrape-status")
    assert r.status_code == 200
    body = r.json()

    # by_source: one entry per source
    sources = {entry["source_site"] for entry in body["by_source"]}
    assert "njuskalo" in sources
    assert "crozilla" in sources

    # running: only the RUNNING crozilla run
    assert len(body["running"]) == 1
    assert body["running"][0]["status"] == "running"

    # recent: only completed runs (njuskalo success)
    assert len(body["recent"]) == 1
    assert body["recent"][0]["status"] == "success"
    assert body["recent"][0]["listings_found"] == 12
    assert body["recent"][0]["listings_new"] == 3
