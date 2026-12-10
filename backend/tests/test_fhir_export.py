from __future__ import annotations

import base64
from datetime import datetime, timezone

from app.db import SessionLocal
from app.models import Appointment, Document, LabResult, Medication, Prescription, Profile, Report


def test_patient_fhir_export_is_owner_scoped_and_maps_records(new_user):
    patient, patient_me = new_user()
    _, other_me = new_user()
    profile_id = next(
        profile["id"] for profile in patient_me["profiles"] if profile["relationship"] == "self"
    )
    other_profile_id = next(
        profile["id"] for profile in other_me["profiles"] if profile["relationship"] == "self"
    )
    with SessionLocal() as db:
        profile = db.get(Profile, profile_id)
        profile.allergies = ["Pollen"]
        profile.conditions = ["Asthma"]
        document = Document(
            profile_id=profile_id,
            filename="lab-result.pdf",
            mime="application/pdf",
            size=123,
            sha256="a" * 64,
            storage_key="private-document-key",
            status="ready",
            doc_type="lab",
        )
        db.add(document)
        db.flush()
        db.add_all(
            [
                LabResult(
                    document_id=document.id,
                    profile_id=profile_id,
                    analyte_code="HGB",
                    analyte_label="Hemoglobin",
                    value=13.2,
                    unit="g/dL",
                    ref_low=12.0,
                    ref_high=16.0,
                    raw_line="Hemoglobin 13.2 g/dL",
                    collected_on="2026-10-12",
                ),
                Medication(
                    profile_id=profile_id,
                    name="Example medicine",
                    strength="10 mg",
                    instructions="Once daily",
                    active=True,
                    started_on="2026-10-01",
                ),
                Appointment(
                    profile_id=profile_id,
                    title="Follow-up",
                    starts_at=datetime(2026, 11, 1, 10, tzinfo=timezone.utc),
                    notes="Bring the lab result",
                    status="planned",
                ),
                Report(
                    profile_id=profile_id,
                    status="approved",
                    content={"summary": "Patient-owned report"},
                    integrity_hash="b" * 64,
                ),
                Prescription(
                    profile_id=profile_id,
                    items=[{"name": "Example medicine", "strength": "10 mg", "quantity": 5}],
                    status="sent",
                ),
                Medication(
                    profile_id=other_profile_id,
                    name="Private other-patient medicine",
                    active=True,
                ),
            ]
        )
        db.commit()
        document_id = document.id

    response = patient.get("/api/me/export/fhir")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/fhir+json")
    bundle = response.json()
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"

    resources = [entry["resource"] for entry in bundle["entry"]]
    by_type = {}
    for resource in resources:
        by_type.setdefault(resource["resourceType"], []).append(resource)
    patient_resource = next(resource for resource in by_type["Patient"] if resource["id"] == profile_id)
    patient_ref = next(
        entry["fullUrl"]
        for entry in bundle["entry"]
        if entry["resource"] is patient_resource
    )
    assert patient_resource["identifier"][0]["value"] == profile_id
    assert any(resource["code"]["text"] == "Pollen" for resource in by_type["AllergyIntolerance"])
    assert any(resource["code"]["text"] == "Asthma" for resource in by_type["Condition"])
    observation = by_type["Observation"][0]
    assert observation["subject"]["reference"] == patient_ref
    assert observation["effectiveDateTime"] == "2026-10-12"
    statement = by_type["MedicationStatement"][0]
    assert statement["status"] == "active"
    assert statement["dosage"][0]["text"] == "Once daily"
    request = by_type["MedicationRequest"][0]
    assert request["status"] == "active"
    assert request["dispenseRequest"]["quantity"]["value"] == 5
    assert by_type["Appointment"][0]["status"] == "proposed"

    exported_document = next(
        resource for resource in by_type["DocumentReference"] if resource["id"] == document_id
    )
    attachment = exported_document["content"][0]["attachment"]
    assert attachment["hash"] == base64.b64encode(bytes.fromhex("a" * 64)).decode("ascii")
    assert "data" not in attachment
    assert "private-document-key" not in response.text
    report_reference = next(
        resource for resource in by_type["DocumentReference"] if resource["id"] != document_id
    )
    report_json = base64.b64decode(report_reference["content"][0]["attachment"]["data"]).decode()
    assert "Patient-owned report" in report_json
    assert "Private other-patient medicine" not in response.text


def test_fhir_export_is_patient_only_and_rejects_malformed_prescription(new_user):
    patient, patient_me = new_user()
    clinician, _ = new_user("clinician")
    admin, _ = new_user("admin")
    profile_id = next(
        profile["id"] for profile in patient_me["profiles"] if profile["relationship"] == "self"
    )

    assert clinician.get("/api/me/export/fhir").status_code == 403
    assert admin.get("/api/me/export/fhir").status_code == 403

    with SessionLocal() as db:
        db.add(
            Prescription(
                profile_id=profile_id,
                items={"unexpected": "shape"},
                status="sent",
            )
        )
        db.commit()

    invalid = patient.get("/api/me/export/fhir")
    assert invalid.status_code == 422
    assert invalid.json()["detail"] == "fhir_export_invalid_record"
