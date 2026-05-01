"""Nekretnine.hr adapter (nekretnine.hr)."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper.sources.base import SourceAdapter
from shared.schema import RawListing, SourceSite

BASE = "https://www.nekretnine.hr"
SEARCH_PATHS = [
    "/oglasi-prodaja/rijeka/stan",
    "/oglasi-prodaja/rijeka/kuca",
    "/oglasi-prodaja/primorsko-goranska/stan",
    "/oglasi-prodaja/primorsko-goranska/kuca",
]
LISTING_ID_RE = re.compile(r"-(\d+)/?$")
PRICE_RE = re.compile(r"([\d.,]+)\s*€")
AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m²")


class NekretnineHrAdapter(SourceAdapter):
    """Adapter for nekretnine.hr aggregator listings."""

    site_id = SourceSite.NEKRETNINE_HR

    def list_search_urls(self) -> list[str]:
        """Return all paginated search URLs for PGŽ buy listings."""
        return [urljoin(BASE, p) for p in SEARCH_PATHS]

    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        """Paginate a search URL and collect listing detail URLs."""
        urls: list[str] = []
        page = 1
        while True:
            paged = f"{search_url}?page={page}" if page > 1 else search_url
            resp = await self.client.get(paged)
            if resp.status_code != 200:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            page_urls = [
                urljoin(BASE, str(a["href"]))
                for a in soup.select("a[href*='/oglas/']")
                if a.get("href")
            ]
            page_urls = list(dict.fromkeys(page_urls))
            if not page_urls:
                break
            urls.extend(page_urls)
            page += 1
            if page > 50:
                break
        return list(dict.fromkeys(urls))

    async def fetch_listing(self, url: str) -> RawListing:
        """Fetch and parse a single listing detail page."""
        resp = await self.client.get(url)
        resp.raise_for_status()
        return self.parse(resp.text, url)

    def parse(self, html: str, url: str) -> RawListing:
        """Parse listing HTML into a RawListing."""
        soup = BeautifulSoup(html, "lxml")
        title_el = soup.select_one("h1")
        title = title_el.get_text(strip=True) if title_el else "Untitled"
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
        # image URLs — nekretnine.hr stores images under /files/ or /listing/
        image_urls: list[str] = []
        for img in soup.select("img"):
            src = img.get("src") or img.get("data-src")
            if src and isinstance(src, str) and src.startswith("http") and (
                "/files/" in src or "/listing/" in src
            ):
                image_urls.append(src)
        # detail dl/dt mapping
        details: dict[str, str] = {}
        for dt in soup.select("dt"):
            dd = dt.find_next_sibling("dd")
            if dd:
                details[dt.get_text(strip=True).lower()] = dd.get_text(strip=True)

        year_built_str = details.get("godina izgradnje", "")
        year_built = int(year_built_str) if year_built_str.isdigit() else None

        return RawListing(
            source_site=SourceSite.NEKRETNINE_HR,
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
            year_built=year_built,
            condition_text=details.get("stanje"),
            floor_text=details.get("kat"),
            energy_class_text=details.get("energetski razred"),
            heating_text=details.get("grijanje"),
            listed_by_text=details.get("vrsta oglasa") or details.get("oglasivač"),
            agency_name=details.get("agencija"),
            image_urls=image_urls[:5],
            raw_data={"details": details, "title": title},
        )
