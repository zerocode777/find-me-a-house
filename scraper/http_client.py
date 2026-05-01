"""Rate-limited, polite HTTP client for scraping."""
from __future__ import annotations

import asyncio
import random
import time
from contextlib import AsyncExitStack
from pathlib import Path
from urllib.parse import urlparse

import httpx
import structlog
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

log = structlog.get_logger()

DEFAULT_USER_AGENTS_FILE = Path(__file__).parent / "reference" / "user_agents.txt"


def _load_user_agents() -> list[str]:
    if not DEFAULT_USER_AGENTS_FILE.exists():
        return ["Mozilla/5.0"]
    return [
        line.strip()
        for line in DEFAULT_USER_AGENTS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class PoliteClient:
    """Async HTTP client that enforces a per-host delay between requests."""

    def __init__(
        self,
        user_agents: list[str] | None = None,
        min_delay_per_host: float = 2.0,
        max_delay_per_host: float = 4.0,
        max_retries: int = 3,
        timeout: float = 30.0,
    ) -> None:
        self._user_agents = user_agents or _load_user_agents()
        self._min_delay = min_delay_per_host
        self._max_delay = max_delay_per_host
        self._max_retries = max_retries
        self._timeout = timeout
        self._last_request_at: dict[str, float] = {}
        self._stack: AsyncExitStack | None = None
        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()

    async def __aenter__(self) -> PoliteClient:
        self._stack = AsyncExitStack()
        self._client = await self._stack.enter_async_context(
            httpx.AsyncClient(timeout=self._timeout, follow_redirects=True)
        )
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._stack:
            await self._stack.aclose()
        self._stack = None
        self._client = None

    def _pick_user_agent(self) -> str:
        return random.choice(self._user_agents)

    async def _wait_for_host(self, host: str) -> None:
        async with self._lock:
            last = self._last_request_at.get(host, 0.0)
            now = time.monotonic()
            delay = random.uniform(self._min_delay, self._max_delay)
            wait = max(0.0, last + delay - now)
        if wait > 0:
            await asyncio.sleep(wait)
        self._last_request_at[host] = time.monotonic()

    async def get(self, url: str, **kwargs: object) -> httpx.Response:
        if self._client is None:
            raise RuntimeError("Use 'async with PoliteClient()' first")
        host = urlparse(url).netloc
        await self._wait_for_host(host)
        raw_headers = kwargs.pop("headers", None)
        headers: dict[str, str] = dict(raw_headers) if raw_headers else {}  # type: ignore[arg-type]
        headers.setdefault("User-Agent", self._pick_user_agent())
        headers.setdefault("Accept-Language", "hr-HR,hr;q=0.9,en;q=0.8")

        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type((httpx.HTTPError,)),
            reraise=True,
        ):
            with attempt:
                resp = await self._client.get(url, headers=headers, **kwargs)  # type: ignore[arg-type]
                if resp.status_code == 429:
                    retry_after = float(resp.headers.get("Retry-After", "1"))
                    log.warning("rate_limited", host=host, retry_after=retry_after)
                    await asyncio.sleep(retry_after)
                    raise httpx.HTTPStatusError("429", request=resp.request, response=resp)
                if resp.status_code >= 500:
                    raise httpx.HTTPStatusError(
                        f"{resp.status_code}", request=resp.request, response=resp
                    )
                return resp
        raise RuntimeError("unreachable")
