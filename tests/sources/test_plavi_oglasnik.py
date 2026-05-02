from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.plavi_oglasnik import PlaviOglasnikAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "plavi_oglasnik"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_plavi_oglasnik_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = PlaviOglasnikAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://oglasnik.hr/stanovi-prodaja/projekt-umag-zgrada-b-stan-4-prizemlje-oglas-6781582")
    assert listing.source_site == SourceSite.PLAVI_OGLASNIK
    assert listing.title  # any non-empty
    assert listing.price_eur is not None and listing.price_eur > 0
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # extracted from URL
    assert listing.image_urls  # at least one image
