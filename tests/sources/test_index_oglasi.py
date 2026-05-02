from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.index_oglasi import IndexOglasiAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "index_oglasi"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_index_oglasi_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = IndexOglasiAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://www.index.hr/oglasi/nekretnine/prodaja-stanova/oglas/stan-pescenica-zitnjak-ferenscica-60m2-2-sobni/7356608")
    assert listing.source_site == SourceSite.INDEX_OGLASI
    assert listing.title
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id
    assert listing.image_urls
