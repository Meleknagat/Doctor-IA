"""Internal administrative clinician-review workflow, not credential verification."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import ClinicianVerification, User
from ..security import get_current_user, require_role
from ..services import iso

router = APIRouter(prefix="/api", tags=["clinician-verification"])
REVIEW_NOTICE = (
    "This status records internal administrative review only; it is not external "
    "credential verification and does not authorize prescribing or pharmacy access."
)


def _status_out(record: ClinicianVerification | None) -> dict:
    return {
        "status": record.status if record else "not_submitted",
        "reviewer_user_id": record.reviewer_user_id if record else None,
        "requested_at": iso(record.requested_at) if record else None,
        "reviewed_at": iso(record.reviewed_at) if record else None,
        "review_basis": "administrative_only",
        "notice": REVIEW_NOTICE,
    }


@router.get("/me/clinician-verification")
def my_verification(user: User = Depends(require_role("clinician")), db: Session = Depends(get_db)):
    record = db.scalar(
        select(ClinicianVerification).where(ClinicianVerification.clinician_user_id == user.id)
    )
    return _status_out(record)


@router.post("/clinician-verification/request")
def request_verification(
    body: VerificationRequestIn,
    user: User = Depends(require_role("clinician")),
    db: Session = Depends(get_db),
):
    """Request an internal admin review. No documents or credential numbers are accepted."""
    record = db.scalar(
        select(ClinicianVerification).where(ClinicianVerification.clinician_user_id == user.id)
    )
    allowed = {"not_submitted", "admin_rejected", "needs_information", "suspended"}
    if record and record.status not in allowed:
        raise HTTPException(409, "invalid_verification_transition")

    requested_at = datetime.now(timezone.utc)
    if record is None:
        record = ClinicianVerification(
            clinician_user_id=user.id, status="pending_review", requested_at=requested_at
        )
        db.add(record)
        db.flush()
    else:
        record.status = "pending_review"
        record.requested_at = requested_at
        record.reviewer_user_id = None
        record.reviewed_at = None

    audit(
        db,
        "clinician_verification.request",
        user,
        "clinician_verification",
        record.id,
        status=record.status,
    )
    return _status_out(record)


@router.get("/admin/clinician-verifications")
def list_verifications(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    records = db.scalars(
        select(ClinicianVerification)
        .order_by(ClinicianVerification.requested_at.desc())
        .limit(limit)
    ).all()
    results = []
    for record in records:
        clinician = db.get(User, record.clinician_user_id)
        if not clinician:
            raise HTTPException(500, "clinician_verification_user_missing")
        results.append({
            "clinician_user_id": clinician.id,
            "display_name": clinician.display_name,
            "email": clinician.email,
            **_status_out(record),
        })
    return results


class VerificationReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "request_information", "suspend"]


class VerificationRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")


@router.post("/admin/clinician-verifications/{clinician_user_id}/review")
def review_verification(
    clinician_user_id: str,
    body: VerificationReviewIn,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    clinician = db.get(User, clinician_user_id)
    record = db.scalar(
        select(ClinicianVerification).where(
            ClinicianVerification.clinician_user_id == clinician_user_id
        )
    )
    if not clinician or clinician.role != "clinician" or record is None:
        raise HTTPException(404, "not_found")

    if record.status == "pending_review":
        transitions = {
            "approve": "admin_approved",
            "reject": "admin_rejected",
            "request_information": "needs_information",
        }
    elif record.status == "admin_approved":
        transitions = {"suspend": "suspended"}
    else:
        transitions = {}
    next_status = transitions.get(body.decision)
    if next_status is None:
        raise HTTPException(409, "invalid_verification_transition")

    record.status = next_status
    record.reviewer_user_id = user.id
    record.reviewed_at = datetime.now(timezone.utc)
    audit(
        db,
        "clinician_verification.review",
        user,
        "clinician_verification",
        record.id,
        status=record.status,
        decision=body.decision,
    )
    return {"clinician_user_id": clinician.id, **_status_out(record)}
