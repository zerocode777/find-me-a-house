"""Scraper CLI entrypoint."""
from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

import structlog
import uvicorn
from dotenv import load_dotenv
from sqlalchemy.orm import sessionmaker

from scraper import server as scrape_server
from scraper.http_client import PoliteClient
from scraper.pipeline import PipelineConfig, ScraperPipeline
from scraper.playwright_client import PlaywrightClient
from scraper.sources.base import SourceAdapter
from scraper.sources.burza import BurzaAdapter
from scraper.sources.burza_oglasi import BurzaOglasiAdapter
from scraper.sources.crozilla import CrozillaAdapter
from scraper.sources.dogma import DogmaAdapter
from scraper.sources.dux import DuxAdapter
from scraper.sources.index_oglasi import IndexOglasiAdapter
from scraper.sources.kvadratko import KvadratkoAdapter
from scraper.sources.nekretnine_hr import NekretnineHrAdapter
from scraper.sources.njuskalo import NjuskaloAdapter
from scraper.sources.plavi_oglasnik import PlaviOglasnikAdapter
from scraper.sources.spatium import SpatiumAdapter
from scraper.sources.svehrnekretnine import SveHrNekretnineAdapter
from shared.db import init_db
from shared.logging import setup_logging
from shared.schema import SourceSite

log = structlog.get_logger()

# Adapters split by fetcher requirement. Sites with bot detection (Cloudflare,
# ShieldSquare) or SPA-rendered listings need a real headless browser.
HTTPX_ADAPTER_CLASSES: list[type[SourceAdapter]] = [
    CrozillaAdapter,
    DuxAdapter,
    DogmaAdapter,
    SpatiumAdapter,
    KvadratkoAdapter,
]
PLAYWRIGHT_ADAPTER_CLASSES: list[type[SourceAdapter]] = [
    NjuskaloAdapter,
    IndexOglasiAdapter,
    PlaviOglasnikAdapter,
    BurzaAdapter,
    BurzaOglasiAdapter,
    NekretnineHrAdapter,
    SveHrNekretnineAdapter,
]
ADAPTER_CLASSES: list[type[SourceAdapter]] = HTTPX_ADAPTER_CLASSES + PLAYWRIGHT_ADAPTER_CLASSES


def _build_adapters(
    httpx_client: PoliteClient,
    playwright_client: PlaywrightClient,
    only: SourceSite | None,
) -> list[SourceAdapter]:
    adapters: list[SourceAdapter] = []
    for cls in HTTPX_ADAPTER_CLASSES:
        adapters.append(cls(client=httpx_client))
    for cls in PLAYWRIGHT_ADAPTER_CLASSES:
        adapters.append(cls(client=playwright_client))  # type: ignore[arg-type]
    if only:
        adapters = [a for a in adapters if a.site_id == only]
    return adapters


def _build_pipeline(only: SourceSite | None = None) -> ScraperPipeline:
    load_dotenv()
    db_path = os.environ.get("DATABASE_PATH", "data/findmeahouse.db")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    engine = init_db(f"sqlite:///{db_path}")
    Session = sessionmaker(bind=engine)  # noqa: N806
    httpx_client = PoliteClient()
    playwright_client = PlaywrightClient()
    config = PipelineConfig(
        images_dir=Path(os.environ.get("IMAGES_DIR", "data/images")),
        geocode_cache_path=Path(os.environ.get("GEOCODE_CACHE_PATH", "data/geocode_cache.json")),
    )
    return ScraperPipeline(
        adapters=_build_adapters(httpx_client, playwright_client, only),
        session_factory=Session,
        config=config,
    )


async def _run_once(only: SourceSite | None) -> None:
    pipeline = _build_pipeline(only)
    await pipeline.run_all()


async def _run_server() -> None:
    scrape_server.set_pipeline_factory(lambda: _build_pipeline(None))
    config = uvicorn.Config(
        scrape_server.app,
        host="127.0.0.1",
        port=int(os.environ.get("SCRAPER_REFRESH_PORT", "4568")),
        log_level="info",
    )
    server = uvicorn.Server(config)
    await server.serve()


def main() -> None:
    parser = argparse.ArgumentParser(prog="scraper")
    parser.add_argument("--once", action="store_true", help="run a single scrape and exit")
    parser.add_argument("--server", action="store_true", help="run refresh HTTP server")
    parser.add_argument("--source", type=str, help="restrict to a single source_site")
    parser.add_argument("--dry-run", action="store_true", help="no DB writes (not yet implemented)")
    parser.add_argument("--repair", action="store_true", help="re-normalize from stored raw_data")
    args = parser.parse_args()

    load_dotenv()
    log_dir = Path(os.environ.get("LOGS_DIR", "data/logs"))
    log_level = os.environ.get("LOG_LEVEL", "INFO")
    setup_logging("scraper", log_dir, level=log_level)

    only = SourceSite(args.source) if args.source else None

    if args.server:
        asyncio.run(_run_server())
    elif args.repair:
        from scraper.repair import run_repair
        run_repair()
    elif args.once:
        asyncio.run(_run_once(only))
    else:
        parser.error("specify --once, --server, or --repair")


if __name__ == "__main__":
    main()
