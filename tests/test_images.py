from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image as PILImage
from pytest_httpx import HTTPXMock

from scraper.images import ImageFetcher
from shared.db import Image as DbImage
from shared.db import Listing as DbListing
from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
)


def _make_jpg_bytes(width: int = 2048, height: int = 1536) -> bytes:
    img = PILImage.new("RGB", (width, height), (200, 100, 50))
    buf = BytesIO()
    img.save(buf, "JPEG")
    return buf.getvalue()


def _seed_listing(db_session) -> DbListing:
    listing = DbListing(
        title="x", price_eur=1, area_m2=1.0, rooms=1.0,
        property_type=PropertyType.APARTMENT, municipality="Rijeka",
        condition=Condition.UNKNOWN, energy_class=EnergyClass.UNKNOWN,
        heating=Heating.UNKNOWN, amenities=[], listed_by=ListedBy.UNKNOWN,
        first_seen_at=datetime.now(UTC), last_seen_at=datetime.now(UTC),
    )
    db_session.add(listing)
    db_session.commit()
    return listing


@pytest.mark.asyncio
async def test_image_fetcher_downloads_resizes_writes(tmp_path, httpx_mock: HTTPXMock, db_session):
    httpx_mock.add_response(url="https://example.com/img1.jpg", content=_make_jpg_bytes())
    httpx_mock.add_response(url="https://example.com/img2.jpg", content=_make_jpg_bytes())
    listing = _seed_listing(db_session)
    fetcher = ImageFetcher(images_dir=tmp_path, max_width=1024, max_per_listing=5)
    await fetcher.fetch_for(
        db_session, listing,
        urls=["https://example.com/img1.jpg", "https://example.com/img2.jpg"],
    )
    db_session.commit()
    images = (
        db_session.query(DbImage)
        .filter_by(listing_id=listing.id)
        .order_by(DbImage.sequence)
        .all()
    )
    assert len(images) == 2
    out_path = Path(images[0].local_path)
    assert out_path.exists()
    with PILImage.open(out_path) as written:
        assert written.size[0] <= 1024


@pytest.mark.asyncio
async def test_image_fetcher_continues_on_failure(tmp_path, httpx_mock: HTTPXMock, db_session):
    httpx_mock.add_response(url="https://example.com/img1.jpg", status_code=404)
    httpx_mock.add_response(url="https://example.com/img2.jpg", content=_make_jpg_bytes())
    listing = _seed_listing(db_session)
    fetcher = ImageFetcher(images_dir=tmp_path, max_width=1024, max_per_listing=5)
    await fetcher.fetch_for(
        db_session, listing,
        urls=["https://example.com/img1.jpg", "https://example.com/img2.jpg"],
    )
    db_session.commit()
    images = db_session.query(DbImage).filter_by(listing_id=listing.id).all()
    assert len(images) == 1


@pytest.mark.asyncio
@pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
async def test_image_fetcher_caps_at_max_per_listing(tmp_path, httpx_mock: HTTPXMock, db_session):
    for i in range(10):
        httpx_mock.add_response(url=f"https://example.com/img{i}.jpg", content=_make_jpg_bytes())
    listing = _seed_listing(db_session)
    fetcher = ImageFetcher(images_dir=tmp_path, max_width=1024, max_per_listing=5)
    await fetcher.fetch_for(
        db_session, listing,
        urls=[f"https://example.com/img{i}.jpg" for i in range(10)],
    )
    db_session.commit()
    images = db_session.query(DbImage).filter_by(listing_id=listing.id).all()
    assert len(images) == 5
