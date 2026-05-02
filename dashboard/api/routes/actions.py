"""POST /api/listings/{id}/action and POST /api/listings/{id}/seen."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dashboard.api.main import get_session
from shared.db import Listing as DbListing
from shared.db import UserAction

router = APIRouter()


class ActionUpdate(BaseModel):
    """Partial update for a UserAction row — all fields are optional."""

    is_favorited: bool | None = None
    is_contacted: bool | None = None
    is_rejected: bool | None = None
    notes: str | None = None


def _get_or_create_action(session: Session, listing_id: str) -> UserAction:
    """Return existing UserAction or create a new one for listing_id."""
    action = session.get(UserAction, listing_id)
    if action is None:
        action = UserAction(listing_id=listing_id)
        session.add(action)
    return action


@router.post("/listings/{listing_id}/action")
def update_action(
    listing_id: str,
    body: ActionUpdate,
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    """Upsert a UserAction row; only updates fields that are provided."""
    if session.get(DbListing, listing_id) is None:
        raise HTTPException(status_code=404, detail="listing not found")

    action = _get_or_create_action(session, listing_id)

    if body.is_favorited is not None:
        action.is_favorited = body.is_favorited
    if body.is_contacted is not None:
        action.is_contacted = body.is_contacted
    if body.is_rejected is not None:
        action.is_rejected = body.is_rejected
    if body.notes is not None:
        action.notes = body.notes

    session.commit()
    session.refresh(action)

    return {
        "ok": True,
        "listing_id": action.listing_id,
        "is_favorited": action.is_favorited,
        "is_contacted": action.is_contacted,
        "is_rejected": action.is_rejected,
        "is_seen": action.is_seen,
        "notes": action.notes,
    }


@router.post("/listings/{listing_id}/seen")
def mark_seen(
    listing_id: str,
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    """Set is_seen=True and last_viewed_at=now for a listing."""
    if session.get(DbListing, listing_id) is None:
        raise HTTPException(status_code=404, detail="listing not found")

    action = _get_or_create_action(session, listing_id)
    action.is_seen = True
    action.last_viewed_at = datetime.now(UTC)

    session.commit()
    session.refresh(action)

    last_viewed = action.last_viewed_at
    return {
        "ok": True,
        "listing_id": action.listing_id,
        "is_seen": action.is_seen,
        "last_viewed_at": last_viewed.isoformat() if last_viewed else None,
    }
