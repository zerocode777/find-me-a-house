# Kvadratko.hr Source Adapter + GitHub Repo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add kvadratko.hr as a fully integrated scraping source across all layers, then publish the project to a public GitHub repository.

**Architecture:** KvadratkoAdapter follows the existing SourceAdapter contract — HTTPX-based, BeautifulSoup HTML parsing, registered in HTTPX_ADAPTER_CLASSES alongside Crozilla/Dogma/etc. Touch points are: SourceSite enum, adapter file, pipeline registration, and frontend SOURCES list. GitHub task uses `gh` CLI.

**Tech Stack:** Python 3.12, httpx, BeautifulSoup/lxml, pytest, GitHub CLI (`gh`)

---

## Site structure (verified 2026-06-04)

- Search URL: `https://www.kvadratko.hr/hr/prodaja/{type}/primorsko-goranska`
- Types: `stan`, `kuca`, `zemljiste`, `poslovni-prostor`
- Pagination: `?Page={n}` (capital P)
- Listing card links on search page: `main a[href*="/o/"]`
- Detail URL pattern: `/hr/prodaja/{type}/o/{id}/{slug}`
- Listing ID: regex `r"/o/(\d+)/"` on detail URL
- Structured attribute rows: `div.grid.grid-cols-2.gap-4.px-4.py-3` — first child = label, second child = value
- Feature/amenity cards: `div.details-card` with `div.details-card-header` (category) + `div.details-chip-container` (values)
- Images: `img[src*="slike.kvadratko.hr"]` — format `ext-{hash}-{size}.webp`, prefer size `960`
- Listed by: `a[href*="/oglasivac/"]` present → agency; absent → private
- Price: next sibling after `h1`, first text before `€`
- Location: `details["lokacija"]` = "Primorsko-goranska, Crikvenica" — last comma-part = municipality

---

### Task 1: Download fixture and write failing test

**Files:**
- Create: `tests/fixtures/kvadratko/listing_page.html`
- Create: `tests/sources/test_kvadratko.py`

- [ ] **Step 1: Download HTML fixture**

```bash
python -c "
from pathlib import Path
import httpx
resp = httpx.get(
    'https://www.kvadratko.hr/hr/prodaja/stan/o/22192/stan-5-novogradnja-crikvenica-2s-db-terasa-vpm',
    headers={'Accept-Language': 'hr', 'User-Agent': 'Mozilla/5.0'},
    follow_redirects=True,
)
resp.raise_for_status()
dest = Path('tests/fixtures/kvadratko/listing_page.html')
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text(resp.text, encoding='utf-8')
print(f'Saved {len(resp.text)} chars to {dest}')
"
```

Expected output: `Saved NNNNN chars to tests/fixtures/kvadratko/listing_page.html`

- [ ] **Step 2: Write the failing test**

Create `tests/sources/test_kvadratko.py`:

```python
from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.kvadratko import KvadratkoAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "kvadratko"
URL = "https://www.kvadratko.hr/hr/prodaja/stan/o/22192/stan-5-novogradnja-crikvenica-2s-db-terasa-vpm"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_kvadratko_parse_extracts_core_fields() -> None:
    html = _read("listing_page.html")
    adapter = KvadratkoAdapter(client=PoliteClient())
    listing = adapter.parse(html, URL)

    assert listing.source_site == SourceSite.KVADRATKO
    assert "Crikvenica" in listing.title
    assert listing.price_eur == 243000
    assert listing.area_m2 == 54.0
    assert listing.energy_class_text == "A"
    assert listing.year_built == 2024
    assert listing.bedrooms == 3
    assert listing.condition_text is not None
    assert listing.floor_text is not None
    assert listing.listed_by_text == "agencija"
    assert listing.image_urls
    assert listing.source_listing_id == "22192"


def test_kvadratko_list_search_urls_covers_pgz() -> None:
    adapter = KvadratkoAdapter(client=PoliteClient())
    urls = adapter.list_search_urls()

    assert len(urls) >= 4
    assert all("primorsko-goranska" in u for u in urls)
    assert any("stan" in u for u in urls)
    assert any("kuca" in u for u in urls)
    assert any("zemljiste" in u for u in urls)
```

- [ ] **Step 3: Run test — confirm import error**

