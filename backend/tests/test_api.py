"""API integration tests: auth, consent, consultations, permission boundaries, reports, review, documents, privacy."""
from app.seed import lab_pdf


def self_profile(me):
    return next(p for p in me["profiles"] if p["relationship"] == "self")


def approve_clinician(clinician, clinician_id, admin):
    requested = clinician.post("/api/clinician-verification/request", json={})
    assert requested.status_code == 200
    reviewed = admin.post(
        f"/api/admin/clinician-verifications/{clinician_id}/review",
        json={"decision": "approve"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "admin_approved"


def test_register_requires_strong_password(app):
    from tests.conftest import make_client

    c = make_client(app)
    r = c.post("/api/auth/register", json={"email": "weak@test.local", "password": "weakpassword", "display_name": "W"})
    assert r.status_code == 422


def test_pharmacy_registration_creates_active_organization_and_no_patient_profile(app):
    from tests.conftest import make_client

    client = make_client(app)
    missing_name = client.post(
        "/api/auth/register",
        json={
            "email": "missing-pharmacy@test.local",
            "password": "Strong-Pass-123",
            "display_name": "Pharmacy owner",
            "role": "pharmacy",
        },
    )
    assert missing_name.status_code == 422
    assert missing_name.json()["detail"] == "organization_name_required"

    registered = client.post(
        "/api/auth/register",
        json={
            "email": "pharmacy@test.local",
            "password": "Strong-Pass-123",
            "display_name": "Pharmacy owner",
            "role": "pharmacy",
            "organization_name": "Example pharmacy",
        },
    )
    assert registered.status_code == 200, registered.text
    assert registered.json()["user"]["role"] == "pharmacy"
    assert registered.json()["consent_required"] is False

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["profiles"] == []
    assert me.json()["consent_required"] is False
    organizations = client.get("/api/me/organizations")
    assert organizations.status_code == 200
    assert len(organizations.json()) == 1
    organization = organizations.json()[0]
    assert organization["name"] == "Example pharmacy"
    assert organization["kind"] == "pharmacy"
    assert organization["review_state"] == "active"
    assert organization["review_basis"] == "not_required"
    assert "no access to patient data" in organization["notice"]

    assert client.get("/api/profiles").status_code == 403
    assert client.post(
        "/api/profiles",
        json={"display_name": "Unauthorized patient profile"},
    ).status_code == 403
    assert client.post(
        "/api/consultations",
        json={"profile_id": "unowned-profile", "language": "en"},
    ).status_code == 403
    assert client.get("/api/review/queue").status_code == 403
    assert client.get("/api/admin/users").status_code == 403


def test_admin_can_restore_pharmacy_role_without_granting_organization_access(new_user):
    pharmacy, pharmacy_me = new_user("pharmacy")
    admin, _ = new_user("admin")

    changed = admin.patch(
        f"/api/admin/users/{pharmacy_me['user']['id']}",
        json={"role": "patient"},
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "patient"

    restored = admin.patch(
        f"/api/admin/users/{pharmacy_me['user']['id']}",
        json={"role": "pharmacy"},
    )
    assert restored.status_code == 200
    assert restored.json()["role"] == "pharmacy"
    assert pharmacy.get("/api/me").json()["user"]["role"] == "pharmacy"
    assert pharmacy.get("/api/pharmacy/inventory?organization_id=not-a-member").status_code == 404


def test_pharmacy_inventory_is_member_scoped_and_auditable(new_user):
    pharmacy, pharmacy_me = new_user("pharmacy")
    other_pharmacy, _ = new_user("pharmacy")
    patient, _ = new_user()
    admin, _ = new_user("admin")
    organization = pharmacy.post(
        "/api/organizations/request",
        json={"name": "Scoped pharmacy inventory", "kind": "pharmacy"},
    ).json()
    organization_id = organization["id"]
    inventory_url = f"/api/pharmacy/inventory?organization_id={organization_id}"

    assert organization["review_state"] == "active"
    assert pharmacy.get(inventory_url).status_code == 200

    invalid_name = pharmacy.post(
        "/api/pharmacy/inventory",
        json={
            "organization_id": organization_id,
            "name": "   ",
            "quantity_on_hand": 4,
        },
    )
    assert invalid_name.status_code == 422
    created = pharmacy.post(
        "/api/pharmacy/inventory",
        json={
            "organization_id": organization_id,
            "name": "Sample tablet",
            "strength": "10 mg",
            "quantity_on_hand": 8,
            "reorder_threshold": 3,
            "expires_on": "2027-12-31",
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item == {
        "id": item["id"],
        "organization_id": organization_id,
        "name": "Sample tablet",
        "strength": "10 mg",
        "quantity_on_hand": 8,
        "reorder_threshold": 3,
        "expires_on": "2027-12-31",
        "created_at": item["created_at"],
        "updated_at": item["updated_at"],
    }

    first_list = pharmacy.get(inventory_url)
    assert first_list.status_code == 200
    assert [row["id"] for row in first_list.json()] == [item["id"]]
    movement_url = f"/api/pharmacy/inventory/{item['id']}/movements?organization_id={organization_id}"
    opening = pharmacy.get(movement_url)
    assert opening.status_code == 200
    assert opening.json()[0]["reason"] == "opening_balance"
    assert opening.json()[0]["quantity_change"] == 8

    delivery = pharmacy.post(
        f"/api/pharmacy/inventory/{item['id']}/adjust",
        json={
            "organization_id": organization_id,
            "quantity_change": 5,
            "reason": "delivery",
        },
    )
    assert delivery.status_code == 200, delivery.text
    assert delivery.json()["item"]["quantity_on_hand"] == 13
    assert delivery.json()["movement"]["resulting_quantity"] == 13
    assert pharmacy.post(
        f"/api/pharmacy/inventory/{item['id']}/adjust",
        json={
            "organization_id": organization_id,
            "quantity_change": -14,
            "reason": "correction",
        },
    ).status_code == 409
    assert pharmacy.post(
        f"/api/pharmacy/inventory/{item['id']}/adjust",
        json={
            "organization_id": organization_id,
            "quantity_change": -1,
            "reason": "delivery",
        },
    ).status_code == 422
    assert pharmacy.post(
        f"/api/pharmacy/inventory/{item['id']}/adjust",
        json={
            "organization_id": organization_id,
            "quantity_change": 0,
            "reason": "correction",
        },
    ).status_code == 422

    assert other_pharmacy.get(inventory_url).status_code == 404
    assert other_pharmacy.get(
        f"/api/pharmacy/inventory/{item['id']}/movements?organization_id={organization_id}"
    ).status_code == 404
    assert patient.get(inventory_url).status_code == 403
    assert admin.get(inventory_url).status_code == 403
    assert pharmacy.get("/api/profiles").status_code == 403
    audit_rows = admin.get("/api/admin/audit?action=pharmacy.inventory").json()
    assert {row["action"] for row in audit_rows} == {
        "pharmacy.inventory.create",
        "pharmacy.inventory.adjust",
    }
    assert "Sample tablet" not in str(audit_rows)

    suspended = admin.post(
        f"/api/admin/organizations/{organization_id}/review",
        json={"decision": "suspend"},
    )
    assert suspended.status_code == 200
    assert pharmacy.get(inventory_url).status_code == 403
    assert pharmacy_me["user"]["role"] == "pharmacy"


def test_clinician_registration_is_pending_and_has_no_clinical_access(app):
    from tests.conftest import make_client

    client = make_client(app)
    registered = client.post(
        "/api/auth/register",
        json={
            "email": "clinician-registration@test.local",
            "password": "Strong-Pass-123",
            "display_name": "Clinician applicant",
            "role": "clinician",
        },
    )
    assert registered.status_code == 200, registered.text
    assert registered.json()["user"]["role"] == "clinician"
    assert registered.json()["consent_required"] is False
    assert client.get("/api/me").json()["profiles"] == []
    verification = client.get("/api/me/clinician-verification")
    assert verification.status_code == 200
    assert verification.json()["status"] == "pending_review"
    assert verification.json()["review_basis"] == "administrative_only"
    assert client.get("/api/review/queue").status_code == 403
    assert client.get("/api/review/stats").status_code == 403
    assert client.get("/api/clinician/care-relationships").status_code == 403
    assert all(
        clinician["id"] != registered.json()["user"]["id"]
        for clinician in client.get("/api/clinicians").json()
    )


def test_unauthenticated_is_rejected(app):
    from tests.conftest import make_client

    c = make_client(app)
    assert c.get("/api/me").status_code == 401
    assert c.get("/api/review/queue").status_code == 401


def test_organization_request_membership_and_admin_review_are_metadata_only(new_user, app):
    from tests.conftest import make_client

    requester, requester_me = new_user()
    other, _ = new_user()
    admin, admin_me = new_user("admin")
    organization_name = "Example clinic name marker"

    assert make_client(app).post(
        "/api/organizations/request",
        json={"name": organization_name, "kind": "clinic"},
    ).status_code == 401
    invalid_kind = requester.post(
        "/api/organizations/request",
        json={"name": "Invalid kind", "kind": "laboratory"},
    )
    assert invalid_kind.status_code == 422
    extra_permission = requester.post(
        "/api/organizations/request",
        json={"name": "No permission injection", "kind": "pharmacy", "role": "pharmacist"},
    )
    assert extra_permission.status_code == 422
    whitespace_name = requester.post(
        "/api/organizations/request", json={"name": "   ", "kind": "clinic"}
    )
    assert whitespace_name.status_code == 422

    created = requester.post(
        "/api/organizations/request",
        json={"name": organization_name, "kind": "clinic"},
    )
    assert created.status_code == 200, created.text
    organization = created.json()
    assert organization["review_state"] == "pending_review"
    assert organization["kind"] == "clinic"
    assert organization["created_by_user_id"] == requester_me["user"]["id"]
    assert organization["membership_id"]
    assert organization["review_basis"] == "administrative_only"
    assert "not external legal or entity verification" in organization["notice"]
    assert requester.get("/api/me/organizations").json() == [organization]
    assert other.get("/api/me/organizations").json() == []
    assert requester.get("/api/admin/organizations").status_code == 403
    assert other.post(
        f"/api/admin/organizations/{organization['id']}/review",
        json={"decision": "approve"},
    ).status_code == 403
    admin_list = admin.get("/api/admin/organizations")
    assert admin_list.status_code == 200
    assert organization["id"] in {row["id"] for row in admin_list.json()}

    review_url = f"/api/admin/organizations/{organization['id']}/review"
    assert admin.post(review_url, json={"decision": "suspend"}).status_code == 409
    assert admin.post(
        review_url, json={"decision": "request_information"}
    ).status_code == 422
    information_request = "Please provide the organization's registration details."
    information = admin.post(
        review_url,
        json={
            "decision": "request_information",
            "information_request": information_request,
        },
    )
    assert information.status_code == 200
    assert information.json()["review_state"] == "needs_information"
    messages_url = f"/api/organizations/{organization['id']}/review-messages"
    owner_messages = requester.get(messages_url)
    assert owner_messages.status_code == 200
    assert owner_messages.json()[0]["content"] == information_request
    assert owner_messages.json()[0]["author_role"] == "admin"
    assert other.get(messages_url).status_code == 404
    assert other.post(
        f"/api/organizations/{organization['id']}/information-response",
        json={"content": "Not authorized"},
    ).status_code == 404
    information_response = "The organization is registered in the test registry."
    response = requester.post(
        f"/api/organizations/{organization['id']}/information-response",
        json={"content": information_response},
    )
    assert response.status_code == 200
    assert response.json()["review_state"] == "pending_review"
    assert requester.post(
        f"/api/organizations/{organization['id']}/information-response",
        json={"content": "Too late"},
    ).status_code == 409
    admin_messages = admin.get(messages_url)
    assert admin_messages.status_code == 200
    assert [message["content"] for message in admin_messages.json()] == [
        information_request,
        information_response,
    ]
    assert admin.post(
        review_url,
        json={
            "decision": "request_information",
            "information_request": "Please provide one more detail.",
        },
    ).status_code == 200
    approved = admin.post(review_url, json={"decision": "approve"})
    assert approved.status_code == 200
    assert approved.json()["review_state"] == "admin_approved"
    assert approved.json()["reviewer_user_id"] == admin_me["user"]["id"]
    assert admin.post(review_url, json={"decision": "reject"}).status_code == 409
    suspended = admin.post(review_url, json={"decision": "suspend"})
    assert suspended.status_code == 200
    assert suspended.json()["review_state"] == "suspended"
    assert admin.post(review_url, json={"decision": "approve"}).status_code == 409
    assert requester.get("/api/me").json()["user"]["role"] == "patient"

    audit_rows = admin.get("/api/admin/audit?action=organization").json()
    relevant = [row for row in audit_rows if row["object_id"] == organization["id"]]
    assert {row["action"] for row in relevant} == {
        "organization.request",
        "organization.review",
        "organization.review_messages_list",
        "organization.information_response",
    }
    assert organization_name not in str(relevant)
    assert information_request not in str(relevant)
    assert information_response not in str(relevant)
    assert all(
        set(row.get("meta") or {}).issubset({"kind", "status", "decision", "count"})
        for row in relevant
    )
    from sqlalchemy import select, text

    from app.db import SessionLocal
    from app.models import OrganizationReviewMessage

    with SessionLocal() as db:
        message = db.scalar(
            select(OrganizationReviewMessage).where(
                OrganizationReviewMessage.organization_id == organization["id"]
            )
        )
        assert message is not None
        ciphertext = db.execute(
            text(
                "SELECT content FROM organization_review_messages WHERE id = :id"
            ),
            {"id": message.id},
        ).scalar_one()
        assert ciphertext not in {information_request, information_response}


def test_organization_membership_does_not_grant_patient_data_access(new_user):
    requester, requester_me = new_user()
    patient, patient_me = new_user()
    profile_id = self_profile(patient_me)["id"]
    consultation = patient.post(
        "/api/consultations", json={"profile_id": profile_id, "language": "en"}
    ).json()
    patient.post(f"/api/consultations/{consultation['id']}/turn", json={"text": "cough"})
    patient.post(
        f"/api/consultations/{consultation['id']}/turn", json={"text": "that's all"}
    )
    report = patient.post(
        "/api/reports", json={"consultation_id": consultation["id"]}
    ).json()
    organization = requester.post(
        "/api/organizations/request",
        json={"name": "Boundary test pharmacy", "kind": "pharmacy"},
    ).json()
    assert organization["review_state"] == "active"

    assert requester.get("/api/me").json()["user"]["role"] == "patient"
    assert requester.get("/api/profiles").status_code == 200
    assert profile_id not in {row["id"] for row in requester.get("/api/profiles").json()}
    assert requester.get(f"/api/reports/{report['id']}").status_code == 404
    assert requester.get(f"/api/consultations/{consultation['id']}").status_code == 404
    cross_owner_grant = requester.post(
        "/api/care-relationships",
        json={
            "profile_id": profile_id,
            "clinician_id": requester_me["user"]["id"],
        },
    )
    assert cross_owner_grant.status_code == 404
    assert requester.get("/api/clinician/care-relationships").status_code == 403
    assert requester.get("/api/review/queue").status_code == 403


def test_clinician_verification_is_admin_managed_and_audited(new_user):
    clinician, clinician_me = new_user("clinician")
    other_clinician, _ = new_user("clinician")
    patient, _ = new_user()
    admin, _ = new_user("admin")
    clinician_id = clinician_me["user"]["id"]

    before = clinician.get("/api/me/clinician-verification")
    assert before.status_code == 200
    assert before.json()["status"] == "not_submitted"
    assert before.json()["review_basis"] == "administrative_only"
    assert patient.get("/api/me/clinician-verification").status_code == 403
    assert patient.post("/api/clinician-verification/request").status_code == 403
    assert other_clinician.get("/api/admin/clinician-verifications").status_code == 403
    assert other_clinician.post(
        f"/api/admin/clinician-verifications/{clinician_id}/review", json={"decision": "approve"}
    ).status_code == 403
    assert all(
        row["clinician_user_id"] != clinician_id
        for row in admin.get("/api/admin/clinician-verifications").json()
    )

    requested = clinician.post("/api/clinician-verification/request", json={})
    assert requested.status_code == 200
    assert requested.json()["status"] == "pending_review"
    assert "not external credential verification" in requested.json()["notice"]
    listed = next(
        row for row in admin.get("/api/admin/clinician-verifications").json()
        if row["clinician_user_id"] == clinician_id
    )
    assert listed["display_name"] == clinician_me["user"]["display_name"]
    assert listed["email"] == clinician_me["user"]["email"]
    assert listed["status"] == "pending_review"
    assert clinician.post("/api/clinician-verification/request", json={}).status_code == 409
    assert clinician.post(
        "/api/clinician-verification/request", json={"credential_number": "do-not-store"}
    ).status_code == 422
    assert clinician.get("/api/review/queue").status_code == 403

    review_url = f"/api/admin/clinician-verifications/{clinician_id}/review"
    assert admin.post(review_url, json={"decision": "suspend"}).status_code == 409
    approved = admin.post(review_url, json={"decision": "approve"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "admin_approved"
    assert approved.json()["review_basis"] == "administrative_only"
    assert clinician.get("/api/me/clinician-verification").json()["reviewer_user_id"] == admin.get(
        "/api/me"
    ).json()["user"]["id"]
    assert clinician.post("/api/clinician-verification/request", json={}).status_code == 409

    suspended = admin.post(review_url, json={"decision": "suspend"})
    assert suspended.status_code == 200 and suspended.json()["status"] == "suspended"
    assert clinician.get("/api/review/queue").status_code == 403
    assert clinician.post("/api/clinician-verification/request", json={}).json()["status"] == "pending_review"
    audits = admin.get("/api/admin/audit?action=clinician_verification").json()
    assert {row["action"] for row in audits} == {
        "clinician_verification.request", "clinician_verification.review"
    }
    assert "do-not-store" not in str(audits)
    assert all(row["meta"] is None or "credential_number" not in row["meta"] for row in audits)


def test_care_relationship_requires_explicit_owner_grant_and_self_profile(new_user):
    patient, patient_me = new_user()
    another_patient, another_me = new_user()
    clinician, clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    profile_id = self_profile(patient_me)["id"]
    another_profile_id = self_profile(another_me)["id"]
    clinician_id = clinician_me["user"]["id"]
    approve_clinician(clinician, clinician_id, admin)

    wrong_owner = patient.post(
        "/api/care-relationships",
        json={"profile_id": another_profile_id, "clinician_id": clinician_id},
    )
    assert wrong_owner.status_code == 404

    dependent = patient.post(
        "/api/profiles",
        json={
            "display_name": "Dependent",
            "relationship": "child",
            "birth_year": 2018,
            "guardian_attestation": True,
        },
    )
    assert dependent.status_code == 200
    rejected_dependent = patient.post(
        "/api/care-relationships",
        json={"profile_id": dependent.json()["id"], "clinician_id": clinician_id},
    )
    assert rejected_dependent.status_code == 422
    assert rejected_dependent.json()["detail"] == "dependent_profile_relationship_not_supported"

    arbitrary_scope = patient.post(
        "/api/care-relationships",
        json={
            "profile_id": profile_id,
            "clinician_id": clinician_id,
            "scope": "all_records",
        },
    )
    assert arbitrary_scope.status_code == 422

    grant = patient.post(
        "/api/care-relationships",
        json={"profile_id": profile_id, "clinician_id": clinician_id},
    )
    assert grant.status_code == 200, grant.text
    assert grant.json()["scope"] == "profile_summary"
    assert grant.json()["profile_id"] == profile_id
    assert grant.json()["status"] == "pending"
    assert clinician.get("/api/clinician/care-relationships").json() == []
    requests = clinician.get("/api/clinician/care-relationships/requests")
    assert [row["id"] for row in requests.json()] == [grant.json()["id"]]
    blocked_thread = patient.post(
        "/api/conversations",
        json={
            "relationship_id": grant.json()["id"],
            "content": "Must wait for clinician acceptance",
            "accept_messaging_notice": True,
        },
    )
    assert blocked_thread.status_code == 404
    assert patient.post(
        "/api/care-relationships",
        json={"profile_id": profile_id, "clinician_id": clinician_id},
    ).status_code == 409
    assert len(patient.get("/api/care-relationships").json()) == 1
    assert another_patient.get("/api/care-relationships").json() == []


def test_care_relationship_rejects_unapproved_disabled_and_non_clinician_recipients(new_user):
    patient, patient_me = new_user()
    unapproved, unapproved_me = new_user("clinician")
    disabled, disabled_me = new_user("clinician")
    non_clinician, non_clinician_me = new_user()
    admin, _ = new_user("admin")
    profile_id = self_profile(patient_me)["id"]

    unapproved_result = patient.post(
        "/api/care-relationships",
        json={
            "profile_id": profile_id,
            "clinician_id": unapproved_me["user"]["id"],
        },
    )
    assert unapproved_result.status_code == 409
    assert unapproved_result.json()["detail"] == "clinician_not_approved"

    approve_clinician(disabled, disabled_me["user"]["id"], admin)
    from app.db import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        db.get(User, disabled_me["user"]["id"]).disabled = True
        db.commit()
    disabled_result = patient.post(
        "/api/care-relationships",
        json={
            "profile_id": profile_id,
            "clinician_id": disabled_me["user"]["id"],
        },
    )
    assert disabled_result.status_code == 404

    non_clinician_result = patient.post(
        "/api/care-relationships",
        json={
            "profile_id": profile_id,
            "clinician_id": non_clinician_me["user"]["id"],
        },
    )
    assert non_clinician_result.status_code == 404


def test_care_relationship_clinician_candidates_are_patient_only_and_filtered(new_user, app):
    patient, _ = new_user()
    approved, approved_me = new_user("clinician")
    unapproved, unapproved_me = new_user("clinician")
    disabled, disabled_me = new_user("clinician")
    admin, admin_me = new_user("admin")
    approve_clinician(approved, approved_me["user"]["id"], admin)
    approve_clinician(disabled, disabled_me["user"]["id"], admin)

    from app.db import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        db.get(User, disabled_me["user"]["id"]).disabled = True
        db.commit()

    candidates = patient.get("/api/care-relationships/clinicians")
    assert candidates.status_code == 200
    candidate_ids = {row["id"] for row in candidates.json()}
    assert approved_me["user"]["id"] in candidate_ids
    assert unapproved_me["user"]["id"] not in candidate_ids
    assert disabled_me["user"]["id"] not in candidate_ids
    assert admin_me["user"]["id"] not in candidate_ids
    assert all(set(row) == {"id", "display_name"} for row in candidates.json())
    assert approved.get("/api/care-relationships/clinicians").status_code == 403
    assert admin.get("/api/care-relationships/clinicians").status_code == 403
    from tests.conftest import make_client

    assert make_client(app).get("/api/care-relationships/clinicians").status_code == 401


def test_clinician_email_invitation_requires_patient_confirmation(new_user):
    patient, patient_me = new_user()
    invited_patient, invited_patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    clinician_id = clinician_me["user"]["id"]
    approve_clinician(clinician, clinician_id, admin)

    invitation = clinician.post(
        "/api/clinician/care-relationships/invite",
        json={"email": patient_me["user"]["email"]},
    )
    unknown_email = clinician.post(
        "/api/clinician/care-relationships/invite",
        json={"email": "not-registered@example.test"},
    )
    assert invitation.status_code == unknown_email.status_code == 202
    assert invitation.json() == unknown_email.json()

    relationship = patient.get("/api/care-relationships").json()[0]
    assert relationship["status"] == "pending"
    assert relationship["initiated_by"] == "clinician"
    assert relationship["clinician_id"] == clinician_id
    assert clinician.get("/api/clinician/care-relationships/requests").json() == []
    assert clinician.get("/api/clinician/care-relationships").json() == []
    assert clinician.get(
        f"/api/clinician/care-relationships/{relationship['id']}/profile-summary"
    ).status_code == 404
    assert invited_patient.get("/api/care-relationships").json() == []

    accepted = patient.post(
        f"/api/care-relationships/{relationship['id']}/respond",
        json={"decision": "accept"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"
    assert clinician.get(
        f"/api/clinician/care-relationships/{relationship['id']}/profile-summary"
    ).json()["profile"]["display_name"] == patient_me["user"]["display_name"]
    assert clinician.post(
        "/api/clinician/care-relationships/invite",
        json={"email": patient_me["user"]["email"]},
    ).status_code == 202
    assert len(patient.get("/api/care-relationships").json()) == 1

    declined_invite = clinician.post(
        "/api/clinician/care-relationships/invite",
        json={"email": invited_patient_me["user"]["email"]},
    )
    assert declined_invite.status_code == 202
    declined_relationship = invited_patient.get("/api/care-relationships").json()[0]
    declined = invited_patient.post(
        f"/api/care-relationships/{declined_relationship['id']}/respond",
        json={"decision": "reject"},
    )
    assert declined.status_code == 200
    assert declined.json()["status"] == "rejected"
    assert declined.json()["revoked_at"] is not None
    assert clinician.get("/api/clinician/care-relationships").json() == [
        {
            "id": relationship["id"],
            "profile_id": relationship["profile_id"],
            "display_name": patient_me["profiles"][0]["display_name"],
            "scope": "profile_summary",
            "status": "accepted",
            "granted_at": relationship["granted_at"],
        }
    ]


def test_clinician_can_decline_a_request_and_patient_can_request_again(new_user):
    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    clinician_id = clinician_me["user"]["id"]
    approve_clinician(clinician, clinician_id, admin)
    request_payload = {
        "profile_id": self_profile(patient_me)["id"],
        "clinician_id": clinician_id,
    }

    first_request = patient.post("/api/care-relationships", json=request_payload)
    assert first_request.status_code == 200
    first_id = first_request.json()["id"]
    declined = clinician.post(
        f"/api/clinician/care-relationships/{first_id}/respond",
        json={"decision": "reject"},
    )
    assert declined.status_code == 200
    assert declined.json()["status"] == "rejected"
    assert declined.json()["revoked_at"] is not None

    second_request = patient.post("/api/care-relationships", json=request_payload)
    assert second_request.status_code == 200
    assert second_request.json()["id"] != first_id
    assert second_request.json()["status"] == "pending"


def test_care_relationship_isolates_clinicians_limits_summary_and_revokes_immediately(new_user):
    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    other_clinician, other_clinician_me = new_user("clinician")
    other_patient, _ = new_user()
    admin, _ = new_user("admin")
    profile_id = self_profile(patient_me)["id"]
    clinician_id = clinician_me["user"]["id"]
    other_clinician_id = other_clinician_me["user"]["id"]
    approve_clinician(clinician, clinician_id, admin)
    approve_clinician(other_clinician, other_clinician_id, admin)

    grant = patient.post(
        "/api/care-relationships",
        json={"profile_id": profile_id, "clinician_id": clinician_id},
    ).json()
    relationship_id = grant["id"]
    assert grant["status"] == "pending"
    assert clinician.get("/api/clinician/care-relationships").json() == []
    assert clinician.get(
        f"/api/clinician/care-relationships/{relationship_id}/profile-summary"
    ).status_code == 404
    assert other_clinician.post(
        f"/api/clinician/care-relationships/{relationship_id}/respond",
        json={"decision": "accept"},
    ).status_code == 404
    request_list = clinician.get("/api/clinician/care-relationships/requests")
    assert request_list.status_code == 200
    assert [row["id"] for row in request_list.json()] == [relationship_id]
    accepted = clinician.post(
        f"/api/clinician/care-relationships/{relationship_id}/respond",
        json={"decision": "accept"},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"

    from datetime import datetime, timezone

    from app.db import SessionLocal
    from app.models import (
        Appointment,
        Consultation,
        Document,
        JournalEntry,
        Medication,
        Message,
        Report,
    )

    with SessionLocal() as db:
        consultation = Consultation(profile_id=profile_id, frame={"private": "frame-marker"})
        db.add(consultation)
        db.flush()
        db.add(
            Message(
                consultation_id=consultation.id,
                seq=1,
                role="patient",
                content="transcript-marker",
            )
        )
        db.add(
            Report(
                profile_id=profile_id,
                consultation_id=consultation.id,
                content={"private": "report-marker"},
                integrity_hash="0" * 64,
            )
        )
        db.add(
            Document(
                profile_id=profile_id,
                filename="document-marker",
                mime="application/pdf",
                size=1,
                sha256="1" * 64,
                storage_key="document-marker",
                status="ready",
            )
        )
        db.add(Medication(profile_id=profile_id, name="medication-marker"))
        db.add(
            Appointment(
                profile_id=profile_id,
                title="appointment-marker",
                starts_at=datetime.now(timezone.utc),
            )
        )
        db.add(JournalEntry(profile_id=profile_id, transcript="journal-marker"))
        db.commit()

    assert patient.get("/api/clinician/care-relationships").status_code == 403
    assert other_patient.get("/api/care-relationships").json() == []
    assert other_patient.post(
        f"/api/care-relationships/{relationship_id}/revoke"
    ).status_code == 404
    assert other_clinician.get("/api/clinician/care-relationships").json() == []
    hidden = other_clinician.get(
        f"/api/clinician/care-relationships/{relationship_id}/profile-summary"
    )
    assert hidden.status_code == 404

    active_relationships = clinician.get("/api/clinician/care-relationships")
    assert active_relationships.status_code == 200
    grants = active_relationships.json()
    assert [row["id"] for row in grants] == [relationship_id]
    assert set(grants[0]) == {
        "id",
        "profile_id",
        "display_name",
        "scope",
        "status",
        "granted_at",
    }
    assert grants[0]["display_name"] == self_profile(patient_me)["display_name"]
    summary_response = clinician.get(
        f"/api/clinician/care-relationships/{relationship_id}/profile-summary"
    )
    assert summary_response.status_code == 200
    summary = summary_response.json()
    assert set(summary) == {"profile"}
    assert set(summary["profile"]) == {"id", "display_name", "birth_year", "sex"}
    assert summary["profile"]["id"] == profile_id
    assert not any(
        marker in str(summary)
        for marker in (
            "frame-marker",
            "transcript-marker",
            "report-marker",
            "document-marker",
            "medication-marker",
            "appointment-marker",
            "journal-marker",
        )
    )

    revoked = patient.post(
        f"/api/care-relationships/{relationship_id}/revoke"
    )
    assert revoked.status_code == 200
    assert revoked.json()["revoked_at"] is not None
    assert clinician.get("/api/clinician/care-relationships").json() == []
    assert clinician.get(
        f"/api/clinician/care-relationships/{relationship_id}/profile-summary"
    ).status_code == 404

    audits = admin.get("/api/admin/audit?action=care_relationship").json()
    assert {
        row["action"]
        for row in audits
    } >= {
        "care_relationship.request",
        "care_relationship.accept",
        "care_relationship.revoke",
        "care_relationship.list",
        "care_relationship.read",
    }
    assert all(
        row["meta"] is None
        or set(row["meta"]).issubset({"scope", "count"})
        for row in audits
    )
    assert all(
        row["meta"] is None
        or row["meta"].get("scope") == "profile_summary"
        for row in audits
    )
    assert not any(
        marker in str(audits)
        for marker in (
            "frame-marker",
            "transcript-marker",
            "report-marker",
            "document-marker",
            "medication-marker",
            "appointment-marker",
            "journal-marker",
        )
    )


def test_clinician_appointments_only_include_explicit_self_profile_handoffs(new_user):
    from datetime import datetime, timedelta, timezone

    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    other_clinician, other_me = new_user("clinician")
    admin, _ = new_user("admin")
    clinician_id = clinician_me["user"]["id"]
    other_id = other_me["user"]["id"]
    approve_clinician(clinician, clinician_id, admin)
    approve_clinician(other_clinician, other_id, admin)
    profile_id = self_profile(patient_me)["id"]
    starts_at = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    shared = patient.post(
        "/api/appointments",
        json={
            "profile_id": profile_id,
            "title": "Shared follow-up",
            "starts_at": starts_at,
            "notes": "private appointment note",
            "handoff_clinician_id": clinician_id,
        },
    )
    assert shared.status_code == 200
    unshared = patient.post(
        "/api/appointments",
        json={"profile_id": profile_id, "title": "Personal plan", "starts_at": starts_at},
    )
    assert unshared.status_code == 200
    dependent_profile = patient.post(
        "/api/profiles",
        json={
            "display_name": "Dependent patient",
            "relationship": "child",
            "birth_year": 2018,
            "guardian_attestation": True,
        },
    )
    assert dependent_profile.status_code == 200
    dependent_handoff = patient.post(
        "/api/appointments",
        json={
            "profile_id": dependent_profile.json()["id"],
            "title": "Dependent plan",
            "starts_at": starts_at,
            "handoff_clinician_id": clinician_id,
        },
    )
    assert dependent_handoff.status_code == 200

    pending, _ = new_user("clinician")
    assert pending.get("/api/clinician/appointments").status_code == 403
    rows = clinician.get("/api/clinician/appointments")
    assert rows.status_code == 200
    assert rows.json() == [{
        "id": shared.json()["id"],
        "patient_name": self_profile(patient_me)["display_name"],
        "title": "Shared follow-up",
        "starts_at": shared.json()["starts_at"],
        "status": "planned",
    }]
    assert other_clinician.get("/api/clinician/appointments").json() == []
    assert "private appointment note" not in rows.text


def test_gastroai_guided_consultation_stores_question_limit(new_user):
    patient, me = new_user()
    profile_id = self_profile(me)["id"]

    started = patient.post(
        "/api/consultations",
        json={
            "profile_id": profile_id,
            "language": "fr",
            "question_limit": 10,
            "guided_report": True,
        },
    )
    assert started.status_code == 200
    assert started.json()["frame"]["question_limit"] == 10
    assert started.json()["frame"]["guided_report"] is True

    invalid = patient.post(
        "/api/consultations",
        json={"profile_id": profile_id, "question_limit": 12},
    )
    assert invalid.status_code == 422


def test_gastroai_guided_report_discloses_unvalidated_hypotheses(new_user):
    patient, me = new_user()
    profile_id = self_profile(me)["id"]

    consultation = patient.post(
        "/api/consultations",
        json={
            "profile_id": profile_id,
            "language": "fr",
            "question_limit": 10,
            "guided_report": True,
        },
    ).json()
    patient.post(
        f"/api/consultations/{consultation['id']}/turn",
        json={"text": "J'ai mal au ventre depuis hier"},
    )
    finished = patient.post(
        f"/api/consultations/{consultation['id']}/turn",
        json={"text": "c'est tout"},
    )
    assert finished.status_code == 200 and finished.json()["done"]

    report = patient.post(
        "/api/reports",
        json={"consultation_id": consultation["id"]},
    ).json()
    assessment = report["content"]["assessment"]
    assert assessment["hypotheses_status"] == "not_validated"
    assert "modèle général configuré n'est pas validé cliniquement" in assessment["hypotheses_note"]


def test_full_consultation_report_share_review_flow(new_user):
    patient, me = new_user()
    clinician, cme = new_user("clinician")
    admin, _ = new_user("admin")
    other, ome = new_user()
    pid = self_profile(me)["id"]

    c = patient.post("/api/consultations", json={"profile_id": pid, "persona_id": "nour", "language": "en"}).json()
    assert "not a doctor" in c["messages"][0]["text"]
    r = patient.post(f"/api/consultations/{c['id']}/turn", json={"text": "I have a cough for 4 days"}).json()
    assert r["safety"]["level"] == "routine" and not r["done"]
    r = patient.post(f"/api/consultations/{c['id']}/turn", json={"text": "that's all"}).json()
    assert r["done"] and r["assessment"]["triage"]["level"] == "routine"
    assert r["assessment"]["education"], "RAG should attach attributed sources"
    assert all(e["url"].startswith("https://medlineplus.gov") for e in r["assessment"]["education"])

    rep = patient.post("/api/reports", json={"consultation_id": c["id"]}).json()
    assert rep["status"] == "draft"
    pdf = patient.get(f"/api/reports/{rep['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    # permission boundaries before sharing
    assert clinician.get(f"/api/reports/{rep['id']}").status_code == 404
    assert other.get(f"/api/reports/{rep['id']}").status_code == 404
    assert other.get(f"/api/consultations/{c['id']}").status_code == 404
    assert other.get(f"/api/timeline?profile_id={pid}").status_code == 404
    assert patient.get("/api/review/queue").status_code == 403
    assert patient.get("/api/admin/users").status_code == 403

    assert clinician.get("/api/review/queue").status_code == 403
    assert all(
        row["id"] != cme["user"]["id"]
        for row in patient.get("/api/clinicians").json()
    )
    rejected_share = patient.post(
        f"/api/reports/{rep['id']}/share",
        json={"clinician_id": cme["user"]["id"]},
    )
    assert rejected_share.status_code == 404
    approve_clinician(clinician, cme["user"]["id"], admin)

    clinicians = patient.get("/api/clinicians").json()
    assert any(x["id"] == cme["user"]["id"] for x in clinicians)
    shared = patient.post(f"/api/reports/{rep['id']}/share", json={"clinician_id": cme["user"]["id"]}).json()
    assert shared["status"] == "shared"
    queue = clinician.get("/api/review/queue").json()
    assert any(q["id"] == rep["id"] for q in queue)
    assert clinician.post(f"/api/review/{rep['id']}", json={"decision": "reject"}).status_code == 422  # comments required
    done = clinician.post(f"/api/review/{rep['id']}", json={"decision": "approve", "comments": "Consistent with history."}).json()
    assert done["status"] == "approved" and done["reviews"][0]["reviewer"].startswith("User")
    hist = clinician.get(f"/api/review/{rep['id']}/history").json()
    assert [h["action"] for h in hist][:1] == ["report.create"]

    # revocation removes clinician access
    grant_id = shared["shares"][0]["id"]
    patient.post(f"/api/reports/{rep['id']}/shares/{grant_id}/revoke")
    assert clinician.get(f"/api/reports/{rep['id']}").status_code == 404
    assert clinician.get(f"/api/review/{rep['id']}/history").status_code == 404

    assert admin.post(
        f"/api/admin/clinician-verifications/{cme['user']['id']}/review",
        json={"decision": "suspend"},
    ).status_code == 200
    assert clinician.get(f"/api/reports/{rep['id']}").status_code == 404
    assert clinician.get("/api/review/queue").status_code == 403


def test_clinician_assistant_uses_only_shared_structured_report_and_sources(new_user, monkeypatch):
    import json

    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    other_clinician, other_me = new_user("clinician")
    admin, _ = new_user("admin")
    approve_clinician(clinician, clinician_me["user"]["id"], admin)
    approve_clinician(other_clinician, other_me["user"]["id"], admin)

    profile_id = self_profile(patient_me)["id"]
    consultation = patient.post(
        "/api/consultations",
        json={"profile_id": profile_id, "persona_id": "nour", "language": "en"},
    ).json()
    patient.post(
        f"/api/consultations/{consultation['id']}/turn",
        json={"text": "I have a cough for four days"},
    )
    patient.post(
        f"/api/consultations/{consultation['id']}/turn",
        json={"text": "that's all"},
    )
    report = patient.post(
        "/api/reports",
        json={"consultation_id": consultation["id"]},
    ).json()
    patient.post(
        f"/api/reports/{report['id']}/share",
        json={"clinician_id": clinician_me["user"]["id"]},
    )

    class StubProvider:
        name = "test-provider"

        def chat_json(self, system, user, schema, **kwargs):
            context = json.loads(user)
            assert "transcript_excerpt" not in context
            assert "do not diagnose" in system
            assert context["attributed_sources"]
            return {
                "summary": "Structured report summary.",
                "review_points": ["Verify the reported symptom duration."],
                "uncertainties": ["The report does not include an examination."],
                "source_ids": ["source-1"],
            }

    monkeypatch.setattr("app.routers.review.safe_llm", lambda: StubProvider())
    response = clinician.post(
        f"/api/review/{report['id']}/assistant",
        json={"question": "What should I verify?"},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["summary"] == "Structured report summary."
    assert result["sources"][0]["id"] == "source-1"
    assert "does not diagnose" in result["disclaimer"]

    forbidden = other_clinician.post(
        f"/api/review/{report['id']}/assistant",
        json={"question": "Review this report"},
    )
    assert forbidden.status_code == 404
    assert patient.post(
        f"/api/review/{report['id']}/assistant",
        json={"question": "Review this report"},
    ).status_code == 403

    monkeypatch.setattr("app.routers.review.safe_llm", lambda: None)
    unavailable = clinician.post(
        f"/api/review/{report['id']}/assistant",
        json={"question": "Review this report"},
    )
    assert unavailable.status_code == 503


def test_emergency_halts_consultation_and_is_audited(new_user):
    patient, me = new_user()
    admin, _ = new_user("admin")
    pid = self_profile(me)["id"]
    c = patient.post("/api/consultations", json={"profile_id": pid, "language": "fr"}).json()
    r = patient.post(f"/api/consultations/{c['id']}/turn", json={"text": "je n'arrive pas à respirer et j'ai les lèvres bleues"}).json()
    assert r["safety"]["halt"] and r["status"] == "escalated"
    assert r["safety"]["resources"][0]["number"] == "190"
    again = patient.post(f"/api/consultations/{c['id']}/turn", json={"text": "ok"})
    assert again.status_code == 409
    audit = admin.get("/api/admin/audit?action=safety").json()
    assert any(a["action"] == "safety.escalation" and a["object_id"] == c["id"] for a in audit)
    # the audit log must never contain the patient's words
    assert "respirer" not in str(audit)


def test_family_profile_requires_guardian_attestation(new_user):
    patient, _ = new_user()
    r = patient.post("/api/profiles", json={"display_name": "Kid", "relationship": "child", "birth_year": 2020})
    assert r.status_code == 422
    r = patient.post("/api/profiles", json={"display_name": "Kid", "relationship": "child", "birth_year": 2020, "guardian_attestation": True})
    assert r.status_code == 200 and r.json()["is_minor"]


def test_document_upload_parses_labs_and_rejects_bad_types(new_user):
    patient, me = new_user()
    pid = self_profile(me)["id"]
    pdf = lab_pdf("01/02/2026", {"a": "Hemoglobine 11,2 g/dL (12,0 - 16,0)", "b": "TSH 2,1 mUI/L (0,4 - 4,0)"})
    r = patient.post("/api/documents", data={"profile_id": pid}, files={"file": ("lab.pdf", pdf, "application/pdf")}).json()
    assert r["doc_type"] == "lab" and r["collected_on"] == "2026-02-01"
    hgb = next(x for x in r["labs"] if x["code"] == "HGB")
    assert hgb["flag"] == "low" and hgb["unit"] == "g/dL" and hgb["page"] == 1 and hgb["raw"]
    bad = patient.post("/api/documents", data={"profile_id": pid}, files={"file": ("x.pdf", b"MZ\x90\x00 not a pdf at all", "application/pdf")})
    assert bad.status_code == 415
    # stored encrypted at rest
    from app.config import get_settings
    from app.db import SessionLocal
    from app.models import Document

    with SessionLocal() as db:
        d = db.get(Document, r["id"])
        raw = (get_settings().storage_dir / d.storage_key).read_bytes()
        assert not raw.startswith(b"%PDF")


def test_message_content_encrypted_at_rest(new_user):
    patient, me = new_user()
    pid = self_profile(me)["id"]
    c = patient.post("/api/consultations", json={"profile_id": pid, "language": "en"}).json()
    patient.post(f"/api/consultations/{c['id']}/turn", json={"text": "unique-marker-headache since yesterday"})
    from sqlalchemy import text

    from app.db import engine

    with engine.connect() as conn:
        rows = conn.execute(text("select content from messages")).fetchall()
    assert rows and not any("unique-marker" in r[0] for r in rows)


def test_export_and_delete_account(new_user):
    patient, me = new_user()
    exp = patient.get("/api/me/export").json()
    assert exp["user"]["email"] == me["user"]["email"] and exp["profiles"]
    assert patient.post("/api/me/delete", json={"confirm": "DELETE"}).status_code == 200
    assert patient.get("/api/me").status_code == 401


def test_medication_allergy_class_warning(new_user):
    patient, me = new_user()
    pid = self_profile(me)["id"]
    patient.patch(f"/api/profiles/{pid}", json={"allergies": ["Pénicilline"]})
    m = patient.post("/api/medications", json={"profile_id": pid, "name": "Amoxicilline", "reminder_times": ["08:00"]}).json()
    assert m["allergy_warnings"] and m["allergy_warnings"][0]["reason"] == "class:penicillin"
    assert patient.post("/api/medications", json={"profile_id": pid, "name": "X", "reminder_times": ["25:00"]}).status_code == 422


def test_journal_entry_runs_safety(new_user):
    patient, me = new_user()
    pid = self_profile(me)["id"]
    r = patient.post("/api/journal", json={"profile_id": pid, "transcript": "Je n'en peux plus, j'ai envie de mourir"}).json()
    assert r["safety"] and r["safety"]["level"] == "emergency"


def test_external_llm_blocked_for_real_data(monkeypatch):
    from app.config import get_settings
    from app.llm.providers import GeminiProvider, PrivacyGuardError, guard_phi

    s = get_settings()
    monkeypatch.setattr(s, "data_mode", "real")
    monkeypatch.setattr(s, "external_llm_phi_allowed", False)
    import pytest

    with pytest.raises(PrivacyGuardError):
        guard_phi(GeminiProvider("key", "gemini-2.5-flash"))


def test_retention_purges_deleted_accounts_after_grace(new_user):
    from datetime import datetime, timedelta, timezone

    from app.config import get_settings
    from app.db import SessionLocal
    from app.models import AuditLog, Consultation, Document, Profile, User
    from app.retention import purge_deleted_accounts
    from app.seed import lab_pdf

    patient, me = new_user()
    pid = self_profile(me)["id"]
    patient.post("/api/consultations", json={"profile_id": pid, "language": "fr"})
    doc = patient.post("/api/documents", data={"profile_id": pid},
                       files={"file": ("lab.pdf", lab_pdf("01/02/2026", {"a": "TSH 2,1 mUI/L (0,4 - 4,0)"}), "application/pdf")}).json()
    assert patient.post("/api/me/delete", json={"confirm": "DELETE"}).status_code == 200
    uid = me["user"]["id"]
    with SessionLocal() as db:
        key = db.get(Document, doc["id"]).storage_key
        assert purge_deleted_accounts(db)["deleted"] == 0  # still inside the grace period
        r = purge_deleted_accounts(db, now=datetime.now(timezone.utc) + timedelta(days=8))
        assert r["deleted"] >= 1 and r["files"] >= 1  # other tests may have pending deletions too
        assert db.get(User, uid) is None and db.get(Profile, pid) is None
        assert db.query(Consultation).filter(Consultation.profile_id == pid).count() == 0
        assert not (get_settings().storage_dir / key).exists()
        assert db.query(AuditLog).filter(AuditLog.action == "account.purged", AuditLog.object_id == uid).count() == 1
