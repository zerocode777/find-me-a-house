"""CRUD routes for FilterPreset: GET/POST/PUT/DELETE /api/filters."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dashboard.api.main import get_session
from shared.db import FilterPreset
from shared.schema import Filter

router = APIRouter()

DEFAULT_PRESET_NAME = "Default"


class PresetCreate(BaseModel):
    name: str
    filter_json: Filter


class PresetUpdate(BaseModel):
    name: str | None = None
    filter_json: Filter | None = None


def _serialize(preset: FilterPreset) -> dict:
    return {
        "id": preset.id,
        "name": preset.name,
        "filter_json": preset.filter_json,
        "created_at": preset.created_at.isoformat(),
    }


def _ensure_default(session: Session) -> None:
    """Create the Default preset if it doesn't exist yet."""
    existing = session.query(FilterPreset).filter_by(name=DEFAULT_PRESET_NAME).first()
    if existing is None:
        default_preset = FilterPreset(
            name=DEFAULT_PRESET_NAME,
            filter_json=Filter().model_dump(),
            created_at=datetime.now(UTC),
        )
        session.add(default_preset)
        session.commit()


@router.get("/filters")
def list_presets(session: Annotated[Session, Depends(get_session)]) -> list[dict]:
    _ensure_default(session)
    presets = session.query(FilterPreset).all()
    return [_serialize(p) for p in presets]


@router.post("/filters", status_code=201)
def create_preset(
    body: PresetCreate,
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    preset = FilterPreset(
        name=body.name,
        filter_json=body.filter_json.model_dump(),
        created_at=datetime.now(UTC),
    )
    session.add(preset)
    session.commit()
    session.refresh(preset)
    return _serialize(preset)


@router.put("/filters/{preset_id}")
def update_preset(
    preset_id: str,
    body: PresetUpdate,
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    preset = session.get(FilterPreset, preset_id)
    if preset is None:
        raise HTTPException(status_code=404, detail="preset not found")
    if body.name is not None:
        preset.name = body.name
    if body.filter_json is not None:
        preset.filter_json = body.filter_json.model_dump()
    session.commit()
    session.refresh(preset)
    return _serialize(preset)


@router.delete("/filters/{preset_id}", status_code=204)
def delete_preset(
    preset_id: str,
    session: Annotated[Session, Depends(get_session)],
) -> None:
    preset = session.get(FilterPreset, preset_id)
    if preset is None:
        raise HTTPException(status_code=404, detail="preset not found")
    if preset.name == DEFAULT_PRESET_NAME:
        raise HTTPException(status_code=400, detail="cannot delete the Default preset")
    session.delete(preset)
    session.commit()
