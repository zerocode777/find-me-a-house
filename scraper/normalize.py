"""Normalizer: converts RawListing (adapter output) into canonical Listing."""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from shared.schema import (
    Amenity,
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    Listing,
    PropertyType,
    RawListing,
)

logger = logging.getLogger(__name__)

_REFERENCE_DIR = Path(__file__).parent / "reference"
_HRK_TO_EUR = 7.5345

# ---------------------------------------------------------------------------
# Lazy-loaded YAML singletons (loaded once on first access)
# ---------------------------------------------------------------------------
_kvarts: dict[str, list[str]] | None = None
_synonyms: dict[str, Any] | None = None


def _load_kvarts() -> dict[str, list[str]]:
    global _kvarts
    if _kvarts is None:
        data = yaml.safe_load((_REFERENCE_DIR / "kvarts.yaml").open(encoding="utf-8"))
        _kvarts = data["canonical"]
    assert _kvarts is not None
    return _kvarts


def _load_synonyms() -> dict[str, Any]:
    global _synonyms
    if _synonyms is None:
        _synonyms = yaml.safe_load(
            (_REFERENCE_DIR / "synonyms.yaml").open(encoding="utf-8")
        )
    assert _synonyms is not None
    return _synonyms


# ---------------------------------------------------------------------------
# Module-level helpers
# ---------------------------------------------------------------------------

_FLOOR_SENTINELS: dict[str, tuple[int | None, bool]] = {
    "suteren": (-2, False),
    "visoko prizemlje": (-1, False),
    "vp": (-1, False),
    "prizemlje": (0, False),
    "pr": (0, False),
    "potkrovlje": (None, True),
    "tavan": (None, True),
    "mansarda": (None, True),
}

_ROOM_STUDIOS = {"garsonijera", "garsoniera", "studio"}


def parse_rooms(text: str | None) -> float | None:
    """Parse Croatian room format into a float count.

    Handles: None/"" → None; "garsonijera" → 1.0; "4+" → 4.0;
    "2 + 1" → 3.0; "2-soban", "2.5-soban", "2,5" → float.
    """
    if not text:
        return None

    lowered = text.strip().lower()

    if not lowered:
        return None

    if lowered in _ROOM_STUDIOS:
        return 1.0

    # "2 + 1" → sum (e.g. bedrooms + living room convention)
    plus_match = re.match(r"^(\d+(?:[.,]\d+)?)\s*\+\s*(\d+(?:[.,]\d+)?)$", lowered)
    if plus_match:
        a = float(plus_match.group(1).replace(",", "."))
        b = float(plus_match.group(2).replace(",", "."))
        return a + b

    # "4+" → 4.0
    trailing_plus = re.match(r"^(\d+(?:[.,]\d+)?)\+$", lowered)
    if trailing_plus:
        return float(trailing_plus.group(1).replace(",", "."))

    # "2-soban", "2.5-soban", "2,5", "3.0"
    leading_number = re.match(r"^(\d+(?:[.,]\d+)?)", lowered)
    if leading_number:
        return float(leading_number.group(1).replace(",", "."))

    return None


def parse_floor(text: str | None) -> tuple[int | None, bool]:
    """Parse Croatian floor text into (floor_int, is_attic).

    Known phrases: suteren=-2, visoko prizemlje=-1, prizemlje=0,
    potkrovlje/tavan/mansarda=(None, True).
    Regex: "3. kat" → 3; plain "1" → 1.
    Returns (None, False) for unrecognized input.
    """
    if not text:
        return (None, False)

    lowered = text.strip().lower()

    # Check longest sentinels first to avoid partial matches
    for phrase in sorted(_FLOOR_SENTINELS, key=len, reverse=True):
        if lowered == phrase:
            return _FLOOR_SENTINELS[phrase]

    # "3. kat" or "3 kat" or plain "3"
    kat_match = re.match(r"^(\d+)\.?\s*(kat)?$", lowered)
    if kat_match:
        return (int(kat_match.group(1)), False)

    return (None, False)


