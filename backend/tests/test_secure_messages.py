from __future__ import annotations

from sqlalchemy import select, text

from app.db import SessionLocal
from app.models import SecureConversation, SecureMessage
from tests.conftest import make_client


def _self_profile(me):
    return next(profile for profile in me["profiles"] if profile["relationship"] == "self")


def _active_relationship(patient, patient_me, clinician, clinician_me, admin):
    clinician_id = clinician_me["user"]["id"]
    request = clinician.post("/api/clinician-verification/request", json={})
    assert request.status_code == 200
    approved = admin.post(
        f"/api/admin/clinician-verifications/{clinician_id}/review",
        json={"decision": "approve"},
    )
    assert approved.status_code == 200
    relationship = patient.post(
        "/api/care-relationships",
        json={
            "profile_id": _self_profile(patient_me)["id"],
            "clinician_id": clinician_id,
        },
    )
    assert relationship.status_code == 200, relationship.text
    request = relationship.json()
    accepted = clinician.post(
        f"/api/clinician/care-relationships/{request['id']}/respond",
        json={"decision": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    return accepted.json()


def test_patient_initiated_messages_are_encrypted_scoped_and_readable(new_user, app):
    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    other_patient, _ = new_user()
    relationship = _active_relationship(
        patient, patient_me, clinician, clinician_me, admin
    )
    marker = "message-content-must-not-enter-audit"

    missing_acceptance = patient.post(
        "/api/conversations",
        json={
            "relationship_id": relationship["id"],
            "content": marker,
            "accept_messaging_notice": False,
        },
    )
    assert missing_acceptance.status_code == 422

    started = patient.post(
        "/api/conversations",
        json={
            "relationship_id": relationship["id"],
            "content": marker,
            "accept_messaging_notice": True,
        },
    )
    assert started.status_code == 200, started.text
    conversation_id = started.json()["id"]

    patient_list = patient.get("/api/conversations")
    assert patient_list.status_code == 200
    assert patient_list.json()[0]["id"] == conversation_id
    assert patient_list.json()[0]["unread_count"] == 0
    clinician_list = clinician.get("/api/conversations")
    assert clinician_list.status_code == 200
    assert clinician_list.json()[0]["unread_count"] == 1
    assert other_patient.get("/api/conversations").json() == []
    assert other_patient.get(
        f"/api/conversations/{conversation_id}/messages"
    ).status_code == 404

    clinician_messages = clinician.get(
        f"/api/conversations/{conversation_id}/messages"
    )
    assert clinician_messages.status_code == 200
    assert clinician_messages.json()[0]["content"] == marker
    assert clinician_messages.json()[0]["read_at"] is not None
    assert patient.get("/api/conversations").json()[0]["unread_count"] == 0

    reply = clinician.post(
        f"/api/conversations/{conversation_id}/messages",
        json={"content": "Reply from clinician"},
    )
    assert reply.status_code == 200, reply.text
    patient_messages = patient.get(
        f"/api/conversations/{conversation_id}/messages"
    )
    assert patient_messages.status_code == 200
    assert [row["content"] for row in patient_messages.json()] == [
        marker,
        "Reply from clinician",
    ]
    assert patient_messages.json()[1]["read_at"] is not None
    assert clinician.get("/api/conversations").json()[0]["unread_count"] == 0

    audit_rows = admin.get("/api/admin/audit?action=secure_message").json()
    assert len(audit_rows) >= 4
    assert marker not in str(audit_rows)
    assert all(
        set(row.get("meta") or {}).issubset({"scope", "decision", "version", "count"})
        for row in audit_rows
    )
    with SessionLocal() as db:
        message = db.scalar(select(SecureMessage).where(SecureMessage.conversation_id == conversation_id))
        assert message is not None
        ciphertext = db.execute(
            text("SELECT content FROM secure_messages WHERE id = :id"),
            {"id": message.id},
        ).scalar_one()
        assert ciphertext != marker
        conversation = db.get(SecureConversation, conversation_id)
        assert conversation is not None
        assert conversation.consent_version == "2026.12-messaging-v1"


def test_revoking_care_relationship_removes_message_history_access(new_user, app):
    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    relationship = _active_relationship(
        patient, patient_me, clinician, clinician_me, admin
    )
    started = patient.post(
        "/api/conversations",
        json={
            "relationship_id": relationship["id"],
            "content": "Initial message",
            "accept_messaging_notice": True,
        },
    )
    assert started.status_code == 200, started.text
    conversation_id = started.json()["id"]

    revoked = patient.post(
        f"/api/care-relationships/{relationship['id']}/revoke"
    )
    assert revoked.status_code == 200
    patient_threads = patient.get("/api/conversations")
    assert patient_threads.status_code == 200
    assert patient_threads.json()[0]["id"] == conversation_id
    assert patient_threads.json()[0]["can_send"] is False
    assert clinician.get("/api/conversations").json() == []
    assert patient.get(
        f"/api/conversations/{conversation_id}/messages"
    ).status_code == 200
    assert patient.post(
        f"/api/conversations/{conversation_id}/messages",
        json={"content": "Should not be delivered"},
    ).status_code == 404
    assert clinician.get(
        f"/api/conversations/{conversation_id}/messages"
    ).status_code == 404
    assert clinician.post(
        f"/api/conversations/{conversation_id}/messages",
        json={"content": "Should not be delivered"},
    ).status_code == 404
