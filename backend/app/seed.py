"""Synthetic development data. Every person and value here is fictional.

Usage:  python -m app.seed            (idempotent: skips if demo users exist)
        python -m app.seed --reset    (drops the dev SQLite database first)

Demo accounts (local development only, synthetic data):
  patient   : amel.demo@medverse.local    / Demo-Patient-2026
  clinician : dr.sana.demo@medverse.local / Demo-Clinician-2026
  admin     : admin.demo@medverse.local   / Demo-Admin-2026
"""
from __future__ import annotations

import io
import sys
from datetime import datetime, timedelta, timezone

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from .config import get_settings
from .crypto import encrypt_bytes, sha256_hex
from .db import Base, SessionLocal, engine
from .documents.labs import extract_pdf, find_collection_date, parse_labs
from .interview import engine as interview
from .interview.labels import CONCEPTS, lbl
from .interview.summary import build_assessment
from .models import (Appointment, ClinicianVerification, Consent, Consultation, Document, JournalEntry, LabResult,
                     Medication, MedicationLog, Message, Profile, Report, ShareGrant, User)
from .rag.core import load_seed, search
from .reports.builder import build_report_content, integrity_hash
from .routers.auth import CONSENT_VERSION
from .security import hash_password
from .services import add_timeline, notify

DEMO = {
    "patient": ("amel.demo@medverse.local", "Demo-Patient-2026", "Amel B. (demo)"),
    "clinician": ("dr.sana.demo@medverse.local", "Demo-Clinician-2026", "Dr Sana K. (demo clinician)"),
    "admin": ("admin.demo@medverse.local", "Demo-Admin-2026", "Admin (demo)"),
}


