"""Real-browser fetcher for sites with bot protection (Cloudflare, ShieldSquare,
SPAs that need JS to render listings).

Mirrors the surface area of PoliteClient.get() — returns a small Response-like
object with .status_code and .text, supports `async with` lifecycle, and
enforces per-host rate limiting.
"""
from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import structlog

log = structlog.get_logger()

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
)


@dataclass
class PlaywrightResponse:
    status_code: int
    text: str
    url: str

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code} for {self.url}")


class PlaywrightClient:
    """Async client that drives a headless Chromium via Playwright."""

    def __init__(
        self,
        min_delay_per_host: float = 3.0,
        max_delay_per_host: float = 5.0,
        headless: bool = True,
        navigation_timeout_ms: int = 30000,
        post_load_wait_ms: int = 1500,
    ) -> None:
        self._min_delay = min_delay_per_host
        self._max_delay = max_delay_per_host
        self._headless = headless
        self._nav_timeout = navigation_timeout_ms
        self._post_load_wait = post_load_wait_ms
        self._last_request_at: dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._playwright = None
        self._browser = None
        self._context = None

    async def __aenter__(self) -> PlaywrightClient:
        # Lazy import — Playwright is heavy; only pay the cost when used.
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self._headless)
        self._context = await self._browser.new_context(
            user_agent=DEFAULT_USER_AGENT,
            viewport={"width": 1920, "height": 1080},
            locale="hr-HR",
            extra_http_headers={"Accept-Language": "hr-HR,hr;q=0.9,en;q=0.8"},
        )
        log.info("playwright_started")
        return self

    async def __aexit__(self, *exc: object) -> None:
        try:
            if self._context is not None:
                await self._context.close()
            if self._browser is not None:
                await self._browser.close()
            if self._playwright is not None:
                await self._playwright.stop()
        except Exception as e:
            log.warning("playwright_close_error", error=str(e))
        finally:
            self._context = None
            self._browser = None
            self._playwright = None

    async def _wait_for_host(self, host: str) -> None:
        async with self._lock:
            last = self._last_request_at.get(host, 0.0)
            now = time.monotonic()
            delay = random.uniform(self._min_delay, self._max_delay)
            wait = max(0.0, last + delay - now)
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_request_at[host] = time.monotonic()

    async def get(self, url: str, **_kwargs: object) -> PlaywrightResponse:
        if self._context is None:
            raise RuntimeError("Use 'async with PlaywrightClient()' first")
        host = urlparse(url).netloc
        await self._wait_for_host(host)
        page = await self._context.new_page()
        status = 200
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=self._nav_timeout)
            if response is not None:
                status = response.status
            # Allow JS-rendered listings to populate
            await page.wait_for_timeout(self._post_load_wait)
            html = await page.content()
            return PlaywrightResponse(status_code=status, text=html, url=url)
        except Exception as exc:
            log.warning("playwright_get_failed", url=url, error=str(exc))
            return PlaywrightResponse(status_code=0, text="", url=url)
        finally:
            await page.close()
