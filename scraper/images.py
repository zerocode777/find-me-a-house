"""Async image downloader with resize + DB record persistence."""
from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import httpx
import structlog
from PIL import Image as PILImage
from sqlalchemy.orm import Session

from shared.db import Image as DbImage
from shared.db import Listing as DbListing

log = structlog.get_logger()


class ImageFetcher:
    def __init__(
        self,
        images_dir: Path,
        max_width: int = 1024,
        max_per_listing: int = 5,
        jpeg_quality: int = 85,
        timeout: float = 30.0,
    ) -> None:
        self.images_dir = Path(images_dir)
        self.max_width = max_width
        self.max_per_listing = max_per_listing
        self.jpeg_quality = jpeg_quality
        self.timeout = timeout

    def _existing_count(self, session: Session, listing_id: str) -> int:
        return session.query(DbImage).filter_by(listing_id=listing_id).count()

    def _resize_to_jpeg(self, raw: bytes) -> bytes:
        with PILImage.open(BytesIO(raw)) as img:
            img = img.convert("RGB")
            if img.size[0] > self.max_width:
                ratio = self.max_width / img.size[0]
                new_size = (self.max_width, int(img.size[1] * ratio))
                img = img.resize(new_size, PILImage.Resampling.LANCZOS)
            out = BytesIO()
            img.save(out, "JPEG", quality=self.jpeg_quality)
            return out.getvalue()

    async def fetch_for(
        self,
        session: Session,
        listing: DbListing,
        urls: list[str],
    ) -> None:
        existing = self._existing_count(session, listing.id)
        slots_remaining = max(0, self.max_per_listing - existing)
        if slots_remaining == 0 or not urls:
            return

        target_dir = self.images_dir / listing.id
        target_dir.mkdir(parents=True, exist_ok=True)

        sequence = existing + 1
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            for url in urls[:slots_remaining]:
                try:
                    resp = await client.get(url)
                    resp.raise_for_status()
                    jpeg = self._resize_to_jpeg(resp.content)
                except (httpx.HTTPError, OSError, ValueError) as exc:
                    log.warning("image_fetch_failed", url=url, error=str(exc))
                    continue

                local_path = target_dir / f"{sequence}.jpg"
                local_path.write_bytes(jpeg)
                session.add(DbImage(
                    listing_id=listing.id,
                    source_url=url,
                    local_path=str(local_path),
                    sequence=sequence,
                    downloaded_at=datetime.now(UTC),
                ))
                sequence += 1
