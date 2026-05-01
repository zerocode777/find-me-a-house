from unittest.mock import AsyncMock

import pytest

from scraper.pipeline import PipelineConfig, ScraperPipeline
from scraper.sources.base import SourceAdapter
from shared.db import Listing as DbListing
from shared.db import ListingSource, ScrapeRun
from shared.schema import RawListing, ScrapeStatus, SourceSite


class StubAdapter(SourceAdapter):
    site_id = SourceSite.NJUSKALO

    def list_search_urls(self) -> list[str]:
        return ["https://stub/search"]

    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        return ["https://stub/listing/1", "https://stub/listing/2"]

    async def fetch_listing(self, url: str) -> RawListing:
        return RawListing(
            source_site=SourceSite.NJUSKALO, source_url=url,
            source_listing_id=url.split("/")[-1],
            title="Stan Rijeka", price_eur=185000, area_m2=65.0, rooms_text="2.5-soban",
            property_type_text="stan", municipality_text="Rijeka", neighborhood_text="Trsat",
            heating_text="centralno", listed_by_text="privatno",
            image_urls=[], raw_data={},
        )

    def parse(self, html: str, url: str) -> RawListing:
        raise NotImplementedError


class FailingAdapter(SourceAdapter):
    site_id = SourceSite.DOGMA

    def list_search_urls(self) -> list[str]:
        return ["https://stub/search"]

    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        raise RuntimeError("simulated failure")

    async def fetch_listing(self, url: str) -> RawListing:
        raise NotImplementedError

    def parse(self, html: str, url: str) -> RawListing:
        raise NotImplementedError


@pytest.mark.asyncio
async def test_pipeline_writes_listings_and_audit(tmp_path, db_session):
    config = PipelineConfig(
        images_dir=tmp_path / "images",
        geocode_cache_path=tmp_path / "g.json",
        offline_geocode=True,
    )
    pipeline = ScraperPipeline(
        adapters=[StubAdapter(client=AsyncMock())],
        session_factory=lambda: db_session,
        config=config,
    )
    await pipeline.run_all()
    sources = db_session.query(ListingSource).all()
    listings = db_session.query(DbListing).all()
    runs = db_session.query(ScrapeRun).all()
    assert len(sources) == 2
    # Same fingerprint (price/area/rooms identical) -> dedup may merge.
    assert 1 <= len(listings) <= 2
    assert len(runs) == 1
    assert runs[0].status == ScrapeStatus.SUCCESS
    assert runs[0].listings_found == 2


@pytest.mark.asyncio
async def test_pipeline_isolates_adapter_failure(tmp_path, db_session):
    config = PipelineConfig(
        images_dir=tmp_path / "images",
        geocode_cache_path=tmp_path / "g.json",
        offline_geocode=True,
    )
    pipeline = ScraperPipeline(
        adapters=[StubAdapter(client=AsyncMock()), FailingAdapter(client=AsyncMock())],
        session_factory=lambda: db_session,
        config=config,
    )
    await pipeline.run_all()
    runs = db_session.query(ScrapeRun).order_by(ScrapeRun.source_site).all()
    assert len(runs) == 2
    statuses = {r.source_site: r.status for r in runs}
    assert statuses[SourceSite.NJUSKALO] == ScrapeStatus.SUCCESS
    assert statuses[SourceSite.DOGMA] == ScrapeStatus.FAILED
