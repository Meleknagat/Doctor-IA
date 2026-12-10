from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

# RFC-light check; avoids rejecting internal dev domains (.local) that email-validator refuses
EmailStr = Field(pattern=r"^[^@\s]{1,64}@[^@\s]{1,255}\.[^@\s]{2,}$", max_length=254)
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..fhir_export import build_fhir_r4_bundle
from ..models import (Appointment, Consent, Consultation, Document, JournalEntry, LabResult, Medication, Notification,
                      ClinicianVerification, Organization, OrganizationMembership, Prescription, Profile, Report,
                      SecureConversation, SecureMessage, TimelineEvent, User)
from ..security import (clear_session_cookie, create_token, get_current_user, hash_password, password_problems,
                        require_role, set_session_cookie, verify_password)
from ..services import iso, profile_out, user_out

router = APIRouter(prefix="/api", tags=["auth"])
CONSENT_VERSION = "2026.12-v1"


class RegisterIn(BaseModel):
    email: str = EmailStr
    password: str = Field(min_length=10, max_length=200)
    display_name: str = Field(min_length=1, max_length=80)
    role: Literal["patient", "pharmacy", "clinician"] = "patient"
    organization_name: str | None = Field(default=None, max_length=160)
    locale: Literal["fr", "en", "ar"] = "fr"
    region: Literal["TN", "FR", "DEFAULT"] = "TN"


class LoginIn(BaseModel):
    email: str = EmailStr
    password: str = Field(max_length=200)


@router.post("/auth/register")
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    problems = password_problems(body.password)
    if problems:
        raise HTTPException(422, {"code": "weak_password", "problems": problems})
    organization_name = (body.organization_name or "").strip()
    if body.role == "pharmacy" and not organization_name:
        raise HTTPException(422, "organization_name_required")
    if body.role != "pharmacy" and body.organization_name is not None:
        raise HTTPException(422, "organization_name_not_allowed")
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "email_taken")
    user = User(email=email, password_hash=hash_password(body.password), display_name=body.display_name,
                role=body.role, locale=body.locale, region=body.region)
    db.add(user)
    db.flush()
    if body.role == "patient":
        db.add(Profile(owner_user_id=user.id, display_name=body.display_name, relationship_to_owner="self"))
    elif body.role == "pharmacy":
        organization = Organization(
            name=organization_name,
            kind="pharmacy",
            review_state="admin_approved",
            reviewed_at=datetime.now(timezone.utc),
            created_by_user_id=user.id,
        )
        db.add(organization)
        db.flush()
        db.add(OrganizationMembership(organization_id=organization.id, user_id=user.id))
        audit(
            db,
            "organization.request",
            user,
            "organization",
            organization.id,
            commit=False,
            kind="pharmacy",
            status="admin_approved",
        )
    else:
        verification = ClinicianVerification(
            clinician_user_id=user.id,
            status="pending_review",
        )
        db.add(verification)
        db.flush()
        audit(
            db,
            "clinician_verification.request",
            user,
            "clinician_verification",
            verification.id,
            commit=False,
            status="pending_review",
        )
    audit(db, "auth.register", user, "user", user.id)
    set_session_cookie(response, create_token(user))
    return {
        "user": user_out(user),
        "consent_required": user.role == "patient" and not _has_core_consent(db, user),
    }


