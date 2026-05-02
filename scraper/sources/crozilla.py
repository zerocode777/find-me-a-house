"""Crozilla adapter (crozilla.com)."""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scraper.sources.base import SourceAdapter
from shared.schema import RawListing, SourceSite

BASE = "https://www.crozilla.com"
SEARCH_PATHS = [
    "/na_prodaju-stanovi/rijeka",
    "/na_prodaju-kuce/rijeka",
    "/na_prodaju-stanovi/primorsko-goranska",
    "/na_prodaju-kuce/primorsko-goranska",
]
LISTING_ID_RE = re.compile(r"/(\d{5,})/?$")
PRICE_RE = re.compile(r"€\s*([\d.,]+)|([\d.,]+)\s*€")
AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*m²")
IMAGE_HOST_RE = re.compile(r"https?://m\d+\.spitogatos\.gr/.+\.jpg", re.IGNORECASE)


class CrozillaAdapter(SourceAdapter):
    site_id = SourceSite.CROZILLA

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
            page_urls: list[str] = []
            for a in soup.select("a[href*='/nekretnina/']"):
                href = a.get("href")
                if href:
                    page_urls.append(urljoin(BASE, str(href)))
            page_urls = list(dict.fromkeys(page_urls))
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
        title_el = soup.select_one("h1")
        title = title_el.get_text(strip=True) if title_el else "Untitled"
        text = soup.get_text(" ", strip=True)
        price_m = PRICE_RE.search(text)
        price_eur: int | None = None
        if price_m:
            num = (price_m.group(1) or price_m.group(2) or "").replace(".", "").replace(",", "")
            if num.isdigit():
                price_eur = int(num)
        area_m = AREA_RE.search(text)
        area_m2 = float(area_m.group(1).replace(",", ".")) if area_m else None
        listing_id_m = LISTING_ID_RE.search(url.rstrip("/"))
        listing_id = listing_id_m.group(1) if listing_id_m else url

        desc_el = soup.select_one(".description, [itemprop='description'], .property-description")
        description = desc_el.get_text("\n", strip=True) if desc_el else None

        # image URLs — Crozilla uses spitogatos.gr CDN
        image_urls: list[str] = []
        seen: set[str] = set()
        for img in soup.select("img"):
            for attr in ("src", "data-src", "data-original"):
                raw = img.get(attr)
                if not raw:
                    continue
                src = str(raw)
                if IMAGE_HOST_RE.match(src) and src not in seen:
                    seen.add(src)
                    image_urls.append(src)
                    break

        details: dict[str, str] = {}
        for dt in soup.select("dt"):
            dd = dt.find_next_sibling("dd")
            if dd:
                details[dt.get_text(strip=True).lower()] = dd.get_text(" ", strip=True)

        year_built_str = details.get("godina izgradnje", "")
        year_built = int(year_built_str) if year_built_str.isdigit() else None

        return RawListing(
            source_site=SourceSite.CROZILLA,
            source_url=url,
            source_listing_id=listing_id,
            title=title,
            description=description,
            price_eur=price_eur,
            area_m2=area_m2,
            rooms_text=details.get("broj soba") or details.get("sobe"),
            property_type_text=details.get("tip nekretnine") or details.get("vrsta nekretnine"),
            municipality_text=details.get("grad") or details.get("lokacija") or details.get("regija"),
            neighborhood_text=details.get("kvart") or details.get("naselje"),
            year_built=year_built,
            condition_text=details.get("stanje"),
            floor_text=details.get("kat"),
            energy_class_text=details.get("energetski razred"),
            heating_text=details.get("grijanje"),
            listed_by_text=details.get("vrsta oglasa") or details.get("oglasivač"),
            agency_name=details.get("agencija") or details.get("ime agencije"),
            image_urls=image_urls[:5],
            raw_data={"details": details, "title": title},
        )
