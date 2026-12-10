"""Patient hub: documents & labs, timeline, medications, appointments, voice journal, insights, notifications."""
from __future__ import annotations

import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..crypto import decrypt_bytes, encrypt_bytes, sha256_hex
from ..db import get_db
from ..documents.labs import extract_pdf, find_collection_date, parse_labs, sniff_mime
from ..interview.labels import CONCEPTS, lbl
from ..models import (Appointment, Consultation, Document, JournalEntry, LabResult, Medication, MedicationLog,
                      Notification, Profile, Report, TimelineEvent, User)
from ..safety import engine as safety
from ..security import clinician_is_approved, get_current_user, owned_profile, require_approved_clinician
from ..services import add_timeline, iso

router = APIRouter(prefix="/api", tags=["records"])
settings = get_settings()


# ───────────────────────────── documents & labs ─────────────────────────────

def _doc_out(d: Document, labs: list[LabResult] | None = None) -> dict:
    out = {"id": d.id, "filename": d.filename, "mime": d.mime, "size": d.size, "sha256": d.sha256, "status": d.status,
           "doc_type": d.doc_type, "page_count": d.page_count, "collected_on": d.collected_on, "created_at": iso(d.created_at)}
    if labs is not None:
        out["labs"] = [_lab_out(x) for x in labs]
    return out


def _lab_out(x: LabResult) -> dict:
    return {"id": x.id, "code": x.analyte_code, "label": x.analyte_label, "value": x.value, "unit": x.unit, "ref_low": x.ref_low,
            "ref_high": x.ref_high, "flag": x.flag, "page": x.page, "line": x.line_no, "raw": x.raw_line,
            "collected_on": x.collected_on, "document_id": x.document_id}


@router.post("/documents")
async def upload_document(profile_id: str = Form(...), file: UploadFile = File(...), user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    profile = owned_profile(db, user, profile_id)
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, "file_too_large")
    if len(data) < 10:
        raise HTTPException(422, "empty_file")
    mime = sniff_mime(data)
    if mime is None:
        raise HTTPException(415, "unsupported_type")  # content sniffing, not the client-declared type
    name = re.sub(r"[^\w.\- ]", "_", (file.filename or "document"))[:120]
    key = uuid.uuid4().hex
    (settings.storage_dir / key).write_bytes(encrypt_bytes(data))
    doc = Document(profile_id=profile.id, filename=name, mime=mime, size=len(data), sha256=sha256_hex(data), storage_key=key)
    db.add(doc)
    db.flush()
    labs: list[LabResult] = []
    if mime == "application/pdf":
        try:
            pages, n = extract_pdf(data)
            doc.page_count = n
            text = "\n\f".join(pages)
            doc.extracted_text = text[:200_000]
            if len(text.strip()) < 20:
                doc.status = "ocr_required"  # scanned PDF: OCR provider not configured
            else:
                parsed = parse_labs(pages)
                doc.collected_on = find_collection_date(pages)
                for p in parsed:
                    lr = LabResult(document_id=doc.id, profile_id=profile.id, analyte_code=p.code, analyte_label=p.label, value=p.value,
                                   unit=p.unit, ref_low=p.ref_low, ref_high=p.ref_high, flag=p.flag, page=p.page, line_no=p.line_no,
                                   raw_line=p.raw, collected_on=doc.collected_on)
                    db.add(lr)
                    labs.append(lr)
                doc.doc_type = "lab" if parsed else "other"
                doc.status = "processed"
        except Exception:  # noqa: BLE001 - malformed PDFs must not crash the upload
            doc.status = "extraction_failed"
    else:
        doc.status = "ocr_required"
    add_timeline(db, profile.id, "document", f"Document: {name}", detail=f"{len(labs)} lab values extracted" if labs else None,
                 ref_type="document", ref_id=doc.id)
    audit(db, "document.upload", user, "document", doc.id, doc_type=doc.doc_type, count=len(labs))
    return _doc_out(doc, labs)