@router.post("/auth/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash) or user.disabled:
        audit(db, "auth.login_failed", None, "user", None)
        raise HTTPException(401, "invalid_credentials")
    audit(db, "auth.login", user, "user", user.id)
    set_session_cookie(response, create_token(user))
    return {"user": user_out(user), "consent_required": not _has_core_consent(db, user)}


@router.post("/auth/logout")
def logout(response: Response):
    clear_session_cookie(response)
    return {"ok": True}


def _has_core_consent(db: Session, user: User) -> bool:
    c = db.scalars(select(Consent).where(Consent.user_id == user.id, Consent.scope == "core").order_by(Consent.created_at.desc())).first()
    return bool(c and c.granted and c.version == CONSENT_VERSION)


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profiles = db.scalars(select(Profile).where(Profile.owner_user_id == user.id).order_by(Profile.created_at)).all()
    consents = {}
    for c in db.scalars(select(Consent).where(Consent.user_id == user.id).order_by(Consent.created_at)).all():
        consents[c.scope] = {"granted": c.granted, "version": c.version, "at": iso(c.created_at)}
    unread = db.query(Notification).filter(Notification.user_id == user.id, Notification.read_at.is_(None)).count()
    return {
        "user": user_out(user), "profiles": [profile_out(p) for p in profiles], "consents": consents,
        "consent_required": not _has_core_consent(db, user) and user.role == "patient",
        "consent_version": CONSENT_VERSION, "unread_notifications": unread,
    }


class ConsentIn(BaseModel):
    scope: Literal["core", "voice", "browser_stt", "sharing"]
    granted: bool


@router.post("/me/consents")
def set_consent(body: ConsentIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.add(Consent(user_id=user.id, scope=body.scope, version=CONSENT_VERSION, granted=body.granted))
    audit(db, "consent.set", user, "consent", None, scope=body.scope, granted=body.granted, version=CONSENT_VERSION)
    return {"ok": True}


class SettingsIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)
    locale: Literal["fr", "en", "ar"] | None = None
    region: Literal["TN", "FR", "DEFAULT"] | None = None
    low_bandwidth: bool | None = None
    reduced_motion: bool | None = None


@router.patch("/me")
def update_me(body: SettingsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.commit()
    return {"user": user_out(user)}


@router.get("/me/export")
def export_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Data portability: everything we hold about the account and its profiles, decrypted, as JSON."""
    profiles = db.scalars(select(Profile).where(Profile.owner_user_id == user.id)).all()
    out = {"exported_at": datetime.now(timezone.utc).isoformat(), "user": user_out(user), "profiles": []}
    for p in profiles:
        consults = db.scalars(select(Consultation).where(Consultation.profile_id == p.id)).all()
        prescriptions = db.scalars(
            select(Prescription)
            .where(Prescription.profile_id == p.id)
            .order_by(Prescription.created_at)
        ).all()
        prescription_exports = []
        for prescription in prescriptions:
            conversation = db.scalar(
                select(SecureConversation).where(
                    SecureConversation.prescription_id == prescription.id
                )
            )
            messages = (
                db.scalars(
                    select(SecureMessage)
                    .where(SecureMessage.conversation_id == conversation.id)
                    .order_by(SecureMessage.created_at)
                ).all()
                if conversation
                else []
            )
            prescription_exports.append({
                "id": prescription.id,
                "created_at": iso(prescription.created_at),
                "status": prescription.status,
                "items": prescription.items,
                "instructions": prescription.instructions,
                "pharmacy_response": prescription.pharmacy_response,
                "patient_authorized_at": iso(prescription.patient_authorized_at),
                "dispensed_items": prescription.dispensed_items,
                "dispensed_at": iso(prescription.dispensed_at),
                "messages": [
                    {
                        "sender_user_id": message.sender_user_id,
                        "content": message.content,
                        "created_at": iso(message.created_at),
                    }
                    for message in messages
                ],
            })
        out["profiles"].append({
            "profile": profile_out(p),
            "consultations": [{"id": c.id, "created_at": iso(c.created_at), "status": c.status, "triage_level": c.triage_level,
                               "frame": c.frame, "messages": [{"role": m.role, "content": m.content, "at": iso(m.created_at)} for m in c.messages]}
                              for c in consults],
            "reports": [{"id": r.id, "status": r.status, "content": r.content, "integrity_hash": r.integrity_hash}
                        for r in db.scalars(select(Report).where(Report.profile_id == p.id))],
            "documents": [{"id": d.id, "filename": d.filename, "sha256": d.sha256, "created_at": iso(d.created_at)}
                          for d in db.scalars(select(Document).where(Document.profile_id == p.id))],
            "lab_results": [{"analyte": lr.analyte_code, "value": lr.value, "unit": lr.unit, "ref_low": lr.ref_low, "ref_high": lr.ref_high,
                             "collected_on": lr.collected_on} for lr in db.scalars(select(LabResult).where(LabResult.profile_id == p.id))],
            "medications": [{"name": m.name, "strength": m.strength, "instructions": m.instructions, "active": m.active}
                            for m in db.scalars(select(Medication).where(Medication.profile_id == p.id))],
            "prescriptions": prescription_exports,
            "appointments": [{"title": a.title, "starts_at": iso(a.starts_at), "status": a.status}
                             for a in db.scalars(select(Appointment).where(Appointment.profile_id == p.id))],
            "journal": [{"transcript": j.transcript, "mood": j.mood, "at": iso(j.created_at)}
                        for j in db.scalars(select(JournalEntry).where(JournalEntry.profile_id == p.id))],
            "timeline": [{"kind": t.kind, "title": t.title, "at": iso(t.occurred_at)}
                         for t in db.scalars(select(TimelineEvent).where(TimelineEvent.profile_id == p.id))],
        })
    audit(db, "account.export", user, "user", user.id)
    return out


@router.get(
    "/me/export/fhir",
    response_class=Response,
    responses={
        200: {
            "content": {"application/fhir+json": {"schema": {"type": "object"}}},
            "description": "FHIR R4 collection Bundle",
        }
    },
    summary="Export patient data as a FHIR R4 collection Bundle",
    description=(
        "Experimental patient-owned mapping for portability. This is a subset export, not a FHIR server, "
        "validated implementation guide, or conformance claim."
    ),
)
def export_me_fhir(user: User = Depends(require_role("patient")), db: Session = Depends(get_db)):
    """Return the signed-in patient's owned profiles in a versioned FHIR R4 collection bundle."""
    profiles = db.scalars(
        select(Profile).where(Profile.owner_user_id == user.id).order_by(Profile.created_at)
    ).all()
    try:
        bundle = build_fhir_r4_bundle(db, profiles)
    except ValueError as exc:
        # Do not return malformed records or expose data details in an API error.
        raise HTTPException(422, "fhir_export_invalid_record") from exc
    audit(db, "account.fhir_export", user, "user", user.id, count=len(profiles))
    payload = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    return Response(
        content=payload,
        media_type="application/fhir+json",
        headers={"Content-Disposition": 'attachment; filename="medverse-fhir-r4.json"'},
    )


class DeleteIn(BaseModel):
    confirm: Literal["DELETE"]


@router.post("/me/delete")
def request_deletion(body: DeleteIn, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Deletion workflow: account disabled now; hard deletion by the retention job (app/retention.py) after a 7-day grace period."""
    user.deletion_requested_at = datetime.now(timezone.utc)
    user.disabled = True
    audit(db, "account.deletion_requested", user, "user", user.id)
    clear_session_cookie(response)
    return {"ok": True, "hard_delete_after_days": 7}
