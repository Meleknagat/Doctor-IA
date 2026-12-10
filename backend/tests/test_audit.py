import logging

import pytest
from sqlalchemy import select

from app.audit import audit
from app.db import SessionLocal
from app.models import AuditLog, uid


@pytest.mark.usefixtures("app")
def test_audit_metadata_rejects_free_text_and_keeps_safe_values(caplog):
    marker = "patient has a severe headache"
    medical_token = "headache"
    object_id = uid()

    with caplog.at_level(logging.INFO, logger="medverse.audit"):
        with SessionLocal() as db:
            audit(
                db,
                "privacy.test",
                object_type="test_record",
                object_id=object_id,
                reason=medical_token,
                persona="nour",
                rule_ids=["STROKE-FAST-01", "HEADACHE-01"],
                scope="secure_messaging",
                count=2,
                granted=True,
                status=medical_token,
                decision=medical_token,
                provider=medical_token,
                doc_type=medical_token,
                version=medical_token,
                unapproved=marker,
            )
            row = db.scalar(select(AuditLog).where(AuditLog.object_id == object_id))

    assert row is not None
    assert row.meta == {
        "persona": "nour",
        "scope": "secure_messaging",
        "count": 2,
        "granted": True,
    }
    assert marker not in caplog.text
    assert medical_token not in str(row.meta)


def test_patient_text_is_not_written_to_technical_logs(new_user, caplog):
    patient, _ = new_user()
    profile_id = patient.get("/api/profiles").json()[0]["id"]
    consultation = patient.post(
        "/api/consultations",
        json={"profile_id": profile_id, "language": "en"},
    ).json()
    marker = "unique-medical-log-marker with chest pain"
    caplog.clear()

    with caplog.at_level(logging.INFO):
        response = patient.post(
            f"/api/consultations/{consultation['id']}/turn",
            json={"text": marker},
        )

    assert response.status_code == 200, response.text
    assert marker not in caplog.text
