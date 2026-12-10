from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from ..audit import audit
from ..db import get_db
from ..interview import engine as interview
from ..interview import protocols as P
from ..interview.labels import CONCEPTS, lbl
from ..interview.summary import assessment_message, build_assessment
from ..llm import safe_llm
from ..models import Consultation, Message, Profile, SafetyEvent, User
from ..rag.core import search
from ..safety.rules import PROTOCOL_VERSION
from ..security import get_current_user, owned_profile
from ..services import add_timeline, age_of, iso

router = APIRouter(prefix="/api/consultations", tags=["consultations"])


class StartIn(BaseModel):
    profile_id: str
    persona_id: Literal["nour", "adam", "lina"] = "nour"
    language: Literal["fr", "en", "ar", "tn", "auto"] = "auto"
    mode: Literal["text", "voice"] = "text"
    question_limit: Literal[10, 16] = 16
    guided_report: bool = False


class TurnIn(BaseModel):
    text: str = Field(default="", max_length=2000)
    input_mode: Literal["text", "voice", "bodymap", "questionnaire"] = "text"
    regions: list[str] = Field(default_factory=list, max_length=12)


def _get_owned(db: Session, user: User, cid: str) -> tuple[Consultation, Profile]:
    c = db.get(Consultation, cid)
    if not c:
        raise HTTPException(404, "not_found")
    p = owned_profile(db, user, c.profile_id)
    return c, p


def _msg_out(m: Message) -> dict:
    return {"id": m.id, "seq": m.seq, "role": m.role, "text": m.content, "input_mode": m.input_mode, "meta": m.meta or {}, "at": iso(m.created_at)}


def _add_msg(db: Session, c: Consultation, role: str, text: str, input_mode: str = "text", meta: dict | None = None) -> Message:
    seq = (db.query(Message).filter(Message.consultation_id == c.id).count()) + 1
    m = Message(consultation_id=c.id, seq=seq, role=role, content=text, input_mode=input_mode, meta=meta)
    db.add(m)
    db.flush()
    return m


def _consultation_out(c: Consultation, include_messages: bool = True) -> dict:
    frame = c.frame or {}
    out = {
        "id": c.id, "profile_id": c.profile_id, "persona_id": c.persona_id, "persona": P.PERSONAS.get(c.persona_id),
        "language": c.language, "mode": c.mode, "status": c.status, "triage_level": c.triage_level,
        "chief_complaint": c.chief_complaint_label, "created_at": iso(c.created_at), "completed_at": iso(c.completed_at),
        "progress": interview.progress(frame) if frame else None,
        "pending_slot": frame.get("pending_slot"),
        "frame": frame,
    }
    if include_messages:
        out["messages"] = [_msg_out(m) for m in c.messages]
    return out


@router.get("/personas")
def personas():
    return [{"id": k, **v} for k, v in P.PERSONAS.items()]


