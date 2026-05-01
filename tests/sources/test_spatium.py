from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.spatium import SpatiumAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "spatium"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_spatium_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = SpatiumAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://www.spatium-nekretnine.com/ponuda/stan-rijeka-centar-12345")
    assert listing.source_site == SourceSite.SPATIUM
    assert listing.title  # any non-empty
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # extracted from URL
    assert listing.image_urls  # at least one image
