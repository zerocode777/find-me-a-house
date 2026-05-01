from scraper.normalize import (
    Normalizer,
    convert_to_eur,
    match_synonym,
    normalize_neighborhood,
    parse_floor,
    parse_rooms,
)
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
    RawListing,
    SourceSite,
)


def test_parse_rooms_handles_croatian_formats():
    assert parse_rooms("2-soban") == 2.0
    assert parse_rooms("3.5-soban") == 3.5
    assert parse_rooms("2 + 1") == 3.0
    assert parse_rooms("garsonijera") == 1.0
    assert parse_rooms("4+") == 4.0
    assert parse_rooms(None) is None
    assert parse_rooms("") is None


def test_parse_floor_handles_sentinels():
    floor, is_attic = parse_floor("prizemlje")
    assert floor == 0 and not is_attic
    assert parse_floor("visoko prizemlje") == (-1, False)
    assert parse_floor("suteren") == (-2, False)
    assert parse_floor("potkrovlje") == (None, True)
    assert parse_floor("3. kat") == (3, False)
    assert parse_floor("1") == (1, False)


def test_normalize_neighborhood_canonicalizes():
    assert normalize_neighborhood("Kvart Trsata") == "Trsat"
    assert normalize_neighborhood("naselje Pecine") == "Pećine"
    assert normalize_neighborhood("nepoznato selo") == "nepoznato selo"  # passthrough
    assert normalize_neighborhood(None) is None


def test_match_synonym_dictionary_lookup():
    assert match_synonym("centralno grijanje", "heating") == Heating.CENTRAL.value
    assert match_synonym("plinsko", "heating") == Heating.GAS.value
    assert match_synonym("nepoznat termin", "heating") is None


def test_convert_to_eur_passes_through_eur():
    assert convert_to_eur(price_eur=100000, price_hrk=None) == 100000


def test_convert_to_eur_converts_hrk():
    # 100000 EUR @ 7.5345 = 753450 HRK
    assert convert_to_eur(price_eur=None, price_hrk=753450) == 100000


def test_normalize_full_raw_listing(tmp_path):
    raw = RawListing(
        source_site=SourceSite.NJUSKALO,
        source_url="https://example.com/x-12345",
        source_listing_id="12345",
        title="Stan Trsat 65m2",
        description="Centralno grijanje, balkon, pogled na more",
        price_eur=185000,
        area_m2=65.0,
        rooms_text="2.5-soban",
        property_type_text="stan",
        municipality_text="Rijeka",
        neighborhood_text="Trsata",
        floor_text="3. kat",
        condition_text="renovirano",
        heating_text="centralno",
        energy_class_text="C",
        listed_by_text="agencija",
        raw_data={},
    )
    n = Normalizer(geocode_cache_path=tmp_path / "g.json", offline=True)
    listing = n.normalize(raw)
    assert listing.price_eur == 185000
    assert listing.rooms == 2.5
    assert listing.property_type == PropertyType.APARTMENT
    assert listing.municipality == "Rijeka"
    assert listing.neighborhood == "Trsat"
    assert listing.floor == 3
    assert listing.is_attic is False
    assert listing.condition == Condition.RENOVATED
    assert listing.heating == Heating.CENTRAL
    assert listing.energy_class == EnergyClass.C
    assert listing.listed_by == ListedBy.AGENCY