def normalize_neighborhood(text: str | None) -> str | None:
    """Return canonical kvart name by substring alias matching.

    Returns original text unchanged if no alias matches.
    """
    if text is None:
        return None

    lowered = text.strip().lower()
    kvarts = _load_kvarts()

    for canonical, aliases in kvarts.items():
        # Sort aliases longest-first to avoid premature short matches
        for alias in sorted(aliases, key=len, reverse=True):
            if alias.lower() in lowered:
                return canonical

    return text.strip()


def match_synonym(text: str | None, category: str) -> str | None:
    """Look up text in synonyms.yaml under category.

    Returns the canonical YAML key (e.g. "central") or None.
    Uses lowercase substring matching; longer aliases checked first.
    """
    if not text:
        return None

    lowered = text.strip().lower()
    synonyms = _load_synonyms()
    category_map: dict[str, list[str]] = synonyms.get(category, {})

    # Build (canonical_key, alias) pairs sorted by alias length desc
    pairs: list[tuple[str, str]] = []
    for canonical_key, aliases in category_map.items():
        for alias in aliases:
            pairs.append((canonical_key, str(alias).lower()))

    pairs.sort(key=lambda p: len(p[1]), reverse=True)

    for canonical_key, alias in pairs:
        if alias in lowered:
            return canonical_key

    return None


def convert_to_eur(price_eur: int | None, price_hrk: int | None) -> int | None:
    """Return price in EUR. Prefers price_eur; falls back to HRK conversion."""
    if price_eur is not None:
        return price_eur
    if price_hrk is not None:
        return round(price_hrk / _HRK_TO_EUR)
    return None


# ---------------------------------------------------------------------------
# Geocoder
# ---------------------------------------------------------------------------

class Geocoder:
    """Address → (lat, lon) with a JSON disk cache."""

    _NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
    _USER_AGENT = "find-me-a-house/1.0 (77nicko@gmail.com)"
    _RATE_LIMIT_S = 1.1  # Nominatim policy: max 1 req/s

    def __init__(self, cache_path: Path, offline: bool = False) -> None:
        self._cache_path = cache_path
        self._offline = offline
        self._cache: dict[str, list[float]] = {}
        if cache_path.exists():
            self._cache = json.loads(cache_path.read_text(encoding="utf-8"))

    def _save_cache(self) -> None:
        self._cache_path.write_text(
            json.dumps(self._cache, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def lookup(self, address: str) -> tuple[float, float] | None:
        """Return (lat, lon) or None. Cache-only when offline=True."""
        key = address.strip().lower()
        if key in self._cache:
            lat, lon = self._cache[key]
            return (lat, lon)
        if self._offline:
            return None
        return self._fetch_nominatim(address, key)

    def _fetch_nominatim(self, address: str, cache_key: str) -> tuple[float, float] | None:
        """Make a live Nominatim request and cache the result."""
        try:
            params = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1})
            req = urllib.request.Request(
                f"{self._NOMINATIM_URL}?{params}",
                headers={"User-Agent": self._USER_AGENT},
            )
            time.sleep(self._RATE_LIMIT_S)
            with urllib.request.urlopen(req, timeout=10) as resp:
                results = json.loads(resp.read().decode())
            if not results:
                return None
            lat = float(results[0]["lat"])
            lon = float(results[0]["lon"])
            self._cache[cache_key] = [lat, lon]
            self._save_cache()
            return (lat, lon)
        except Exception:
            logger.exception("Nominatim lookup failed for %r", address)
            return None


# ---------------------------------------------------------------------------
# Normalizer
# ---------------------------------------------------------------------------

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")


def _strip_html(text: str | None) -> str | None:
    """Remove HTML tags and normalize whitespace."""
    if text is None:
        return None
    cleaned = _HTML_TAG_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", cleaned).strip() or None


