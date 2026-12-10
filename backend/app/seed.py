"""Synthetic development data. Every person and value here is fictional.

Usage:  python -m app.seed            (idempotently adds missing synthetic demo workflows)
        python -m app.seed --reset    (destructively recreates the dev SQLite database)

Demo accounts (local development only, synthetic data):
  patient   : amel.demo@medverse.local    / Demo-Patient-2026
  patient   : nadia.demo@medverse.local   / Demo-Nadia-2026
  patient   : karim.demo@medverse.local   / Demo-Karim-2026
  clinician : dr.sana.demo@medverse.local / Demo-Clinician-2026
  clinician : dr.leila.demo@medverse.local / Demo-Leila-2026
  pharmacy  : pharmacie.demo@medverse.local / Demo-Pharmacy-2026
  admin     : admin.demo@medverse.local   / Demo-Admin-2026
"""
from __future__ import annotations

import io
import sys
from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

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
from .models import (Appointment, CareRelationship, ClinicianVerification, Consent, Consultation, Document,
                     GastroAIConversation, GastroAIMessage, GastroAIShare, JournalEntry, LabResult, Medication,
                     MedicationLog, Message, Notification, Organization, OrganizationMembership,
                     PharmacyInventoryItem, PharmacyStockMovement, Prescription, Profile, Report, ReportReview,
                     SecureConversation, SecureMessage, ShareGrant, User)
from .rag.core import load_seed, search
from .reports.builder import build_report_content, integrity_hash
from .routers.auth import CONSENT_VERSION
from .routers.prescriptions import PRESCRIPTION_CONSENT_VERSION
from .security import hash_password
from .services import add_timeline, notify

DEMO = {
    "patient": ("amel.demo@medverse.local", "Demo-Patient-2026", "Amel B. (demo)"),
    "clinician": ("dr.sana.demo@medverse.local", "Demo-Clinician-2026", "Dr Sana K. (demo clinician)"),
    "admin": ("admin.demo@medverse.local", "Demo-Admin-2026", "Admin (demo)"),
}
EXTRA_DEMO_PATIENTS = (
    ("nadia.demo@medverse.local", "Demo-Nadia-2026", "Nadia S. (demo)", 1988, "female",
     ["Pollen"], ["Reflux déclaré"]),
    ("karim.demo@medverse.local", "Demo-Karim-2026", "Karim H. (demo)", 1979, "male",
     [], ["Asthme déclaré"]),
)
EXTRA_DEMO_CLINICIAN = (
    "dr.leila.demo@medverse.local",
    "Demo-Leila-2026",
    "Dr Leila M. (demo clinician)",
)
DEMO_PHARMACY = (
    "pharmacie.demo@medverse.local",
    "Demo-Pharmacy-2026",
    "Pharmacie Démo (synthetic)",
)
DEMO_PHARMACY_NAME = "MEDVERSE Démo — Pharmacie de Tunis"
DEMO_FIXTURE_MARKER = "medverse_dashboard_demo_v1"


def lab_pdf(date_str: str, values: dict[str, str], patient_name: str = "Amel B. (demo)") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(60, 800, "LABORATOIRE CENTRAL — DOCUMENT FICTIF / SYNTHETIC")
    c.setFont("Helvetica", 10)
    c.drawString(60, 782, f"Patient: {patient_name}    Date de prelevement: {date_str}")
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


def _ensure_demo_user(db, email: str, password: str, name: str, role: str, *, sharing: bool = False):
    user = db.scalar(select(User).where(User.email == email))
    if user:
        if user.role != role or user.disabled:
            raise RuntimeError(f"reserved_demo_account_unavailable:{email}")
        return user

    user = User(
        email=email,
        password_hash=hash_password(password),
        display_name=name,
        role=role,
        locale="fr",
        region="TN",
    )
    db.add(user)
    db.flush()
    db.add(Consent(user_id=user.id, scope="core", version=CONSENT_VERSION, granted=True))
    if sharing:
        db.add(Consent(user_id=user.id, scope="sharing", version=CONSENT_VERSION, granted=True))
    return user


