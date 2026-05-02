"""Auto-create placeholder image on module import."""
from pathlib import Path

from PIL import Image

# Create placeholder if it doesn't exist
placeholder_path = Path(__file__).parent / "_placeholder.jpg"
if not placeholder_path.exists():
    img = Image.new("RGB", (1024, 768), (180, 180, 180))
    placeholder_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(placeholder_path), "JPEG", quality=85)
