from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.dux import DuxAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "dux"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_dux_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = DuxAdapter(client=PoliteClient())
    listing = adapter.parse(
        html, "https://www.dux-nekretnine.hr/ponuda/kuca-opatija-12345"
    )
    assert listing.source_site == SourceSite.DUX
    assert listing.title  # any non-empty
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # extracted from URL
    assert listing.image_urls  # at least one image