def _ensure_demo_self_profile(db, user: User, display_name: str, birth_year: int, sex: str,
                              allergies: list[str], conditions: list[str]) -> Profile:
    profile = db.scalar(
        select(Profile)
        .where(Profile.owner_user_id == user.id, Profile.relationship_to_owner == "self")
        .order_by(Profile.created_at)
    )
    if profile:
        return profile
    profile = Profile(
        owner_user_id=user.id,
        display_name=display_name,
        relationship_to_owner="self",
        birth_year=birth_year,
        sex=sex,
        allergies=allergies,
        conditions=conditions,
    )
    db.add(profile)
    db.flush()
    return profile


def _ensure_demo_clinician_approval(db, clinician: User, admin: User) -> None:
    verification = db.scalar(
        select(ClinicianVerification).where(
            ClinicianVerification.clinician_user_id == clinician.id
        )
    )
    if verification is None:
        db.add(ClinicianVerification(
            clinician_user_id=clinician.id,
            status="admin_approved",
            reviewer_user_id=admin.id,
            reviewed_at=datetime.now(timezone.utc),
        ))
        db.flush()
        return
    if verification.status != "admin_approved":
        raise RuntimeError("demo_clinician_must_be_internally_approved")


def _ensure_demo_pharmacy_organization(db, pharmacy: User, admin: User) -> Organization:
    organization = db.scalar(
        select(Organization).where(Organization.name == DEMO_PHARMACY_NAME)
    )
    now = datetime.now(timezone.utc)
    if organization is None:
        organization = Organization(
            name=DEMO_PHARMACY_NAME,
            kind="pharmacy",
            review_state="admin_approved",
            created_by_user_id=pharmacy.id,
            reviewer_user_id=admin.id,
            reviewed_at=now,
        )
        db.add(organization)
        db.flush()
    elif organization.kind != "pharmacy" or organization.review_state in (
        "admin_rejected",
        "suspended",
    ):
        raise RuntimeError("demo_pharmacy_organization_unavailable")
    if not db.scalar(select(OrganizationMembership.id).where(
        OrganizationMembership.organization_id == organization.id,
        OrganizationMembership.user_id == pharmacy.id,
    )):
        db.add(OrganizationMembership(
            organization_id=organization.id,
            user_id=pharmacy.id,
        ))
    return organization


def _ensure_demo_relationship(db, profile: Profile, clinician: User, status: str, initiated_by: str):
    relationship = db.scalar(
        select(CareRelationship)
        .where(
            CareRelationship.profile_id == profile.id,
            CareRelationship.clinician_user_id == clinician.id,
        )
        .order_by(CareRelationship.granted_at.desc())
    )
    if relationship:
        return relationship
    relationship = CareRelationship(
        profile_id=profile.id,
        clinician_user_id=clinician.id,
        status=status,
        initiated_by=initiated_by,
    )
    db.add(relationship)
    db.flush()
    return relationship


