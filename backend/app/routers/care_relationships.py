"""Patient-consented, profile-summary-only clinician relationships."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from ..audit import audit
from ..db import get_db
from ..models import CareRelationship, ClinicianVerification, Profile, User
from ..security import get_current_user, owned_profile, require_role
from ..services import iso

router = APIRouter(prefix="/api", tags=["care-relationships"])
PROFILE_SUMMARY_SCOPE = "profile_summary"
INTERNALLY_APPROVED_STATUS = "admin_approved"


class CareRelationshipGrantIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    clinician_id: str


def _is_internally_approved(db: Session, clinician_id: str) -> bool:
    record = db.scalar(
        select(ClinicianVerification).where(
            ClinicianVerification.clinician_user_id == clinician_id
        )
    )
    return record is not None and record.status == INTERNALLY_APPROVED_STATUS


def _relationship_out(db: Session, relationship: CareRelationship) -> dict:
    clinician = db.get(User, relationship.clinician_user_id)
    return {
        "id": relationship.id,
        "profile_id": relationship.profile_id,
        "clinician_id": relationship.clinician_user_id,
        "clinician_display_name": clinician.display_name if clinician else None,
        "scope": relationship.scope,
        "granted_at": iso(relationship.granted_at),
        "revoked_at": iso(relationship.revoked_at),
    }


@router.post("/care-relationships")
def grant_care_relationship(
    body: CareRelationshipGrantIn,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    profile = owned_profile(db, user, body.profile_id)
    if profile.relationship_to_owner != "self":
        raise HTTPException(422, "dependent_profile_relationship_not_supported")

    clinician = db.get(User, body.clinician_id)
    if not clinician or clinician.role != "clinician" or clinician.disabled:
        raise HTTPException(404, "clinician_not_found")
    if not _is_internally_approved(db, clinician.id):
        raise HTTPException(409, "clinician_not_approved")

    active = db.scalar(
        select(CareRelationship).where(
            CareRelationship.profile_id == profile.id,
            CareRelationship.clinician_user_id == clinician.id,
            CareRelationship.revoked_at.is_(None),
        )
    )
    if active:
        raise HTTPException(409, "care_relationship_already_active")

    relationship = CareRelationship(
        profile_id=profile.id,
        clinician_user_id=clinician.id,
        scope=PROFILE_SUMMARY_SCOPE,
    )
    db.add(relationship)
    db.flush()
    audit(
        db,
        "care_relationship.grant",
        user,
        "care_relationship",
        relationship.id,
        scope=PROFILE_SUMMARY_SCOPE,
    )
    return _relationship_out(db, relationship)


@router.get("/care-relationships")
def list_patient_care_relationships(
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(CareRelationship)
        .join(Profile, CareRelationship.profile_id == Profile.id)
        .where(
            Profile.owner_user_id == user.id,
            Profile.relationship_to_owner == "self",
        )
        .order_by(CareRelationship.granted_at.desc())
    ).all()
    audit(
        db,
        "care_relationship.list",
        user,
        "care_relationship",
        scope=PROFILE_SUMMARY_SCOPE,
        count=len(rows),
    )
    return [_relationship_out(db, relationship) for relationship in rows]


@router.get("/care-relationships/clinicians")
def list_care_relationship_clinicians(
    _user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(User.id, User.display_name)
        .join(
            ClinicianVerification,
            ClinicianVerification.clinician_user_id == User.id,
        )
        .where(
            User.role == "clinician",
            User.disabled.is_(False),
            ClinicianVerification.status == INTERNALLY_APPROVED_STATUS,
        )
        .order_by(User.display_name)
    ).all()
    return [{"id": user_id, "display_name": display_name} for user_id, display_name in rows]


@router.post("/care-relationships/{relationship_id}/revoke")
def revoke_care_relationship(
    relationship_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    relationship = db.get(CareRelationship, relationship_id)
    profile = db.get(Profile, relationship.profile_id) if relationship else None
    if (
        not relationship
        or not profile
        or profile.owner_user_id != user.id
        or profile.relationship_to_owner != "self"
    ):
        raise HTTPException(404, "not_found")

    if relationship.revoked_at is None:
        relationship.revoked_at = datetime.now(timezone.utc)
        audit(
            db,
            "care_relationship.revoke",
            user,
            "care_relationship",
            relationship.id,
            scope=PROFILE_SUMMARY_SCOPE,
        )
    return _relationship_out(db, relationship)


@router.get("/clinician/care-relationships")
def list_clinician_care_relationships(
    user: User = Depends(require_role("clinician")),
    db: Session = Depends(get_db),
):
    if not _is_internally_approved(db, user.id):
        raise HTTPException(403, "clinician_not_approved")

    patient_account = aliased(User)
    rows = db.execute(
        select(CareRelationship, Profile)
        .join(Profile, CareRelationship.profile_id == Profile.id)
        .join(patient_account, Profile.owner_user_id == patient_account.id)
        .where(
            CareRelationship.clinician_user_id == user.id,
            CareRelationship.revoked_at.is_(None),
            CareRelationship.scope == PROFILE_SUMMARY_SCOPE,
            Profile.relationship_to_owner == "self",
            patient_account.disabled.is_(False),
        )
        .order_by(CareRelationship.granted_at.desc())
    ).all()
    result = [
        {
            "id": relationship.id,
            "profile_id": profile.id,
            "display_name": profile.display_name,
            "scope": relationship.scope,
            "granted_at": iso(relationship.granted_at),
        }
        for relationship, profile in rows
    ]
    audit(
        db,
        "care_relationship.list",
        user,
        "care_relationship",
        scope=PROFILE_SUMMARY_SCOPE,
        count=len(result),
    )
    return result


@router.get("/clinician/care-relationships/{relationship_id}/profile-summary")
def read_profile_summary(
    relationship_id: str,
    user: User = Depends(require_role("clinician")),
    db: Session = Depends(get_db),
):
    relationship = db.scalar(
        select(CareRelationship).where(
            CareRelationship.id == relationship_id,
            CareRelationship.clinician_user_id == user.id,
            CareRelationship.revoked_at.is_(None),
            CareRelationship.scope == PROFILE_SUMMARY_SCOPE,
        )
    )
    if not relationship or not _is_internally_approved(db, user.id):
        raise HTTPException(404, "not_found")

    profile = db.get(Profile, relationship.profile_id)
    owner = db.get(User, profile.owner_user_id) if profile else None
    if (
        not profile
        or profile.relationship_to_owner != "self"
        or not owner
        or owner.disabled
    ):
        raise HTTPException(404, "not_found")

    audit(
        db,
        "care_relationship.read",
        user,
        "care_relationship",
        relationship.id,
        scope=PROFILE_SUMMARY_SCOPE,
    )
    return {
        "profile": {
            "id": profile.id,
            "display_name": profile.display_name,
            "birth_year": profile.birth_year,
            "sex": profile.sex,
        }
    }
