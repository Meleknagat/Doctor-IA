from __future__ import annotations

from sqlalchemy import select, text

from app.db import SessionLocal
from app.models import GastroAIConversation, GastroAIMessage, Profile
from tests.conftest import make_client


def _patient(new_user):
    client, me = new_user()
    profile = next(profile for profile in me["profiles"] if profile["relationship"] == "self")
    return client, profile


def _new_conversation(client, profile_id):
    response = client.post(
        "/api/gastroai/conversations",
        json={"profile_id": profile_id},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_gastroai_is_authenticated_and_conversations_are_owner_scoped(app, new_user):
    assert make_client(app).get("/api/gastroai/status").status_code == 401
    first_client, first_profile = _patient(new_user)
    other_client, _ = _patient(new_user)
    conversation = _new_conversation(first_client, first_profile["id"])

    assert first_client.get(
        f"/api/gastroai/conversations/{conversation['id']}"
    ).status_code == 200
    assert other_client.get(
        f"/api/gastroai/conversations/{conversation['id']}"
    ).status_code == 404
    assert other_client.delete(
        f"/api/gastroai/conversations/{conversation['id']}"
    ).status_code == 404


def test_chat_uses_model_without_overriding_ollama_system_prompt(
    app, new_user, monkeypatch
):
    client, profile = _patient(new_user)
    conversation = _new_conversation(client, profile["id"])
    captured = []

    def fake_chat(messages):
        captured.extend(messages)
        return "Response from GastroAI."

    monkeypatch.setattr("app.routers.gastroai.gastroai_service.chat", fake_chat)
    response = client.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "I have mild stomach discomfort.",
        },
    )

    assert response.status_code == 200, response.text
    assert [item["role"] for item in captured] == ["user"]
    assert all(item["role"] != "system" for item in captured)
    assert response.json()["safety"]["level"] == "routine"
    assert response.json()["messages"][1]["content"] == "Response from GastroAI."
    assert client.get(
        f"/api/gastroai/conversations/{conversation['id']}"
    ).json()["messages"][1]["content"] == "Response from GastroAI."
    with SessionLocal() as db:
        raw_content = db.execute(
            text(
                "SELECT content FROM gastroai_messages "
                "WHERE conversation_id = :conversation_id AND role = 'user'"
            ),
            {"conversation_id": conversation["id"]},
        ).scalar_one()
        assert raw_content != "I have mild stomach discomfort."
        assert db.scalar(
            select(GastroAIMessage).where(
                GastroAIMessage.conversation_id == conversation["id"],
                GastroAIMessage.role == "user",
            )
        ).content == "I have mild stomach discomfort."


def test_patient_context_is_sent_only_after_explicit_opt_in(
    app, new_user, monkeypatch
):
    client, profile_data = _patient(new_user)
    with SessionLocal() as db:
        profile = db.get(Profile, profile_data["id"])
        profile.conditions = ["synthetic condition"]
        profile.allergies = ["synthetic allergy"]
        db.commit()
    conversation = _new_conversation(client, profile_data["id"])
    captured = []
    monkeypatch.setattr(
        "app.routers.gastroai.gastroai_service.chat",
        lambda messages: captured.append(messages) or "Acknowledged.",
    )

    without_context = client.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "What could cause mild discomfort?",
        },
    )
    assert without_context.status_code == 200
    assert "synthetic condition" not in repr(captured[-1])
    assert "synthetic allergy" not in repr(captured[-1])
    assert all(item["role"] != "system" for item in captured[-1])

    with_context = client.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "Please consider my saved context.",
            "include_context": True,
        },
    )
    assert with_context.status_code == 200
    assert "synthetic condition" in repr(captured[-1])
    assert "synthetic allergy" in repr(captured[-1])
    assert all(item["role"] != "system" for item in captured[-1])