```bash
pytest tests/sources/test_kvadratko.py -v
```

Expected: `FAILED` with `ModuleNotFoundError: No module named 'scraper.sources.kvadratko'`

- [ ] **Step 4: Commit fixture + test**

```bash
git add tests/fixtures/kvadratko/listing_page.html tests/sources/test_kvadratko.py
git commit -m "test(kvadratko): add fixture and failing parse tests"
```

---

### Task 2: Add KVADRATKO to SourceSite enum and frontend SOURCES list

**Files:**
- Modify: `shared/schema.py` (SourceSite enum)
- Modify: `dashboard/web/src/reference.ts` (SOURCES array)

- [ ] **Step 1: Add enum value to shared/schema.py**

Replace the `SourceSite` class (lines 11–22) with:

```python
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
```

- [ ] **Step 2: Add to frontend SOURCES list in dashboard/web/src/reference.ts**

Replace the `SOURCES` export (lines 112–123) with:

```typescript
export const SOURCES = [
  { value: "njuskalo", label: "Njuskalo" },
  { value: "index_oglasi", label: "Index Oglasi" },
  { value: "nekretnine_hr", label: "Nekretnine.hr" },
  { value: "burza", label: "Burza Nekretnina" },
  { value: "burza_oglasi", label: "Burza Oglasi" },
  { value: "svehrnekretnine", label: "SveHrNekretnine" },
  { value: "plavi_oglasnik", label: "Plavi Oglasnik" },
  { value: "spatium", label: "Spatium" },
  { value: "dogma", label: "Dogma Nekretnine" },
  { value: "dux", label: "Dux Nekretnine" },
  { value: "kvadratko", label: "Kvadratko" },
] as const;
```

- [ ] **Step 3: Commit**

```bash
git add shared/schema.py dashboard/web/src/reference.ts
git commit -m "feat(schema): add KVADRATKO to SourceSite enum and frontend sources"
```

---

### Task 3: Implement KvadratkoAdapter

**Files:**
- Create: `scraper/sources/kvadratko.py`

- [ ] **Step 1: Create the adapter file**

Create `scraper/sources/kvadratko.py` with the full implementation:

