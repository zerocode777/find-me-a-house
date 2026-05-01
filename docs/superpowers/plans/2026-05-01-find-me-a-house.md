# find-me-a-house Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a personal real estate aggregation tool that scrapes nine Croatian sources daily, normalizes & deduplicates listings, and surfaces matches for Rijeka & Primorsko-goranska županija through a local web dashboard at `localhost:4567`.

**Architecture:** Two decoupled Python processes sharing one SQLite database. **Scraper** runs as a Windows Scheduled Task (daily 08:00) and exposes a tiny HTTP server on `localhost:4568` for on-demand refreshes. **Dashboard** is FastAPI + React on `localhost:4567`. Per-source adapter pattern with a common `RawListing` schema; soft-dedup via fingerprint matching.

**Tech Stack:** Python 3.12+ (uv), httpx, BeautifulSoup4, Playwright, SQLAlchemy 2.x, Pydantic v2, FastAPI, SQLite, Pillow, pytest, ruff, pyright. Frontend: TypeScript, React 18, Vite, Leaflet, OpenStreetMap.

**Spec:** [`docs/superpowers/specs/2026-05-01-find-me-a-house-design.md`](../specs/2026-05-01-find-me-a-house-design.md)

---

## File Structure

This plan creates the following directory tree (every file produced by some task below):

```
find-me-a-house/
├── pyproject.toml                     # Task 1
├── .env.example                       # Task 1
├── README.md                          # Task 45
├── data/                              # Task 1 (creates dirs)
├── shared/
│   ├── __init__.py
│   ├── schema.py                      # Task 2 — Pydantic models
│   └── db.py                          # Task 3 — SQLAlchemy engine + models
├── scraper/
│   ├── __init__.py
│   ├── main.py                        # Task 13 — CLI entrypoint
│   ├── server.py                      # Task 12 — refresh endpoint
│   ├── http_client.py                 # Task 5
│   ├── normalize.py                   # Task 8
│   ├── dedup.py                       # Task 9
│   ├── images.py                      # Task 10
│   ├── pipeline.py                    # Task 11
│   ├── sources/
│   │   ├── __init__.py
│   │   ├── base.py                    # Task 6 — SourceAdapter ABC
│   │   ├── njuskalo.py                # Task 7
│   │   ├── index_oglasi.py            # Task 15
│   │   ├── crozilla.py                # Task 16
│   │   ├── plavi_oglasnik.py          # Task 17
│   │   ├── burza.py                   # Task 18
│   │   ├── nekretnine_hr.py           # Task 19
│   │   ├── spatium.py                 # Task 20
│   │   ├── dux.py                     # Task 21
│   │   └── dogma.py                   # Task 22
│   └── reference/
│       ├── kvarts.yaml                # Task 4
│       ├── municipalities.yaml        # Task 4
│       ├── synonyms.yaml              # Task 4
│       └── user_agents.txt            # Task 4
├── dashboard/
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py                    # Task 23 — FastAPI app
│   │   ├── filters.py                 # Task 24 — filter JSON → SQL
│   │   ├── stats.py                   # Task 28
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── listings.py            # Task 25
│   │       ├── actions.py             # Task 26
│   │       ├── presets.py             # Task 27
│   │       ├── stats.py               # Task 28
│   │       ├── scrape.py              # Task 29
│   │       ├── images.py              # Task 30
│   │       └── merge.py               # Task 31
│   └── web/
│       ├── package.json               # Task 32
│       ├── vite.config.ts             # Task 32
│       ├── tsconfig.json              # Task 32
│       ├── index.html                 # Task 32
│       └── src/
│           ├── main.tsx               # Task 32
│           ├── App.tsx                # Task 32
│           ├── api.ts                 # Task 33
│           ├── types.ts               # Task 33
│           ├── components/
│           │   ├── FilterSidebar.tsx  # Task 34
│           │   ├── ListingCard.tsx    # Task 35
│           │   ├── ListingGrid.tsx    # Task 35
│           │   ├── DetailModal.tsx    # Task 36
│           │   ├── MapView.tsx        # Task 37
│           │   ├── PresetDropdown.tsx # Task 38
│           │   ├── RefreshButton.tsx  # Task 39
│           │   └── NeighborhoodStats.tsx # Task 40
│           └── styles/
├── scripts/
│   ├── install_task.ps1               # Task 14
│   ├── uninstall_task.ps1             # Task 14
│   ├── start_dashboard.ps1            # Task 44
│   └── backup.ps1                     # Task 43
└── tests/
    ├── __init__.py
    ├── conftest.py                    # Task 3 — DB fixtures
    ├── test_schema.py                 # Task 2
    ├── test_db.py                     # Task 3
    ├── test_http_client.py            # Task 5
    ├── test_normalize.py              # Task 8
    ├── test_dedup.py                  # Task 9
    ├── test_images.py                 # Task 10
    ├── test_pipeline.py               # Task 11
    ├── test_filters.py                # Task 24
    ├── api/
    │   ├── test_listings_route.py     # Task 25
    │   ├── test_actions_route.py      # Task 26
    │   ├── test_presets_route.py      # Task 27
    │   ├── test_stats_route.py        # Task 28
    │   ├── test_scrape_route.py       # Task 29
    │   └── test_merge_route.py        # Task 31
    ├── sources/
    │   ├── test_njuskalo.py           # Task 7
    │   ├── test_index_oglasi.py       # Task 15
    │   ├── test_crozilla.py           # Task 16
    │   ├── test_plavi_oglasnik.py     # Task 17
    │   ├── test_burza.py              # Task 18
    │   ├── test_nekretnine_hr.py      # Task 19
    │   ├── test_spatium.py            # Task 20
    │   ├── test_dux.py                # Task 21
    │   └── test_dogma.py              # Task 22
    └── fixtures/
        └── <site>/
            ├── search_page.html       # captured search-results page
            └── listing_page.html      # captured single-listing page
```

## Phase Overview

| Phase | Tasks | Outcome |
|---|---|---|
| 1 — Foundation | 1–4 | Project scaffolded, Pydantic + DB schema, reference data |
| 2 — Scraper core | 5–14 | Working CLI scraper (Njuškalo only) writing to SQLite + Windows Task Scheduler entry |
| 3 — Remaining adapters | 15–22 | All 9 sources scraping (parallelizable) |
| 4 — Dashboard backend | 23–31 | All API endpoints with tests |
| 5 — Dashboard frontend | 32–41 | React UI fully functional |
| 6 — Operations & polish | 42–45 | Logging, backup, launcher, README |

**Verification gate after each phase**: run `ruff check . && pyright && pytest tests/ -v`. All must pass before next phase.

---

## Phase 1 — Foundation

### Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `.env.example`
- Create: `data/.gitkeep` (preserve directory)
- Create: `shared/__init__.py`
- Create: `scraper/__init__.py`
- Create: `scraper/sources/__init__.py`
- Create: `dashboard/__init__.py`
- Create: `dashboard/api/__init__.py`
- Create: `dashboard/api/routes/__init__.py`
- Create: `tests/__init__.py`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "find-me-a-house"
version = "0.1.0"
description = "Personal real estate aggregator for Rijeka & Primorsko-goranska zupanija"
requires-python = ">=3.12"
dependencies = [
    "httpx>=0.27",
    "beautifulsoup4>=4.12",
    "lxml>=5.2",
    "playwright>=1.45",
    "pydantic>=2.7",
    "sqlalchemy>=2.0",
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "pillow>=10.4",
    "pyyaml>=6.0",
    "python-dotenv>=1.0",
    "tenacity>=9.0",
    "structlog>=24.4",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "pytest-httpx>=0.30",
    "ruff>=0.6",
    "pyright>=1.1.380",
]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "N", "UP", "B", "C4", "SIM", "RUF"]
ignore = ["E501"]

[tool.pyright]
include = ["shared", "scraper", "dashboard", "tests"]
typeCheckingMode = "standard"
pythonVersion = "3.12"

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Create `.env.example`**

```
DASHBOARD_PORT=4567
SCRAPER_REFRESH_PORT=4568
DATABASE_PATH=data/findmeahouse.db
IMAGES_DIR=data/images
LOGS_DIR=data/logs
GEOCODE_CACHE_PATH=data/geocode_cache.json
SCRAPE_TIME_OF_DAY=08:00
LOG_LEVEL=INFO
```

- [ ] **Step 3: Create empty `__init__.py` files and `data/.gitkeep`**

All listed paths above. Each `__init__.py` is empty.

- [ ] **Step 4: Run `uv sync` to create venv and install deps**

```powershell
uv sync --extra dev
```

Expected: `.venv/` created, lock file written.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml .env.example data/.gitkeep shared/__init__.py scraper/__init__.py scraper/sources/__init__.py dashboard/__init__.py dashboard/api/__init__.py dashboard/api/routes/__init__.py tests/__init__.py uv.lock
git commit -m "chore: scaffold project structure and dependencies"
```

---

### Task 2: Shared Pydantic schemas

**Files:**
- Create: `shared/schema.py`
- Create: `tests/test_schema.py`

These are the canonical models used everywhere — `RawListing` (adapter output), `Listing` (normalized DB-ready), `Filter` (dashboard query model), enums for property type, condition, energy class, heating, listed_by, source_site, amenity.

- [ ] **Step 1: Write failing tests in `tests/test_schema.py`**

```python
import pytest
from datetime import datetime, UTC
from pydantic import ValidationError
from shared.schema import (
    RawListing, Listing, Filter,
    PropertyType, Condition, EnergyClass, Heating, ListedBy, SourceSite, Amenity,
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
        municipality="Rijeka",
        raw_data={"any": "json"},
    )
    assert raw.source_site == SourceSite.NJUSKALO
    assert raw.price_eur == 185000


def test_raw_listing_url_required():
    with pytest.raises(ValidationError):
        RawListing(
            source_site=SourceSite.NJUSKALO,
            source_listing_id="x",
            title="x",
            raw_data={},
        )  # missing source_url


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
```

- [ ] **Step 2: Run tests — must FAIL (module doesn't exist)**

```powershell
.venv\Scripts\pytest tests/test_schema.py -v
```

Expected: `ModuleNotFoundError: No module named 'shared.schema'`

- [ ] **Step 3: Implement `shared/schema.py`**

```python
"""Pydantic schemas shared between scraper and dashboard."""
from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceSite(StrEnum):
    NJUSKALO = "njuskalo"
    INDEX_OGLASI = "index_oglasi"
    CROZILLA = "crozilla"
    PLAVI_OGLASNIK = "plavi_oglasnik"
    BURZA = "burza"
    NEKRETNINE_HR = "nekretnine_hr"
    SPATIUM = "spatium"
    DUX = "dux"
    DOGMA = "dogma"


class PropertyType(StrEnum):
    APARTMENT = "apartment"
    HOUSE = "house"
    STUDIO = "studio"
    LAND = "land"
    COMMERCIAL = "commercial"
    VACATION_HOME = "vacation_home"


class Condition(StrEnum):
    NEW_BUILD = "new_build"
    RENOVATED = "renovated"
    GOOD = "good"
    NEEDS_RENOVATION = "needs_renovation"
    UNKNOWN = "unknown"


class EnergyClass(StrEnum):
    A_PLUS = "A+"
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    UNKNOWN = "unknown"


class Heating(StrEnum):
    CENTRAL = "central"
    GAS = "gas"
    ELECTRIC = "electric"
    ETAZNO = "etazno"
    HEAT_PUMP = "heat_pump"
    NONE = "none"
    UNKNOWN = "unknown"


class ListedBy(StrEnum):
    PRIVATE = "private"
    AGENCY = "agency"
    UNKNOWN = "unknown"


class Amenity(StrEnum):
    SEA_VIEW = "sea_view"
    BALCONY = "balcony"
    TERRACE = "terrace"
    GARDEN = "garden"
    PARKING = "parking"
    GARAGE = "garage"
    ELEVATOR = "elevator"
    AC = "ac"
    POOL = "pool"


class ScrapeStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


# ---------- Adapter output (pre-normalization) ----------

class RawListing(BaseModel):
    """Output of a SourceAdapter.parse() call. Verbatim per-site fields."""
    model_config = ConfigDict(extra="forbid")

    source_site: SourceSite
    source_url: str
    source_listing_id: str
    title: str
    description: str | None = None
    price_eur: int | None = None
    price_hrk: int | None = None  # rare legacy
    area_m2: float | None = None
    lot_m2: float | None = None
    rooms_text: str | None = None  # raw e.g. "2-soban", "2 + 1"
    bedrooms: int | None = None
    property_type_text: str | None = None
    municipality_text: str | None = None
    neighborhood_text: str | None = None
    address_text: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    year_built: int | None = None
    condition_text: str | None = None
    floor_text: str | None = None
    total_floors: int | None = None
    energy_class_text: str | None = None
    heating_text: str | None = None
    amenities_text: list[str] = Field(default_factory=list)
    listed_by_text: str | None = None
    agency_name: str | None = None
    image_urls: list[str] = Field(default_factory=list)
    raw_data: dict[str, Any]