def _ensure_demo_pharmacy_connection(
    db,
    patient: User,
    profile: Profile,
    clinician: User,
    pharmacy: User,
    organization: Organization,
    report: Report,
) -> bool:
    existing_relationship = db.scalar(
        select(CareRelationship).where(
            CareRelationship.profile_id == profile.id,
            CareRelationship.clinician_user_id == clinician.id,
        )
    )
    relationship = _ensure_demo_relationship(
        db, profile, clinician, "accepted", "patient"
    )
    changed = existing_relationship is None
    if (
        relationship.status != "accepted"
        or relationship.revoked_at is not None
        or relationship.scope != "profile_summary"
    ):
        return changed

    share = db.scalar(
        select(ShareGrant).where(
            ShareGrant.report_id == report.id,
            ShareGrant.grantee_user_id == clinician.id,
        )
    )
    if share is None and report.status == "draft":
        report.status = "shared"
        share = ShareGrant(
            report_id=report.id,
            profile_id=profile.id,
            grantee_user_id=clinician.id,
            granted_by_user_id=patient.id,
            message="Partage fictif pour tester le lien patient-clinicien.",
        )
        db.add(share)
        changed = True
    if share is None or share.revoked_at is not None:
        return changed

    from .routers.secure_messages import MESSAGING_CONSENT_VERSION

    conversation = db.scalar(
        select(SecureConversation).where(
            SecureConversation.relationship_id == relationship.id,
            SecureConversation.prescription_id.is_(None),
        )
    )
    if conversation is None:
        now = datetime.now(timezone.utc)
        conversation = SecureConversation(
            relationship_id=relationship.id,
            profile_id=profile.id,
            patient_user_id=patient.id,
            clinician_user_id=clinician.id,
            consent_version=MESSAGING_CONSENT_VERSION,
            patient_consented_at=now - timedelta(days=1),
        )
        db.add(conversation)
        db.flush()
        db.add_all([
            SecureMessage(
                conversation_id=conversation.id,
                sender_user_id=patient.id,
                content="Message fictif : je partage ce rapport pour tester le suivi.",
                created_at=now - timedelta(hours=2),
            ),
            SecureMessage(
                conversation_id=conversation.id,
                sender_user_id=clinician.id,
                content="Réponse fictive de la clinicienne pour tester les échanges.",
                created_at=now - timedelta(hours=1),
            ),
        ])
        changed = True

    item = db.scalar(
        select(PharmacyInventoryItem).where(
            PharmacyInventoryItem.organization_id == organization.id,
            PharmacyInventoryItem.name == "Gélules fictives",
            PharmacyInventoryItem.strength == "5 mg",
        )
    )
    if item is None:
        now = datetime.now(timezone.utc)
        item = PharmacyInventoryItem(
            organization_id=organization.id,
            name="Gélules fictives",
            strength="5 mg",
            quantity_on_hand=12,
            reorder_threshold=3,
            expires_on=date(now.year + 1, 6, 30),
            created_by_user_id=pharmacy.id,
        )
        db.add(item)
        db.flush()
        db.add(PharmacyStockMovement(
            item_id=item.id,
            organization_id=organization.id,
            quantity_change=12,
            resulting_quantity=12,
            reason="opening_balance",
            actor_user_id=pharmacy.id,
        ))
        changed = True

    prescription = db.scalar(
        select(Prescription).where(
            Prescription.report_id == report.id,
            Prescription.organization_id == organization.id,
            Prescription.clinician_user_id == clinician.id,
        )
    )
    if prescription is None:
        authorized_at = datetime.now(timezone.utc) - timedelta(hours=4)
        prescription = Prescription(
            profile_id=profile.id,
            report_id=report.id,
            relationship_id=relationship.id,
            clinician_user_id=clinician.id,
            organization_id=organization.id,
            items=[{
                "id": uuid4().hex,
                "name": item.name,
                "strength": item.strength,
                "form": "gélule fictive",
                "dosage": "1 gélule",
                "route": "orale",
                "frequency": "exemple",
                "duration": "durée fictive",
                "quantity": 4,
                "instructions": "Donnée synthétique de démonstration uniquement.",
            }],
            status="sent",
            patient_authorized_at=authorized_at,
        )
        db.add(prescription)
        changed = True
    return changed


def _add_demo_report(db, patient: User, clinician: User, profile: Profile, fixture_id: str,
                     turns: list[str], days_ago: int, status: str, shared: bool):
    consultation = run_consultation(db, profile, "nour", "fr", turns, days_ago=days_ago)
    assessment = consultation.frame["assessment"]
    excerpt = [
        {"role": message.role, "text": message.content}
        for message in sorted(consultation.messages, key=lambda message: message.seq)
    ]
    content = build_report_content(
        consultation=consultation,
        profile=profile,
        assessment=assessment,
        transcript_excerpt=excerpt,
    )
    content["demo_fixture_id"] = fixture_id
    report = Report(
        profile_id=profile.id,
        consultation_id=consultation.id,
        status=status,
        content=content,
        integrity_hash=integrity_hash(content),
        language="fr",
        created_at=consultation.created_at + timedelta(minutes=8),
    )
    db.add(report)
    db.flush()
    add_timeline(
        db,
        profile.id,
        "report",
        f"Rapport de démonstration — {assessment['triage']['headline']}",
        ref_type="report",
        ref_id=report.id,
        occurred_at=report.created_at,
    )
    if shared:
        db.add(ShareGrant(
            report_id=report.id,
            profile_id=profile.id,
            grantee_user_id=clinician.id,
            granted_by_user_id=patient.id,
            message="Partage synthétique de démonstration — merci pour votre relecture.",
        ))
        db.add(Notification(
            user_id=clinician.id,
            kind="review_request",
            title="Nouveau rapport de démonstration partagé",
            body="Donnée fictive destinée à tester la relecture clinique.",
            link=f"/clinical-review?report={report.id}",
        ))
    if status == "approved":
        db.add(ReportReview(
            report_id=report.id,
            reviewer_user_id=clinician.id,
            decision="approve",
            comments="Relecture fictive pour tester l'historique; vérifier les informations avec le patient.",
        ))
    return report