def test_emergency_red_flag_stops_model_and_escalates_conversation(
    app, new_user, monkeypatch
):
    client, profile = _patient(new_user)
    conversation = _new_conversation(client, profile["id"])

    def unexpected_chat(_messages):
        raise AssertionError("GastroAI must not receive an emergency report.")

    monkeypatch.setattr(
        "app.routers.gastroai.gastroai_service.chat", unexpected_chat
    )
    response = client.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "I am vomiting blood.",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["safety"]["level"] == "emergency"
    assert response.json()["conversation"]["status"] == "escalated"
    assert "not clinically validated" in response.json()["messages"][1]["content"]
    followup = client.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "Can I continue?",
        },
    )
    assert followup.status_code == 409


def test_deleting_conversation_cascades_to_encrypted_messages(
    app, new_user, monkeypatch
):
    client, profile = _patient(new_user)
    conversation = _new_conversation(client, profile["id"])
    monkeypatch.setattr(
        "app.routers.gastroai.gastroai_service.chat",
        lambda _messages: "A short reply.",
    )
    sent = client.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "Hello.",
        },
    )
    assert sent.status_code == 200

    deleted = client.delete(
        f"/api/gastroai/conversations/{conversation['id']}"
    )

    assert deleted.status_code == 200
    with SessionLocal() as db:
        assert db.get(GastroAIConversation, conversation["id"]) is None
        assert db.scalars(
            select(GastroAIMessage).where(
                GastroAIMessage.conversation_id == conversation["id"]
            )
        ).all() == []


def test_patient_shares_only_an_edited_summary_with_an_accepted_clinician(
    app, new_user, monkeypatch
):
    patient, patient_profile = _patient(new_user)
    clinician, clinician_me = new_user("clinician")
    other_clinician, other_clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    for candidate, candidate_id in (
        (clinician, clinician_me["user"]["id"]),
        (other_clinician, other_clinician_me["user"]["id"]),
    ):
        assert candidate.post("/api/clinician-verification/request", json={}).status_code == 200
        assert admin.post(
            f"/api/admin/clinician-verifications/{candidate_id}/review",
            json={"decision": "approve"},
        ).status_code == 200

    conversation = _new_conversation(patient, patient_profile["id"])
    monkeypatch.setattr(
        "app.routers.gastroai.gastroai_service.chat",
        lambda _messages: "A private assistant response not shared with the clinician.",
    )
    sent = patient.post(
        "/api/gastroai/chat",
        json={
            "conversation_id": conversation["id"],
            "message": "I have had mild abdominal discomfort since yesterday.",
        },
    )
    assert sent.status_code == 200

    relationship = patient.post(
        "/api/care-relationships",
        json={
            "profile_id": patient_profile["id"],
            "clinician_id": clinician_me["user"]["id"],
        },
    ).json()
    assert relationship["status"] == "pending"
    assert clinician.post(
        f"/api/clinician/care-relationships/{relationship['id']}/respond",
        json={"decision": "accept"},
    ).status_code == 200

    summary_text = "Patient reports mild abdominal discomfort since yesterday."
    shared = patient.post(
        f"/api/gastroai/conversations/{conversation['id']}/share-summary",
        json={
            "clinician_id": clinician_me["user"]["id"],
            "summary": summary_text,
        },
    )
    assert shared.status_code == 200, shared.text
    clinician_rows = clinician.get("/api/gastroai/shared-summaries").json()
    assert [row["summary"] for row in clinician_rows] == [summary_text]
    assert "private assistant response" not in str(clinician_rows)
    assert other_clinician.get("/api/gastroai/shared-summaries").json() == []

    with SessionLocal() as db:
        raw_summary = db.execute(
            text("SELECT summary FROM gastroai_shares WHERE id = :id"),
            {"id": shared.json()["id"]},
        ).scalar_one()
    assert raw_summary != summary_text

    revoked = patient.delete(
        f"/api/gastroai/conversations/{conversation['id']}/shares/{shared.json()['id']}"
    )
    assert revoked.status_code == 200
    assert clinician.get("/api/gastroai/shared-summaries").json() == []