@router.get("")
def list_consultations(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    rows = db.scalars(select(Consultation).where(Consultation.profile_id == profile_id).order_by(Consultation.created_at.desc())).all()
    return [_consultation_out(c, include_messages=False) | {"frame": None} for c in rows]


@router.post("")
def start(body: StartIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = owned_profile(db, user, body.profile_id)
    lang = body.language if body.language != "auto" else (user.locale or "fr")
    frame = interview.new_frame(
        lang, body.persona_id, patient={"age": age_of(profile), "sex": profile.sex},
        profile_prefill={"history": profile.conditions or [], "allergies": profile.allergies or []},
        question_limit=body.question_limit, guided_report=body.guided_report,
    )
    c = Consultation(profile_id=profile.id, persona_id=body.persona_id, language=lang, mode=body.mode, frame=frame)
    db.add(c)
    db.flush()
    dependant = profile.display_name if profile.relationship_to_owner != "self" else None
    _add_msg(db, c, "assistant", interview.opener(body.persona_id, lang, dependant), meta={"kind": "opener"})
    audit(db, "consultation.start", user, "consultation", c.id, persona=body.persona_id, language=lang, mode=body.mode)
    db.refresh(c)
    return _consultation_out(c)


@router.get("/{cid}")
def get_consultation(cid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, _ = _get_owned(db, user, cid)
    return _consultation_out(c)


@router.post("/{cid}/turn")
def turn(cid: str, body: TurnIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, profile = _get_owned(db, user, cid)
    if c.status != "active":
        raise HTTPException(409, f"consultation_{c.status}")
    if not body.text.strip() and not body.regions:
        raise HTTPException(422, "empty_turn")
    patient_text = body.text.strip()
    if body.regions and not patient_text:
        patient_text = "[body map] " + ", ".join(body.regions)
    _add_msg(db, c, "patient", patient_text, body.input_mode, meta={"regions": body.regions} if body.regions else None)
    frame = copy.deepcopy(c.frame or {})
    result = interview.process_turn(
        frame, body.text, input_mode=body.input_mode, regions=body.regions,
        region_code=user.region or "TN",
    )
    c.frame = result.frame
    flag_modified(c, "frame")
    c.triage_level = result.safety["level"]
    lang = P.resp_lang(result.frame["language"])
    c.language = result.frame["language"]
    cc = result.frame.get("chief_complaint") or {}
    if cc.get("concept") and not c.chief_complaint_label:
        c.chief_complaint_label = lbl(CONCEPTS, cc["concept"], lang)

    out_messages = []
    for m in result.messages:
        meta = {k: v for k, v in m.items() if k in ("kind", "slot", "chips", "level")}
        out_messages.append(_msg_out(_add_msg(db, c, m["role"], m["text"], meta=meta)))

    for ev in result.events:
        if ev["type"] == "safety_level_raised" and ev["level"] in ("emergency", "urgent"):
            db.add(SafetyEvent(profile_id=profile.id, consultation_id=c.id, level=ev["level"], rule_ids=ev["rule_ids"],
                               protocol_version=PROTOCOL_VERSION, source=body.input_mode))
            audit(db, "safety.escalation", user, "consultation", c.id, commit=False, level=ev["level"], rule_ids=ev["rule_ids"])

    assessment = None
    if result.safety["halt"]:
        c.status = "escalated"
        c.completed_at = datetime.now(timezone.utc)
        add_timeline(db, profile.id, "safety", c.chief_complaint_label or "Safety alert", detail=result.safety["headline"],
                     ref_type="consultation", ref_id=c.id, severity=10)
    elif result.done:
        assessment = _finish(db, c, profile, user)
        out_messages.append(_msg_out(_add_msg(db, c, "assistant", assessment_message(assessment), meta={"kind": "assessment"})))
    db.commit()
    return {
        "messages": out_messages,
        "safety": result.safety,
        "done": result.done,
        "status": c.status,
        "progress": result.progress,
        "pending_slot": result.frame.get("pending_slot"),
        "assessment": assessment,
        "frame": result.frame,
    }


def _finish(db: Session, c: Consultation, profile: Profile, user: User) -> dict:
    frame = c.frame
    cc = frame.get("chief_complaint") or {}
    query = " ".join(filter(None, [lbl(CONCEPTS, cc["concept"], "en") if cc.get("concept") else None,
                                   *[lbl(CONCEPTS, k, "en") for k, f in frame["findings"].items() if f.get("present")][:4]]))
    knowledge = search(db, query, k=3) if query else []
    llm = None if frame.get("guided_report") else safe_llm()
    assessment = build_assessment(
        frame, region_code=user.region or "TN", knowledge=knowledge,
        llm=llm,
    )
    frame = copy.deepcopy(frame)
    frame["assessment"] = assessment
    c.frame = frame
    flag_modified(c, "frame")
    c.status = "completed"
    c.completed_at = datetime.now(timezone.utc)
    sev = (frame.get("fields", {}).get("severity") or {}).get("value")
    add_timeline(db, profile.id, "consultation", c.chief_complaint_label or "Consultation",
                 detail=assessment["triage"]["headline"], ref_type="consultation", ref_id=c.id, severity=sev)
    audit(db, "consultation.complete", user, "consultation", c.id, commit=False, level=assessment["triage"]["level"])
    return assessment


@router.post("/{cid}/finish")
def finish(cid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, profile = _get_owned(db, user, cid)
    if c.status == "completed":
        return {"assessment": (c.frame or {}).get("assessment"), "status": c.status}
    if c.status != "active":
        raise HTTPException(409, f"consultation_{c.status}")
    if not (c.frame or {}).get("chief_complaint"):
        raise HTTPException(422, "nothing_to_summarise")
    assessment = _finish(db, c, profile, user)
    m = _add_msg(db, c, "assistant", assessment_message(assessment), meta={"kind": "assessment"})
    db.commit()
    return {"assessment": assessment, "status": c.status, "message": _msg_out(m)}


@router.post("/{cid}/acknowledge-safety")
def acknowledge(cid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, _ = _get_owned(db, user, cid)
    ev = db.scalars(select(SafetyEvent).where(SafetyEvent.consultation_id == c.id).order_by(SafetyEvent.created_at.desc())).first()
    if ev and not ev.acknowledged_at:
        ev.acknowledged_at = datetime.now(timezone.utc)
    audit(db, "safety.acknowledged", user, "consultation", c.id)
    return {"ok": True}


@router.delete("/{cid}")
def delete_consultation(cid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c, _ = _get_owned(db, user, cid)
    db.delete(c)
    audit(db, "consultation.delete", user, "consultation", cid)
    return {"ok": True}
