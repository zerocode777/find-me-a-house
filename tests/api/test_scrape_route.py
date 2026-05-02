"""Tests for POST /api/scrape/refresh and POST /api/scrape/cancel proxy routes."""
from __future__ import annotations

import httpx
from fastapi.testclient import TestClient
from pytest_httpx import HTTPXMock

from dashboard.api.main import app

client = TestClient(app)


def test_refresh_succeeds(httpx_mock: HTTPXMock) -> None:
    """Refresh endpoint forwards 200 + body from scraper service."""
    httpx_mock.add_response(
        method="POST",
        url="http://127.0.0.1:4568/refresh",
        json={"running": True, "triggered": True},
    )

    r = client.post("/api/scrape/refresh")

    assert r.status_code == 200
    assert r.json() == {"running": True, "triggered": True}


def test_cancel_succeeds(httpx_mock: HTTPXMock) -> None:
    """Cancel endpoint forwards 200 + body from scraper service."""
    httpx_mock.add_response(
        method="POST",
        url="http://127.0.0.1:4568/cancel",
        json={"running": False, "triggered": True},
    )

    r = client.post("/api/scrape/cancel")

    assert r.status_code == 200
    assert r.json() == {"running": False, "triggered": True}


def test_refresh_scraper_unreachable(httpx_mock: HTTPXMock) -> None:
    """Returns 503 with standard error body when scraper is unreachable."""
    httpx_mock.add_exception(
        httpx.ConnectError("Connection refused"),
        url="http://127.0.0.1:4568/refresh",
    )

    r = client.post("/api/scrape/refresh")

    assert r.status_code == 503
    body = r.json()
    assert body["error"] == "scraper not running"
    assert body["running"] is False
    assert body["triggered"] is False
