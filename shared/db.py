"""SQLAlchemy declarative models + engine setup."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from shared.schema import (
    Condition,
    EnergyClass,
    Heating,
    ListedBy,
    PropertyType,
    ScrapeStatus,
    SourceSite,
)


class Base(DeclarativeBase):
    pass


def _uuid() -> str:
    return str(uuid.uuid4())


class Listing(Base):
    __tablename__ = "listing"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price_eur: Mapped[int] = mapped_column(Integer, index=True)
    area_m2: Mapped[float] = mapped_column(Float, index=True)
    lot_m2: Mapped[float | None] = mapped_column(Float, nullable=True)
    rooms: Mapped[float] = mapped_column(Float, index=True)
    bedrooms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    property_type: Mapped[PropertyType] = mapped_column(String(20), index=True)
    municipality: Mapped[str] = mapped_column(String(100), index=True)
    neighborhood: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    year_built: Mapped[int | None] = mapped_column(Integer, nullable=True)
    condition: Mapped[Condition] = mapped_column(String(20))
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_floors: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_attic: Mapped[bool] = mapped_column(Boolean, default=False)
    energy_class: Mapped[EnergyClass] = mapped_column(String(10))
    heating: Mapped[Heating] = mapped_column(String(20))
    amenities: Mapped[list[str]] = mapped_column(JSON, default=list)
    listed_by: Mapped[ListedBy] = mapped_column(String(20))
    agency_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)

    sources: Mapped[list[ListingSource]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )
    images: Mapped[list[Image]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )
    price_history: Mapped[list[PriceHistory]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )


class ListingSource(Base):
    __tablename__ = "listing_source"
    __table_args__ = (UniqueConstraint("source_url", name="uq_listing_source_url"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), index=True)
    source_site: Mapped[SourceSite] = mapped_column(String(30), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    source_listing_id: Mapped[str] = mapped_column(String(100))
    raw_data: Mapped[dict[str, Any]] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime)

    listing: Mapped[Listing] = relationship(back_populates="sources")


class PriceHistory(Base):
    __tablename__ = "price_history"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), index=True)
    price_eur: Mapped[int] = mapped_column(Integer)
    observed_at: Mapped[datetime] = mapped_column(DateTime)

    listing: Mapped[Listing] = relationship(back_populates="price_history")


class Image(Base):
    __tablename__ = "image"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), index=True)
    source_url: Mapped[str] = mapped_column(Text)
    local_path: Mapped[str] = mapped_column(Text)
    sequence: Mapped[int] = mapped_column(Integer)
    downloaded_at: Mapped[datetime] = mapped_column(DateTime)

    listing: Mapped[Listing] = relationship(back_populates="images")


class UserAction(Base):
    __tablename__ = "user_action"

    listing_id: Mapped[str] = mapped_column(ForeignKey("listing.id"), primary_key=True)
    is_favorited: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_contacted: Mapped[bool] = mapped_column(Boolean, default=False)
    is_rejected: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_seen: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_viewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FilterPreset(Base):
    __tablename__ = "filter_preset"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200))
    filter_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class ScrapeRun(Base):
    __tablename__ = "scrape_run"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    source_site: Mapped[SourceSite] = mapped_column(String(30), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[ScrapeStatus] = mapped_column(String(20), index=True)
    listings_found: Mapped[int] = mapped_column(Integer, default=0)
    listings_new: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)


def init_db(url: str) -> Engine:
    """Create all tables and return the engine."""
    engine = create_engine(url, future=True)
    Base.metadata.create_all(engine)
    return engine


def make_engine(url: str) -> Engine:
    """Create an engine without creating tables."""
    return create_engine(url, future=True)
