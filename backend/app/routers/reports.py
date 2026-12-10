from __future__ import annotations

import copy
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..interview.summary import HYPOTHESES_NOT_VALIDATED
from ..models import Consultation, Profile, Report, ReportReview, ShareGrant, User
from ..reports.builder import STATUS_LABELS, build_report_content, integrity_hash, render_pdf
from ..security import clinician_is_approved, get_current_user, owned_profile
from ..services import add_timeline, iso, notify

router = APIRouter(prefix="/api/reports", tags=["reports"])


def report_out(db: Session, r: Report, include_content: bool = True) -> dict:
    grants = db.scalars(select(ShareGrant).where(ShareGrant.report_id == r.id)).all()
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_([g.grantee_user_id for g in grants] + [rv.reviewer_user_id for rv in r.reviews])))}
    content = r.content or {}
    a = content.get("assessment") or {}
    out = {
        "id": r.id, "profile_id": r.profile_id, "consultation_id": r.consultation_id, "status": r.status,
        "status_label": STATUS_LABELS.get(r.status, {}), "language": r.language, "integrity_hash": r.integrity_hash,
        "created_at": iso(r.created_at), "updated_at": iso(r.updated_at),
        "title": (a.get("chief_complaint") or {}).get("label") or (a.get("chief_complaint") or {}).get("patient_words") or "Consultation",
        "triage_level": (a.get("triage") or {}).get("level"),
        "shares": [{"id": g.id, "grantee": users[g.grantee_user_id].display_name if g.grantee_user_id in users else "?",
                    "grantee_id": g.grantee_user_id, "created_at": iso(g.created_at), "revoked_at": iso(g.revoked_at)} for g in grants],
        "reviews": [{"id": rv.id, "decision": rv.decision, "comments": rv.comments, "corrections": rv.corrections,
                     "reviewer": users[rv.reviewer_user_id].display_name if rv.reviewer_user_id in users else "?",
                     "at": iso(rv.created_at)} for rv in r.reviews],
    }
    if include_content:
        out["content"] = content
    return out


class FromConsultationIn(BaseModel):
    consultation_id: str


@router.post("")
def create_from_consultation(
    body: FromConsultationIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.get(Consultation, body.consultation_id)
    if not c:
        raise HTTPException(404, "not_found")
    profile = owned_profile(db, user, c.profile_id)
    frame = c.frame or {}
    if c.status not in ("completed", "escalated") or not frame.get("assessment") and c.status != "escalated":
        raise HTTPException(409, "consultation_not_finished")
    existing = db.scalars(select(Report).where(Report.consultation_id == c.id)).first()
    if existing:
        return report_out(db, existing)
    assessment = frame.get("assessment")
    if assessment is None:  # escalated: build a safety-only assessment
        from ..interview.summary import build_assessment
        assessment = build_assessment(frame, region_code=user.region or "TN")
    guided_report = bool(frame.get("guided_report") and c.status == "completed")
    if guided_report:
        assessment = copy.deepcopy(assessment)
        lang = assessment.get("language", "fr")
        assessment["hypotheses_status"] = "not_validated"
        assessment["hypotheses_note"] = HYPOTHESES_NOT_VALIDATED.get(
            lang, HYPOTHESES_NOT_VALIDATED["en"]
        )
    excerpt = [{"role": m.role, "text": m.content} for m in c.messages if m.role in ("patient", "assistant", "safety")]
    content = build_report_content(consultation=c, profile=profile, assessment=assessment, transcript_excerpt=excerpt)
    r = Report(profile_id=profile.id, consultation_id=c.id, status="draft", content=content,
               integrity_hash=integrity_hash(content), language=assessment.get("language", "fr"))
    db.add(r)
    db.flush()
    add_timeline(db, profile.id, "report", f"Report: {content['assessment']['chief_complaint'].get('label') or 'consultation'}",
                 ref_type="report", ref_id=r.id)
    audit(db, "report.create", user, "report", r.id)
    db.refresh(r)
    return report_out(db, r)


@router.get("")
def list_reports(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    rows = db.scalars(select(Report).where(Report.profile_id == profile_id).order_by(Report.created_at.desc())).all()
    return [report_out(db, r, include_content=False) for r in rows]


def _owned_report(db: Session, user: User, rid: str) -> Report:
    r = db.get(Report, rid)
    if not r:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, r.profile_id)
    return r


def can_read_report(db: Session, user: User, r: Report) -> bool:
    p = db.get(Profile, r.profile_id)
    if p and p.owner_user_id == user.id:
        return True
    if user.role == "clinician":
        if not clinician_is_approved(db, user.id):
            return False
        g = db.scalars(select(ShareGrant).where(ShareGrant.report_id == r.id, ShareGrant.grantee_user_id == user.id,
                                                ShareGrant.revoked_at.is_(None))).first()
        return g is not None
    return False


@router.get("/{rid}")
def get_report(rid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Report, rid)
    if not r or not can_read_report(db, user, r):
        raise HTTPException(404, "not_found")
    audit(db, "report.read", user, "report", r.id)
    return report_out(db, r)


@router.get("/{rid}/pdf")
def report_pdf(rid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Report, rid)
    if not r or not can_read_report(db, user, r):
        raise HTTPException(404, "not_found")
    reviews = report_out(db, r, include_content=False)["reviews"]
    pdf = render_pdf(r, reviews)
    audit(db, "report.pdf", user, "report", r.id)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="medverse-report-{r.id[:8]}.pdf"', "Cache-Control": "no-store"})


class ShareIn(BaseModel):
    clinician_id: str
    message: str | None = Field(default=None, max_length=500)


@router.post("/{rid}/share")
def share(rid: str, body: ShareIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, user, rid)
    clinician = db.get(User, body.clinician_id)
    if (
        not clinician
        or clinician.role != "clinician"
        or clinician.disabled
        or not clinician_is_approved(db, clinician.id)
    ):
        raise HTTPException(404, "clinician_not_found")
    active = db.scalars(select(ShareGrant).where(ShareGrant.report_id == r.id, ShareGrant.grantee_user_id == clinician.id,
                                                 ShareGrant.revoked_at.is_(None))).first()
    if not active:
        db.add(ShareGrant(report_id=r.id, profile_id=r.profile_id, grantee_user_id=clinician.id, granted_by_user_id=user.id, message=body.message))
    if r.status == "draft":
        r.status = "shared"
    notify(db, clinician.id, "review_request", "New report shared for review", link=f"/clinical-review?report={r.id}")
    add_timeline(db, r.profile_id, "share", f"Report shared with {clinician.display_name}", ref_type="report", ref_id=r.id)
    audit(db, "report.share", user, "report", r.id, grantee=clinician.id)
    return report_out(db, r, include_content=False)


@router.post("/{rid}/shares/{gid}/revoke")
def revoke(rid: str, gid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, user, rid)
    g = db.get(ShareGrant, gid)
    if not g or g.report_id != r.id:
        raise HTTPException(404, "not_found")
    g.revoked_at = datetime.now(timezone.utc)
    if r.status == "shared" and not db.scalars(select(ShareGrant).where(ShareGrant.report_id == r.id, ShareGrant.revoked_at.is_(None))).first():
        r.status = "draft"
    audit(db, "report.share_revoked", user, "report", r.id, grantee=g.grantee_user_id)
    return report_out(db, r, include_content=False)


@router.delete("/{rid}")
def delete_report(rid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = _owned_report(db, user, rid)
    db.delete(r)
    audit(db, "report.delete", user, "report", rid)
    return {"ok": True}


_ = ReportReview