class Normalizer:
    """Converts a RawListing into a canonical Listing."""

    def __init__(
        self,
        geocode_cache_path: Path | None = None,
        offline: bool = False,
    ) -> None:
        # Pre-load YAML files to surface errors at init time
        self._kvarts = _load_kvarts()
        self._synonyms = _load_synonyms()
        cache_path = geocode_cache_path or Path(".geocode_cache.json")
        self._geocoder = Geocoder(cache_path=cache_path, offline=offline)

    def normalize(self, raw: RawListing) -> Listing:
        """Map RawListing → Listing. Raises ValueError if price cannot be resolved."""
        price = convert_to_eur(raw.price_eur, raw.price_hrk)
        if price is None:
            raise ValueError(f"No price data for listing {raw.source_listing_id!r}")

        rooms = parse_rooms(raw.rooms_text)
        if rooms is None:
            rooms = 1.0  # sensible fallback

        area = raw.area_m2 if raw.area_m2 is not None else 0.0

        floor, is_attic = parse_floor(raw.floor_text)

        neighborhood = normalize_neighborhood(raw.neighborhood_text)
        municipality = (raw.municipality_text or "").strip() or "Unknown"

        condition = _resolve_enum(
            match_synonym(raw.condition_text, "condition"),
            Condition,
            Condition.UNKNOWN,
        )
        heating = _resolve_enum(
            match_synonym(raw.heating_text, "heating"),
            Heating,
            Heating.UNKNOWN,
        )
        energy_class = _resolve_energy_class(raw.energy_class_text)
        listed_by = _resolve_enum(
            match_synonym(raw.listed_by_text, "listed_by"),
            ListedBy,
            ListedBy.UNKNOWN,
        )

        # PropertyType has no UNKNOWN; fall back to APARTMENT (most common)
        property_type = _resolve_enum(
            match_synonym(raw.property_type_text, "property_type"),
            PropertyType,
            PropertyType.APARTMENT,  # fallback — no UNKNOWN in enum
        )

        amenities = self._detect_amenities(raw.description)

        lat = raw.latitude
        lon = raw.longitude
        if lat is None and raw.address_text:
            coords = self._geocoder.lookup(raw.address_text)
            if coords:
                lat, lon = coords

        now = datetime.now(UTC)

        return Listing(
            title=raw.title,
            description=_strip_html(raw.description),
            price_eur=price,
            area_m2=area,
            lot_m2=raw.lot_m2,
            rooms=rooms,
            bedrooms=raw.bedrooms,
            property_type=property_type,
            municipality=municipality,
            neighborhood=neighborhood,
            latitude=lat,
            longitude=lon,
            year_built=raw.year_built,
            condition=condition,
            floor=floor,
            total_floors=raw.total_floors,
            is_attic=is_attic,
            energy_class=energy_class,
            heating=heating,
            amenities=amenities,
            listed_by=listed_by,
            agency_name=raw.agency_name,
            first_seen_at=now,
            last_seen_at=now,
        )

    def _detect_amenities(self, description: str | None) -> list[Amenity]:
        """Scan description for amenity synonyms and return matched Amenity values."""
        if not description:
            return []

        lowered = description.lower()
        amenity_map: dict[str, list[str]] = self._synonyms.get("amenity", {})
        found: list[Amenity] = []

        for canonical_key, aliases in amenity_map.items():
            for alias in sorted(aliases, key=len, reverse=True):
                if str(alias).lower() in lowered:
                    try:
                        found.append(Amenity(canonical_key))
                    except ValueError:
                        logger.warning("Unknown amenity key: %r", canonical_key)
                    break  # one match per amenity is enough

        return found


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _resolve_enum(value: str | None, enum_cls: type, default: Any) -> Any:
    """Try to construct an enum from value string; return default on failure."""
    if value is None:
        return default
    try:
        return enum_cls(value)
    except ValueError:
        return default


def _resolve_energy_class(text: str | None) -> EnergyClass:
    """Match energy class text (e.g. 'C', 'A+') to EnergyClass enum."""
    if not text:
        return EnergyClass.UNKNOWN
    matched = match_synonym(text.strip(), "energy_class")
    if matched is None:
        return EnergyClass.UNKNOWN
    return _resolve_enum(matched, EnergyClass, EnergyClass.UNKNOWN)
