def test_clinician_patient_report_list_requires_active_report_share(new_user):
    patient, patient_me = new_user()
    clinician, clinician_me = new_user("clinician")
    admin, _ = new_user("admin")
    profile_id = patient_me["profiles"][0]["id"]

    assert clinician.get("/api/clinician/patients").status_code == 403
    assert clinician.post("/api/clinician-verification/request", json={}).status_code == 200
    approved = admin.post(
        f"/api/admin/clinician-verifications/{clinician_me['user']['id']}/review",
        json={"decision": "approve"},
    )
    assert approved.status_code == 200

    relationship = patient.post(
        "/api/care-relationships",
        json={"profile_id": profile_id, "clinician_id": clinician_me["user"]["id"]},
    ).json()
    accepted = clinician.post(
        f"/api/clinician/care-relationships/{relationship['id']}/respond",
        json={"decision": "accept"},
    )
    assert accepted.status_code == 200

    consultation = patient.post(
        "/api/consultations",
        json={"profile_id": profile_id, "language": "en"},
    ).json()
    patient.post(
        f"/api/consultations/{consultation['id']}/turn",
        json={"text": "I have had a cough for four days"},
    )
    finished = patient.post(
        f"/api/consultations/{consultation['id']}/turn",
        json={"text": "that's all"},
    ).json()
    assert finished["done"]
    report = patient.post(
        "/api/reports",
        json={"consultation_id": consultation["id"]},
    ).json()

    # A care-summary grant alone does not silently expose the medical report.
    patients = clinician.get("/api/clinician/patients").json()
    assert any(row["profile_id"] == profile_id for row in patients)
    assert clinician.get(
        f"/api/clinician/patients/{profile_id}/reports"
    ).json() == []
    assert clinician.get(f"/api/reports/{report['id']}").status_code == 404

    shared = patient.post(
        f"/api/reports/{report['id']}/share",
        json={"clinician_id": clinician_me["user"]["id"]},
    )
    assert shared.status_code == 200
    report_rows = clinician.get(
        f"/api/clinician/patients/{profile_id}/reports"
    ).json()
    assert len(report_rows) == 1
    assert report_rows[0]["id"] == report["id"]
    assert report_rows[0]["profile_id"] == profile_id

    reviewed = clinician.post(
        f"/api/review/{report['id']}",
        json={"decision": "approve", "comments": "Reviewed."},
    )
    assert reviewed.status_code == 200
    assert clinician.get(
        f"/api/clinician/patients/{profile_id}/reports"
    ).json()[0]["status"] == "approved"

    grant_id = shared.json()["shares"][0]["id"]
    assert patient.post(
        f"/api/reports/{report['id']}/shares/{grant_id}/revoke"
    ).status_code == 200
    assert clinician.get(
        f"/api/clinician/patients/{profile_id}/reports"
    ).json() == []
    assert clinician.get(f"/api/reports/{report['id']}").status_code == 404
