import time

import pytest
from pytest_httpx import HTTPXMock

from scraper.http_client import PoliteClient


@pytest.mark.asyncio
async def test_get_returns_response(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://example.com/", text="ok")
    client = PoliteClient(min_delay_per_host=0.0, max_delay_per_host=0.0)
    async with client:
        r = await client.get("https://example.com/")
    assert r.status_code == 200
    assert r.text == "ok"


@pytest.mark.asyncio
async def test_per_host_delay_enforced(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://example.com/a", text="a")
    httpx_mock.add_response(url="https://example.com/b", text="b")
    client = PoliteClient(min_delay_per_host=0.2, max_delay_per_host=0.2)
    async with client:
        t0 = time.monotonic()
        await client.get("https://example.com/a")
        await client.get("https://example.com/b")
        elapsed = time.monotonic() - t0
    assert elapsed >= 0.18  # 10% slack


@pytest.mark.asyncio
async def test_user_agent_rotation():
    client = PoliteClient(user_agents=["UA1", "UA2"], min_delay_per_host=0.0, max_delay_per_host=0.0)
    seen = {client._pick_user_agent() for _ in range(50)}
    assert seen == {"UA1", "UA2"}


@pytest.mark.asyncio
async def test_retries_on_429(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url="https://example.com/", status_code=429, headers={"Retry-After": "0"})
    httpx_mock.add_response(url="https://example.com/", text="ok")
    client = PoliteClient(min_delay_per_host=0.0, max_delay_per_host=0.0, max_retries=3)
    async with client:
        r = await client.get("https://example.com/")
    assert r.status_code == 200
