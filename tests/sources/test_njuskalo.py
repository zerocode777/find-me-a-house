from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.njuskalo import NjuskaloAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "njuskalo"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_njuskalo_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = NjuskaloAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://www.njuskalo.hr/nekretnine/stan-rijeka-65m2-12345")
    assert listing.source_site == SourceSite.NJUSKALO
    assert listing.title  # any non-empty
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # extracted from URL
    assert listing.image_urls  # at least one image