# ---------- Canonical normalized listing ----------

class Listing(BaseModel):
    """Normalized canonical listing — what lives in the listing table."""
    model_config = ConfigDict(extra="forbid")

    id: str | None = None  # UUID, set by DB layer
    title: str
    description: str | None = None
    price_eur: int
    area_m2: float
    lot_m2: float | None = None
    rooms: float
    bedrooms: int | None = None
    property_type: PropertyType
    municipality: str
    neighborhood: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    year_built: int | None = None
    condition: Condition = Condition.UNKNOWN
    floor: int | None = None  # -2 basement, -1 high ground, 0 ground, 1+
    total_floors: int | None = None
    is_attic: bool = False
    energy_class: EnergyClass = EnergyClass.UNKNOWN
    heating: Heating = Heating.UNKNOWN
    amenities: list[Amenity] = Field(default_factory=list)
    listed_by: ListedBy = ListedBy.UNKNOWN
    agency_name: str | None = None
    first_seen_at: datetime
    last_seen_at: datetime
    status: str = "active"


# ---------- Dashboard filter query model ----------

class Filter(BaseModel):
    """JSON query model used by GET /api/listings."""
    model_config = ConfigDict(extra="forbid")

    # property
    property_types: list[PropertyType] = Field(default_factory=list)
    price_min: int | None = None
    price_max: int | None = None
    area_min: float | None = None
    area_max: float | None = None
    lot_min: float | None = None
    lot_max: float | None = None
    rooms_min: float | None = None
    rooms_max: float | None = None
    bedrooms_min: int | None = None
    bedrooms_max: int | None = None
    # location
    municipalities: list[str] = Field(default_factory=list)
    neighborhoods: list[str] = Field(default_factory=list)
    # building & condition
    year_built_min: int | None = None
    year_built_max: int | None = None
    conditions: list[Condition] = Field(default_factory=list)
    floor_min: int | None = None
    floor_max: int | None = None
    energy_classes: list[EnergyClass] = Field(default_factory=list)
    heatings: list[Heating] = Field(default_factory=list)
    # amenities (multi-select; mode AND or OR)
    amenities_required: list[Amenity] = Field(default_factory=list)
    amenities_mode: str = "AND"  # "AND" | "OR"
    # meta
    posted_within_days: int | None = None
    price_per_m2_min: float | None = None
    price_per_m2_max: float | None = None
    listed_by: list[ListedBy] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    # workflow
    include_rejected: bool = False
    only_favorited: bool = False
    only_unseen: bool = False

    @model_validator(mode="after")
    def _validate_min_max(self) -> "Filter":
        pairs = [
            ("price_min", self.price_min, "price_max", self.price_max),
            ("area_min", self.area_min, "area_max", self.area_max),
            ("lot_min", self.lot_min, "lot_max", self.lot_max),
            ("rooms_min", self.rooms_min, "rooms_max", self.rooms_max),
            ("bedrooms_min", self.bedrooms_min, "bedrooms_max", self.bedrooms_max),
            ("year_built_min", self.year_built_min, "year_built_max", self.year_built_max),
            ("floor_min", self.floor_min, "floor_max", self.floor_max),
            ("price_per_m2_min", self.price_per_m2_min, "price_per_m2_max", self.price_per_m2_max),
        ]
        for lo_name, lo, hi_name, hi in pairs:
            if lo is not None and hi is not None and lo > hi:
                raise ValueError(f"{lo_name} ({lo}) > {hi_name} ({hi})")
        if self.amenities_mode not in ("AND", "OR"):
            raise ValueError("amenities_mode must be 'AND' or 'OR'")
        return self
```

- [ ] **Step 4: Run tests — must PASS**

```powershell
.venv\Scripts\pytest tests/test_schema.py -v
```

Expected: 5 passed.

- [ ] **Step 5: Verify lint + types**

```powershell
.venv\Scripts\ruff check shared/ tests/test_schema.py
.venv\Scripts\pyright shared/schema.py
```

Expected: no issues.

- [ ] **Step 6: Commit**

```bash
git add shared/schema.py tests/test_schema.py
git commit -m "feat(schema): add Pydantic models for RawListing, Listing, Filter"
```

---

### Task 3: SQLAlchemy DB models + engine

**Files:**
- Create: `shared/db.py`
- Create: `tests/conftest.py`
- Create: `tests/test_db.py`

Mirror the §6 schema from the spec into SQLAlchemy 2.x declarative models. Provide `get_engine()` and `init_db()` helpers. `conftest.py` provides an in-memory SQLite session fixture used by every later test.

- [ ] **Step 1: Write failing tests in `tests/test_db.py`**

```python
import uuid
from datetime import datetime, UTC, timedelta

from shared.db import (
    Listing as DbListing, ListingSource, PriceHistory, Image,
    UserAction, FilterPreset, ScrapeRun, init_db,
)
from shared.schema import (
    SourceSite, PropertyType, Condition, EnergyClass, Heating, ListedBy, Amenity, ScrapeStatus,
)


def test_init_db_creates_all_tables(tmp_path):
    db_path = tmp_path / "test.db"
    engine = init_db(f"sqlite:///{db_path}")
    insp = engine.dialect.get_table_names(engine.connect())
    expected = {"listing", "listing_source", "price_history", "image",
                "user_action", "filter_preset", "scrape_run"}
    assert expected.issubset(set(insp))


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
    import sqlalchemy.exc
    import pytest
    with pytest.raises(sqlalchemy.exc.IntegrityError):
        db_session.commit()
```

- [ ] **Step 2: Write `tests/conftest.py`**

```python
import pytest
from sqlalchemy.orm import sessionmaker
from shared.db import init_db


