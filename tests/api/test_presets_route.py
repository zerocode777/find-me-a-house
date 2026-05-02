"""Tests for GET/POST/PUT/DELETE /api/filters (FilterPreset CRUD)."""
from fastapi.testclient import TestClient

from dashboard.api.main import app, get_session

_EMPTY_FILTER = {
    "property_types": [],
    "price_min": None,
    "price_max": None,
    "area_min": None,
    "area_max": None,
    "lot_min": None,
    "lot_max": None,
    "rooms_min": None,
    "rooms_max": None,
    "bedrooms_min": None,
    "bedrooms_max": None,
    "municipalities": [],
    "neighborhoods": [],
    "year_built_min": None,
    "year_built_max": None,
    "conditions": [],
    "floor_min": None,
    "floor_max": None,
    "energy_classes": [],
    "heatings": [],
    "amenities_required": [],
    "amenities_mode": "AND",
    "posted_within_days": None,
    "price_per_m2_min": None,
    "price_per_m2_max": None,
    "listed_by": [],
    "exclude_keywords": [],
    "include_rejected": False,
    "only_favorited": False,
    "only_unseen": False,
}


def _override(db_session):
    def _g():
        yield db_session

    app.dependency_overrides[get_session] = _g


def test_get_filters_empty_db_creates_default(db_session):
    """GET /filters on an empty DB auto-creates and returns the Default preset."""
    _override(db_session)
    client = TestClient(app)
    r = client.get("/api/filters")
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 1
    assert items[0]["name"] == "Default"
    assert "id" in items[0]
    assert "created_at" in items[0]
    assert items[0]["filter_json"] == _EMPTY_FILTER


def test_post_filters_creates_preset_and_appears_in_list(db_session):
    """POST /filters creates a new preset; subsequent GET returns it."""
    _override(db_session)
    client = TestClient(app)
    payload = {"name": "My Search", "filter_json": _EMPTY_FILTER | {"price_max": 200000}}
    r = client.post("/api/filters", json=payload)
    assert r.status_code == 201
    created = r.json()
    assert created["name"] == "My Search"
    assert created["filter_json"]["price_max"] == 200000
    assert "id" in created

    r_list = client.get("/api/filters")
    assert r_list.status_code == 200
    names = [p["name"] for p in r_list.json()]
    assert "My Search" in names
    assert "Default" in names


def test_put_filters_updates_name(db_session):
    """PUT /filters/{id} updates the name field of a preset."""
    _override(db_session)
    client = TestClient(app)
    r = client.post("/api/filters", json={"name": "Old Name", "filter_json": _EMPTY_FILTER})
    assert r.status_code == 201
    preset_id = r.json()["id"]

    r_update = client.put(f"/api/filters/{preset_id}", json={"name": "New Name"})
    assert r_update.status_code == 200
    assert r_update.json()["name"] == "New Name"


def test_delete_filters_removes_non_default_preset(db_session):
    """DELETE /filters/{id} on a non-Default preset succeeds and removes it."""
    _override(db_session)
    client = TestClient(app)
    r = client.post("/api/filters", json={"name": "Temporary", "filter_json": _EMPTY_FILTER})
    assert r.status_code == 201
    preset_id = r.json()["id"]

    r_del = client.delete(f"/api/filters/{preset_id}")
    assert r_del.status_code == 204

    r_list = client.get("/api/filters")
    ids = [p["id"] for p in r_list.json()]
    assert preset_id not in ids


def test_delete_filters_default_returns_400(db_session):
    """DELETE /filters/{id} on the Default preset returns 400."""
    _override(db_session)
    client = TestClient(app)
    r_list = client.get("/api/filters")
    assert r_list.status_code == 200
    default = next(p for p in r_list.json() if p["name"] == "Default")
    default_id = default["id"]

    r_del = client.delete(f"/api/filters/{default_id}")
    assert r_del.status_code == 400
