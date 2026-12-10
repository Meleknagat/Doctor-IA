from __future__ import annotations

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import (
    CareRelationship,
    Document,
    GastroAIShare,
    LabResult,
    Organization,
    PharmacyInventoryItem,
    Prescription,
    Profile,
    Report,
    ReportReview,
    SecureConversation,
    SecureMessage,
    ShareGrant,
    User,
)


def test_dashboard_demo_seed_populates_workflows_and_is_idempotent(app):
    from app.seed import (
        DEMO,
        DEMO_FIXTURE_MARKER,
        EXTRA_DEMO_CLINICIAN,
        EXTRA_DEMO_PATIENTS,
        seed_dashboard_fixtures,
    )
    from tests.conftest import make_client

    with SessionLocal() as db:
        assert seed_dashboard_fixtures(db) is True
        db.commit()

    clinician = make_client(app)
    assert clinician.post(
        "/api/auth/login",
        json={"email": DEMO["clinician"][0], "password": DEMO["clinician"][1]},
    ).status_code == 200
    assert len(clinician.get("/api/clinician/patients").json()) == 2
    assert len(clinician.get("/api/review/queue").json()) == 3
    assert len(clinician.get("/api/clinician/care-relationships/requests").json()) == 1
    assert len(clinician.get("/api/clinician/prescriptions").json()) == 3
    assert len(clinician.get("/api/clinician/appointments").json()) == 2
    assert len(clinician.get("/api/gastroai/shared-summaries").json()) == 1

    second_clinician = make_client(app)
    assert second_clinician.post(
        "/api/auth/login",
        json={
            "email": EXTRA_DEMO_CLINICIAN[0],
            "password": EXTRA_DEMO_CLINICIAN[1],
        },
    ).status_code == 200
    assert len(second_clinician.get("/api/clinician/patients").json()) == 1
    assert len(second_clinician.get("/api/review/queue").json()) == 1
    assert len(second_clinician.get("/api/clinician/prescriptions").json()) == 1

    nadia = make_client(app)
    assert nadia.post(
        "/api/auth/login",
        json={"email": EXTRA_DEMO_PATIENTS[0][0], "password": EXTRA_DEMO_PATIENTS[0][1]},
    ).status_code == 200
    nadia_profile = nadia.get("/api/me").json()["profiles"][0]["id"]
    assert len(nadia.get(f"/api/reports?profile_id={nadia_profile}").json()) == 2
    assert len(nadia.get("/api/conversations").json()) == 1
    assert len(nadia.get(f"/api/gastroai/conversations?profile_id={nadia_profile}").json()) == 1
    nadia_prescriptions = nadia.get("/api/prescriptions").json()
    assert len(nadia_prescriptions) == 1
    prescription_messages = nadia.get(
        f"/api/prescriptions/{nadia_prescriptions[0]['id']}/messages"
    )
    assert prescription_messages.status_code == 200
    assert len(prescription_messages.json()) == 2

    karim = make_client(app)
    assert karim.post(
        "/api/auth/login",
        json={
            "email": EXTRA_DEMO_PATIENTS[1][0],
            "password": EXTRA_DEMO_PATIENTS[1][1],
        },
    ).status_code == 200
    karim_profile = karim.get("/api/me").json()["profiles"][0]["id"]
    assert len(karim.get(f"/api/reports?profile_id={karim_profile}").json()) == 1
    assert len(karim.get("/api/conversations").json()) == 1
    karim_prescriptions = karim.get("/api/prescriptions").json()
    assert len(karim_prescriptions) == 1
    assert len(
        karim.get(
            f"/api/prescriptions/{karim_prescriptions[0]['id']}/messages"
        ).json()
    ) == 2

    pharmacy = make_client(app)
    assert pharmacy.post(
        "/api/auth/login",
        json={"email": "pharmacie.demo@medverse.local", "password": "Demo-Pharmacy-2026"},
    ).status_code == 200
    organization = pharmacy.get("/api/me/organizations").json()[0]
    stock = pharmacy.get(f"/api/pharmacy/inventory?organization_id={organization['id']}")
    orders = pharmacy.get(f"/api/pharmacy/prescriptions?organization_id={organization['id']}")
    assert stock.status_code == 200 and len(stock.json()) == 2
    assert orders.status_code == 200 and len(orders.json()) == 3
    assert {item["status"] for item in orders.json()} == {"sent", "dispensed"}
    assert {item["patient_name"] for item in orders.json()} == {
        "Amel B. (demo)",
        "Nadia S. (demo)",
        "Karim H. (demo)",
    }
    assert {item["clinician_name"] for item in orders.json()} == {
        "Dr Sana K. (demo clinician)",
        EXTRA_DEMO_CLINICIAN[2],
    }

    with SessionLocal() as db:
        before = {
            "users": db.scalar(select(func.count(User.id))),
            "profiles": db.scalar(select(func.count(Profile.id))),
            "reports": db.scalar(select(func.count(Report.id))),
            "shares": db.scalar(select(func.count(ShareGrant.id))),
            "relationships": db.scalar(select(func.count(CareRelationship.id))),
            "secure_conversations": db.scalar(select(func.count(SecureConversation.id))),
            "secure_messages": db.scalar(select(func.count(SecureMessage.id))),
            "gastro_shares": db.scalar(select(func.count(GastroAIShare.id))),
            "documents": db.scalar(select(func.count(Document.id))),
            "labs": db.scalar(select(func.count(LabResult.id))),
            "organizations": db.scalar(select(func.count(Organization.id))),
            "inventory": db.scalar(select(func.count(PharmacyInventoryItem.id))),
            "prescriptions": db.scalar(select(func.count(Prescription.id))),
            "reviews": db.scalar(select(func.count(ReportReview.id))),
        }
        demo_emails = [account[0] for account in DEMO.values()]
        demo_emails.extend(patient[0] for patient in EXTRA_DEMO_PATIENTS)
        demo_emails.append(EXTRA_DEMO_CLINICIAN[0])
        demo_emails.append("pharmacie.demo@medverse.local")
        demo_users = db.scalars(select(User).where(User.email.in_(demo_emails))).all()
        demo_profiles = db.scalars(
            select(Profile).where(Profile.owner_user_id.in_([user.id for user in demo_users]))
        ).all()
        seeded_reports = [
            report
            for report in db.scalars(
                select(Report).where(Profile.id.in_([profile.id for profile in demo_profiles]))
                .join(Profile, Report.profile_id == Profile.id)
            )
            if (report.content or {}).get("demo_fixture_id", "").startswith(DEMO_FIXTURE_MARKER)
        ]
        assert len(EXTRA_DEMO_PATIENTS) == 2
        assert len(seeded_reports) >= 4
        assert before["shares"] >= 3
        assert before["relationships"] >= 4
        assert before["secure_conversations"] >= 5
        assert before["secure_messages"] >= 10
        assert before["gastro_shares"] >= 1
        assert before["documents"] >= 2
        assert before["labs"] >= 6
        assert before["inventory"] >= 2
        assert before["prescriptions"] >= 4
        assert before["reviews"] >= 1
        assert seed_dashboard_fixtures(db) is False
        db.commit()

    with SessionLocal() as db:
        conversation = db.scalar(
            select(SecureConversation).where(
                SecureConversation.prescription_id == nadia_prescriptions[0]["id"]
            )
        )
        assert conversation is not None
        db.execute(
            SecureMessage.__table__.delete().where(
                SecureMessage.conversation_id == conversation.id
            )
        )
        db.delete(conversation)
        db.commit()

    with SessionLocal() as db:
        assert seed_dashboard_fixtures(db) is True
        db.commit()

    with SessionLocal() as db:
        conversation = db.scalar(
            select(SecureConversation).where(
                SecureConversation.prescription_id == nadia_prescriptions[0]["id"]
            )
        )
        assert conversation is not None
        message_count = db.scalar(
            select(func.count(SecureMessage.id)).where(
                SecureMessage.conversation_id == conversation.id
            )
        )
        assert message_count == 2
        assert seed_dashboard_fixtures(db) is False
        db.commit()

    with SessionLocal() as db:
        after = {
            "users": db.scalar(select(func.count(User.id))),
            "profiles": db.scalar(select(func.count(Profile.id))),
            "reports": db.scalar(select(func.count(Report.id))),
            "shares": db.scalar(select(func.count(ShareGrant.id))),
            "relationships": db.scalar(select(func.count(CareRelationship.id))),
            "secure_conversations": db.scalar(select(func.count(SecureConversation.id))),
            "secure_messages": db.scalar(select(func.count(SecureMessage.id))),
            "gastro_shares": db.scalar(select(func.count(GastroAIShare.id))),
            "documents": db.scalar(select(func.count(Document.id))),
            "labs": db.scalar(select(func.count(LabResult.id))),
            "organizations": db.scalar(select(func.count(Organization.id))),
            "inventory": db.scalar(select(func.count(PharmacyInventoryItem.id))),
            "prescriptions": db.scalar(select(func.count(Prescription.id))),
            "reviews": db.scalar(select(func.count(ReportReview.id))),
        }
    assert after == before