def lab_pdf(date_str: str, values: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(60, 800, "LABORATOIRE CENTRAL — DOCUMENT FICTIF / SYNTHETIC")
    c.setFont("Helvetica", 10)
    c.drawString(60, 782, f"Patient: Amel B. (demo)    Date de prelevement: {date_str}")
    y = 750
    for line in values.values():
        c.drawString(60, y, line)
        y -= 18
    c.drawString(60, y - 20, "Ce document est genere pour la demonstration. Aucune donnee reelle.")
    c.save()
    return buf.getvalue()


def run_consultation(db, profile, persona, lang, turns, user_region="TN", days_ago=0):
    frame = interview.new_frame(lang, persona, patient={"age": datetime.now().year - (profile.birth_year or 1990), "sex": profile.sex},
                                profile_prefill={"history": profile.conditions or [], "allergies": profile.allergies or []})
    c = Consultation(profile_id=profile.id, persona_id=persona, language=lang, mode="text", frame=frame,
                     created_at=datetime.now(timezone.utc) - timedelta(days=days_ago))
    db.add(c)
    db.flush()
    seq = 1
    dep = profile.display_name if profile.relationship_to_owner != "self" else None
    db.add(Message(consultation_id=c.id, seq=seq, role="assistant", content=interview.opener(persona, lang, dep)))
    res = None
    for t in turns:
        seq += 1
        db.add(Message(consultation_id=c.id, seq=seq, role="patient", content=t))
        res = interview.process_turn(frame, t, region_code=user_region)
        frame = res.frame
        for m in res.messages:
            seq += 1
            db.add(Message(consultation_id=c.id, seq=seq, role=m["role"], content=m["text"], meta={k: m.get(k) for k in ("kind", "slot")}))
        if res.done:
            break
    cc = (frame.get("chief_complaint") or {}).get("concept")
    c.chief_complaint_label = lbl(CONCEPTS, cc, interview.P.resp_lang(lang)) if cc else None
    c.triage_level = res.safety["level"] if res else "routine"
    if res and res.safety["halt"]:
        c.status = "escalated"
    else:
        q = " ".join(filter(None, [lbl(CONCEPTS, cc, "en") if cc else None]))
        assessment = build_assessment(frame, region_code=user_region, knowledge=search(db, q, k=3) if q else [])
        frame = dict(frame, assessment=assessment)
        c.status = "completed"
    c.frame = frame
    flag_modified(c, "frame")
    c.completed_at = c.created_at + timedelta(minutes=6)
    sev = (frame.get("fields", {}).get("severity") or {}).get("value")
    add_timeline(db, profile.id, "consultation" if c.status == "completed" else "safety", c.chief_complaint_label or "Consultation",
                 detail=(frame.get("assessment") or {}).get("triage", {}).get("headline"), ref_type="consultation", ref_id=c.id,
                 severity=sev, occurred_at=c.created_at)
    return c


def main(reset: bool = False) -> None:
    settings = get_settings()
    if reset and settings.database_url.startswith("sqlite"):
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == DEMO["patient"][0])):
            print("seed: demo data already present (use --reset to recreate)")
            return
        print("seed: knowledge", load_seed(db))
        users = {}
        for role, (email, pw, name) in DEMO.items():
            u = User(email=email, password_hash=hash_password(pw), display_name=name, role=role, locale="fr", region="TN")
            db.add(u)
            db.flush()
            users[role] = u
            db.add(Consent(user_id=u.id, scope="core", version=CONSENT_VERSION, granted=True))
        db.add(ClinicianVerification(
            clinician_user_id=users["clinician"].id,
            status="admin_approved",
            reviewer_user_id=users["admin"].id,
            reviewed_at=datetime.now(timezone.utc),
        ))
        patient = users["patient"]
        me = Profile(owner_user_id=patient.id, display_name="Amel B. (demo)", relationship_to_owner="self", birth_year=1991, sex="female",
                     allergies=["Pénicilline"], conditions=["Migraine"])
        kid = Profile(owner_user_id=patient.id, display_name="Youssef (demo, 6 ans)", relationship_to_owner="child", birth_year=datetime.now().year - 6,
                      sex="male", allergies=[], conditions=[], guardian_attested_at=datetime.now(timezone.utc))
        db.add_all([me, kid])
        db.flush()

        c1 = run_consultation(db, me, "nour", "fr", [
            "J'ai mal à la tête depuis 2 jours, surtout le soir",
            "non", "non", "non", "non", "non", "6/10", "ça va et ça vient",
            "les écrans et le bruit", "le repos dans le noir", "un peu de nausée", "paracétamol si besoin",
        ], days_ago=12)
        run_consultation(db, me, "nour", "fr", [
            "mal de tête encore, depuis ce matin", "non", "non", "non", "non", "non", "5/10", "c'est tout",
        ], days_ago=4)
        run_consultation(db, kid, "lina", "fr", [
            "Mon fils a de la fièvre depuis hier, 38,6", "non", "non", "non", "non", "4/10", "c'est tout",
        ], days_ago=2)
        run_consultation(db, me, "adam", "fr", [
            "J'ai une douleur à la poitrine et je transpire beaucoup",
        ], days_ago=30)

        assessment = c1.frame["assessment"]
        excerpt = [{"role": m.role, "text": m.content} for m in sorted(c1.messages, key=lambda m: m.seq)]
        content = build_report_content(consultation=c1, profile=me, assessment=assessment, transcript_excerpt=excerpt)
        rep = Report(profile_id=me.id, consultation_id=c1.id, status="shared", content=content, integrity_hash=integrity_hash(content), language="fr",
                     created_at=c1.created_at + timedelta(minutes=8))
        db.add(rep)
        db.flush()
        db.add(ShareGrant(report_id=rep.id, profile_id=me.id, grantee_user_id=users["clinician"].id, granted_by_user_id=patient.id,
                          message="Maux de tête récurrents, merci pour votre avis."))
        add_timeline(db, me.id, "report", "Report: Mal de tête", ref_type="report", ref_id=rep.id, occurred_at=rep.created_at)
        notify(db, users["clinician"].id, "review_request", "New report shared for review", link=f"/clinical-review?report={rep.id}")

        for i, (d, vals) in enumerate([
            ("12/03/2026", {"a": "Hemoglobine 12,1 g/dL (12,0 - 16,0)", "b": "Glycemie a jeun 0,98 g/L (0,70 - 1,10)", "c": "Cholesterol total 2,34 g/L (< 2,00)",
                            "d": "Ferritine 18 ng/mL (20 - 200)", "e": "TSH 1,9 mUI/L (0,4 - 4,0)", "f": "CRP 3 mg/L (< 5)"}),
            ("02/10/2026", {"a": "Hemoglobine 12,8 g/dL (12,0 - 16,0)", "b": "Glycemie a jeun 1,04 g/L (0,70 - 1,10)", "c": "Cholesterol total 2,12 g/L (< 2,00)",
                            "d": "Ferritine 34 ng/mL (20 - 200)", "e": "Vitamine D 21 ng/mL (30 - 100)", "f": "Creatinine 7,1 mg/L (5,0 - 9,0)"}),
        ]):
            data = lab_pdf(d, vals)
            key = f"seed-lab-{i}"
            (settings.storage_dir / key).write_bytes(encrypt_bytes(data))
            pages, n = extract_pdf(data)
            doc = Document(profile_id=me.id, filename=f"bilan-sanguin-{d.replace('/', '-')}.pdf", mime="application/pdf", size=len(data),
                           sha256=sha256_hex(data), storage_key=key, status="processed", doc_type="lab", page_count=n,
                           extracted_text="\n".join(pages), collected_on=find_collection_date(pages))
            db.add(doc)
            db.flush()
            for p in parse_labs(pages):
                db.add(LabResult(document_id=doc.id, profile_id=me.id, analyte_code=p.code, analyte_label=p.label, value=p.value, unit=p.unit,
                                 ref_low=p.ref_low, ref_high=p.ref_high, flag=p.flag, page=p.page, line_no=p.line_no, raw_line=p.raw,
                                 collected_on=doc.collected_on))
            add_timeline(db, me.id, "document", f"Document: {doc.filename}", ref_type="document", ref_id=doc.id,
                         occurred_at=datetime.fromisoformat(doc.collected_on).replace(tzinfo=timezone.utc) if doc.collected_on else None)

        m1 = Medication(profile_id=me.id, name="Paracétamol", strength="1 g", instructions="Selon l'ordonnance de mon médecin", reminder_times=[], started_on="2026-11-01")
        m2 = Medication(profile_id=me.id, name="Fer (sulfate ferreux)", strength="80 mg", instructions="Le matin, prescrit par mon médecin", reminder_times=["08:00"], started_on="2026-10-05")
        m3 = Medication(profile_id=me.id, name="Amoxicilline", strength="1 g", instructions="Ancienne ordonnance (arrêtée)", active=False, stopped_on="2026-06-10")
        db.add_all([m1, m2, m3])
        db.flush()
        for d in range(1, 7):
            day = (datetime.now() - timedelta(days=d)).strftime("%Y-%m-%d")
            db.add(MedicationLog(medication_id=m2.id, scheduled_for=f"{day}T08:00", status="taken" if d != 3 else "skipped"))

        db.add(Appointment(profile_id=me.id, title="Médecin généraliste — suivi maux de tête", clinician_name="Dr Sana K. (demo)",
                           location="Cabinet fictif, Tunis", starts_at=datetime.now(timezone.utc) + timedelta(days=5, hours=3),
                           report_id=rep.id, handoff_clinician_id=users["clinician"].id,
                           prep_questions=["J'ai utilisé un assistant IA pour mes maux de tête. Voici son résumé : qu'en pensez-vous ?",
                                           "Quels signes doivent me faire consulter en urgence ?", "Ai-je besoin d'examens ?"]))
        for d, txt, mood, en in [(6, "Bonne nuit, pas de mal de tête aujourd'hui.", 4, 4), (3, "Mal de tête en fin de journée après beaucoup d'écran.", 3, 2),
                                 (1, "Fatiguée mais ça va mieux, j'ai bien dormi.", 3, 3)]:
            j = JournalEntry(profile_id=me.id, transcript=txt, mood=mood, energy=en, source="text", created_at=datetime.now(timezone.utc) - timedelta(days=d),
                             tags=["headache"] if "mal de tête" in txt.lower() and "pas de" not in txt.lower() else (["fatigue"] if "fatigu" in txt.lower() else []))
            db.add(j)
        db.commit()
        print("seed: done — demo accounts created (see app/seed.py docstring)")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
