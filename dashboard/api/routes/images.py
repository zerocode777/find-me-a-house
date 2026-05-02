import os
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

# Ensure placeholder exists on import
from . import _create_placeholder_on_import  # noqa: F401

router = APIRouter()
IMAGES_DIR = Path(os.environ.get("IMAGES_DIR", "data/images"))
PLACEHOLDER = Path(__file__).parent / "_placeholder.jpg"


@router.get("/images/{listing_id}/{n}.jpg", response_model=None)
def get_image(listing_id: str, n: int) -> FileResponse | Response:
    """Serve listing images with fallback to placeholder."""
    path = IMAGES_DIR / listing_id / f"{n}.jpg"
    if path.exists():
        return FileResponse(str(path), media_type="image/jpeg")
    if PLACEHOLDER.exists():
        return FileResponse(str(PLACEHOLDER), media_type="image/jpeg")
    return Response(status_code=404)