```python
"""Kvadratko adapter (kvadratko.hr)."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper.sources.base import SourceAdapter
from shared.schema import RawListing, SourceSite

BASE = "https://www.kvadratko.hr"
SEARCH_PATHS = [
    "/hr/prodaja/stan/primorsko-goranska",
    "/hr/prodaja/kuca/primorsko-goranska",
    "/hr/prodaja/zemljiste/primorsko-goranska",
    "/hr/prodaja/poslovni-prostor/primorsko-goranska",
]
LISTING_ID_RE = re.compile(r"/o/(\d+)/")
PRICE_RE = re.compile(r"([\d][\d\s]*\d)\s*€")
AREA_RE = re.compile(r"([\d.,]+)\s*m")
IMAGE_ID_RE = re.compile(r"/(ext-[a-f0-9]+)-\d+\.")

_URL_TYPE_MAP = [
    ("poslovni-prostor", "poslovni prostor"),
    ("zemljiste", "zemljište"),
    ("kuca", "kuća"),
    ("stan", "stan"),
]


def _infer_type_from_url(url: str) -> str | None:
    for fragment, label in _URL_TYPE_MAP:
        if fragment in url:
            return label
    return None


def _parse_area(text: str) -> float | None:
    m = AREA_RE.search(text)
    if not m:
        return None
    raw = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


class KvadratkoAdapter(SourceAdapter):
    """Source adapter for kvadratko.hr (HTTPX, server-rendered HTML)."""

    site_id = SourceSite.KVADRATKO

    def list_search_urls(self) -> list[str]:
        return [urljoin(BASE, p) for p in SEARCH_PATHS]

    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        urls: list[str] = []
        page = 1
        while True:
            paged = f"{search_url}?Page={page}" if page > 1 else search_url
            resp = await self.client.get(paged)
            if resp.status_code != 200:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            page_urls = list(dict.fromkeys(
                urljoin(BASE, str(a["href"]))
                for a in soup.select("main a[href*='/o/']")
                if a.get("href")
            ))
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

    def parse(self, html: str, url: str) -> RawListing:  # noqa: PLR0912
        soup = BeautifulSoup(html, "lxml")

        title_el = soup.select_one("h1")
        title = title_el.get_text(strip=True) if title_el else "Untitled"

        # Price: next sibling of h1 holds "243 000 € 4 498 €/m²"
        price_eur: int | None = None
        if title_el:
            price_container = title_el.find_next_sibling()
            if price_container:
                price_text = price_container.get_text(" ", strip=True)
                m = PRICE_RE.match(price_text.strip())
                if m:
                    num = m.group(1).replace(" ", "").replace(".", "").replace(",", "")
                    if num.isdigit():
                        price_eur = int(num)

        # Listing ID
        id_m = LISTING_ID_RE.search(url)
        listing_id = id_m.group(1) if id_m else url

        # Structured attribute rows: div.grid.grid-cols-2.gap-4.px-4.py-3
        details: dict[str, str] = {}
        for row in soup.select("div.grid.grid-cols-2.gap-4.px-4.py-3"):
            cols = row.find_all(recursive=False)
            if len(cols) == 2:
                k = cols[0].get_text(strip=True).lower()
                v = cols[1].get_text(" ", strip=True)
                details[k] = v

        # Feature cards: div.details-card (condition, floor, amenities)
        card_data: dict[str, str] = {}
        for card in soup.select("div.details-card"):
            hdr = card.select_one("div.details-card-header")
            body = card.select_one("div.details-chip-container")
            if hdr and body:
                k = hdr.get_text(strip=True).lower()
                v = body.get_text(" ", strip=True)
                card_data[k] = v

        area_m2 = _parse_area(
            details.get("stambena površina", "") or details.get("površina", "")
        )
        lot_m2 = _parse_area(details.get("površina zemljišta", ""))

        # Location: "Primorsko-goranska, Crikvenica[, Neighborhood]"
        location_raw = details.get("lokacija", "")
        loc_parts = [p.strip() for p in location_raw.split(",")]
        municipality_text = loc_parts[1] if len(loc_parts) >= 2 else (loc_parts[0] if loc_parts else None)
        neighborhood_text = loc_parts[2] if len(loc_parts) >= 3 else None

        energy_class_text = details.get("energetski certifikat")

        year_built_str = details.get("godina izgradnje", "")
        year_built = int(year_built_str) if year_built_str.isdigit() else None

        bedrooms_str = details.get("odvojenih spavaćih soba", "")
        bedrooms = int(bedrooms_str) if bedrooms_str.isdigit() else None

        # Floor and total floors from "katovi" card: "2 Ukupno katova: 3"
        floor_text: str | None = None
        total_floors: int | None = None
        katovi_val = card_data.get("katovi", "")
        if katovi_val:
            floor_m = re.match(r"(\d+)", katovi_val.strip())
            if floor_m:
                floor_text = floor_m.group(1)
            total_m = re.search(r"ukupno katova:\s*(\d+)", katovi_val, re.IGNORECASE)
            if total_m:
                total_floors = int(total_m.group(1))

        condition_text = card_data.get("status") or None

        # Heating: look for "Grijanje: X" in the utilities card
        heating_text: str | None = None
        heat_raw = card_data.get("priključci i grijanje", "")
        heat_m = re.search(r"grijanje:\s*([^\s][^\n]+?)(?:\s+[A-Z]|$)", heat_raw, re.IGNORECASE)
        if heat_m:
            heating_text = heat_m.group(1).strip()

        # Listed by: agency if oglasivac link exists
        agency_link = soup.select_one("a[href*='/oglasivac/']")
        listed_by_text: str
        agency_name: str | None
        if agency_link:
            listed_by_text = "agencija"
            name_els = agency_link.find_all(recursive=False)
            agency_name = name_els[0].get_text(strip=True) if name_els else None
        else:
            listed_by_text = "vlasnik"
            agency_name = None

        # Description: first 10 non-empty paragraphs in main
        desc_parts = [
            p.get_text(strip=True)
            for p in soup.select("main p")
            if p.get_text(strip=True)
        ]
        description = "\n".join(desc_parts[:10]) or None

        # Images: deduplicate by image hash, prefer 960px version
        seen_img_ids: set[str] = set()
        image_urls: list[str] = []
        for img in soup.select("img[src*='slike.kvadratko.hr']"):
            src = str(img.get("src", ""))
            if not src:
                continue
            img_id_m = IMAGE_ID_RE.search(src)
            img_id = img_id_m.group(1) if img_id_m else src
            if img_id not in seen_img_ids:
                seen_img_ids.add(img_id)
                high_res = re.sub(r"-\d+\.(webp|jpg|png)$", "-960.webp", src)
                image_urls.append(high_res)

        return RawListing(
            source_site=SourceSite.KVADRATKO,
            source_url=url,
            source_listing_id=listing_id,
            title=title,
            description=description,
            price_eur=price_eur,
            area_m2=area_m2,
            lot_m2=lot_m2,
            bedrooms=bedrooms,
            property_type_text=details.get("kategorija") or _infer_type_from_url(url),
            municipality_text=municipality_text,
            neighborhood_text=neighborhood_text,
            year_built=year_built,
            condition_text=condition_text,
            floor_text=floor_text,
            total_floors=total_floors,
            energy_class_text=energy_class_text,
            heating_text=heating_text,
            listed_by_text=listed_by_text,
            agency_name=agency_name,
            image_urls=image_urls[:5],
            raw_data={"details": details, "card_data": card_data, "title": title},
        )
```