def _add_demo_lab(db, settings, profile: Profile, patient_name: str, slug: str, date_str: str,
                  values: dict[str, str]) -> None:
    data = lab_pdf(date_str, values, patient_name=patient_name)
    key = f"dashboard-demo-{slug}-lab"
    (settings.storage_dir / key).write_bytes(encrypt_bytes(data))
    pages, page_count = extract_pdf(data)
    document = Document(
        profile_id=profile.id,
        filename=f"bilan-demo-{slug}.pdf",
        mime="application/pdf",
        size=len(data),
        sha256=sha256_hex(data),
        storage_key=key,
        status="processed",
        doc_type="lab",
        page_count=page_count,
        extracted_text="\n".join(pages),
        collected_on=find_collection_date(pages),
    )
    db.add(document)
    db.flush()
    for parsed in parse_labs(pages):
        db.add(LabResult(
            document_id=document.id,
            profile_id=profile.id,
            analyte_code=parsed.code,
            analyte_label=parsed.label,
            value=parsed.value,
            unit=parsed.unit,
            ref_low=parsed.ref_low,
            ref_high=parsed.ref_high,
            flag=parsed.flag,
            page=parsed.page,
            line_no=parsed.line_no,
            raw_line=parsed.raw,
            collected_on=document.collected_on,
        ))
    add_timeline(db, profile.id, "document", f"Document fictif: {document.filename}",
                 ref_type="document", ref_id=document.id)


def _ensure_demo_prescription_conversations(db, reports: list[Report]) -> bool:
    db.flush()
    report_ids = [
        report.id
        for report in reports
        if (report.content or {}).get("demo_fixture_id", "").startswith(DEMO_FIXTURE_MARKER)
    ]
    if not report_ids:
        return False

    prescriptions = db.scalars(
        select(Prescription).where(
            Prescription.report_id.in_(report_ids),
            Prescription.patient_authorized_at.is_not(None),
        )
    ).all()
    changed = False
    for prescription in prescriptions:
        if db.scalar(
            select(SecureConversation.id).where(
                SecureConversation.prescription_id == prescription.id
            )
        ):
            continue

        profile = db.get(Profile, prescription.profile_id)
        relationship = db.get(CareRelationship, prescription.relationship_id)
        clinician = db.get(User, prescription.clinician_user_id)
        if not profile or not relationship or not clinician:
            raise RuntimeError("demo_prescription_conversation_context_unavailable")

        authorized_at = prescription.patient_authorized_at
        conversation = SecureConversation(
            relationship_id=relationship.id,
            prescription_id=prescription.id,
            profile_id=profile.id,
            patient_user_id=profile.owner_user_id,
            clinician_user_id=clinician.id,
            consent_version=PRESCRIPTION_CONSENT_VERSION,
            patient_consented_at=authorized_at,
        )
        db.add(conversation)
        db.flush()
        db.add_all([
            SecureMessage(
                conversation_id=conversation.id,
                sender_user_id=profile.owner_user_id,
                content="Message fictif : je souhaite tester le suivi de cette ordonnance.",
                created_at=authorized_at + timedelta(minutes=1),
            ),
            SecureMessage(
                conversation_id=conversation.id,
                sender_user_id=clinician.id,
                content="Réponse fictive du clinicien pour tester la messagerie sécurisée.",
                created_at=authorized_at + timedelta(minutes=2),
            ),
        ])
        changed = True
    return changed