@pytest.fixture
def db_session():
    engine = init_db("sqlite:///:memory:")
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
```

- [ ] **Step 3: Run tests — must FAIL**

```powershell
.venv\Scripts\pytest tests/test_db.py -v
```

Expected: ImportError on `shared.db`.

- [ ] **Step 4: Implement `shared/db.py`**

```python
"""SQLAlchemy declarative models + engine setup."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean, DateTime, Float, Integer, JSON, String, Text,
    UniqueConstraint, create_engine, ForeignKey,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from shared.schema import (
    Condition, EnergyClass, Heating, ListedBy, PropertyType, ScrapeStatus, SourceSite,
)


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


class Listing(Base):
    __tablename__ = "listing"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_eur: Mapped[int] = mapped_column(Integer, index=True)
    area_m2: Mapped[float] = mapped_column(Float, index=True)
    lot_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rooms: Mapped[float] = mapped_column(Float, index=True)
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    property_type: Mapped[PropertyType] = mapped_column(String(20), index=True)
    municipality: Mapped[str] = mapped_column(String(100), index=True)
    neighborhood: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    year_built: Mapped[int | None] = mapped_column(Integer, nullable=True)
    condition: Mapped[Condition] = mapped_column(String(20))
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_floors: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_attic: Mapped[bool] = mapped_column(Boolean, default=False)
    energy_class: Mapped[EnergyClass] = mapped_column(String(10))
    heating: Mapped[Heating] = mapped_column(String(20))
    amenities: Mapped[list[str]] = mapped_column(JSON, default=list)
    listed_by: Mapped[ListedBy] = mapped_column(String(20))
    agency_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)

    sources: Mapped[list["ListingSource"]] = relationship(back_populates="listing", cascade="all, delete-orphan")
    images: Mapped[list["Image"]] = relationship(back_populates="listing", cascade="all, delete-orphan")
    price_history: Mapped[list["PriceHistory"]] = relationship(back_populates="listing", cascade="all, delete-orphan")


class ListingSource(Base):
    __tablename__ = "listing_source"
    __table_args__ = (UniqueConstraint("source_url", name="uq_listing_source_url"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), index=True)
    source_site: Mapped[SourceSite] = mapped_column(String(30), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    source_listing_id: Mapped[str] = mapped_column(String(100))
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime)

    listing: Mapped[Listing] = relationship(back_populates="sources")


class PriceHistory(Base):
    __tablename__ = "price_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), index=True)
    price_eur: Mapped[int] = mapped_column(Integer)
    observed_at: Mapped[datetime] = mapped_column(DateTime)

    listing: Mapped[Listing] = relationship(back_populates="price_history")


class Image(Base):
    __tablename__ = "image"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    local_path: Mapped[str] = mapped_column(Text)
    sequence: Mapped[int] = mapped_column(Integer)
    downloaded_at: Mapped[datetime] = mapped_column(DateTime)

    listing: Mapped[Listing] = relationship(back_populates="images")


class UserAction(Base):
    __tablename__ = "user_action"

    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), primary_key=True)
    is_favorited: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_contacted: Mapped[bool] = mapped_column(Boolean, default=False)
    is_rejected: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_seen: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FilterPreset(Base):
    __tablename__ = "filter_preset"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    filter_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class ScrapeRun(Base):
    __tablename__ = "scrape_run"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_site: Mapped[SourceSite] = mapped_column(String(30), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[ScrapeStatus] = mapped_column(String(20), index=True)
    listings_found: Mapped[int] = mapped_column(Integer, default=0)
    listings_new: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


def init_db(url: str) -> Engine:
    engine = create_engine(url, future=True)
    Base.metadata.create_all(engine)
    return engine


def make_engine(url: str) -> Engine:
    return create_engine(url, future=True)
```

- [ ] **Step 5: Run tests — must PASS**

```powershell
.venv\Scripts\pytest tests/test_db.py -v
```

Expected: 3 passed.

- [ ] **Step 6: Run lint + types**

```powershell
.venv\Scripts\ruff check shared/ tests/
.venv\Scripts\pyright shared/db.py
```

- [ ] **Step 7: Commit**

```bash
git add shared/db.py tests/conftest.py tests/test_db.py
git commit -m "feat(db): add SQLAlchemy models for all 7 tables"
```

---

### Task 4: Reference data files

**Files:**
- Create: `scraper/reference/kvarts.yaml`
- Create: `scraper/reference/municipalities.yaml`
- Create: `scraper/reference/synonyms.yaml`
- Create: `scraper/reference/user_agents.txt`

These drive normalization and adapter URL building. Curated lists.

- [ ] **Step 1: Create `scraper/reference/kvarts.yaml`** (Rijeka neighborhoods)

```yaml
# Curated Rijeka kvarts. Used by normalizer to canonicalize neighborhood names.
# Each entry: canonical_name -> list of aliases (case-insensitive substring match)
canonical:
  Centar: [centar, center, centra, centru, gradska luka]
  Trsat: [trsat, trsata, trsatu]
  Kantrida: [kantrida, kantride]
  Zamet: [zamet, zameta, zametu]
  Pećine: [pećine, pecine, pecina, pećina]
  Krnjevo: [krnjevo, krnjeva]
  Sušak: [sušak, susak, sušaka]
  Donja Vežica: [donja vežica, donja vezica, vežica, vezica]
  Kozala: [kozala]
  Belveder: [belveder, belvedera]
  Mlaka: [mlaka, mlake]
  Banderovo: [banderovo, banderova]
  Brajda: [brajda, brajde]
  Drenova: [drenova, drenove, drenovi]
  Gornja Vežica: [gornja vežica, gornja vezica]
  Kozala-Brajda: [kozala-brajda]
  Marčeljeva Draga: [marčeljeva draga, marceljeva draga, marčeljevadraga]
  Pehlin: [pehlin, pehlina, pehlinu]
  Podvežica: [podvežica, podvezica]
  Potok: [potok]
  Rastočine: [rastočine, rastocine]
  Srdoči: [srdoči, srdoci]
  Škurinje: [škurinje, skurinje]
  Turnić: [turnić, turnic]
  Vojak: [vojak]
```

- [ ] **Step 2: Create `scraper/reference/municipalities.yaml`** (PGŽ towns)

```yaml
# Primorsko-goranska zupanija municipalities (cities + općine)
priority:
  - Rijeka
others:
  - Opatija
  - Kastav
  - Kraljevica
  - Bakar
  - Crikvenica
  - Novi Vinodolski
  - Vrbovsko
  - Delnice
  - Mali Lošinj
  - Cres
  - Krk
  - Rab
  - Mrkopalj
  - Skrad
  - Ravna Gora
  - Lokve
  - Brod Moravice
  - Fužine
  - Čavle
  - Kostrena
  - Klana
  - Jelenje
  - Matulji
  - Lovran
  - Mošćenička Draga
  - Viškovo
  - Punat
  - Vrbnik
  - Omišalj
  - Malinska-Dubašnica
  - Dobrinj
  - Baška
  - Lopar
  - Cernik (Čavle)
  - Mali Lošinj
  - Vinodolska općina
```

- [ ] **Step 3: Create `scraper/reference/synonyms.yaml`** (heating, condition, etc.)

```yaml
# Croatian → canonical enum mapping. Case-insensitive, longest match wins.

heating:
  central: [centralno, centralno grijanje, etažno + centralno]
  gas: [plinsko, plin, plinsko grijanje]
  electric: [struja, električno, klima uređaj]
  etazno: [etažno, etazno, etažno grijanje]
  heat_pump: [dizalica topline, toplinska pumpa]
  none: [bez grijanja, nema grijanja]

condition:
  new_build: [novogradnja, nova gradnja, novoizgrađeno, u izgradnji]
  renovated: [renovirano, obnovljeno, kompletno renovirano, nedavno renovirano]
  good: [u dobrom stanju, useljivo, redovno održavano]
  needs_renovation: [za adaptaciju, za renovaciju, potreban remont, staro stanje, za uređenje]

property_type:
  apartment: [stan, apartmen, dvosoban, trosoban, jednosoban]
  house: [kuća, kuca, samostojeća kuća, obiteljska kuća, vila]
  studio: [garsonijera, garsoniera, studio]
  land: [zemljište, parcela, građevinsko zemljište]
  commercial: [poslovni prostor, ured, lokal, skladište]
  vacation_home: [apartman za odmor, vikendica]

energy_class:
  "A+": ["a+", "a +"]
  A: ["a"]
  B: ["b"]
  C: ["c"]
  D: ["d"]
  E: ["e"]
  F: ["f"]
  G: ["g"]

floor:
  -2: [suteren]
  -1: [visoko prizemlje, vp]
  0: [prizemlje, pr]
  attic: [potkrovlje, tavan, mansarda]

listed_by:
  agency: [agencija, posredstvom agencije]
  private: [privatno, prodaje vlasnik, vlasnik]

amenity:
  sea_view: [pogled na more, more, morski pogled]
  balcony: [balkon, balkonom]
  terrace: [terasa, terasom]
  garden: [vrt, vrtom, dvorište]
  parking: [parking, parkirno mjesto]
  garage: [garaža, garaze]
  elevator: [lift, dizalo]
  ac: [klima, klima uređaj]
  pool: [bazen, bazenom]
```

- [ ] **Step 4: Create `scraper/reference/user_agents.txt`** (one UA per line)

```
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36
Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:128.0) Gecko/20100101 Firefox/128.0
Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0
Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36
```

- [ ] **Step 5: Commit**

```bash
git add scraper/reference/
git commit -m "feat(reference): add curated kvarts, municipalities, synonyms, user agents"
```

**Phase 1 verification gate**: `ruff check . && pyright && pytest tests/ -v` — all green.

---

## Phase 2 — Scraper Core

### Task 5: Polite HTTP client

**Files:**
- Create: `scraper/http_client.py`
- Create: `tests/test_http_client.py`

Wraps `httpx.AsyncClient` with rate limiting, UA rotation, retry on 429/5xx, per-host throttle. Emits structured logs.

- [ ] **Step 1: Write failing tests**

```python
import asyncio
import time
import pytest
from pytest_httpx import HTTPXMock
from scraper.http_client import PoliteClient


@pytest.mark.asyncio
async def test_get_returns_response(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://example.com/", text="ok")
    client = PoliteClient(min_delay_per_host=0.0, max_delay_per_host=0.0)
    async with client:
        r = await client.get("https://example.com/")
    assert r.status_code == 200
    assert r.text == "ok"


@pytest.mark.asyncio
async def test_per_host_delay_enforced(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://example.com/a", text="a")
    httpx_mock.add_response(url="https://example.com/b", text="b")
    client = PoliteClient(min_delay_per_host=0.2, max_delay_per_host=0.2)
    async with client:
        t0 = time.monotonic()
        await client.get("https://example.com/a")
        await client.get("https://example.com/b")
        elapsed = time.monotonic() - t0
    assert elapsed >= 0.18  # leave 10% slack


@pytest.mark.asyncio
async def test_user_agent_rotation():
    client = PoliteClient(user_agents=["UA1", "UA2"], min_delay_per_host=0.0, max_delay_per_host=0.0)
    seen = {client._pick_user_agent() for _ in range(50)}
    assert seen == {"UA1", "UA2"}


@pytest.mark.asyncio
async def test_retries_on_429(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://example.com/", status_code=429, headers={"Retry-After": "0"})
    httpx_mock.add_response(url="https://example.com/", text="ok")
    client = PoliteClient(min_delay_per_host=0.0, max_delay_per_host=0.0, max_retries=3)
    async with client:
        r = await client.get("https://example.com/")
    assert r.status_code == 200
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `scraper/http_client.py`**

```python
"""Rate-limited, polite HTTP client for scraping."""
from __future__ import annotations

import asyncio
import random
import time
from contextlib import AsyncExitStack
from pathlib import Path
from urllib.parse import urlparse

import httpx
import structlog
from tenacity import (
    AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential,
)

log = structlog.get_logger()

DEFAULT_USER_AGENTS_FILE = Path(__file__).parent / "reference" / "user_agents.txt"


def _load_user_agents() -> list[str]:
    if not DEFAULT_USER_AGENTS_FILE.exists():
        return ["Mozilla/5.0"]
    return [line.strip() for line in DEFAULT_USER_AGENTS_FILE.read_text().splitlines() if line.strip()]


class PoliteClient:
    """Async HTTP client that enforces a per-host delay between requests."""

    def __init__(
        self,
        user_agents: list[str] | None = None,
        min_delay_per_host: float = 2.0,
        max_delay_per_host: float = 4.0,
        max_retries: int = 3,
        timeout: float = 30.0,
    ) -> None:
        self._user_agents = user_agents or _load_user_agents()
        self._min_delay = min_delay_per_host
        self._max_delay = max_delay_per_host
        self._max_retries = max_retries
        self._timeout = timeout
        self._last_request_at: dict[str, float] = {}
        self._stack: AsyncExitStack | None = None
        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> "PoliteClient":
        self._stack = AsyncExitStack()
        self._client = await self._stack.enter_async_context(
            httpx.AsyncClient(timeout=self._timeout, follow_redirects=True)
        )
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._stack:
            await self._stack.aclose()
        self._stack = None
        self._client = None

    def _pick_user_agent(self) -> str:
        return random.choice(self._user_agents)

    async def _wait_for_host(self, host: str) -> None:
        async with self._lock:
            last = self._last_request_at.get(host, 0.0)
            now = time.monotonic()
            delay = random.uniform(self._min_delay, self._max_delay)
            wait = max(0.0, last + delay - now)
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_request_at[host] = time.monotonic()

    async def get(self, url: str, **kwargs: object) -> httpx.Response:
        if self._client is None:
            raise RuntimeError("Use 'async with PoliteClient()' first")
        host = urlparse(url).netloc
        await self._wait_for_host(host)
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("User-Agent", self._pick_user_agent())
        headers.setdefault("Accept-Language", "hr-HR,hr;q=0.9,en;q=0.8")

        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type((httpx.HTTPError,)),
            reraise=True,
        ):
            with attempt:
                resp = await self._client.get(url, headers=headers, **kwargs)
                if resp.status_code == 429:
                    retry_after = float(resp.headers.get("Retry-After", "1"))
                    log.warning("rate_limited", host=host, retry_after=retry_after)
                    await asyncio.sleep(retry_after)
                    raise httpx.HTTPStatusError("429", request=resp.request, response=resp)
                if resp.status_code >= 500:
                    raise httpx.HTTPStatusError(f"{resp.status_code}", request=resp.request, response=resp)
                return resp
        raise RuntimeError("unreachable")
```

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Lint + types + commit**

```bash
git add scraper/http_client.py tests/test_http_client.py
git commit -m "feat(scraper): add polite HTTP client with rate-limiting and retry"
```

---

### Task 6: SourceAdapter ABC

**Files:**
- Create: `scraper/sources/base.py`

Abstract base class. All adapters implement four methods. No tests yet (covered by per-adapter tests).

- [ ] **Step 1: Implement `scraper/sources/base.py`**

```python
"""Abstract base for source adapters."""
from __future__ import annotations

from abc import ABC, abstractmethod

from scraper.http_client import PoliteClient
from shared.schema import RawListing, SourceSite


class SourceAdapter(ABC):
    """One implementation per real estate site."""

    site_id: SourceSite

    def __init__(self, client: PoliteClient) -> None:
        self.client = client

    @abstractmethod
    def list_search_urls(self) -> list[str]:
        """Build the search-result URLs covering PGŽ buy listings."""

    @abstractmethod
    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        """Paginate a search URL, return list of listing-detail URLs."""

    @abstractmethod
    async def fetch_listing(self, url: str) -> RawListing:
        """Fetch one listing's detail page; return parsed RawListing."""

    @abstractmethod
    def parse(self, html: str, url: str) -> RawListing:
        """Pure parse (HTML → RawListing). Tested with HTML fixtures."""
```

- [ ] **Step 2: Commit**

```bash
git add scraper/sources/base.py
git commit -m "feat(scraper): add SourceAdapter ABC"
```

---

### Task 7: Njuškalo adapter (reference implementation)

**Files:**
- Create: `scraper/sources/njuskalo.py`
- Create: `tests/sources/__init__.py`
- Create: `tests/sources/test_njuskalo.py`
- Create: `tests/fixtures/njuskalo/listing_page.html` (real captured HTML — see step 1)
- Create: `tests/fixtures/njuskalo/search_page.html`

This is the canonical reference; all 8 later adapters follow this pattern.

- [ ] **Step 1: Capture HTML fixtures (manual, one-time)**

Open Chrome → `https://www.njuskalo.hr/prodaja-stanova/rijeka` → save full HTML to `tests/fixtures/njuskalo/search_page.html`. Pick one listing → save to `listing_page.html`. **Trim to <500 KB by removing inline `<script>` and `<style>` blocks** so fixtures stay readable.

**If you don't have browser access (sandboxed agent):** create a synthetic fixture matching the documented selector shape — an `<h1>` for title, plain text containing `XXX €` and `YY m²`, a `<dl>` with `<dt>`/`<dd>` pairs for the detail fields the parser reads (`broj soba`, `vrsta nekretnine`, `lokacija`, `kvart`, `godina izgradnje`, `stanje`, `kat`, `energetski razred`, `grijanje`, `vrsta oglasa`, `agencija`), and at least one `<img src="https://example.com/slika/x.jpg">`. The point is to exercise `parse()` end-to-end. The user can re-capture from the live site later and re-run the test.

- [ ] **Step 2: Write failing parse test in `tests/sources/test_njuskalo.py`**

```python
from pathlib import Path
import pytest

from scraper.http_client import PoliteClient
from scraper.sources.njuskalo import NjuskaloAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "njuskalo"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_njuskalo_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = NjuskaloAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://www.njuskalo.hr/nekretnine/stan-rijeka-65m2-12345")
    assert listing.source_site == SourceSite.NJUSKALO
    assert listing.title  # any non-empty
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # extracted from URL
    assert listing.image_urls  # at least one image
```

- [ ] **Step 3: Run test — must FAIL**

- [ ] **Step 4: Implement `scraper/sources/njuskalo.py`**

```python
"""Njuškalo adapter (njuskalo.hr)."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper.sources.base import SourceAdapter
from shared.schema import RawListing, SourceSite

BASE = "https://www.njuskalo.hr"
SEARCH_PATHS = [
    "/prodaja-stanova/rijeka",
    "/prodaja-kuca/rijeka",
    "/prodaja-stanova/primorsko-goranska",
    "/prodaja-kuca/primorsko-goranska",
]
LISTING_ID_RE = re.compile(r"-(\d+)/?$")
PRICE_RE = re.compile(r"([\d.,]+)\s*€")
AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m²")


class NjuskaloAdapter(SourceAdapter):
    site_id = SourceSite.NJUSKALO

    def list_search_urls(self) -> list[str]:
        return [urljoin(BASE, p) for p in SEARCH_PATHS]

    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        urls: list[str] = []
        page = 1
        while True:
            paged = f"{search_url}?page={page}" if page > 1 else search_url
            resp = await self.client.get(paged)
            if resp.status_code != 200:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            page_urls = [
                urljoin(BASE, a["href"])
                for a in soup.select("a.link[href*='/nekretnine/']")
                if a.get("href")
            ]
            page_urls = list(dict.fromkeys(page_urls))  # dedup, keep order
            if not page_urls:
                break
            urls.extend(page_urls)
            page += 1
            if page > 50:
                break
        return list(dict.fromkeys(urls))

    async def fetch_listing(self, url: str) -> RawListing:
        resp = await self.client.get(url)
        resp.raise_for_status()
        return self.parse(resp.text, url)

    def parse(self, html: str, url: str) -> RawListing:
        soup = BeautifulSoup(html, "lxml")
        title = (soup.select_one("h1") or soup.new_tag("h1")).get_text(strip=True) or "Untitled"
        text = soup.get_text(" ", strip=True)
        price_m = PRICE_RE.search(text)
        price_eur = int(price_m.group(1).replace(".", "").replace(",", "")) if price_m else None
        area_m = AREA_RE.search(text)
        area_m2 = float(area_m.group(1).replace(",", ".")) if area_m else None
        listing_id_m = LISTING_ID_RE.search(url.rstrip("/"))
        listing_id = listing_id_m.group(1) if listing_id_m else url
        # description
        desc_el = soup.select_one(".OglasDescription, .description, [data-testid='ad-description']")
        description = desc_el.get_text("\n", strip=True) if desc_el else None
        # image URLs
        image_urls = []
        for img in soup.select("img[src*='/slika'], img[data-src*='/slika']"):
            src = img.get("src") or img.get("data-src")
            if src and src.startswith("http"):
                image_urls.append(src)
        # detail dl/dt mapping (njuskalo uses definition lists)
        details: dict[str, str] = {}
        for dt in soup.select("dt"):
            dd = dt.find_next_sibling("dd")
            if dd:
                details[dt.get_text(strip=True).lower()] = dd.get_text(strip=True)

        return RawListing(
            source_site=SourceSite.NJUSKALO,
            source_url=url,
            source_listing_id=listing_id,
            title=title,
            description=description,
            price_eur=price_eur,
            area_m2=area_m2,
            rooms_text=details.get("broj soba"),
            property_type_text=details.get("vrsta nekretnine"),
            municipality_text=details.get("lokacija") or details.get("grad"),
            neighborhood_text=details.get("kvart") or details.get("naselje"),
            year_built=int(details["godina izgradnje"]) if details.get("godina izgradnje", "").isdigit() else None,
            condition_text=details.get("stanje"),
            floor_text=details.get("kat"),
            energy_class_text=details.get("energetski razred"),
            heating_text=details.get("grijanje"),
            listed_by_text=details.get("vrsta oglasa") or details.get("oglasivač"),
            agency_name=details.get("agencija"),
            image_urls=image_urls[:5],
            raw_data={"details": details, "title": title},
        )
```