- [ ] **Step 2: Run tests — verify they pass**

```bash
pytest tests/sources/test_kvadratko.py -v
```

Expected:
```
PASSED tests/sources/test_kvadratko.py::test_kvadratko_parse_extracts_core_fields
PASSED tests/sources/test_kvadratko.py::test_kvadratko_list_search_urls_covers_pgz
```

If a field assertion fails (price, area, etc.), inspect the fixture HTML to find the actual selector path and adjust the corresponding extraction logic in `parse()`.

- [ ] **Step 3: Lint and typecheck**

```bash
ruff check scraper/sources/kvadratko.py --fix && pyright scraper/sources/kvadratko.py
```

Expected: no errors.

- [ ] **Step 4: Commit adapter**

```bash
git add scraper/sources/kvadratko.py
git commit -m "feat(scraper): add KvadratkoAdapter for kvadratko.hr"
```

---

### Task 4: Register adapter in scraper pipeline

**Files:**
- Modify: `scraper/main.py`

- [ ] **Step 1: Add import**

In `scraper/main.py`, add after the existing source imports (around line 29):

```python
from scraper.sources.kvadratko import KvadratkoAdapter
```

- [ ] **Step 2: Add to HTTPX_ADAPTER_CLASSES**

Replace `HTTPX_ADAPTER_CLASSES` (lines 38–43):

```python
HTTPX_ADAPTER_CLASSES: list[type[SourceAdapter]] = [
    CrozillaAdapter,
    DuxAdapter,
    DogmaAdapter,
    SpatiumAdapter,
    KvadratkoAdapter,
]
```

- [ ] **Step 3: Lint and typecheck**

```bash
ruff check scraper/main.py && pyright scraper/main.py
```

Expected: no errors.

- [ ] **Step 4: Run full test suite to check for regressions**

```bash
pytest tests/ -v --ignore=tests/sources/test_kvadratko.py -x
```

Expected: all pre-existing tests pass.

- [ ] **Step 5: Commit**

```bash
git add scraper/main.py
git commit -m "feat(scraper): register KvadratkoAdapter in pipeline"
```

---

### Task 5: Create GitHub repository and push

- [ ] **Step 1: Verify gh CLI is authenticated**

```bash
gh auth status
```

Expected: shows `Logged in to github.com as {username}`.  
If not authenticated: run `gh auth login` and follow prompts.

- [ ] **Step 2: Create public repo and add remote**

```bash
gh repo create find-me-a-house --public --source=. --remote=origin
```

Expected: `✓ Created repository {username}/find-me-a-house on GitHub`

- [ ] **Step 3: Push current branch as master**

```bash
git push -u origin feat/phase-1-foundation:master
```

Expected:
```
Branch 'feat/phase-1-foundation' set up to track remote branch 'master' of 'origin'.
```

- [ ] **Step 4: Confirm repo is live**

```bash
gh repo view
```

Expected: displays repo name, URL, and confirms `master` branch exists with commits.
