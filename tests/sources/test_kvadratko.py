from pathlib import Path

from scraper.http_client import PoliteClient
from scraper.sources.kvadratko import KvadratkoAdapter
from shared.schema import SourceSite

FIXTURES = Path(__file__).parent.parent / "fixtures" / "kvadratko"
URL = "https://www.kvadratko.hr/hr/prodaja/stan/o/22192/stan-5-novogradnja-crikvenica-2s-db-terasa-vpm"


def _read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_kvadratko_parse_extracts_core_fields() -> None:
    html = _read("listing_page.html")
    adapter = KvadratkoAdapter(client=PoliteClient())
    listing = adapter.parse(html, URL)

    assert listing.source_site == SourceSite.KVADRATKO
    assert "Crikvenica" in listing.title
    assert listing.price_eur == 243000
    assert listing.area_m2 == 54.0
    assert listing.energy_class_text == "A"
    assert listing.year_built == 2024
    assert listing.bedrooms == 3
    assert listing.condition_text is not None
    assert listing.floor_text is not None
    assert listing.listed_by_text == "agencija"
    assert listing.image_urls
    assert listing.source_listing_id == "22192"


def test_kvadratko_list_search_urls_covers_pgz() -> None:
    adapter = KvadratkoAdapter(client=PoliteClient())
    urls = adapter.list_search_urls()

    assert len(urls) >= 4
    assert all("primorsko-goranska" in u for u in urls)
    assert any("stan" in u for u in urls)
    assert any("kuca" in u for u in urls)
    assert any("zemljiste" in u for u in urls)