- [ ] **Step 5: Run test — must PASS**

```powershell
.venv\Scripts\pytest tests/sources/test_njuskalo.py -v
```

If selectors don't match the captured HTML, **adjust selectors in the parser** — the fixture is the source of truth for the test. (Note: HTML capture may need redoing if njuskalo's markup has changed since this plan was drafted; iterate until the parser extracts the core fields.)

- [ ] **Step 6: Commit**

```bash
git add scraper/sources/njuskalo.py tests/sources/__init__.py tests/sources/test_njuskalo.py tests/fixtures/njuskalo/
git commit -m "feat(scraper): add Njuskalo adapter with HTML fixture test"
```

---

### Task 8: Normalizer

**Files:**
- Create: `scraper/normalize.py`
- Create: `tests/test_normalize.py`

Maps `RawListing` → `Listing`. Reads `synonyms.yaml`, `kvarts.yaml`, `municipalities.yaml`. Uses Nominatim with disk cache for geocoding.

- [ ] **Step 1: Write tests covering rooms parsing, floor parsing, currency, neighborhood matching, condition/heating synonyms, energy class, geocoding cache**

```python
import pytest
from datetime import datetime, UTC

from scraper.normalize import (
    parse_rooms, parse_floor, normalize_neighborhood, match_synonym,
    convert_to_eur, Normalizer,
)
from shared.schema import (
    RawListing, Listing, SourceSite, PropertyType, Condition, Heating, EnergyClass, ListedBy,
)


def test_parse_rooms_handles_croatian_formats():
    assert parse_rooms("2-soban") == 2.0
    assert parse_rooms("3.5-soban") == 3.5
    assert parse_rooms("2 + 1") == 3.0
    assert parse_rooms("garsonijera") == 1.0
    assert parse_rooms("4+") == 4.0
    assert parse_rooms(None) is None
    assert parse_rooms("") is None


def test_parse_floor_handles_sentinels():
    floor, is_attic = parse_floor("prizemlje")
    assert floor == 0 and not is_attic
    assert parse_floor("visoko prizemlje") == (-1, False)
    assert parse_floor("suteren") == (-2, False)
    assert parse_floor("potkrovlje") == (None, True)
    assert parse_floor("3. kat") == (3, False)
    assert parse_floor("1") == (1, False)


def test_normalize_neighborhood_canonicalizes():
    assert normalize_neighborhood("Kvart Trsata") == "Trsat"
    assert normalize_neighborhood("naselje Pecine") == "Pećine"
    assert normalize_neighborhood("nepoznato selo") == "nepoznato selo"  # passthrough
    assert normalize_neighborhood(None) is None


def test_match_synonym_dictionary_lookup():
    assert match_synonym("centralno grijanje", "heating") == Heating.CENTRAL.value
    assert match_synonym("plinsko", "heating") == Heating.GAS.value
    assert match_synonym("nepoznat termin", "heating") is None


def test_convert_to_eur_passes_through_eur():
    assert convert_to_eur(price_eur=100000, price_hrk=None) == 100000


def test_convert_to_eur_converts_hrk():
    assert convert_to_eur(price_eur=None, price_hrk=753450) == 100000


def test_normalize_full_raw_listing(tmp_path):
    raw = RawListing(
        source_site=SourceSite.NJUSKALO,
        source_url="https://example.com/x-12345",
        source_listing_id="12345",
        title="Stan Trsat 65m2",
        description="Centralno grijanje, balkon, pogled na more",
        price_eur=185000,
        area_m2=65.0,
        rooms_text="2.5-soban",
        property_type_text="stan",
        municipality_text="Rijeka",
        neighborhood_text="Trsata",
        floor_text="3. kat",
        condition_text="renovirano",
        heating_text="centralno",
        energy_class_text="C",
        listed_by_text="agencija",
        raw_data={},
    )
    n = Normalizer(geocode_cache_path=tmp_path / "g.json", offline=True)
    listing = n.normalize(raw)
    assert listing.price_eur == 185000
    assert listing.rooms == 2.5
    assert listing.property_type == PropertyType.APARTMENT
    assert listing.municipality == "Rijeka"
    assert listing.neighborhood == "Trsat"
    assert listing.floor == 3
    assert listing.is_attic is False
    assert listing.condition == Condition.RENOVATED
    assert listing.heating == Heating.CENTRAL
    assert listing.energy_class == EnergyClass.C
    assert listing.listed_by == ListedBy.AGENCY
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `scraper/normalize.py`** (~250 lines; include the helpers tested above plus a `Normalizer` class that loads YAML reference files, exposes `normalize(raw: RawListing) -> Listing`, and uses an injectable `Geocoder` that defaults to Nominatim with `data/geocode_cache.json` but accepts `offline=True` to skip network calls)

Implementation notes for the agent:
- Load all 3 YAML files in `__init__`. Cache the synonym lookups as `{phrase: canonical}` dicts.
- `parse_rooms`: regex `(\d+(?:[.,]\d+)?)\s*[-+]?\s*(soban)?`; handle "X + Y" by summing; "garsonijera" → 1.0; "4+" → 4.0.
- `parse_floor`: lowercase, strip; check synonym map first; else regex `(\d+)\.?\s*kat` or pure digit.
- `normalize_neighborhood`: lowercase substring match against `kvarts.yaml` aliases; return canonical or original.
- HRK→EUR: divide by 7.5345 and round.
- Currency rule: if both present, prefer `price_eur`; else convert hrk; else None (raises validator since `Listing.price_eur` is required — adapter must produce one).
- Geocoder: `class Geocoder` reads/writes `geocode_cache.json` (`{"<municipality>|<neighborhood>": [lat, lon]}`). When `offline=True`, only reads cache; never calls network. Online uses `httpx` to `https://nominatim.openstreetmap.org/search` with 1 req/sec rate limit + descriptive User-Agent.

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Commit**

```bash
git add scraper/normalize.py tests/test_normalize.py
git commit -m "feat(scraper): add normalizer with rooms/floor/synonym/geocoding logic"
```

---

### Task 9: Dedup engine

**Files:**
- Create: `scraper/dedup.py`
- Create: `tests/test_dedup.py`

Fingerprint-based soft dedup. Operates on `Listing` (post-normalization) + DB session.

- [ ] **Step 1: Write tests**

```python
from datetime import datetime, UTC

from scraper.dedup import fingerprint_key, find_duplicate, attach_or_create
from shared.db import Listing as DbListing, ListingSource
from shared.schema import (
    Listing, RawListing, SourceSite, PropertyType, Condition, Heating, EnergyClass, ListedBy,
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


def test_fingerprint_key_uses_coords_when_present():
    l = _mk_listing()
    key = fingerprint_key(l)
    assert key.startswith("geo|")


def test_fingerprint_key_falls_back_to_text():
    l = _mk_listing(lat=None, lon=None)
    l.latitude = None
    l.longitude = None
    key = fingerprint_key(l)
    assert key.startswith("txt|")


def test_find_duplicate_matches_within_tolerance(db_session):
    # seed
    seed_canon = _mk_listing()
    seed = DbListing(
        title=seed_canon.title, price_eur=seed_canon.price_eur, area_m2=seed_canon.area_m2,
        rooms=seed_canon.rooms, property_type=seed_canon.property_type,
        municipality=seed_canon.municipality, neighborhood=seed_canon.neighborhood,
        latitude=seed_canon.latitude, longitude=seed_canon.longitude,
        condition=seed_canon.condition, energy_class=seed_canon.energy_class,
        heating=seed_canon.heating, amenities=[], listed_by=seed_canon.listed_by,
        first_seen_at=seed_canon.first_seen_at, last_seen_at=seed_canon.last_seen_at,
    )
    db_session.add(seed); db_session.commit()
    # candidate within ±5% on price + area
    candidate = _mk_listing(price=187000, area=66.0)
    found = find_duplicate(db_session, candidate)
    assert found is not None and found.id == seed.id


def test_find_duplicate_returns_none_outside_tolerance(db_session):
    seed_canon = _mk_listing()
    db_session.add(DbListing(
        title="x", price_eur=seed_canon.price_eur, area_m2=seed_canon.area_m2,
        rooms=seed_canon.rooms, property_type=seed_canon.property_type,
        municipality=seed_canon.municipality, neighborhood=seed_canon.neighborhood,
        latitude=seed_canon.latitude, longitude=seed_canon.longitude,
        condition=seed_canon.condition, energy_class=seed_canon.energy_class,
        heating=seed_canon.heating, amenities=[], listed_by=seed_canon.listed_by,
        first_seen_at=seed_canon.first_seen_at, last_seen_at=seed_canon.last_seen_at,
    ))
    db_session.commit()
    different = _mk_listing(price=300000, area=120.0)
    assert find_duplicate(db_session, different) is None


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
    raw1 = RawListing(source_site=SourceSite.NJUSKALO, source_url="https://example.com/1",
                     source_listing_id="1", title="x", price_eur=185000, area_m2=65.0, raw_data={})
    canon1 = _mk_listing()
    attach_or_create(db_session, canon1, raw1); db_session.commit()
    raw2 = RawListing(source_site=SourceSite.DOGMA, source_url="https://other.com/2",
                     source_listing_id="2", title="y", price_eur=187000, area_m2=66.0, raw_data={})
    canon2 = _mk_listing(price=187000, area=66.0)
    result = attach_or_create(db_session, canon2, raw2); db_session.commit()
    assert db_session.query(DbListing).count() == 1
    assert db_session.query(ListingSource).count() == 2
    assert result.was_new is False
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `scraper/dedup.py`** (~150 lines)

Implementation notes:
- `fingerprint_key(listing)` returns a string used for index lookups. Coords path: `geo|<lat:.3f>|<lon:.3f>|<rooms>` (rough cluster); text path: `txt|<municipality>|<neighborhood>|<rooms>`.
- `find_duplicate(session, candidate)` queries DbListing where `municipality == candidate.municipality AND rooms == candidate.rooms` (and matching coords cluster if available), then in Python filters those whose `price_eur` is within ±5% AND `area_m2` is within ±5%. Returns first match or None.
- `attach_or_create(session, canon: Listing, raw: RawListing) -> AttachResult` (dataclass with `db_listing` and `was_new`):
  - If `find_duplicate` returns existing: create `ListingSource` row, update `last_seen_at` on the canonical, append `PriceHistory` if new price.
  - Else: create `DbListing` from canon + `ListingSource` for raw + initial `PriceHistory`.

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Commit**

```bash
git add scraper/dedup.py tests/test_dedup.py
git commit -m "feat(scraper): add fingerprint-based soft dedup"
```

---

### Task 10: Image fetcher

**Files:**
- Create: `scraper/images.py`
- Create: `tests/test_images.py`

Async download of up to 5 images per listing. Resize to max-width 1024 px via Pillow.

- [ ] **Step 1: Write tests**

```python
from pathlib import Path

import pytest
from pytest_httpx import HTTPXMock
from PIL import Image as PILImage
from io import BytesIO

from scraper.images import ImageFetcher
from shared.db import Listing as DbListing, Image as DbImage
from shared.schema import PropertyType, Condition, EnergyClass, Heating, ListedBy
from datetime import datetime, UTC


