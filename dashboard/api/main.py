"""FastAPI app for the find-me-a-house dashboard backend."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker

from shared.db import init_db

load_dotenv()

DB_URL = f"sqlite:///{os.environ.get('DATABASE_PATH', 'data/findmeahouse.db')}"
IMAGES_DIR = Path(os.environ.get("IMAGES_DIR", "data/images"))
WEB_DIST = Path(__file__).parent.parent / "web" / "dist"

Path(os.environ.get("DATABASE_PATH", "data/findmeahouse.db")).parent.mkdir(parents=True, exist_ok=True)
engine = init_db(DB_URL)
SessionLocal = sessionmaker(bind=engine)


def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="find-me-a-house", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4567", "http://127.0.0.1:4567"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from dashboard.api.routes import actions as r_actions  # noqa: E402
from dashboard.api.routes import images as r_images  # noqa: E402
from dashboard.api.routes import listings as r_listings  # noqa: E402
from dashboard.api.routes import merge as r_merge  # noqa: E402
from dashboard.api.routes import presets as r_presets  # noqa: E402
from dashboard.api.routes import scrape as r_scrape  # noqa: E402
from dashboard.api.routes import stats as r_stats  # noqa: E402

app.include_router(r_listings.router, prefix="/api")
app.include_router(r_actions.router, prefix="/api")
app.include_router(r_presets.router, prefix="/api")
app.include_router(r_stats.router, prefix="/api")
app.include_router(r_scrape.router, prefix="/api")
app.include_router(r_images.router)
app.include_router(r_merge.router, prefix="/api")

if IMAGES_DIR.exists():
    app.mount("/images", StaticFiles(directory=str(IMAGES_DIR)), name="images")

if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
