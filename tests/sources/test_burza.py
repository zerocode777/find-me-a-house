from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.burza import BurzaAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "burza"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_burza_parse_extracts_core_fields() -> None:
    html = _read("listing_page.html")
    adapter = BurzaAdapter(client=PoliteClient())
    listing = adapter.parse(
        html,
        "https://www.burza-nekretnina.com/property/90-kuca-samobor-550-m2-anindol-prodaja",
    )
    assert listing.source_site == SourceSite.BURZA
    assert listing.title  # any non-empty
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # extracted from URL
    assert listing.image_urls  # at least one image