def _make_jpg_bytes(width: int = 2048, height: int = 1536) -> bytes:
    img = PILImage.new("RGB", (width, height), (200, 100, 50))
    buf = BytesIO()
    img.save(buf, "JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_image_fetcher_downloads_resizes_writes(tmp_path, httpx_mock: HTTPXMock, db_session):
    httpx_mock.add_response(url="https://example.com/img1.jpg", content=_make_jpg_bytes())
    httpx_mock.add_response(url="https://example.com/img2.jpg", content=_make_jpg_bytes())
    listing = DbListing(
        title="x", price_eur=1, area_m2=1.0, rooms=1.0,
        property_type=PropertyType.APARTMENT, municipality="Rijeka",
        condition=Condition.UNKNOWN, energy_class=EnergyClass.UNKNOWN,
        heating=Heating.UNKNOWN, amenities=[], listed_by=ListedBy.UNKNOWN,
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    )
    db_session.add(listing); db_session.commit()
    fetcher = ImageFetcher(images_dir=tmp_path, max_width=1024, max_per_listing=5)
    await fetcher.fetch_for(
        db_session, listing,
        urls=["https://example.com/img1.jpg", "https://example.com/img2.jpg"],
    )
    db_session.commit()
    images = db_session.query(DbImage).filter_by(listing_id=listing.id).order_by(DbImage.sequence).all()
    assert len(images) == 2
    out_path = Path(images[0].local_path)
    assert out_path.exists()
    with PILImage.open(out_path) as written:
        assert written.size[0] <= 1024


@pytest.mark.asyncio
async def test_image_fetcher_continues_on_failure(tmp_path, httpx_mock: HTTPXMock, db_session):
    httpx_mock.add_response(url="https://example.com/img1.jpg", status_code=404)
    httpx_mock.add_response(url="https://example.com/img2.jpg", content=_make_jpg_bytes())
    listing = DbListing(
        title="x", price_eur=1, area_m2=1.0, rooms=1.0,
        property_type=PropertyType.APARTMENT, municipality="Rijeka",
        condition=Condition.UNKNOWN, energy_class=EnergyClass.UNKNOWN,
        heating=Heating.UNKNOWN, amenities=[], listed_by=ListedBy.UNKNOWN,
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    )
    db_session.add(listing); db_session.commit()
    fetcher = ImageFetcher(images_dir=tmp_path, max_width=1024, max_per_listing=5)
    await fetcher.fetch_for(
        db_session, listing,
        urls=["https://example.com/img1.jpg", "https://example.com/img2.jpg"],
    )
    db_session.commit()
    images = db_session.query(DbImage).filter_by(listing_id=listing.id).all()
    assert len(images) == 1
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `scraper/images.py`** (~120 lines)

Implementation notes:
- `ImageFetcher.__init__(images_dir, max_width=1024, max_per_listing=5, jpeg_quality=85)`.
- `fetch_for(session, listing, urls)`: skip if listing already has 5 image rows; create dir `images_dir/<listing_id>/`; for each url (cap at remaining slots) download via shared httpx, resize via Pillow (preserve aspect), write `<sequence>.jpg`, insert `Image` row. Wrap each url in try/except — log + continue on failure.
- Use a separate `httpx.AsyncClient` (no rate limit needed — image hosts usually permit hotlinks; if denied, the failure path skips gracefully).

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Commit**

```bash
git add scraper/images.py tests/test_images.py
git commit -m "feat(scraper): add image fetcher with resize and failure isolation"
```

---

### Task 11: Pipeline orchestrator

**Files:**
- Create: `scraper/pipeline.py`
- Create: `tests/test_pipeline.py`

Wires adapters + normalizer + dedup + image fetcher + scrape_run logging.

- [ ] **Step 1: Write integration test using a stub adapter**

```python
from datetime import datetime, UTC
from unittest.mock import AsyncMock

import pytest

from scraper.pipeline import ScraperPipeline, PipelineConfig
from scraper.sources.base import SourceAdapter
from shared.db import Listing as DbListing, ScrapeRun, ListingSource
from shared.schema import RawListing, SourceSite, ScrapeStatus


class StubAdapter(SourceAdapter):
    site_id = SourceSite.NJUSKALO
    def list_search_urls(self): return ["https://stub/search"]
    async def fetch_listing_urls(self, search_url): return ["https://stub/listing/1", "https://stub/listing/2"]
    async def fetch_listing(self, url):
        return RawListing(
            source_site=SourceSite.NJUSKALO, source_url=url, source_listing_id=url.split("/")[-1],
            title="Stan Rijeka", price_eur=185000, area_m2=65.0, rooms_text="2.5-soban",
            property_type_text="stan", municipality_text="Rijeka", neighborhood_text="Trsat",
            heating_text="centralno", listed_by_text="privatno",
            image_urls=[], raw_data={},
        )
    def parse(self, html, url):  # not used in this test
        raise NotImplementedError


@pytest.mark.asyncio
async def test_pipeline_writes_listings_and_audit(tmp_path, db_session):
    config = PipelineConfig(images_dir=tmp_path, geocode_cache_path=tmp_path / "g.json", offline_geocode=True)
    pipeline = ScraperPipeline(adapters=[StubAdapter(client=AsyncMock())], session_factory=lambda: db_session, config=config)
    await pipeline.run_all()
    listings = db_session.query(DbListing).all()
    sources = db_session.query(ListingSource).all()
    runs = db_session.query(ScrapeRun).all()
    assert len(sources) == 2
    # both stub listings have same fingerprint (price/area/rooms identical) so dedup may merge them
    assert 1 <= len(listings) <= 2
    assert len(runs) == 1
    assert runs[0].status == ScrapeStatus.SUCCESS
    assert runs[0].listings_found == 2


@pytest.mark.asyncio
async def test_pipeline_isolates_adapter_failure(tmp_path, db_session):
    class FailingAdapter(StubAdapter):
        site_id = SourceSite.DOGMA
        async def fetch_listing_urls(self, search_url):
            raise RuntimeError("simulated failure")
    config = PipelineConfig(images_dir=tmp_path, geocode_cache_path=tmp_path / "g.json", offline_geocode=True)
    adapters = [StubAdapter(client=AsyncMock()), FailingAdapter(client=AsyncMock())]
    pipeline = ScraperPipeline(adapters=adapters, session_factory=lambda: db_session, config=config)
    await pipeline.run_all()
    runs = db_session.query(ScrapeRun).order_by(ScrapeRun.source_site).all()
    assert len(runs) == 2
    statuses = {r.source_site: r.status for r in runs}
    assert statuses[SourceSite.NJUSKALO] == ScrapeStatus.SUCCESS
    assert statuses[SourceSite.DOGMA] == ScrapeStatus.FAILED
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `scraper/pipeline.py`**

Implementation notes:
- `PipelineConfig` dataclass: `images_dir`, `geocode_cache_path`, `offline_geocode: bool = False`, `image_max_width: int = 1024`, `images_per_listing: int = 5`.
- `ScraperPipeline.__init__(adapters, session_factory, config)`.
- `async run_all()`: for each adapter, call `_run_adapter(adapter)` wrapped in try/except. On exception, write a ScrapeRun with status=FAILED + traceback. Never raise.
- `_run_adapter(adapter)`:
  1. Open ScrapeRun row with status=RUNNING.
  2. For each search URL: fetch listing URLs.
  3. For each listing URL: fetch_listing → normalize → attach_or_create → image fetcher (async, fire-and-forget per listing).
  4. Update ScrapeRun: status=SUCCESS (or PARTIAL if any listing-level errors), listings_found, listings_new, completed_at.
- Use `structlog` for progress logs.

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Commit**

```bash
git add scraper/pipeline.py tests/test_pipeline.py
git commit -m "feat(scraper): add pipeline orchestrator with per-adapter failure isolation"
```

---

### Task 12: Scraper refresh HTTP server

**Files:**
- Create: `scraper/server.py`

Tiny FastAPI app on `localhost:4568` for the dashboard's "Refresh now" button. Single endpoint `POST /refresh`.

- [ ] **Step 1: Implement `scraper/server.py`**

```python
"""Tiny HTTP server exposing scraper to the dashboard."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel

# Module-level state: only one scrape may run at a time.
_running = asyncio.Lock()
_current_task: asyncio.Task | None = None
_pipeline_factory = None  # set by main.py at startup


def _set_pipeline_factory(factory):
    global _pipeline_factory
    _pipeline_factory = factory


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield


app = FastAPI(lifespan=_lifespan)


class StatusResponse(BaseModel):
    running: bool
    triggered: bool


@app.post("/refresh", response_model=StatusResponse)
async def refresh() -> StatusResponse:
    global _current_task
    if _running.locked():
        return StatusResponse(running=True, triggered=False)
    if _pipeline_factory is None:
        return StatusResponse(running=False, triggered=False)

    async def _do():
        async with _running:
            pipeline = _pipeline_factory()
            await pipeline.run_all()

    _current_task = asyncio.create_task(_do())
    return StatusResponse(running=True, triggered=True)


@app.post("/cancel", response_model=StatusResponse)
async def cancel() -> StatusResponse:
    global _current_task
    if _current_task and not _current_task.done():
        _current_task.cancel()
        return StatusResponse(running=False, triggered=True)
    return StatusResponse(running=False, triggered=False)


@app.get("/status", response_model=StatusResponse)
async def status() -> StatusResponse:
    return StatusResponse(running=_running.locked(), triggered=False)
```

- [ ] **Step 2: Commit**

```bash
git add scraper/server.py
git commit -m "feat(scraper): add HTTP refresh server on :4568"
```

---

### Task 13: Scraper CLI entrypoint

**Files:**
- Create: `scraper/main.py`

Single Python entry, multiple modes via argparse: `--once` (single run, exit), `--server` (run refresh server, idle), `--repair` (re-normalize from raw_data), `--source <name>` (filter to one), `--dry-run` (no DB writes).

- [ ] **Step 1: Implement `scraper/main.py`**

```python
"""Scraper CLI entrypoint. Supports scheduled, on-demand, and repair modes."""
from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

import structlog
import uvicorn
from dotenv import load_dotenv
from sqlalchemy.orm import sessionmaker

from scraper import server as scrape_server
from scraper.http_client import PoliteClient
from scraper.pipeline import PipelineConfig, ScraperPipeline
from scraper.sources.njuskalo import NjuskaloAdapter
# (additional adapters imported as they're added in Phase 3)
from shared.db import init_db
from shared.schema import SourceSite

log = structlog.get_logger()


def _build_adapters(client: PoliteClient, only: SourceSite | None) -> list:
    classes = [NjuskaloAdapter]  # extend as Phase 3 progresses
    adapters = [cls(client=client) for cls in classes]
    if only:
        adapters = [a for a in adapters if a.site_id == only]
    return adapters


def _build_pipeline(only: SourceSite | None = None) -> ScraperPipeline:
    load_dotenv()
    db_url = f"sqlite:///{os.environ.get('DATABASE_PATH', 'data/findmeahouse.db')}"
    engine = init_db(db_url)
    Session = sessionmaker(bind=engine)
    client = PoliteClient()
    config = PipelineConfig(
        images_dir=Path(os.environ.get("IMAGES_DIR", "data/images")),
        geocode_cache_path=Path(os.environ.get("GEOCODE_CACHE_PATH", "data/geocode_cache.json")),
    )
    return ScraperPipeline(adapters=_build_adapters(client, only), session_factory=Session, config=config)


async def _run_once(only: SourceSite | None) -> None:
    pipeline = _build_pipeline(only)
    await pipeline.run_all()


async def _run_server() -> None:
    scrape_server._set_pipeline_factory(lambda: _build_pipeline(None))
    config = uvicorn.Config(
        scrape_server.app,
        host="127.0.0.1",
        port=int(os.environ.get("SCRAPER_REFRESH_PORT", "4568")),
        log_level="info",
    )
    server = uvicorn.Server(config)
    await server.serve()


def main() -> None:
    parser = argparse.ArgumentParser(prog="scraper")
    parser.add_argument("--once", action="store_true", help="run a single scrape and exit")
    parser.add_argument("--server", action="store_true", help="run refresh HTTP server")
    parser.add_argument("--source", type=str, help="restrict to a single source_site")
    parser.add_argument("--dry-run", action="store_true", help="no DB writes")
    parser.add_argument("--repair", action="store_true", help="re-normalize from stored raw_data")
    args = parser.parse_args()

    only = SourceSite(args.source) if args.source else None

    if args.server:
        asyncio.run(_run_server())
    elif args.repair:
        from scraper.repair import run_repair
        run_repair()
    elif args.once:
        asyncio.run(_run_once(only))
    else:
        parser.error("specify --once, --server, or --repair")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Smoke test (manual, optional, run only when ready)**

```powershell
.venv\Scripts\python -m scraper.main --once --source njuskalo
```

Expected: writes ≥1 listing into `data/findmeahouse.db`. Live network call.

- [ ] **Step 3: Commit**

```bash
git add scraper/main.py
git commit -m "feat(scraper): add CLI entrypoint with --once/--server/--source modes"
```

---

### Task 13b: `--repair` implementation

**Files:**
- Create: `scraper/repair.py`
- Create: `tests/test_repair.py`

The `--repair` flag re-runs normalization against stored `raw_data` for every `listing_source` row, then upserts the resulting fields onto the canonical `Listing`. No re-fetching, no image work, no network calls. Used after parser improvements to backfill better data without re-scraping.

- [ ] **Step 1: Write failing test**

```python
from datetime import datetime, UTC

from scraper.repair import run_repair
from shared.db import Listing as DbListing, ListingSource, init_db
from shared.schema import (
    SourceSite, PropertyType, Condition, EnergyClass, Heating, ListedBy,
)
from sqlalchemy.orm import sessionmaker


def test_repair_renormalizes_from_raw_data(tmp_path):
    engine = init_db(f"sqlite:///{tmp_path}/r.db")
    Session = sessionmaker(bind=engine)
    session = Session()
    now = datetime.now(UTC)
    listing = DbListing(
        title="Old title", price_eur=180000, area_m2=65.0, rooms=2.5,
        property_type=PropertyType.APARTMENT, municipality="Rijeka", neighborhood=None,
        condition=Condition.UNKNOWN, energy_class=EnergyClass.UNKNOWN,
        heating=Heating.UNKNOWN, amenities=[], listed_by=ListedBy.UNKNOWN,
        first_seen_at=now, last_seen_at=now,
    )
    session.add(listing); session.commit()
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
    run_repair(session_factory=lambda: Session(), geocode_cache_path=tmp_path / "g.json")
    session.refresh(listing)
    assert listing.neighborhood == "Trsat"  # canonicalized by repair
    assert listing.heating == Heating.CENTRAL
    assert listing.listed_by == ListedBy.AGENCY
```

- [ ] **Step 2: Implement `scraper/repair.py`**

Implementation notes:
- `run_repair(session_factory=None, geocode_cache_path=None)`: defaults pull from env like `main._build_pipeline`.
- For each `listing_source` row: deserialize `raw_data` JSON → `RawListing` (fields are stored verbatim from the original adapter, so `RawListing.model_validate(row.raw_data)` works), feed through `Normalizer.normalize(...)` with `offline=True` so geocoding only consults the cache.
- For each canonical `Listing`: pick the most-recently-updated source row's normalized output as authoritative; copy normalized fields onto the `Listing` row. Wrap each listing's update in its own transaction; log + continue on per-row errors.
- Print progress: `Repaired N/M listings`.

- [ ] **Step 3: Run tests — must PASS**

- [ ] **Step 4: Commit**

```bash
git add scraper/repair.py tests/test_repair.py
git commit -m "feat(scraper): implement --repair to re-normalize from raw_data"
```

---

### Task 14: Windows Task Scheduler install scripts

**Files:**
- Create: `scripts/install_task.ps1`
- Create: `scripts/uninstall_task.ps1`

PowerShell scripts to register/unregister the daily scrape.

- [ ] **Step 1: Implement `scripts/install_task.ps1`**

```powershell
#Requires -Version 5.1
$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path "$PSScriptRoot\..").Path
$pythonExe = Join-Path $repo ".venv\Scripts\python.exe"
$args = "-m scraper.main --once"

if (-not (Test-Path $pythonExe)) {
    Write-Error ".venv not found at $pythonExe — run 'uv sync' first."
}

$action = New-ScheduledTaskAction -Execute $pythonExe -Argument $args -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Daily -At 8:00am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask `
  -TaskName 'FindMeAHouse-DailyScrape' `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Principal $principal `
  -Description 'Daily real-estate scrape for find-me-a-house' `
  -Force | Out-Null

Write-Host "Registered scheduled task 'FindMeAHouse-DailyScrape' (daily 08:00, runs at next boot if missed)."
```

- [ ] **Step 2: Implement `scripts/uninstall_task.ps1`**

```powershell
#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
Unregister-ScheduledTask -TaskName 'FindMeAHouse-DailyScrape' -Confirm:$false
Write-Host "Unregistered scheduled task 'FindMeAHouse-DailyScrape'."
```

- [ ] **Step 3: Commit**

```bash
git add scripts/install_task.ps1 scripts/uninstall_task.ps1
git commit -m "feat(scripts): add Windows Task Scheduler install/uninstall"
```

**Phase 2 verification gate**: `ruff check . && pyright && pytest tests/ -v`. Smoke run `python -m scraper.main --once --source njuskalo` should produce DB rows.

---

## Phase 3 — Remaining Adapters

Tasks 15–22 follow the **exact same shape as Task 7** (Njuškalo). Each adapter task is one file in `scraper/sources/<site>.py`, one fixture-based test in `tests/sources/test_<site>.py`, two captured HTML files under `tests/fixtures/<site>/`. **These tasks are independent and parallelizable** — ideal for subagent dispatch.

For each, the implementing subagent should:

1. Capture `search_page.html` and `listing_page.html` fixtures from the live site (manual, one-time, trim to <500 KB). **If you don't have browser access, use the synthetic-fixture fallback described in Task 7, Step 1** — same approach applies to every adapter here.
2. Write a `test_<site>.py` mirroring `test_njuskalo.py` — extracts `title`, `price_eur > 0`, `area_m2 > 0`, `source_listing_id`.
3. Implement `<site>.py` adapter inheriting `SourceAdapter`. Site-specific HTML selectors, but `RawListing` output shape is identical.
4. Update `scraper/main.py:_build_adapters` to register the new adapter class (single line addition).
5. Run `pytest tests/sources/test_<site>.py -v` until passing.
6. Commit with message `feat(scraper): add <site> adapter`.

**Per-source-site notes** (helps the implementer):

| # | Task | Site | URL pattern | Tier | Notes |
|---|---|---|---|---|---|
| 15 | Index Oglasi | `oglasi.index.hr` | `/oglasi/nekretnine/prodaja-stanova/` | 1 | May require Playwright if Cloudflare-protected. Try httpx first. |
| 16 | Crozilla | `crozilla-nekretnine.com` | `/prodaja-stanova/rijeka/` | 1 | Static HTML, JSON-LD often present in `<script type="application/ld+json">` — parse that for cleaner data. |
| 17 | Plavi Oglasnik | `plavioglasnik.hr` | search endpoint | 1 | Older site; static HTML. |
| 18 | Burza Nekretnina | `burza-nekretnina.com` | `/oglasi/prodaja/` | 2 | Static. |
| 19 | Nekretnine.hr | `nekretnine.hr` | `/oglasi-prodaja/` | 2 | Aggregator — many duplicates expected; that's the point of soft-dedup. |
| 20 | Spatium Nekretnine | check live | `/ponuda/` typical | 2 | Local agency, smaller catalogue (~tens of listings). |
| 21 | Dux Nekretnine | `dux-nekretnine.hr` | `/ponuda/prodaja/` | 2 | Local agency. |
| 22 | Dogma Nekretnine | `dogma-nekretnine.com` | `/ponuda/` | 2 | Local agency. |

If a site's `robots.txt` explicitly disallows scraping listings, log a warning, do not proceed with that adapter, and surface it to the user.

After all 8 adapters are complete:

- [ ] Run full test suite: `.venv\Scripts\pytest tests/ -v` — all green.
- [ ] Smoke run: `python -m scraper.main --once --source <site>` for each site — at least 1 listing scraped per site.
- [ ] Commit any final integration fixes: `git commit -m "feat(scraper): all 9 adapters integrated"`

**Phase 3 verification gate**: Full test suite green; smoke run touches all 9 sites.

---

## Phase 4 — Dashboard Backend

### Task 23: FastAPI app skeleton

**Files:**
- Create: `dashboard/api/main.py`

Sets up the FastAPI app, CORS (allow only localhost), DB session dependency, mounts `/api` router and `/images` static files, serves the built React `dist/` at `/`.

- [ ] **Step 1: Implement `dashboard/api/main.py`**

```python
"""FastAPI app for dashboard backend."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker

from shared.db import init_db

load_dotenv()

DB_URL = f"sqlite:///{os.environ.get('DATABASE_PATH', 'data/findmeahouse.db')}"
IMAGES_DIR = Path(os.environ.get("IMAGES_DIR", "data/images"))
WEB_DIST = Path(__file__).parent.parent / "web" / "dist"

engine = init_db(DB_URL)
SessionLocal = sessionmaker(bind=engine)


def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="find-me-a-house", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4567", "http://127.0.0.1:4567"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes registered in their own modules — imported at end to avoid circular imports.
from dashboard.api.routes import (  # noqa: E402
    listings as r_listings,
    actions as r_actions,
    presets as r_presets,
    stats as r_stats,
    scrape as r_scrape,
    images as r_images,
    merge as r_merge,
)
app.include_router(r_listings.router, prefix="/api")
app.include_router(r_actions.router, prefix="/api")
app.include_router(r_presets.router, prefix="/api")
app.include_router(r_stats.router, prefix="/api")
app.include_router(r_scrape.router, prefix="/api")
app.include_router(r_images.router)  # /images/...
app.include_router(r_merge.router, prefix="/api")

# Local image cache served as static files
if IMAGES_DIR.exists():
    app.mount("/images", StaticFiles(directory=str(IMAGES_DIR)), name="images")

# Built React dist served at root (last mount, catches /)
if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
```

- [ ] **Step 2: Commit**

```bash
git add dashboard/api/main.py
git commit -m "feat(api): add FastAPI app skeleton with CORS and static mounts"
```

---

### Task 24: Filter engine (JSON → SQL)

**Files:**
- Create: `dashboard/api/filters.py`
- Create: `tests/test_filters.py`

Translate `Filter` Pydantic model into a SQLAlchemy query against `Listing` joined with `UserAction`.

- [ ] **Step 1: Write tests**

```python
from datetime import datetime, UTC, timedelta

from dashboard.api.filters import apply_filter
from shared.db import Listing as DbListing, UserAction
from shared.schema import (
    Filter, PropertyType, Condition, EnergyClass, Heating, ListedBy, Amenity,
)


def _seed(db_session, **overrides) -> DbListing:
    base = dict(
        title="x", price_eur=185000, area_m2=65.0, rooms=2.5,
        property_type=PropertyType.APARTMENT, municipality="Rijeka", neighborhood="Trsat",
        condition=Condition.GOOD, energy_class=EnergyClass.C, heating=Heating.CENTRAL,
        amenities=[Amenity.BALCONY.value, Amenity.SEA_VIEW.value],
        listed_by=ListedBy.AGENCY,
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC), status="active",
    )
    base.update(overrides)
    listing = DbListing(**base)
    db_session.add(listing); db_session.commit()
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


