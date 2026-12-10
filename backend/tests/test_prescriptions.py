from __future__ import annotations

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Medication, PharmacyInventoryItem, PharmacyStockMovement


def _self_profile(me):
    return next(profile for profile in me["profiles"] if profile["relationship"] == "self")


def _accepted_relationship(patient, profile_id, clinician, clinician_id, admin):
    assert clinician.post("/api/clinician-verification/request", json={}).status_code == 200
    approved = admin.post(
        f"/api/admin/clinician-verifications/{clinician_id}/review",
        json={"decision": "approve"},
    )
    assert approved.status_code == 200
    requested = patient.post(
        "/api/care-relationships",
        json={"profile_id": profile_id, "clinician_id": clinician_id},
    )
    assert requested.status_code == 200
    accepted = clinician.post(
        f"/api/clinician/care-relationships/{requested.json()['id']}/respond",
        json={"decision": "accept"},
    )
    assert accepted.status_code == 200


def test_prescription_requires_patient_authorization_and_dispenses_to_medication_record(new_user):
    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    pharmacy, _ = new_user("pharmacy")
    other_pharmacy, _ = new_user("pharmacy")
    admin, _ = new_user("admin")
    profile_id = _self_profile(patient_me)["id"]
    clinician_id = clinician_me["user"]["id"]
    _accepted_relationship(patient, profile_id, clinician, clinician_id, admin)

    organization = pharmacy.post(
        "/api/organizations/request",
        json={"name": "Prescription test pharmacy", "kind": "pharmacy"},
    ).json()
    other_organization = other_pharmacy.post(
        "/api/organizations/request",
        json={"name": "Other prescription pharmacy", "kind": "pharmacy"},
    )
    assert other_organization.status_code == 200
    created = clinician.post(
        "/api/prescriptions",
        json={
            "profile_id": profile_id,
            "organization_id": organization["id"],
            "items": [
                {
                    "name": "Test medicine",
                    "strength": "10 mg",
                    "form": "tablet",
                    "dosage": "1 tablet",
                    "route": "oral",
                    "frequency": "once daily",
                    "duration": "5 days",
                    "quantity": 5,
                }
            ],
        },
    )
    assert created.status_code == 201, created.text
    prescription_id = created.json()["id"]
    assert created.json()["status"] == "awaiting_patient_authorization"
    assert pharmacy.get(
        f"/api/prescriptions/{prescription_id}"
    ).status_code == 404
    assert other_pharmacy.get(
        f"/api/prescriptions/{prescription_id}"
    ).status_code == 404
    assert pharmacy.get(
        f"/api/pharmacy/prescriptions?organization_id={organization['id']}"
    ).json() == []
    assert patient.get("/api/conversations").json() == []

    authorized = patient.post(f"/api/prescriptions/{prescription_id}/authorize")
    assert authorized.status_code == 200, authorized.text
    assert authorized.json()["status"] == "sent"
    patient_notifications = patient.get("/api/notifications").json()
    assert any(
        notice["kind"] == "prescription_authorization"
        and notice["link"] == "/dashboard"
        for notice in patient_notifications
    )
    assert len(pharmacy.get(
        f"/api/pharmacy/prescriptions?organization_id={organization['id']}"
    ).json()) == 1
    assert pharmacy.get(
        f"/api/prescriptions/{prescription_id}"
    ).status_code == 200
    assert other_pharmacy.get(
        f"/api/pharmacy/prescriptions?organization_id={organization['id']}"
    ).status_code == 404

    conversation = clinician.get("/api/conversations")
    assert conversation.status_code == 200
    assert conversation.json() == []
    messages = pharmacy.post(
        f"/api/prescriptions/{prescription_id}/messages",
        json={"content": "Please confirm the directions."},
    )
    assert messages.status_code == 201, messages.text
    clinician_messages = clinician.get(
        f"/api/prescriptions/{prescription_id}/messages"
    )
    assert clinician_messages.status_code == 200
    assert clinician_messages.json()[0]["content"] == "Please confirm the directions."

    item = pharmacy.post(
        "/api/pharmacy/inventory",
        json={
            "organization_id": organization["id"],
            "name": "Test medicine",
            "strength": "10 mg",
            "quantity_on_hand": 8,
            "expires_on": "2027-12-31",
        },
    )
    assert item.status_code == 201, item.text
    clarification = pharmacy.post(
        f"/api/pharmacy/prescriptions/{prescription_id}/clarification",
        json={"content": "Please confirm the directions."},
    )
    assert clarification.status_code == 200
    assert clarification.json()["status"] == "clarification_requested"
    response = clinician.post(
        f"/api/prescriptions/{prescription_id}/clarification",
        json={"content": "The instructions are one tablet by mouth daily."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "clarification_answered"
    assert pharmacy.post(
        f"/api/pharmacy/prescriptions/{prescription_id}/accept"
    ).status_code == 200
    dispensed = pharmacy.post(
        f"/api/pharmacy/prescriptions/{prescription_id}/dispense"
    )
    assert dispensed.status_code == 200, dispensed.text
    assert dispensed.json()["status"] == "dispensed"
    assert pharmacy.post(
        f"/api/pharmacy/prescriptions/{prescription_id}/dispense"
    ).status_code == 409

    with SessionLocal() as db:
        medication = db.scalar(
            select(Medication).where(
                Medication.source_prescription_id == prescription_id
            )
        )
        stock = db.get(PharmacyInventoryItem, item.json()["id"])
        movement = db.scalar(
            select(PharmacyStockMovement).where(
                PharmacyStockMovement.prescription_id == prescription_id
            )
        )
        assert medication is not None
        assert stock.quantity_on_hand == 3
        assert movement.reason == "dispensing"
        assert movement.quantity_change == -5
    patient_medications = patient.get(
        f"/api/medications?profile_id={profile_id}"
    )
    assert patient_medications.status_code == 200
    assert any(
        row["source_prescription_id"] == prescription_id
        and row["source"] == "dispensed"
        for row in patient_medications.json()
    )
    exported = patient.get("/api/me/export")
    assert exported.status_code == 200
    patient_export = next(
        row for row in exported.json()["profiles"] if row["profile"]["id"] == profile_id
    )
    exported_prescription = next(
        row for row in patient_export["prescriptions"] if row["id"] == prescription_id
    )
    assert exported_prescription["status"] == "dispensed"
    assert any(
        message["content"] == "Please confirm the directions."
        for message in exported_prescription["messages"]
    )