@router.get("/documents")
def list_documents(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    docs = db.scalars(select(Document).where(Document.profile_id == profile_id).order_by(Document.created_at.desc())).all()
    return [_doc_out(d) for d in docs]


def _owned_doc(db: Session, user: User, did: str) -> Document:
    d = db.get(Document, did)
    if not d:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, d.profile_id)
    return d


@router.get("/documents/{did}")
def get_document(did: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(db, user, did)
    labs = db.scalars(select(LabResult).where(LabResult.document_id == d.id).order_by(LabResult.page, LabResult.line_no)).all()
    out = _doc_out(d, labs)
    out["text_preview"] = (d.extracted_text or "")[:4000]
    return out


@router.get("/documents/{did}/file")
def download_document(did: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(db, user, did)
    data = decrypt_bytes((settings.storage_dir / d.storage_key).read_bytes())
    audit(db, "document.download", user, "document", d.id)
    return Response(data, media_type=d.mime, headers={"Content-Disposition": f'inline; filename="{quote(d.filename)}"', "Cache-Control": "no-store"})


@router.delete("/documents/{did}")
def delete_document(did: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = _owned_doc(db, user, did)
    path = settings.storage_dir / d.storage_key
    if path.exists():
        path.unlink()
    db.delete(d)
    audit(db, "document.delete", user, "document", did)
    return {"ok": True}


@router.get("/labs")
def lab_history(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    rows = db.scalars(select(LabResult).where(LabResult.profile_id == profile_id)).all()
    series: dict[str, dict] = {}
    for r in rows:
        s = series.setdefault(r.analyte_code, {"code": r.analyte_code, "label": r.analyte_label, "unit": r.unit, "points": []})
        s["points"].append(_lab_out(r))
    for s in series.values():
        s["points"].sort(key=lambda p: (p["collected_on"] or "", p["id"]))
        pts = s["points"]
        s["latest"] = pts[-1]
        if len(pts) >= 2:
            a, b = pts[-2]["value"], pts[-1]["value"]
            s["change"] = {"from": a, "to": b, "delta": round(b - a, 3), "pct": round((b - a) / a * 100, 1) if a else None,
                           "unit_mismatch": pts[-2]["unit"] != pts[-1]["unit"]}
    return sorted(series.values(), key=lambda s: s["label"])


# ───────────────────────────── timeline ─────────────────────────────

@router.get("/timeline")
def timeline(profile_id: str, kind: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    q = select(TimelineEvent).where(TimelineEvent.profile_id == profile_id)
    if kind:
        q = q.where(TimelineEvent.kind == kind)
    rows = db.scalars(q.order_by(TimelineEvent.occurred_at.desc()).limit(300)).all()
    return [{"id": t.id, "kind": t.kind, "title": t.title, "detail": t.detail, "ref_type": t.ref_type, "ref_id": t.ref_id,
             "severity": t.severity, "at": iso(t.occurred_at)} for t in rows]


class TimelineIn(BaseModel):
    profile_id: str
    title: str = Field(min_length=1, max_length=160)
    detail: str | None = Field(default=None, max_length=1000)
    kind: Literal["symptom", "note", "followup"] = "symptom"
    severity: int | None = Field(default=None, ge=0, le=10)
    occurred_at: datetime | None = None


@router.post("/timeline")
def add_event(body: TimelineIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, body.profile_id)
    ev = add_timeline(db, body.profile_id, body.kind, body.title, detail=body.detail, severity=body.severity, occurred_at=body.occurred_at)
    db.flush()
    # patient-entered symptom notes also go through the safety engine
    det = safety.detect(f"{body.title}. {body.detail or ''}")
    frame = {"findings": {d.concept: {"present": not d.negated} for d in det}, "fields": {"severity": {"value": body.severity}}}
    a = safety.evaluate(frame, lang=user.locale, region=user.region)
    audit(db, "timeline.add", user, "timeline", ev.id, kind=body.kind)
    return {"id": ev.id, "safety": a.to_dict() if a.level in ("urgent", "emergency") else None}


# ───────────────────────────── medications ─────────────────────────────

# Conservative, well-established class cross-reactivity only. Not exhaustive: always "confirm with a pharmacist".
ALLERGY_CLASSES = {
    "penicillin": ["penicillin", "amoxicillin", "ampicillin", "augmentin", "amoxicilline", "co-amoxiclav", "piperacillin", "flucloxacillin", "oxacillin"],
    "nsaid": ["ibuprofen", "ibuprofene", "naproxen", "diclofenac", "ketoprofen", "ketoprofene", "aspirin", "aspirine", "acide acetylsalicylique", "celecoxib", "indomethacin"],
    "sulfonamide": ["sulfamethoxazole", "cotrimoxazole", "bactrim", "trimethoprim-sulfamethoxazole"],
    "cephalosporin": ["cefalexin", "cephalexin", "ceftriaxone", "cefuroxime", "cefixime", "cefpodoxime"],
}
ALLERGY_KEYWORDS = {"penicillin": ["penicillin", "penicilline", "بنسلين"], "nsaid": ["nsaid", "ains", "anti-inflammatoire", "aspirin", "aspirine", "ibuprofen", "ibuprofene"],
                    "sulfonamide": ["sulfa", "sulfamide", "sulfonamide"], "cephalosporin": ["cephalosporin", "cephalosporine"]}


def allergy_warnings(med_name: str, allergies: list[str]) -> list[dict]:
    from ..safety.normalize import normalize as n
    name = n(med_name)
    warns = []
    for a in allergies or []:
        an = n(a)
        if an and (an in name or name.split()[0] in an):
            warns.append({"allergy": a, "reason": "name_match"})
            continue
        for cls, kws in ALLERGY_KEYWORDS.items():
            if any(k in an for k in kws) and any(m in name for m in ALLERGY_CLASSES[cls]):
                warns.append({"allergy": a, "reason": f"class:{cls}"})
    return warns


def _med_out(m: Medication, allergies: list[str], logs: list[MedicationLog] | None = None) -> dict:
    return {"id": m.id, "name": m.name, "strength": m.strength, "instructions": m.instructions, "prescriber": m.prescriber,
            "source": "dispensed" if m.source_prescription_id else "patient_record",
            "source_prescription_id": m.source_prescription_id,
            "active": m.active, "reminder_times": m.reminder_times or [], "started_on": m.started_on, "stopped_on": m.stopped_on,
            "info_url": f"https://medlineplus.gov/search/?query={quote(m.name)}",
            "allergy_warnings": allergy_warnings(m.name, allergies),
            "logs": [{"scheduled_for": lg.scheduled_for, "status": lg.status, "at": iso(lg.created_at)} for lg in (logs or [])]}


class MedIn(BaseModel):
    profile_id: str
    name: str = Field(min_length=1, max_length=120)
    strength: str | None = Field(default=None, max_length=60)
    instructions: str | None = Field(default=None, max_length=300)
    prescriber: str | None = Field(default=None, max_length=120)
    reminder_times: list[str] = Field(default_factory=list, max_length=8)
    started_on: str | None = None


class MedPatch(BaseModel):
    active: bool | None = None
    reminder_times: list[str] | None = Field(default=None, max_length=8)
    instructions: str | None = Field(default=None, max_length=300)
    strength: str | None = Field(default=None, max_length=60)


_HHMM = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


@router.get("/medications")
def list_meds(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = owned_profile(db, user, profile_id)
    meds = db.scalars(select(Medication).where(Medication.profile_id == profile_id).order_by(Medication.active.desc(), Medication.created_at)).all()
    since = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    out = []
    for m in meds:
        logs = db.scalars(select(MedicationLog).where(MedicationLog.medication_id == m.id, MedicationLog.scheduled_for >= since)).all()
        out.append(_med_out(m, p.allergies or [], logs))
    return out


@router.post("/medications")
def add_med(body: MedIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = owned_profile(db, user, body.profile_id)
    if any(not _HHMM.match(t) for t in body.reminder_times):
        raise HTTPException(422, "invalid_time")
    m = Medication(profile_id=p.id, name=body.name.strip(), strength=body.strength, instructions=body.instructions,
                   prescriber=body.prescriber, reminder_times=sorted(set(body.reminder_times)), started_on=body.started_on)
    db.add(m)
    db.flush()
    add_timeline(db, p.id, "medication", f"Started: {m.name}", ref_type="medication", ref_id=m.id)
    audit(db, "medication.add", user, "medication", m.id)
    return _med_out(m, p.allergies or [])


@router.patch("/medications/{mid}")
def update_med(mid: str, body: MedPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(Medication, mid)
    if not m:
        raise HTTPException(404, "not_found")
    p = owned_profile(db, user, m.profile_id)
    data = body.model_dump(exclude_none=True)
    if "reminder_times" in data and any(not _HHMM.match(t) for t in data["reminder_times"]):
        raise HTTPException(422, "invalid_time")
    if data.get("active") is False and m.active:
        m.stopped_on = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        add_timeline(db, p.id, "medication", f"Stopped: {m.name}", ref_type="medication", ref_id=m.id)
    for k, v in data.items():
        setattr(m, k, v)
    audit(db, "medication.update", user, "medication", m.id)
    return _med_out(m, p.allergies or [])


class MedLogIn(BaseModel):
    scheduled_for: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
    status: Literal["taken", "skipped"]


@router.post("/medications/{mid}/log")
def log_med(mid: str, body: MedLogIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(Medication, mid)
    if not m:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, m.profile_id)
    existing = db.scalars(select(MedicationLog).where(MedicationLog.medication_id == mid, MedicationLog.scheduled_for == body.scheduled_for)).first()
    if existing:
        existing.status = body.status
    else:
        db.add(MedicationLog(medication_id=mid, scheduled_for=body.scheduled_for, status=body.status))
    db.commit()
    return {"ok": True}


@router.delete("/medications/{mid}")
def delete_med(mid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(Medication, mid)
    if not m:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, m.profile_id)
    db.delete(m)
    audit(db, "medication.delete", user, "medication", mid)
    return {"ok": True}


# ───────────────────────────── appointments ─────────────────────────────

PREP = {
    "en": ["What could be causing my symptoms?", "Which warning signs should make me seek urgent care?",
           "Do I need any tests or examinations?", "How long should it take to improve, and when should I come back?"],
    "fr": ["Quelles peuvent être les causes de mes symptômes ?", "Quels signes doivent me faire consulter en urgence ?",
           "Ai-je besoin d'examens ou d'analyses ?", "En combien de temps cela devrait-il s'améliorer, et quand revenir ?"],
    "ar": ["ما الذي قد يسبب أعراضي؟", "ما علامات الخطر التي تستدعي طلب رعاية عاجلة؟", "هل أحتاج إلى فحوصات أو تحاليل؟",
           "كم من الوقت يلزم للتحسن، ومتى يجب أن أعود؟"],
}


def _appt_out(a: Appointment) -> dict:
    return {"id": a.id, "title": a.title, "clinician_name": a.clinician_name, "location": a.location, "starts_at": iso(a.starts_at),
            "notes": a.notes, "prep_questions": a.prep_questions or [], "report_id": a.report_id,
            "handoff_clinician_id": a.handoff_clinician_id, "status": a.status}


class ApptIn(BaseModel):
    profile_id: str
    title: str = Field(min_length=1, max_length=120)
    clinician_name: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=200)
    starts_at: datetime
    notes: str | None = Field(default=None, max_length=1000)
    report_id: str | None = None
    handoff_clinician_id: str | None = None


class ApptPatch(BaseModel):
    status: Literal["planned", "done", "cancelled"] | None = None
    prep_questions: list[str] | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=1000)
    starts_at: datetime | None = None


def _prep_questions(db: Session, profile_id: str, report_id: str | None, lang: str) -> list[str]:
    lang = lang if lang in PREP else "en"
    qs = list(PREP[lang])
    r = db.get(Report, report_id) if report_id else None
    if r and r.profile_id == profile_id:
        a = (r.content or {}).get("assessment") or {}
        cc = (a.get("chief_complaint") or {}).get("label")
        if cc:
            qs.insert(0, {"en": f"I used an AI assistant about my {cc.lower()}. Here is its summary — what do you make of it?",
                          "fr": f"J'ai utilisé un assistant IA pour mon problème ({cc.lower()}). Voici son résumé : qu'en pensez-vous ?",
                          "ar": f"استخدمت مساعداً ذكياً بخصوص ({cc}). هذا ملخصه، ما رأيك؟"}[lang])
    return qs


@router.get("/appointments")
def list_appts(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    rows = db.scalars(select(Appointment).where(Appointment.profile_id == profile_id).order_by(Appointment.starts_at)).all()
    return [_appt_out(a) for a in rows]


@router.get("/clinician/appointments")
def list_clinician_appts(
    user: User = Depends(require_approved_clinician()),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Appointment, Profile)
        .join(Profile, Appointment.profile_id == Profile.id)
        .join(User, Profile.owner_user_id == User.id)
        .where(
            Appointment.handoff_clinician_id == user.id,
            Appointment.status == "planned",
            Profile.relationship_to_owner == "self",
            User.disabled.is_(False),
        )
        .order_by(Appointment.starts_at)
    ).all()
    result = [
        {
            "id": appointment.id,
            "patient_name": profile.display_name,
            "title": appointment.title,
            "starts_at": iso(appointment.starts_at),
            "status": appointment.status,
        }
        for appointment, profile in rows
    ]
    for appointment, _profile in rows:
        audit(db, "appointment.handoff_list", user, "appointment", appointment.id)
    return result


@router.post("/appointments")
def add_appt(body: ApptIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = owned_profile(db, user, body.profile_id)
    if body.handoff_clinician_id:
        c = db.get(User, body.handoff_clinician_id)
        if not c or c.role != "clinician" or not clinician_is_approved(db, c.id):
            raise HTTPException(404, "clinician_not_found")
    a = Appointment(profile_id=p.id, title=body.title, clinician_name=body.clinician_name, location=body.location,
                    starts_at=body.starts_at, notes=body.notes, report_id=body.report_id, handoff_clinician_id=body.handoff_clinician_id,
                    prep_questions=_prep_questions(db, p.id, body.report_id, user.locale))
    db.add(a)
    db.flush()
    add_timeline(db, p.id, "appointment", f"Appointment: {a.title}", ref_type="appointment", ref_id=a.id, occurred_at=body.starts_at)
    audit(db, "appointment.add", user, "appointment", a.id)
    return _appt_out(a)


@router.patch("/appointments/{aid}")
def update_appt(aid: str, body: ApptPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(Appointment, aid)
    if not a:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, a.profile_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(a, k, v)
    audit(db, "appointment.update", user, "appointment", a.id, status=a.status)
    return _appt_out(a)


@router.delete("/appointments/{aid}")
def delete_appt(aid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(Appointment, aid)
    if not a:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, a.profile_id)
    db.delete(a)
    audit(db, "appointment.delete", user, "appointment", aid)
    return {"ok": True}


# ───────────────────────────── voice journal ─────────────────────────────

class JournalIn(BaseModel):
    profile_id: str
    transcript: str = Field(min_length=1, max_length=5000)
    mood: int | None = Field(default=None, ge=1, le=5)
    energy: int | None = Field(default=None, ge=1, le=5)
    source: Literal["voice", "text"] = "text"
    duration_s: float | None = Field(default=None, ge=0, le=600)


@router.get("/journal")
def list_journal(profile_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    owned_profile(db, user, profile_id)
    rows = db.scalars(select(JournalEntry).where(JournalEntry.profile_id == profile_id).order_by(JournalEntry.created_at.desc()).limit(200)).all()
    return [{"id": j.id, "transcript": j.transcript, "mood": j.mood, "energy": j.energy, "source": j.source, "duration_s": j.duration_s,
             "tags": j.tags or [], "at": iso(j.created_at)} for j in rows]


@router.post("/journal")
def add_journal(body: JournalIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = owned_profile(db, user, body.profile_id)
    det = safety.detect(body.transcript)
    tags = sorted({d.concept for d in det if not d.negated})
    j = JournalEntry(profile_id=p.id, transcript=body.transcript, mood=body.mood, energy=body.energy, source=body.source,
                     duration_s=body.duration_s, tags=tags)
    db.add(j)
    db.flush()
    add_timeline(db, p.id, "journal", "Journal entry", detail=body.transcript[:140], ref_type="journal", ref_id=j.id)
    frame = {"findings": {c: {"present": True} for c in tags}, "fields": {}}
    a = safety.evaluate(frame, lang=user.locale, region=user.region)
    audit(db, "journal.add", user, "journal", j.id)
    return {"id": j.id, "tags": tags, "tag_labels": [lbl(CONCEPTS, t, user.locale) for t in tags],
            "safety": a.to_dict() if a.level in ("urgent", "emergency") else None}


@router.delete("/journal/{jid}")
def delete_journal(jid: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    j = db.get(JournalEntry, jid)
    if not j:
        raise HTTPException(404, "not_found")
    owned_profile(db, user, j.profile_id)
    db.delete(j)
    audit(db, "journal.delete", user, "journal", jid)
    return {"ok": True}


# ───────────────────────────── insights ─────────────────────────────

@router.get("/insights")
def insights(profile_id: str, days: int = 90, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Explainable observations: each insight lists the data points it is computed from."""
    p = owned_profile(db, user, profile_id)
    lang = user.locale if user.locale in ("en", "fr", "ar") else "en"
    since = datetime.now(timezone.utc) - timedelta(days=days)
    consults = [c for c in db.scalars(select(Consultation).where(Consultation.profile_id == p.id)) if _aware(c.created_at) >= since]
    journal = [j for j in db.scalars(select(JournalEntry).where(JournalEntry.profile_id == p.id)) if _aware(j.created_at) >= since]
    events = [t for t in db.scalars(select(TimelineEvent).where(TimelineEvent.profile_id == p.id)) if _aware(t.occurred_at) >= since]

    symptom_counts: Counter = Counter()
    severity_series: dict[str, list] = defaultdict(list)
    for c in consults:
        f = c.frame or {}
        sev = (f.get("fields", {}).get("severity") or {}).get("value")
        for concept, fd in (f.get("findings") or {}).items():
            if fd.get("present"):
                symptom_counts[concept] += 1
        cc = (f.get("chief_complaint") or {}).get("concept")
        if cc and sev is not None:
            severity_series[cc].append({"at": iso(c.created_at), "severity": sev, "source": "consultation", "ref": c.id})
    for t in events:
        if t.kind == "symptom" and t.severity is not None:
            severity_series[f"note:{t.title[:40]}"].append({"at": iso(t.occurred_at), "severity": t.severity, "source": "timeline", "ref": t.id})
    for j in journal:
        for tag in j.tags or []:
            symptom_counts[tag] += 1

    observations = []
    for concept, n in symptom_counts.most_common(5):
        if n >= 2:
            observations.append({
                "kind": "recurrence", "concept": concept, "count": n,
                "text": {"en": f"{lbl(CONCEPTS, concept, 'en')} was reported {n} times in the last {days} days.",
                         "fr": f"{lbl(CONCEPTS, concept, 'fr')} a été signalé {n} fois ces {days} derniers jours.",
                         "ar": f"تم الإبلاغ عن {lbl(CONCEPTS, concept, 'ar')} {n} مرات خلال آخر {days} يوماً."}[lang],
                "why": {"en": "Counted from your consultations and journal entries.", "fr": "Compté à partir de vos consultations et de votre journal.",
                        "ar": "محسوب من استشاراتك ويومياتك."}[lang],
                "suggestion": {"en": "Recurring symptoms are worth mentioning to a doctor.", "fr": "Des symptômes récurrents méritent d'être signalés à un médecin.",
                               "ar": "الأعراض المتكررة تستحق إبلاغ الطبيب بها."}[lang],
            })
    labs = db.scalars(select(LabResult).where(LabResult.profile_id == p.id)).all()
    out_of_range = [x for x in labs if x.flag in ("low", "high")]
    if out_of_range:
        names = sorted({x.analyte_label for x in out_of_range})
        observations.append({
            "kind": "labs", "count": len(out_of_range),
            "text": {"en": f"{len(out_of_range)} lab values were outside the range printed by the lab: {', '.join(names)}.",
                     "fr": f"{len(out_of_range)} valeurs d'analyses étaient hors de l'intervalle indiqué par le laboratoire : {', '.join(names)}.",
                     "ar": f"{len(out_of_range)} قيم تحاليل كانت خارج النطاق المطبوع من المختبر: {', '.join(names)}."}[lang],
            "why": {"en": "Compared only with the reference range on your document.", "fr": "Comparé uniquement à l'intervalle de référence de votre document.",
                    "ar": "مقارنة فقط بالنطاق المرجعي في وثيقتك."}[lang],
            "suggestion": {"en": "Ask your doctor what these results mean for you.", "fr": "Demandez à votre médecin ce que ces résultats signifient pour vous.",
                           "ar": "اسأل طبيبك عما تعنيه هذه النتائج بالنسبة لك."}[lang],
        })
    meds = db.scalars(select(Medication).where(Medication.profile_id == p.id, Medication.active.is_(True))).all()
    logs = [lg for m in meds for lg in db.scalars(select(MedicationLog).where(MedicationLog.medication_id == m.id))]
    adherence = None
    if logs:
        taken = sum(1 for lg in logs if lg.status == "taken")
        adherence = {"taken": taken, "total": len(logs), "pct": round(taken / len(logs) * 100)}
    moods = [{"at": iso(j.created_at), "mood": j.mood, "energy": j.energy} for j in sorted(journal, key=lambda j: j.created_at) if j.mood]
    preventive = {"en": ["Keep your vaccination record up to date with your doctor.", "Blood pressure checks are part of routine adult care: ask your GP how often."],
                  "fr": ["Tenez votre carnet de vaccination à jour avec votre médecin.", "La mesure de la tension fait partie du suivi des adultes : demandez la fréquence à votre médecin."],
                  "ar": ["حافظ على تحديث سجل التطعيمات مع طبيبك.", "قياس ضغط الدم جزء من الرعاية الروتينية للبالغين: اسأل طبيبك عن عدد المرات."]}[lang]
    return {"window_days": days, "symptom_counts": [{"concept": c, "label": lbl(CONCEPTS, c, lang), "count": n} for c, n in symptom_counts.most_common(8)],
            "severity_series": [{"key": k, "label": lbl(CONCEPTS, k, lang) if not k.startswith("note:") else k[5:], "points": sorted(v, key=lambda x: x["at"])}
                                for k, v in severity_series.items()],
            "observations": observations, "adherence": adherence, "moods": moods, "preventive": preventive,
            "counts": {"consultations": len(consults), "journal": len(journal), "labs": len(labs)}}


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ───────────────────────────── notifications ─────────────────────────────

@router.get("/notifications")
def notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(50)).all()
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "link": n.link, "read": n.read_at is not None, "at": iso(n.created_at)} for n in rows]


@router.post("/notifications/read-all")
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))):
        n.read_at = now
    db.commit()
    return {"ok": True}