def test_amenities_AND(db_session):
    _seed(db_session, amenities=[Amenity.BALCONY.value])
    _seed(db_session, amenities=[Amenity.BALCONY.value, Amenity.SEA_VIEW.value])
    q = apply_filter(db_session, Filter(amenities_required=[Amenity.BALCONY, Amenity.SEA_VIEW], amenities_mode="AND"))
    assert q.count() == 1


def test_amenities_OR(db_session):
    _seed(db_session, amenities=[Amenity.BALCONY.value])
    _seed(db_session, amenities=[Amenity.SEA_VIEW.value])
    _seed(db_session, amenities=[])
    q = apply_filter(db_session, Filter(amenities_required=[Amenity.BALCONY, Amenity.SEA_VIEW], amenities_mode="OR"))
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
    assert rows[0].municipality == "Rijeka"  # priority despite older
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `dashboard/api/filters.py`**

```python
"""Filter JSON → SQLAlchemy query translator."""
from __future__ import annotations

from datetime import datetime, UTC, timedelta

from sqlalchemy import case, or_, and_, func, select
from sqlalchemy.orm import Session, Query

from shared.db import Listing as DbListing, UserAction
from shared.schema import Filter


def apply_filter(session: Session, f: Filter) -> Query:
    q = session.query(DbListing).outerjoin(UserAction, DbListing.id == UserAction.listing_id)

    if f.property_types:
        q = q.filter(DbListing.property_type.in_([p.value for p in f.property_types]))
    if f.price_min is not None:
        q = q.filter(DbListing.price_eur >= f.price_min)
    if f.price_max is not None:
        q = q.filter(DbListing.price_eur <= f.price_max)
    if f.area_min is not None:
        q = q.filter(DbListing.area_m2 >= f.area_min)
    if f.area_max is not None:
        q = q.filter(DbListing.area_m2 <= f.area_max)
    if f.lot_min is not None:
        q = q.filter(DbListing.lot_m2 >= f.lot_min)
    if f.lot_max is not None:
        q = q.filter(DbListing.lot_m2 <= f.lot_max)
    if f.rooms_min is not None:
        q = q.filter(DbListing.rooms >= f.rooms_min)
    if f.rooms_max is not None:
        q = q.filter(DbListing.rooms <= f.rooms_max)
    if f.bedrooms_min is not None:
        q = q.filter(DbListing.bedrooms >= f.bedrooms_min)
    if f.bedrooms_max is not None:
        q = q.filter(DbListing.bedrooms <= f.bedrooms_max)
    if f.municipalities:
        q = q.filter(DbListing.municipality.in_(f.municipalities))
    if f.neighborhoods:
        q = q.filter(DbListing.neighborhood.in_(f.neighborhoods))
    if f.year_built_min is not None:
        q = q.filter(DbListing.year_built >= f.year_built_min)
    if f.year_built_max is not None:
        q = q.filter(DbListing.year_built <= f.year_built_max)
    if f.conditions:
        q = q.filter(DbListing.condition.in_([c.value for c in f.conditions]))
    if f.floor_min is not None:
        q = q.filter(DbListing.floor >= f.floor_min)
    if f.floor_max is not None:
        q = q.filter(DbListing.floor <= f.floor_max)
    if f.energy_classes:
        q = q.filter(DbListing.energy_class.in_([e.value for e in f.energy_classes]))
    if f.heatings:
        q = q.filter(DbListing.heating.in_([h.value for h in f.heatings]))
    if f.amenities_required:
        # `a.value` is a closed Amenity StrEnum — Pydantic rejects any value not in the enum
        # before the request reaches this code, so f-string interpolation is safe (not user input).
        # We use INSTR-on-serialized-JSON rather than json_each to keep the query portable.
        from sqlalchemy import String
        if f.amenities_mode == "AND":
            for a in f.amenities_required:
                q = q.filter(func.instr(func.cast(DbListing.amenities, String), f'"{a.value}"') > 0)
        else:  # OR
            ors = [
                func.instr(func.cast(DbListing.amenities, String), f'"{a.value}"') > 0
                for a in f.amenities_required
            ]
            q = q.filter(or_(*ors))
    if f.posted_within_days is not None:
        cutoff = datetime.now(UTC) - timedelta(days=f.posted_within_days)
        q = q.filter(DbListing.first_seen_at >= cutoff)
    if f.price_per_m2_min is not None:
        q = q.filter(DbListing.price_eur / DbListing.area_m2 >= f.price_per_m2_min)
    if f.price_per_m2_max is not None:
        q = q.filter(DbListing.price_eur / DbListing.area_m2 <= f.price_per_m2_max)
    if f.listed_by:
        q = q.filter(DbListing.listed_by.in_([lb.value for lb in f.listed_by]))
    for kw in f.exclude_keywords:
        like = f"%{kw.lower()}%"
        q = q.filter(~(func.lower(DbListing.title).like(like) | func.lower(DbListing.description).like(like)))

    if not f.include_rejected:
        q = q.filter(or_(UserAction.is_rejected.is_(None), UserAction.is_rejected.is_(False)))
    if f.only_favorited:
        q = q.filter(UserAction.is_favorited.is_(True))
    if f.only_unseen:
        q = q.filter(or_(UserAction.is_seen.is_(None), UserAction.is_seen.is_(False)))

    rijeka_priority = case((DbListing.municipality == "Rijeka", 0), else_=1)
    q = q.order_by(rijeka_priority.asc(), DbListing.first_seen_at.desc())

    return q
```

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Commit**

