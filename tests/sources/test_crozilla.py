from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.crozilla import CrozillaAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "crozilla"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_crozilla_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = CrozillaAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://www.crozilla-nekretnine.com/nekretnina/stan-rijeka-pecine-12345")
    assert listing.source_site == SourceSite.CROZILLA
    assert listing.title
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id
    assert listing.image_urls