def seed_dashboard_fixtures(db) -> bool:
    """Add fictional, consent-scoped workflows once without resetting existing data."""
    accounts = {
        role: _ensure_demo_user(db, *account, role)
        for role, account in DEMO.items()
    }
    patient_specs = [
        (accounts["patient"], "Amel B. (demo)", 1991, "female", ["Pénicilline"], ["Migraine"]),
    ]
    extra_users = []
    for email, password, name, birth_year, sex, allergies, conditions in EXTRA_DEMO_PATIENTS:
        user = _ensure_demo_user(db, email, password, name, "patient", sharing=True)
        extra_users.append(user)
        patient_specs.append((user, name, birth_year, sex, allergies, conditions))

    pharmacy = _ensure_demo_user(db, *DEMO_PHARMACY, "pharmacy")
    extra_clinician = _ensure_demo_user(
        db, *EXTRA_DEMO_CLINICIAN, "clinician"
    )
    profiles = {
        user.id: _ensure_demo_self_profile(db, user, name, birth_year, sex, allergies, conditions)
        for user, name, birth_year, sex, allergies, conditions in patient_specs
    }
    clinician = accounts["clinician"]
    admin = accounts["admin"]
    _ensure_demo_clinician_approval(db, clinician, admin)
    _ensure_demo_clinician_approval(db, extra_clinician, admin)
    organization = _ensure_demo_pharmacy_organization(db, pharmacy, admin)

    # Existing fixture data or a patient-revoked share must not be re-created on reruns.
    existing_reports = db.scalars(
        select(Report).where(Report.profile_id.in_([profile.id for profile in profiles.values()]))
    ).all()
    if any((report.content or {}).get("demo_fixture_id", "").startswith(DEMO_FIXTURE_MARKER)
           for report in existing_reports):
        karim_report = next(
            (
                report for report in existing_reports
                if (report.content or {}).get("demo_fixture_id")
                == f"{DEMO_FIXTURE_MARKER}:karim"
            ),
            None,
        )
        if karim_report is None:
            raise RuntimeError("demo_pharmacy_report_unavailable")
        connection_added = _ensure_demo_pharmacy_connection(
            db,
            extra_users[1],
            profiles[extra_users[1].id],
            extra_clinician,
            pharmacy,
            organization,
            karim_report,
        )
        messaging_added = _ensure_demo_prescription_conversations(
            db, existing_reports
        )
        return connection_added or messaging_added

    relationships = {
        "amel": _ensure_demo_relationship(db, profiles[accounts["patient"].id], clinician, "accepted", "patient"),
        "nadia": _ensure_demo_relationship(db, profiles[extra_users[0].id], clinician, "accepted", "patient"),
        "karim": _ensure_demo_relationship(db, profiles[extra_users[1].id], clinician, "pending", "patient"),
    }
    now = datetime.now(timezone.utc)
    reports = {}
    reports["amel"] = _add_demo_report(
        db, accounts["patient"], clinician, profiles[accounts["patient"].id], f"{DEMO_FIXTURE_MARKER}:amel",
        ["J'ai encore mal à la tête depuis ce matin", "non", "non", "non", "non", "4/10",
         "ça va et ça vient", "les écrans", "le repos", "non"],
        3, "shared", True,
    )
    reports["nadia"] = _add_demo_report(
        db, extra_users[0], clinician, profiles[extra_users[0].id], f"{DEMO_FIXTURE_MARKER}:nadia",
        ["J'ai une brûlure après les repas depuis deux jours", "non", "non", "non", "non", "3/10",
         "surtout le soir", "les repas copieux", "boire de l'eau", "non"],
        6, "shared", True,
    )
    reports["nadia_reviewed"] = _add_demo_report(
        db, extra_users[0], clinician, profiles[extra_users[0].id], f"{DEMO_FIXTURE_MARKER}:nadia-reviewed",
        ["La gêne après les repas est moins forte aujourd'hui", "non", "non", "non", "non", "2/10",
         "depuis hier", "repas tardif", "repas plus léger", "non"],
        1, "approved", True,
    )
    reports["karim"] = _add_demo_report(
        db, extra_users[1], clinician, profiles[extra_users[1].id], f"{DEMO_FIXTURE_MARKER}:karim",
        ["Je tousse depuis trois jours", "non", "non", "non", "non", "3/10",
         "par moments", "air froid", "repos", "non"],
        2, "draft", False,
    )

    for user, profile, relationship, title, days in (
        (accounts["patient"], profiles[accounts["patient"].id], relationships["amel"],
         "Suivi de démonstration — symptômes", 4),
        (extra_users[0], profiles[extra_users[0].id], relationships["nadia"],
         "Point de suivi de démonstration", 2),
    ):
        db.add(Appointment(
            profile_id=profile.id,
            title=title,
            clinician_name=clinician.display_name,
            location="Cabinet fictif — Tunis",
            starts_at=now + timedelta(days=days),
            notes="Rendez-vous planifié par le patient; aucune réservation réelle.",
            handoff_clinician_id=clinician.id,
            status="planned",
        ))
        db.add(Medication(
            profile_id=profile.id,
            name="Traitement déclaré — exemple",
            strength="dose fictive",
            instructions="Entrée de démonstration, ne pas utiliser comme conseil médical.",
            active=True,
            started_on=(now - timedelta(days=10)).date().isoformat(),
        ))
        if relationship.status == "accepted":
            from .routers.secure_messages import MESSAGING_CONSENT_VERSION

            conversation = SecureConversation(
                relationship_id=relationship.id,
                profile_id=profile.id,
                patient_user_id=user.id,
                clinician_user_id=clinician.id,
                consent_version=MESSAGING_CONSENT_VERSION,
                patient_consented_at=now - timedelta(days=2),
            )
            db.add(conversation)
            db.flush()
            db.add_all([
                SecureMessage(
                    conversation_id=conversation.id,
                    sender_user_id=user.id,
                    content="Bonjour docteur, voici un message fictif pour tester la messagerie.",
                    created_at=now - timedelta(days=2),
                ),
                SecureMessage(
                    conversation_id=conversation.id,
                    sender_user_id=clinician.id,
                    content="Bonjour, message de démonstration reçu. Nous pouvons revoir le rapport partagé.",
                    created_at=now - timedelta(days=1),
                ),
            ])

    _add_demo_lab(
        db, get_settings(), profiles[extra_users[0].id], extra_users[0].display_name, "nadia",
        "05/12/2026",
        {"a": "Hemoglobine 13,4 g/dL (12,0 - 16,0)", "b": "Ferritine 36 ng/mL (20 - 200)",
         "c": "CRP 2 mg/L (< 5)"},
    )
    _add_demo_lab(
        db, get_settings(), profiles[extra_users[1].id], extra_users[1].display_name, "karim",
        "07/12/2026",
        {"a": "Hemoglobine 14,1 g/dL (13,0 - 17,0)", "b": "CRP 4 mg/L (< 5)",
         "c": "Glycemie a jeun 0,92 g/L (0,70 - 1,10)"},
    )

    gastro = GastroAIConversation(
        owner_user_id=extra_users[0].id,
        profile_id=profiles[extra_users[0].id].id,
        title="Échange fictif — habitudes après les repas",
        status="completed",
        created_at=now - timedelta(days=2),
        updated_at=now - timedelta(days=1),
    )
    db.add(gastro)
    db.flush()
    db.add_all([
        GastroAIMessage(conversation_id=gastro.id, seq=1, role="user",
                        content="Exemple fictif : que puis-je noter avant mon rendez-vous ?",
                        created_at=now - timedelta(days=2)),
        GastroAIMessage(conversation_id=gastro.id, seq=2, role="assistant",
                        content="Vous pouvez noter les heures des repas et les symptômes ressentis. Ceci n'est pas un diagnostic.",
                        created_at=now - timedelta(days=2) + timedelta(minutes=1)),
    ])
    db.add(GastroAIShare(
        conversation_id=gastro.id,
        profile_id=profiles[extra_users[0].id].id,
        clinician_user_id=clinician.id,
        summary="Résumé fictif partagé : gêne déclarée après certains repas; à confirmer avec la patiente.",
        created_at=now - timedelta(days=1),
    ))

    inventory = PharmacyInventoryItem(
        organization_id=organization.id,
        name="Comprimés fictifs",
        strength="10 mg",
        quantity_on_hand=18,
        reorder_threshold=4,
        expires_on=date(now.year + 1, 6, 30),
        created_by_user_id=pharmacy.id,
    )
    db.add(inventory)
    db.flush()
    db.add(PharmacyStockMovement(
        item_id=inventory.id,
        organization_id=organization.id,
        quantity_change=20,
        resulting_quantity=20,
        reason="opening_balance",
        actor_user_id=pharmacy.id,
    ))
    db.add(PharmacyStockMovement(
        item_id=inventory.id,
        organization_id=organization.id,
        quantity_change=-2,
        resulting_quantity=18,
        reason="dispensing",
        actor_user_id=pharmacy.id,
    ))

    def demo_items(quantity: int) -> list[dict]:
        return [{
            "id": uuid4().hex,
            "name": "Comprimés fictifs",
            "strength": "10 mg",
            "form": "comprimé",
            "dosage": "1 comprimé",
            "route": "orale",
            "frequency": "exemple",
            "duration": "durée fictive",
            "quantity": quantity,
            "instructions": "Donnée de démonstration uniquement.",
        }]

    maya_profile = profiles[extra_users[0].id]
    sent_items = demo_items(3)
    sent = Prescription(
        profile_id=maya_profile.id,
        report_id=reports["nadia"].id,
        relationship_id=relationships["nadia"].id,
        clinician_user_id=clinician.id,
        organization_id=organization.id,
        items=sent_items,
        status="sent",
        patient_authorized_at=now - timedelta(hours=5),
        pharmacy_response="Commande de démonstration acceptée.",
    )
    dispensed_items = demo_items(2)
    dispensed = Prescription(
        profile_id=profiles[accounts["patient"].id].id,
        report_id=reports["amel"].id,
        relationship_id=relationships["amel"].id,
        clinician_user_id=clinician.id,
        organization_id=organization.id,
        items=dispensed_items,
        status="dispensed",
        patient_authorized_at=now - timedelta(days=4),
        dispensed_at=now - timedelta(days=3),
        dispensed_items=dispensed_items,
    )
    awaiting = Prescription(
        profile_id=profiles[accounts["patient"].id].id,
        report_id=reports["amel"].id,
        relationship_id=relationships["amel"].id,
        clinician_user_id=clinician.id,
        organization_id=organization.id,
        items=demo_items(5),
        status="awaiting_patient_authorization",
    )
    db.add_all([sent, dispensed, awaiting])
    db.flush()
    db.add(Medication(
        profile_id=profiles[accounts["patient"].id].id,
        name="Comprimés fictifs",
        strength="10 mg",
        instructions="Délivré dans le scénario de démonstration.",
        source_prescription_id=dispensed.id,
        active=True,
    ))
    db.add(Notification(
        user_id=accounts["patient"].id,
        kind="prescription_authorization",
        title="Ordonnance de démonstration à autoriser",
        body="Exemple fictif : vérifiez le parcours d'autorisation.",
        link="/dashboard",
    ))
    db.add(Notification(
        user_id=pharmacy.id,
        kind="prescription_authorization",
        title="Commande de démonstration disponible",
        body="Commande synthétique autorisée par le patient.",
        link="/pharmacy-portal",
    ))
    _ensure_demo_pharmacy_connection(
        db,
        extra_users[1],
        profiles[extra_users[1].id],
        extra_clinician,
        pharmacy,
        organization,
        reports["karim"],
    )
    _ensure_demo_prescription_conversations(db, list(reports.values()))
    return True


def main(reset: bool = False) -> None:
    settings = get_settings()
    if settings.app_env == "production" or settings.data_mode != "synthetic":
        raise RuntimeError("demo_seed_requires_synthetic_nonproduction_database")
    if reset and settings.database_url.startswith("sqlite"):
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == DEMO["patient"][0])):
            added = seed_dashboard_fixtures(db)
            db.commit()
            print("seed: dashboard fixtures added" if added else "seed: dashboard fixtures already present")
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
        added = seed_dashboard_fixtures(db)
        db.commit()
        print("seed: done — demo accounts and dashboard fixtures created" if added
              else "seed: done — dashboard fixtures already present")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