```bash
git add dashboard/api/filters.py tests/test_filters.py
git commit -m "feat(api): add filter engine with all dimensions and Rijeka priority"
```

---

### Task 25: Listings routes (list + detail)

**Files:**
- Create: `dashboard/api/routes/listings.py`
- Create: `tests/api/__init__.py`
- Create: `tests/api/test_listings_route.py`

Endpoints `GET /api/listings`, `GET /api/listings/{id}`. Use TestClient.

- [ ] **Step 1: Write tests** (use `from fastapi.testclient import TestClient` and override `get_session` dependency to use the in-memory DB).

```python
from datetime import datetime, UTC

from fastapi.testclient import TestClient

from dashboard.api.main import app, get_session
from shared.db import Listing as DbListing, ListingSource, Image, PriceHistory
from shared.schema import (
    PropertyType, Condition, EnergyClass, Heating, ListedBy, SourceSite,
)


def _override_session(db_session):
    def _g():
        yield db_session
    app.dependency_overrides[get_session] = _g


def _seed(db_session, **overrides) -> DbListing:
    base = dict(
        title="Stan Trsat", price_eur=185000, area_m2=65.0, rooms=2.5,
        property_type=PropertyType.APARTMENT, municipality="Rijeka", neighborhood="Trsat",
        condition=Condition.GOOD, energy_class=EnergyClass.C, heating=Heating.CENTRAL,
        amenities=[], listed_by=ListedBy.AGENCY,
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC), status="active",
    )
    base.update(overrides)
    listing = DbListing(**base)
    db_session.add(listing); db_session.commit()
    return listing


def test_listings_list_returns_paginated(db_session):
    _override_session(db_session)
    for i in range(5):
        _seed(db_session, title=f"L{i}", price_eur=100000 + i*10000)
    client = TestClient(app)
    r = client.get("/api/listings", params={"limit": 3})
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 3
    assert body["total"] == 5


def test_listings_filter_by_price(db_session):
    _override_session(db_session)
    _seed(db_session, price_eur=100000)
    _seed(db_session, price_eur=200000)
    client = TestClient(app)
    r = client.get("/api/listings", params={"price_min": 150000})
    assert r.status_code == 200
    assert len(r.json()["items"]) == 1


def test_listings_detail_includes_sources_and_images(db_session):
    _override_session(db_session)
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
    db_session.add(PriceHistory(listing_id=listing.id, price_eur=185000, observed_at=datetime.now(UTC)))
    db_session.commit()
    client = TestClient(app)
    r = client.get(f"/api/listings/{listing.id}")
    assert r.status_code == 200
    body = r.json()
    assert len(body["sources"]) == 1
    assert len(body["images"]) == 1
    assert len(body["price_history"]) == 1
```

- [ ] **Step 2: Run tests — must FAIL**

- [ ] **Step 3: Implement `dashboard/api/routes/listings.py`**

Implementation notes:
- Define `router = APIRouter()`.
- `GET /listings` accepts every `Filter` field as a query param (use `Filter` model with `Depends`), plus `limit: int = 50, offset: int = 0`. Returns `{"items": [...], "total": int, "limit": int, "offset": int}`.
- `GET /listings/{id}` returns full canonical listing + sources + images + price_history (last 30 days).
- Add a `price_drop_eur: int | None` field to each item — computed as `current_price - max(price_history within last 30d)` if positive.

- [ ] **Step 4: Run tests — must PASS**

- [ ] **Step 5: Commit**

```bash
git add dashboard/api/routes/listings.py tests/api/__init__.py tests/api/test_listings_route.py
git commit -m "feat(api): add /listings list and detail routes"
```

---

### Task 26: User actions routes

**Files:**
- Create: `dashboard/api/routes/actions.py`
- Create: `tests/api/test_actions_route.py`

`POST /listings/{id}/action` — body `{is_favorited?, is_contacted?, is_rejected?, notes?}`. `POST /listings/{id}/seen` — sets `is_seen=true, last_viewed_at=now`.

- [ ] **Step 1: Write tests** (toggle each flag, persist notes, mark-seen idempotent — at least 4 tests)

- [ ] **Step 2: Implement** — upsert `UserAction` row keyed by `listing_id`. Body uses optional fields; only provided fields are updated.

- [ ] **Step 3: Tests pass + commit**

```bash
git add dashboard/api/routes/actions.py tests/api/test_actions_route.py
git commit -m "feat(api): add /listings/{id}/action and /seen routes"
```

---

### Task 27: Filter presets routes

**Files:**
- Create: `dashboard/api/routes/presets.py`
- Create: `tests/api/test_presets_route.py`

CRUD on `FilterPreset`. `GET /filters`, `POST /filters`, `PUT /filters/{id}`, `DELETE /filters/{id}`.

- [ ] **Step 1: Write tests** (4 tests, one per route)

- [ ] **Step 2: Implement** — body validates against `Filter`. The "Default" preset (created on first GET if absent) cannot be deleted (return 400).

- [ ] **Step 3: Tests pass + commit**

```bash
git add dashboard/api/routes/presets.py tests/api/test_presets_route.py
git commit -m "feat(api): add filter presets CRUD"
```

---

### Task 28: Stats routes

**Files:**
- Create: `dashboard/api/routes/stats.py`
- Create: `dashboard/api/stats.py` (logic, separate from route)
- Create: `tests/api/test_stats_route.py`

`GET /stats/neighborhoods` — `{kvarts: [{name, median_per_m2, count}], municipalities: [...]}`. Cached in memory for 1 hour.

`GET /scrape-status` — last `ScrapeRun` per source + any rows currently `RUNNING` + 3 most recent completed runs overall. **This is the single source of truth for scrape progress UI.** The pipeline (Task 11) writes a `scrape_run` row per adapter with `status=RUNNING` at start and updates it to `SUCCESS`/`PARTIAL`/`FAILED` on completion. Task 39's poll-every-3s "live progress" is therefore implemented by repeatedly hitting this endpoint and rendering the status field of any row with `started_at >= now() - 1h` and `completed_at IS NULL`. There is **no** per-source progress endpoint on the scraper service beyond this — the dashboard reads the DB.

- [ ] **Step 1: Write tests** (median calc on seeded data, cache hit/miss, scrape-status structure)

- [ ] **Step 2: Implement**

Implementation notes:
- `dashboard/api/stats.py:compute_neighborhood_stats(session) -> dict`: `SELECT neighborhood, COUNT(*), median(price_eur/area_m2)` grouped by neighborhood (and same for municipality). SQLite has no `MEDIAN` — implement in Python: pull `(neighborhood, price_per_m2)` rows, sort & take middle.
- Module-level `_cache: tuple[datetime, dict] | None` for 1-hour TTL.

- [ ] **Step 3: Tests pass + commit**

```bash
git add dashboard/api/routes/stats.py dashboard/api/stats.py tests/api/test_stats_route.py
git commit -m "feat(api): add stats routes (neighborhood medians + scrape status)"
```

---

### Task 29: Scrape proxy routes

**Files:**
- Create: `dashboard/api/routes/scrape.py`
- Create: `tests/api/test_scrape_route.py`

`POST /scrape/refresh` — proxy to `localhost:4568/refresh`. `POST /scrape/cancel` — proxy to `/cancel`.

- [ ] **Step 1: Write tests using `pytest_httpx` to mock `localhost:4568`**

- [ ] **Step 2: Implement** — uses `httpx.AsyncClient` to forward; returns whatever scraper server returns. If scraper unreachable (connection refused), return 503 with `{"error": "scraper not running"}`.

- [ ] **Step 3: Tests pass + commit**

```bash
git add dashboard/api/routes/scrape.py tests/api/test_scrape_route.py
git commit -m "feat(api): add /scrape/refresh and /scrape/cancel proxies"
```

---

### Task 30: Image route

**Files:**
- Create: `dashboard/api/routes/images.py`

`GET /images/{listing_id}/{n}.jpg` — already covered by `StaticFiles` mount in Task 23. This file exists only to expose a fallback that handles missing images with a placeholder.

- [ ] **Step 1: Implement**

```python
from pathlib import Path
import os
from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

router = APIRouter()
IMAGES_DIR = Path(os.environ.get("IMAGES_DIR", "data/images"))
PLACEHOLDER = Path(__file__).parent / "_placeholder.jpg"


@router.get("/images/{listing_id}/{n}.jpg")
def get_image(listing_id: str, n: int):
    path = IMAGES_DIR / listing_id / f"{n}.jpg"
    if path.exists():
        return FileResponse(str(path), media_type="image/jpeg")
    if PLACEHOLDER.exists():
        return FileResponse(str(PLACEHOLDER), media_type="image/jpeg")
    return Response(status_code=404)
```

(Pre-create a 1024×768 grey placeholder JPG at `dashboard/api/routes/_placeholder.jpg`.)

- [ ] **Step 2: Commit**

```bash
git add dashboard/api/routes/images.py dashboard/api/routes/_placeholder.jpg
git commit -m "feat(api): add image route with placeholder fallback"
```

---

### Task 31: Manual merge/unmerge routes

**Files:**
- Create: `dashboard/api/routes/merge.py`
- Create: `tests/api/test_merge_route.py`

