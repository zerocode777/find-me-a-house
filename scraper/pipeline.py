"""Scraper pipeline orchestrator: adapter -> normalize -> dedup -> images -> DB."""
from __future__ import annotations

import re
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import structlog
import yaml
from sqlalchemy.orm import Session

from scraper.dedup import attach_or_create
from scraper.images import ImageFetcher
from scraper.normalize import Normalizer
from scraper.sources.base import SourceAdapter
from shared.db import ScrapeRun
from shared.schema import RawListing, ScrapeStatus

log = structlog.get_logger()

# Hard region + sale filters applied at the pipeline level. Each adapter's
# search URL is national (the sites don't always offer a clean PGZ-only filter
# at the URL layer), so we drop everything outside the whitelist before write.
_REFERENCE_DIR = Path(__file__).parent / "reference"


def _load_pgz_municipalities() -> set[str]:
    data = yaml.safe_load((_REFERENCE_DIR / "municipalities.yaml").read_text(encoding="utf-8"))
    names: set[str] = set()
    for n in data.get("priority", []):
        names.add(n.lower())
    for n in data.get("others", []):
        names.add(n.lower())
    return names


PGZ_NAMES = _load_pgz_municipalities()

# Patterns that mean "this is a rental listing" — we only want prodaja (sale).
NAJAM_PATTERN = re.compile(
    r"\b(najam|iznajml|za najam|rent|na najam|long[- ]?term)\b",
    re.IGNORECASE,
)


def _is_pgz(municipality: str | None) -> bool:
    if not municipality:
        return False
    return municipality.lower() in PGZ_NAMES


def _is_najam(raw: RawListing) -> bool:
    haystack = " ".join(
        s for s in (raw.title, raw.description, raw.source_url) if s
    )
    return bool(NAJAM_PATTERN.search(haystack))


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
        if not self.adapters:
            return
        # Each adapter declares its own client (PoliteClient or PlaywrightClient).
        # We open every UNIQUE client object once for the whole run, share the
        # entered version across adapters that use it, and close them all at the
        # end. AsyncMock clients (used in tests) silently no-op.
        unique_clients: list[object] = []
        seen: set[int] = set()
        for adapter in self.adapters:
            cid = id(adapter.client)
            if cid not in seen:
                seen.add(cid)
                unique_clients.append(adapter.client)

        opened: list[object] = []
        try:
            for client in unique_clients:
                try:
                    entered = await client.__aenter__()  # type: ignore[attr-defined]
                except (AttributeError, TypeError):
                    continue
                opened.append(client)
                # Re-point every adapter using this client to the entered version
                for adapter in self.adapters:
                    if id(adapter.client) == id(client):
                        adapter.client = entered  # type: ignore[assignment]

            for adapter in self.adapters:
                try:
                    await self._run_adapter(adapter)
                except Exception as exc:
                    log.error(
                        "adapter_top_level_failed",
                        site=adapter.site_id.value,
                        error=str(exc),
                    )
                    self._record_failure(adapter, str(exc), traceback.format_exc())
        finally:
            for client in opened:
                try:
                    await client.__aexit__(None, None, None)  # type: ignore[attr-defined]
                except Exception as exc:
                    log.warning("client_close_failed", error=str(exc))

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
                        # Drop rentals — spec says buy-only.
                        if _is_najam(raw):
                            log.debug("listing_skipped_najam", url=listing_url)
                            continue
                        canon = self.normalizer.normalize(raw)
                        # Drop listings outside Primorsko-goranska zupanija.
                        if not _is_pgz(canon.municipality):
                            log.debug(
                                "listing_skipped_outside_pgz",
                                url=listing_url,
                                municipality=canon.municipality,
                            )
                            continue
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
