from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.dogma import DogmaAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "dogma"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_dogma_parse_extracts_core_fields():
    html = _read("listing_page.html")
    adapter = DogmaAdapter(client=PoliteClient())
    listing = adapter.parse(html, "https://dogma-nekretnine.com/stan/stan-4082-m2-300-m-od-mora")
    assert listing.source_site == SourceSite.DOGMA
    assert listing.title  # any non-empty
    # Dogma may show "Cijena na upit"
    assert listing.area_m2 is not None and listing.area_m2 > 0
    assert listing.source_listing_id  # slug-based ID
    assert listing.image_urls  # at least one image (og:image)
