"""System status, emergency resources, knowledge search, voice endpoints, and admin console."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..llm import get_llm
from ..models import AuditLog, Consent, Consultation, KnowledgeChunk, KnowledgeSource, Report, SafetyEvent, User
from ..rag.core import get_embedder, search
from ..safety import engine as safety
from ..safety.rules import CLINICALLY_REVIEWED, PROTOCOL_VERSION, RULES
from ..security import get_current_user, require_role
from ..services import iso, user_out
from ..voice.providers import VoiceUnavailable, get_stt, get_tts

router = APIRouter(prefix="/api", tags=["system"])
settings = get_settings()


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/system/status")
def status(db: Session = Depends(get_db)):
    llm = get_llm()
    return {
        "data_mode": settings.data_mode,
        "llm": {
            "provider": llm.name,
            "model": getattr(llm, "model", settings.llm_model) if llm.name != "none" else None,
            "available": llm.available(),
            "external": llm.external,
        },
        "stt": {"provider": get_stt().name, "available": get_stt().available()},
        "tts": {"provider": get_tts().name, "available": get_tts().available()},
        "embeddings": get_embedder().name,
        "knowledge": {"sources": db.query(KnowledgeSource).count(), "chunks": db.query(KnowledgeChunk).count()},
        "safety": {"protocol_version": PROTOCOL_VERSION, "clinically_reviewed": CLINICALLY_REVIEWED, "rules": len(RULES)},
        "region_default": settings.default_region,
    }


@router.get("/emergency/resources")
def resources(region: str = "TN", lang: Literal["en", "fr", "ar", "tn"] = "fr"):
    data = safety._resources()
    entry = data["regions"].get(region.upper()) or data["regions"]["DEFAULT"]
    return {"region": region.upper(), "country": entry["country"], "verified_on": entry["verified_on"], "source_url": entry["source_url"],
            "notes": entry.get("notes"), "numbers": safety.emergency_resources(region, lang), "available_regions": sorted(data["regions"])}


class SafetyCheckIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    lang: Literal["en", "fr", "ar", "tn"] = "fr"
    region: str = "TN"


@router.post("/safety/check")
def safety_check(body: SafetyCheckIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Stateless red-flag check used by the emergency page and quick symptom entry."""
    det = safety.detect(body.text)
    frame = {"findings": {d.concept: {"present": not d.negated} for d in det}, "fields": {}}
    a = safety.evaluate(frame, lang=body.lang, region=body.region)
    if a.level in ("urgent", "emergency"):
        audit(db, "safety.check_flag", user, None, None, level=a.level, rule_ids=[t.rule_id for t in a.triggered])
    return {"assessment": a.to_dict(), "detections": [{"concept": d.concept, "negated": d.negated} for d in det]}


@router.get("/safety/rules")
def safety_rules(lang: Literal["en", "fr", "ar"] = "en"):
    return {"protocol_version": PROTOCOL_VERSION, "clinically_reviewed": CLINICALLY_REVIEWED,
            "rules": [{"id": r.id, "level": r.level, "category": r.category, "title": r.title.get(lang, r.title["en"]),
                       "all_of": list(r.all_of), "any_of": list(r.any_of), "has_predicate": r.predicate is not None} for r in RULES]}


@router.get("/knowledge/search")
def knowledge_search(q: str, k: int = 4, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if len(q) > 300:
        raise HTTPException(422, "query_too_long")
    hits = search(db, q, k=min(k, 8))
    return [{"title": h.title, "url": h.url, "publisher": h.publisher, "license": h.license, "retrieved_on": h.retrieved_on,
             "text": h.text, "score": round(h.score, 3)} for h in hits]


@router.get("/knowledge/sources")
def knowledge_sources(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.execute(select(KnowledgeSource, func.count(KnowledgeChunk.id)).join(KnowledgeChunk, isouter=True)
                      .group_by(KnowledgeSource.id).order_by(KnowledgeSource.title)).all()
    return [{"id": s.id, "title": s.title, "url": s.url, "publisher": s.publisher, "license": s.license, "version": s.version,
             "retrieved_on": s.retrieved_on, "chunks": n} for s, n in rows]


# ───────────────────────────── voice ─────────────────────────────

@router.post("/voice/transcribe")
async def transcribe(file: UploadFile = File(...), language: str | None = Form(default=None),
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Local speech-to-text. Audio is held in memory only for the request and never stored or logged."""
    consent = db.scalars(select(Consent).where(Consent.user_id == user.id, Consent.scope == "voice")
                         .order_by(Consent.created_at.desc())).first()
    if not (consent and consent.granted):
        raise HTTPException(403, "voice_consent_required")
    stt = get_stt()
    if not stt.available():
        raise HTTPException(501, "stt_unavailable")
    audio = await file.read(15 * 1024 * 1024 + 1)
    if len(audio) > 15 * 1024 * 1024:
        raise HTTPException(413, "audio_too_large")
    try:
        return await run_in_threadpool(stt.transcribe, audio, language)
    except VoiceUnavailable as e:
        code = 415 if str(e).startswith("unsupported_audio") else 503
        raise HTTPException(code, str(e).split(":")[0]) from e


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    language: Literal["en", "fr", "ar", "tn"] = "fr"
    voice: str | None = None


@router.post("/voice/speak")
def speak(body: SpeakIn, user: User = Depends(get_current_user)):
    tts = get_tts()
    if not tts.available():
        raise HTTPException(501, "tts_unavailable")
    try:
        audio, mime = tts.synthesize(body.text, body.voice, body.language)
    except VoiceUnavailable as e:
        raise HTTPException(503, str(e)) from e
    return Response(audio, media_type=mime, headers={"Cache-Control": "no-store"})


# ───────────────────────────── admin ─────────────────────────────

@router.get("/admin/users")
def admin_users(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return [user_out(u) | {"disabled": u.disabled} for u in db.scalars(select(User).order_by(User.created_at))]


class RoleIn(BaseModel):
    role: Literal["patient", "pharmacy", "clinician", "admin"] | None = None
    disabled: bool | None = None


@router.patch("/admin/users/{uid}")
def admin_update_user(uid: str, body: RoleIn, user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    target = db.get(User, uid)
    if not target:
        raise HTTPException(404, "not_found")
    if target.id == user.id:
        raise HTTPException(422, "cannot_modify_self")
    if body.role:
        target.role = body.role
    if body.disabled is not None:
        target.disabled = body.disabled
    audit(db, "admin.user_update", user, "user", target.id, role=target.role, status="disabled" if target.disabled else "active")
    return user_out(target) | {"disabled": target.disabled}


@router.get("/admin/audit")
def admin_audit(limit: int = 200, action: str | None = None, user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    q = select(AuditLog)
    if action:
        q = q.where(AuditLog.action.like(f"{action}%"))
    rows = db.scalars(q.order_by(AuditLog.id.desc()).limit(min(limit, 1000))).all()
    return [{"id": a.id, "at": iso(a.at), "actor": a.actor_user_id, "role": a.actor_role, "action": a.action,
             "object_type": a.object_type, "object_id": a.object_id, "meta": a.meta} for a in rows]


@router.get("/admin/metrics")
def admin_metrics(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    by_level = dict(db.execute(select(SafetyEvent.level, func.count()).group_by(SafetyEvent.level)).all())
    by_status = dict(db.execute(select(Report.status, func.count()).group_by(Report.status)).all())
    roles = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    return {"users_by_role": roles, "consultations": db.query(Consultation).count(), "safety_events_by_level": by_level,
            "reports_by_status": by_status, "audit_entries": db.query(AuditLog).count()}
