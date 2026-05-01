"""Scraper pipeline orchestrator: adapter -> normalize -> dedup -> images -> DB."""
from __future__ import annotations

import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import structlog
from sqlalchemy.orm import Session

from scraper.dedup import attach_or_create
from scraper.images import ImageFetcher
from scraper.normalize import Normalizer
from scraper.sources.base import SourceAdapter
from shared.db import ScrapeRun
from shared.schema import ScrapeStatus

log = structlog.get_logger()


@dataclass
class PipelineConfig:
    images_dir: Path
    geocode_cache_path: Path
    offline_geocode: bool = False
    image_max_width: int = 1024
    images_per_listing: int = 5


class ScraperPipeline:
    def __init__(
        self,
        adapters: list[SourceAdapter],
        session_factory: Callable[[], Session],
        config: PipelineConfig,
    ) -> None:
        self.adapters = adapters
        self.session_factory = session_factory
        self.config = config
        self.normalizer = Normalizer(
            geocode_cache_path=config.geocode_cache_path,
            offline=config.offline_geocode,
        )
        self.image_fetcher = ImageFetcher(
            images_dir=config.images_dir,
            max_width=config.image_max_width,
            max_per_listing=config.images_per_listing,
        )

    async def run_all(self) -> None:
        for adapter in self.adapters:
            try:
                await self._run_adapter(adapter)
            except Exception as exc:
                # _run_adapter normally records its own failure; this only fires
                # if something escaped its inner handlers (e.g. session_factory).
                log.error("adapter_top_level_failed", site=adapter.site_id.value, error=str(exc))
                self._record_failure(adapter, str(exc), traceback.format_exc())

    async def _run_adapter(self, adapter: SourceAdapter) -> None:
        session = self.session_factory()
        run = ScrapeRun(
            source_site=adapter.site_id,
            started_at=datetime.now(UTC),
            status=ScrapeStatus.RUNNING,
            listings_found=0,
            listings_new=0,
        )
        session.add(run)
        session.commit()

        listings_found = 0
        listings_new = 0
        partial_errors: list[str] = []

        try:
            for search_url in adapter.list_search_urls():
                listing_urls = await adapter.fetch_listing_urls(search_url)
                for listing_url in listing_urls:
                    try:
                        raw = await adapter.fetch_listing(listing_url)
                        canon = self.normalizer.normalize(raw)
                        result = attach_or_create(session, canon, raw)
                        session.flush()
                        if raw.image_urls:
                            await self.image_fetcher.fetch_for(
                                session, result.db_listing, raw.image_urls
                            )
                        session.commit()
                        listings_found += 1
                        if result.was_new:
                            listings_new += 1
                    except Exception as exc:
                        session.rollback()
                        partial_errors.append(f"{listing_url}: {exc}")
                        log.warning("listing_failed", url=listing_url, error=str(exc))

            run.completed_at = datetime.now(UTC)
            run.listings_found = listings_found
            run.listings_new = listings_new
            run.status = ScrapeStatus.PARTIAL if partial_errors else ScrapeStatus.SUCCESS
            if partial_errors:
                run.error_message = "\n".join(partial_errors[:50])
            session.commit()
        except Exception as exc:
            run.completed_at = datetime.now(UTC)
            run.status = ScrapeStatus.FAILED
            run.error_message = f"{exc}\n{traceback.format_exc()}"
            run.listings_found = listings_found
            run.listings_new = listings_new
            session.commit()
            log.error("adapter_run_failed", site=adapter.site_id.value, error=str(exc))
        finally:
            session.close()

    def _record_failure(self, adapter: SourceAdapter, message: str, tb: str) -> None:
        session = self.session_factory()
        try:
            existing_running = (
                session.query(ScrapeRun)
                .filter_by(source_site=adapter.site_id, status=ScrapeStatus.RUNNING)
                .order_by(ScrapeRun.started_at.desc())
                .first()
            )
            if existing_running is not None:
                existing_running.completed_at = datetime.now(UTC)
                existing_running.status = ScrapeStatus.FAILED
                existing_running.error_message = f"{message}\n{tb}"
            else:
                session.add(ScrapeRun(
                    source_site=adapter.site_id,
                    started_at=datetime.now(UTC),
                    completed_at=datetime.now(UTC),
                    status=ScrapeStatus.FAILED,
                    listings_found=0,
                    listings_new=0,
                    error_message=f"{message}\n{tb}",
                ))
            session.commit()
        finally:
            session.close()
