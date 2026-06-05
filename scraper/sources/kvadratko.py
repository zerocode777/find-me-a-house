"""Kvadratko adapter (kvadratko.hr)."""

from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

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
PRICE_RE = re.compile(r"([\d][\d\s.]*\d)\s*€")
AREA_RE = re.compile(r"([\d.,]+)\s*m")
IMAGE_ID_RE = re.compile(r"/(ext-[a-f0-9]+)-\d+\.")

_URL_TYPE_MAP = [
    ("poslovni-prostor", "poslovni prostor"),
    ("zemljiste", "zemljište"),
    ("kuca", "kuća"),
    ("stan", "stan"),
]


def _infer_type_from_url(url: str) -> str | None:
    """Infer property type from URL path segments."""
    for fragment, label in _URL_TYPE_MAP:
        if fragment in url:
            return label
    return None


def _parse_area(text: str) -> float | None:
    """Extract a numeric area value (m²) from a text string."""
    m = AREA_RE.search(text)
    if not m:
        return None
    raw = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _extract_price(title_el: Tag | None) -> int | None:
    """Extract price in EUR from the sibling div of the title element."""
    if not title_el:
        return None
    price_container = title_el.find_next_sibling()
    if not price_container:
        return None
    price_text = price_container.get_text(" ", strip=True)
    m = PRICE_RE.match(price_text.strip())
    if not m:
        return None
    num = m.group(1).replace(" ", "").replace(".", "").replace(",", "")
    return int(num) if num.isdigit() else None


class KvadratkoAdapter(SourceAdapter):
    """Source adapter for kvadratko.hr (HTTPX, server-rendered HTML)."""

    site_id = SourceSite.KVADRATKO

    def list_search_urls(self) -> list[str]:
        """Return search URLs covering PGŽ buy listings."""
        return [urljoin(BASE, p) for p in SEARCH_PATHS]

    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        """Paginate a search URL and return all listing-detail URLs."""
        urls: list[str] = []
        page = 1
        while True:
            paged = f"{search_url}?Page={page}" if page > 1 else search_url
            resp = await self.client.get(paged)
            if resp.status_code != 200:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            page_urls = list(
                dict.fromkeys(
                    urljoin(BASE, str(a["href"]))
                    for a in soup.select("main a[href*='/o/']")
                    if a.get("href")
                )
            )
            if not page_urls:
                break
            urls.extend(page_urls)
            page += 1
            if page > 50:
                break
        return list(dict.fromkeys(urls))

    async def fetch_listing(self, url: str) -> RawListing:
        """Fetch one listing's detail page and return a parsed RawListing."""
        resp = await self.client.get(url)
        resp.raise_for_status()
        return self.parse(resp.text, url)

    def parse(self, html: str, url: str) -> RawListing:
        """Parse a listing detail page HTML into a RawListing."""
        soup = BeautifulSoup(html, "lxml")

        title_el = soup.select_one("h1")
        title = title_el.get_text(strip=True) if title_el else "Untitled"

        # Price: sibling div of h1 contains "243 000 € 4 498 €/m²"
        price_eur = _extract_price(title_el)

        # Listing ID from URL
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

        area_m2 = _parse_area(details.get("stambena površina", "") or details.get("površina", ""))
        lot_m2 = _parse_area(details.get("površina zemljišta", ""))

        # Location: "Primorsko-goranska, Crikvenica[, Neighborhood]"
        location_raw = details.get("lokacija", "")
        loc_parts = [p.strip() for p in location_raw.split(",")]
        municipality_text = (
            loc_parts[1] if len(loc_parts) >= 2 else (loc_parts[0] if loc_parts else None)
        )
        neighborhood_text = loc_parts[2] if len(loc_parts) >= 3 else None

        energy_class_text = details.get("energetski certifikat")

        year_built_str = details.get("godina izgradnje", "")
        year_built = int(year_built_str) if year_built_str.isdigit() else None

        bedrooms_str = details.get("odvojenih spavaćih soba", "")
        bedrooms = int(bedrooms_str) if bedrooms_str.isdigit() else None

        # Floor and total floors from "katovi" card: "2 Ukupno katova: 2"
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

        # Listed by: agency if oglasivac link present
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
            p.get_text(strip=True) for p in soup.select("main p") if p.get_text(strip=True)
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
