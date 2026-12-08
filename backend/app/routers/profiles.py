from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import Profile, User
from ..security import get_current_user, owned_profile, require_role
from ..services import profile_out

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


class ProfileIn(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    relationship: Literal["self", "child", "parent", "partner", "other"] = "child"
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    sex: Literal["female", "male", "other", "unspecified"] = "unspecified"
    allergies: list[str] = Field(default_factory=list, max_length=30)
    conditions: list[str] = Field(default_factory=list, max_length=30)
    guardian_attestation: bool = False


class ProfilePatch(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)
    birth_year: int | None = Field(default=None, ge=1900, le=2100)
    sex: Literal["female", "male", "other", "unspecified"] | None = None
    allergies: list[str] | None = Field(default=None, max_length=30)
    conditions: list[str] | None = Field(default=None, max_length=30)


@router.get("")
def list_profiles(user: User = Depends(require_role("patient")), db: Session = Depends(get_db)):
    return [profile_out(p) for p in db.scalars(select(Profile).where(Profile.owner_user_id == user.id).order_by(Profile.created_at))]


@router.post("")
def create_profile(body: ProfileIn, user: User = Depends(require_role("patient")), db: Session = Depends(get_db)):
    if body.relationship == "self":
        raise HTTPException(422, "self_profile_exists")
    is_minor = body.birth_year is not None and date.today().year - body.birth_year < 18
    if is_minor and not body.guardian_attestation:
        raise HTTPException(422, "guardian_attestation_required")
    count = db.query(Profile).filter(Profile.owner_user_id == user.id).count()
    if count >= 8:
        raise HTTPException(422, "profile_limit")
    p = Profile(owner_user_id=user.id, display_name=body.display_name, relationship_to_owner=body.relationship,
                birth_year=body.birth_year, sex=body.sex, allergies=body.allergies, conditions=body.conditions,
                guardian_attested_at=datetime.now(timezone.utc) if body.guardian_attestation else None)
    db.add(p)
    db.flush()
    audit(db, "profile.create", user, "profile", p.id, kind=body.relationship)
    return profile_out(p)


@router.patch("/{profile_id}")
def update_profile(profile_id: str, body: ProfilePatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = owned_profile(db, user, profile_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    audit(db, "profile.update", user, "profile", p.id)
    return profile_out(p)


@router.delete("/{profile_id}")
def delete_profile(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = owned_profile(db, user, profile_id)
    if p.relationship_to_owner == "self":
        raise HTTPException(422, "cannot_delete_self_profile")
    db.delete(p)
    audit(db, "profile.delete", user, "profile", profile_id)
    return {"ok": True}
