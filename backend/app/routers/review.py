"""Professional portal: clinicians see ONLY reports explicitly shared with them (patient-controlled)."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import Appointment, AuditLog, ClinicianVerification, Profile, Report, ReportReview, ShareGrant, User
from ..security import get_current_user, require_approved_clinician
from ..services import add_timeline, iso, notify, profile_out
from .reports import report_out

router = APIRouter(prefix="/api", tags=["clinical-review"])


@router.get("/clinicians")
def list_clinicians(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(User)
        .join(ClinicianVerification, ClinicianVerification.clinician_user_id == User.id)
        .where(
            User.role == "clinician",
            User.disabled.is_(False),
            ClinicianVerification.status == "admin_approved",
        )
    ).all()
    return [{"id": u.id, "display_name": u.display_name} for u in rows]


@router.get("/review/queue")
def queue(user: User = Depends(require_approved_clinician()), db: Session = Depends(get_db)):
    grants = db.scalars(select(ShareGrant).where(ShareGrant.grantee_user_id == user.id, ShareGrant.revoked_at.is_(None))
                        .order_by(ShareGrant.created_at.desc())).all()
    out = []
    for g in grants:
        r = db.get(Report, g.report_id)
        if not r:
            continue
        p = db.get(Profile, r.profile_id)
        item = report_out(db, r, include_content=False)
        item["patient"] = {"display_name": p.display_name, "age": profile_out(p)["age"], "sex": p.sex} if p else None
        item["shared_at"] = iso(g.created_at)
        item["share_message"] = g.message
        out.append(item)
    return out


@router.get("/review/stats")
def stats(user: User = Depends(require_approved_clinician()), db: Session = Depends(get_db)):
    q = queue(user, db)
    mine = db.query(ReportReview).filter(ReportReview.reviewer_user_id == user.id).count()
    handoffs = db.query(Appointment).filter(Appointment.handoff_clinician_id == user.id, Appointment.status == "planned").count()
    return {
        "pending": sum(1 for r in q if r["status"] == "shared"),
        "urgent_pending": sum(1 for r in q if r["status"] == "shared" and r["triage_level"] in ("urgent", "emergency")),
        "reviewed_by_me": mine,
        "total_shared": len(q),
        "handoffs": handoffs,
    }


class ReviewIn(BaseModel):
    decision: Literal["approve", "reject", "request_changes"]
    comments: str | None = Field(default=None, max_length=2000)
    corrections: dict | None = None


@router.post("/review/{rid}")
def review(rid: str, body: ReviewIn, user: User = Depends(require_approved_clinician()), db: Session = Depends(get_db)):
    r = db.get(Report, rid)
    grant = db.scalars(select(ShareGrant).where(ShareGrant.report_id == rid, ShareGrant.grantee_user_id == user.id,
                                                ShareGrant.revoked_at.is_(None))).first() if r else None
    if not r or not grant:
        raise HTTPException(404, "not_found")
    if body.decision in ("reject", "request_changes") and not (body.comments or "").strip():
        raise HTTPException(422, "comments_required")
    db.add(ReportReview(report_id=r.id, reviewer_user_id=user.id, decision=body.decision, comments=body.comments, corrections=body.corrections))
    r.status = {"approve": "approved", "reject": "rejected", "request_changes": "changes_requested"}[body.decision]
    p = db.get(Profile, r.profile_id)
    if p:
        notify(db, p.owner_user_id, "review_done", f"Your report was reviewed: {r.status.replace('_', ' ')}", link=f"/reports?id={r.id}")
        add_timeline(db, p.id, "review", f"Clinical review: {r.status.replace('_', ' ')}", detail=body.comments, ref_type="report", ref_id=r.id)
    audit(db, "report.review", user, "report", r.id, decision=body.decision)
    db.refresh(r)
    return report_out(db, r)


@router.get("/review/{rid}/history")
def history(rid: str, user: User = Depends(require_approved_clinician()), db: Session = Depends(get_db)):
    grant = db.scalars(select(ShareGrant).where(
        ShareGrant.report_id == rid,
        ShareGrant.grantee_user_id == user.id,
        ShareGrant.revoked_at.is_(None),
    )).first()
    if not grant:
        raise HTTPException(404, "not_found")
    rows = db.scalars(select(AuditLog).where(AuditLog.object_type == "report", AuditLog.object_id == rid).order_by(AuditLog.at)).all()
    actors = {u.id: u.display_name for u in db.scalars(select(User).where(User.id.in_([a.actor_user_id for a in rows if a.actor_user_id])))}
    return [{"at": iso(a.at), "action": a.action, "actor": actors.get(a.actor_user_id, "system"), "role": a.actor_role, "meta": a.meta} for a in rows]