`POST /listings/{id}/merge` — body `{other_id}` — moves all `listing_source` rows from `other_id` to `id`, deletes `other_id`. `POST /listings/{id}/unmerge` — body `{listing_source_id}` — splits one source out into its own canonical listing (copies the listing's fields).

- [ ] **Step 1: Write tests** (merge moves sources + deletes other; unmerge creates new listing)

- [ ] **Step 2: Implement** — wrap in a transaction; reject if `other_id == id`.

- [ ] **Step 3: Tests pass + commit**

```bash
git add dashboard/api/routes/merge.py tests/api/test_merge_route.py
git commit -m "feat(api): add manual merge/unmerge routes"
```

**Phase 4 verification gate**: `pytest tests/ -v` all green. Manual smoke: `uvicorn dashboard.api.main:app --port 4567`, hit `http://localhost:4567/api/listings` and verify JSON.

---

## Phase 5 — Dashboard Frontend

### Task 32: React + Vite scaffolding

**Files:**
- Create: `dashboard/web/package.json`
- Create: `dashboard/web/vite.config.ts`
- Create: `dashboard/web/tsconfig.json`
- Create: `dashboard/web/index.html`
- Create: `dashboard/web/src/main.tsx`
- Create: `dashboard/web/src/App.tsx`
- Create: `dashboard/web/src/styles/index.css`

- [ ] **Step 1: `package.json`**

```json
{
  "name": "find-me-a-house-web",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "leaflet": "^1.9.4",
    "react-leaflet": "^4.2.1"
  },
  "devDependencies": {
    "@types/leaflet": "^1.9.12",
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "typescript": "^5.5.3",
    "vite": "^5.4.1"
  }
}
```

- [ ] **Step 2: `vite.config.ts`** — `server.proxy["/api"] → http://localhost:4567` for dev mode (so `npm run dev` works without CORS friction). `build.outDir: "dist"`.

- [ ] **Step 3: `tsconfig.json`** — strict mode, target ES2022.

- [ ] **Step 4: `index.html`, `main.tsx`, `App.tsx`** — minimal "Hello find-me-a-house" placeholder.

- [ ] **Step 5: Install + build smoke**

```powershell
cd dashboard\web
npm install
npm run build
```

Expected: `dist/` produced.

- [ ] **Step 6: Commit**

```bash
git add dashboard/web/package.json dashboard/web/package-lock.json dashboard/web/vite.config.ts dashboard/web/tsconfig.json dashboard/web/index.html dashboard/web/src/main.tsx dashboard/web/src/App.tsx dashboard/web/src/styles/index.css
git commit -m "feat(web): scaffold React + Vite + TypeScript app"
```

---

### Task 33: API client + types

**Files:**
- Create: `dashboard/web/src/types.ts`
- Create: `dashboard/web/src/api.ts`

TypeScript types mirroring backend Pydantic models. Thin fetch wrappers.

- [ ] **Step 1: Implement `types.ts`** — interfaces: `Listing`, `ListingSourceRef`, `ImageRef`, `Filter`, `Preset`, `ScrapeStatus`, `NeighborhoodStats`. Match Pydantic field shapes exactly (snake_case).

- [ ] **Step 2: Implement `api.ts`** — `listListings(filter, limit, offset)`, `getListing(id)`, `setAction(id, body)`, `markSeen(id)`, `listPresets()`, `savePreset(...)`, `getStats()`, `getScrapeStatus()`, `triggerRefresh()`, `cancelScrape()`, `mergeListings(...)`, `unmergeListing(...)`. All use `fetch("/api/...")` returning typed promises.

- [ ] **Step 3: Commit**

```bash
git add dashboard/web/src/types.ts dashboard/web/src/api.ts
git commit -m "feat(web): add TypeScript types and API client"
```

---

### Task 34: Filter sidebar component

**Files:**
- Create: `dashboard/web/src/components/FilterSidebar.tsx`

All filter dimensions as collapsible sections. Emits `Filter` object via `onChange` prop. Reads `Filter` value via prop.

- [ ] **Step 1: Implement** — sections: Property basics, Location, Building, Amenities, Listing meta, Workflow. Use HTML `<input type="number">`, `<select multiple>`, `<input type="checkbox">`. Store local state, debounce-emit changes (300ms).

Implementation notes for the agent:
- Render municipality multi-select from a hard-coded list mirroring `municipalities.yaml`.
- Render neighborhood multi-select from kvart list.
- "Excluded keywords" is a tag-input: type → enter → tag. Click tag X to remove.
- Reset button clears all filters.

- [ ] **Step 2: Commit**

```bash
git add dashboard/web/src/components/FilterSidebar.tsx
git commit -m "feat(web): add FilterSidebar with all filter dimensions"
```

---

### Task 35: ListingCard + ListingGrid

**Files:**
- Create: `dashboard/web/src/components/ListingCard.tsx`
- Create: `dashboard/web/src/components/ListingGrid.tsx`

Card shows 1st image (`/images/<id>/1.jpg`), title, price (with ↓ badge if `price_drop_eur > 0`), area m², rooms, location, source-site icons, action buttons (★ ✉ ✕), unseen ring.

`ListingGrid` is the parent — renders cards in CSS grid, handles "Load more" pagination.

- [ ] **Step 1: Implement both components**

- [ ] **Step 2: Wire into App.tsx** — render `<FilterSidebar>` + `<ListingGrid filter={...} />` side-by-side.

- [ ] **Step 3: Manual browser smoke** — `npm run dev` → visit `http://localhost:5173/` → verify cards load and filtering updates.

- [ ] **Step 4: Commit**

```bash
git add dashboard/web/src/components/ListingCard.tsx dashboard/web/src/components/ListingGrid.tsx dashboard/web/src/App.tsx
git commit -m "feat(web): add ListingCard, ListingGrid with pagination"
```

---

### Task 36: DetailModal + image gallery

**Files:**
- Create: `dashboard/web/src/components/DetailModal.tsx`

Modal triggered by clicking a card. Shows full description, photo gallery (5 images, click → full-size), all source links side-by-side, price history sparkline (inline SVG, no chart lib needed), notes textarea, action buttons.

- [ ] **Step 1: Implement** — POSTs `/listings/{id}/seen` on open. Notes auto-save (debounced 1 s). Sparkline: 200×40 SVG plotting `price_history`.

- [ ] **Step 2: Wire to ListingCard click**

- [ ] **Step 3: Commit**

```bash
git add dashboard/web/src/components/DetailModal.tsx
git commit -m "feat(web): add DetailModal with gallery, price history, notes"
```

---

### Task 37: Map view

**Files:**
- Create: `dashboard/web/src/components/MapView.tsx`

Leaflet + OpenStreetMap. Receives same `Filter` as list view. Markers colored by €/m² (green/yellow/red against current median).

- [ ] **Step 1: Implement** — center on Rijeka (lat 45.328, lon 14.444), zoom 11. Skip listings without lat/lon. Marker click → mini-popup → "Open detail" → opens `DetailModal`.

- [ ] **Step 2: Add view toggle to App.tsx** — `[List | Map]` tabs at the top.

- [ ] **Step 3: Commit**

```bash
git add dashboard/web/src/components/MapView.tsx dashboard/web/src/App.tsx
git commit -m "feat(web): add Map view with Leaflet markers"
```

---

### Task 38: Saved presets dropdown

**Files:**
- Create: `dashboard/web/src/components/PresetDropdown.tsx`

Dropdown above sidebar. Lists all presets + "Save current as…" + "Update Default". Selecting a preset replaces the active filter.

- [ ] **Step 1: Implement** — uses `listPresets`, `savePreset`. "Default" auto-tracks last filter — on every filter change, app PUTs Default.

- [ ] **Step 2: Commit**

```bash
git add dashboard/web/src/components/PresetDropdown.tsx
git commit -m "feat(web): add saved-presets dropdown"
```

---

### Task 39: Refresh button + scrape status

**Files:**
- Create: `dashboard/web/src/components/RefreshButton.tsx`

Button + status text "last scrape: X min ago". On click → `triggerRefresh` → polls `/scrape-status` every 3 s while running → shows live progress per source. Cancel button when running. Surfaces "⚠ <site> failed" banner per failed source.

- [ ] **Step 1: Implement**

- [ ] **Step 2: Place in app header**

- [ ] **Step 3: Commit**

```bash
git add dashboard/web/src/components/RefreshButton.tsx dashboard/web/src/App.tsx
git commit -m "feat(web): add Refresh now button with live progress"
```

---

### Task 40: Neighborhood stats widget

**Files:**
- Create: `dashboard/web/src/components/NeighborhoodStats.tsx`

Collapsible panel above `ListingGrid`. Shows median €/m² + count for each kvart and PGŽ town. Click a row → adds that neighborhood/municipality to the filter.

- [ ] **Step 1: Implement** — uses `getStats`. Sort by listing count descending.

- [ ] **Step 2: Commit**

```bash
git add dashboard/web/src/components/NeighborhoodStats.tsx
git commit -m "feat(web): add neighborhood-stats panel"
```

---

### Task 41: Build integration

- [ ] **Step 1: Production build**

```powershell
cd dashboard\web; npm run build
```

- [ ] **Step 2: Verify served correctly via FastAPI**

```powershell
.venv\Scripts\python -m uvicorn dashboard.api.main:app --port 4567
```

Visit `http://localhost:4567/` — full app should load (no Vite dev server needed). API at `/api/*`.

- [ ] **Step 3: Commit `dist/`'s presence ignored — but commit a small note in README about `npm run build` requirement** (covered in Task 45).

**Phase 5 verification gate**: full UI works end-to-end at `localhost:4567`. Manually verify: filter, view list, view map, open detail, save preset, click refresh, see stats.

---

## Phase 6 — Operations & Polish

### Task 42: Logging setup

**Files:**
- Modify: `scraper/main.py`, `dashboard/api/main.py`

Configure `structlog` to write JSON to `data/logs/scraper-YYYYMMDD.log` and `data/logs/api-YYYYMMDD.log` with daily rotation (`logging.handlers.TimedRotatingFileHandler`, `backupCount=14`).

- [ ] **Step 1: Add logging config helper in `shared/logging.py`** (new file): `setup_logging(name: str, log_dir: Path)`.

- [ ] **Step 2: Call from both `main.py` files at startup.**

- [ ] **Step 3: Commit**

```bash
git add shared/logging.py scraper/main.py dashboard/api/main.py
git commit -m "feat: add daily-rotated structlog logging for scraper and api"
```

---

### Task 43: Backup script

**Files:**
- Create: `scripts/backup.ps1`

Copies `data/findmeahouse.db` and `data/images/` to `data/backups/<timestamp>/`. Keeps last 7.

- [ ] **Step 1: Implement** — pure PowerShell. Use `Copy-Item -Recurse`. List existing backups (`Get-ChildItem`), sort by `LastWriteTime` desc, remove tail past 7.

- [ ] **Step 2: Commit**

```bash
git add scripts/backup.ps1
git commit -m "feat(scripts): add weekly backup script"
```

---

### Task 44: Dashboard launcher

**Files:**
- Create: `scripts/start_dashboard.ps1`

Activates venv, starts FastAPI on `localhost:4567`, opens default browser.

- [ ] **Step 1: Implement**

```powershell
#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot\..").Path
& "$repo\.venv\Scripts\Activate.ps1"
$port = ($env:DASHBOARD_PORT, '4567' -ne $null)[0]
Start-Process "http://localhost:$port"
Set-Location $repo
& "$repo\.venv\Scripts\python.exe" -m uvicorn dashboard.api.main:app --host 127.0.0.1 --port $port
```

- [ ] **Step 2: Commit**

```bash
git add scripts/start_dashboard.ps1
git commit -m "feat(scripts): add dashboard launcher"
```

---

### Task 45: README

**Files:**
- Create: `README.md`

End-user setup walkthrough.

- [ ] **Step 1: Write the README** covering:
  - One-paragraph what-it-is
  - Prerequisites (Python 3.12, Node 18, `uv`, Windows 10/11)
  - Setup: `uv sync --extra dev`, `cd dashboard/web && npm install && npm run build`, `playwright install chromium`, copy `.env.example` → `.env`
  - Register scheduled task: `.\scripts\install_task.ps1`
  - Start dashboard: `.\scripts\start_dashboard.ps1`
  - Open `http://localhost:4567`
  - First-run note: ~5–10 minutes for first full scrape (geocoding cold cache)
  - Troubleshooting: how to view logs, how to re-run a single source, how to repair, how to back up
  - Add new sources: pointer to `scraper/sources/base.py` ABC + the existing adapters as templates
  - License / personal-use note

- [ ] **Step 2: Update project-root `CLAUDE.md` with port reservation** (manual edit, **outside this repo**, NOT a git operation)

Manually append to `c:\Users\Niko\Desktop\CLAUDE.md` (the parent-folder shared doc, which is outside this repo and tracked separately by the user — do not `git add` it):

```
- find-me-a-house (Dashboard) → localhost:4567
- find-me-a-house (Scraper refresh) → localhost:4568
```

- [ ] **Step 3: Commit (README only)**

```bash
git add README.md
git commit -m "docs: add README"
```

---

## Final Verification Gate

After Task 45:

- [ ] `ruff check . && pyright && pytest tests/ -v` — all green
- [ ] `cd dashboard/web && npm run build` — succeeds
- [ ] `.\scripts\install_task.ps1` — succeeds (then `.\scripts\uninstall_task.ps1` to clean up if desired)
- [ ] `.\scripts\start_dashboard.ps1` — opens browser to working dashboard
- [ ] Click "Refresh now" — scrape kicks off, listings appear
- [ ] Filter, mark favorited, mark contacted, mark rejected — all persist after page reload
- [ ] Switch to Map view — markers render
- [ ] Open a detail modal — gallery + sources + price history + notes work
- [ ] Run `.\scripts\backup.ps1` — produces a backup directory

If all pass — ship it.

---

## Skills Reference

- @superpowers:test-driven-development — every task is structured as test-first.
- @superpowers:systematic-debugging — when an adapter test fails on captured fixture, methodically narrow the selector.
- @superpowers:dispatching-parallel-agents — Phase 3 (8 adapter tasks) is the canonical parallel-dispatch opportunity.
- @superpowers:verification-before-completion — run the verification gate after each phase before claiming done.
