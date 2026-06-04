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
    BURZA_OGLASI = "burza_oglasi"
    NEKRETNINE_HR = "nekretnine_hr"
    SVEHRNEKRETNINE = "svehrnekretnine"
    SPATIUM = "spatium"
    DUX = "dux"
    DOGMA = "dogma"
    KVADRATKO = "kvadratko"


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
    source_url: str | None = None  # Primary source URL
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
    # source sites
    source_sites: list[SourceSite] = Field(default_factory=list)
    # building & condition
    year_built_min: int | None = None
    year_built_max: int | None = None
    conditions: list[Condition] = Field(default_factory=list)
    floor_min: int | None = None
    floor_max: int | None = None
    energy_classes: list[EnergyClass] = Field(default_factory=list)
    heatings: list[Heating] = Field(default_factory=list)
    # amenities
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
    def _validate_min_max(self) -> Filter:
        """Validate that min values do not exceed max values."""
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
