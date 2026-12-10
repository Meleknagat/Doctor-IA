# MEDVERSE API reference

Generated from the FastAPI OpenAPI schema by `backend/scripts/gen_docs.py`; do not edit by hand.
The interactive version is served by the API at `/docs` (Swagger UI) and `/openapi.json` in development.

**Conventions**
- Base path `/api`. The web app proxies `/api/*` to the API, so the browser only talks to one origin.
- Auth: an `HttpOnly`, `SameSite=Lax` session cookie (`mv_session`) set by `/api/auth/login` or `/api/auth/register`.
- Errors: `{"detail": "<code>"}` or `{"detail": {"code": ..., ...}}`. Common codes: 401 signed out, 403 role/consent, 404 not found *or not yours* (resources owned by others are never acknowledged), 409 consultation halted by safety, 413 too large, 415 unsupported file, 422 validation, 429 rate limited, 501 optional provider not configured.
- Patients only reach their own profiles. They may request a connection with an internally approved clinician, or accept/decline an email invitation initiated by one. A clinician invitation response does not disclose whether an address is eligible; no profile is disclosed until the patient accepts. Either direction grants only the account owner's self-profile summary after the required acceptance; dependants are not supported. This grants no reports, transcripts, documents, medications, appointments, or journal access.
- Clinicians may accept or decline patient-initiated connection requests and may invite a patient by exact email. A clinician-initiated request remains pending until the patient accepts; only then can the clinician read the minimal profile summary. Clinicians must have `admin_approved` internal review; this is not external credential verification. Report sharing remains a distinct patient-controlled permission.
- `POST /api/review/{rid}/assistant` is available only to an internally approved clinician with an active share grant for that report. It sends only the structured report assessment, professional summary, and report-attributed educational sources to the configured LLM; the existing privacy guard blocks external providers for real-data mode unless explicitly enabled. Output is not stored and is review support only, not a diagnosis, prescription, or change to rule-based triage.
- Clinic organizations require internal administrative review. Pharmacy-role users can manage manually entered stock and prescription orders only for pharmacy organizations where they are members; rejected or suspended organizations are blocked. Organization names and status are not external legal/entity or pharmacist verification.
- A prescription is created by an internally approved clinician with an accepted patient relationship. The pharmacy cannot see or process it until the patient explicitly authorizes it. Dispensing checks non-expired organization stock, records stock movements, and adds a sourced medication record for the patient. Pharmacy inventory is manually entered and is not independently verified or synchronized with suppliers.
- Prescription messages reuse the encrypted secure-message store and are available only to the patient, prescribing clinician, and members of the selected pharmacy after patient authorization. Message content is omitted from audit metadata; the workflow is not an emergency service.
- Organization review messages are encrypted at rest and visible only to the requesting user and administrators; do not send patient data, identity numbers, or confidential documents. Messages do not support attachments.
- Patient-initiated secure messaging is available only through an active patient-granted relationship and internally approved clinician account. Revocation immediately blocks clinician access; the patient retains read-only history. Message text is encrypted at rest and omitted from audit metadata. It is not monitored for emergencies.
- Admins see metadata and the audit log, never secure-message content.
- `GET /api/me/export/fhir` returns an experimental, patient-owned FHIR R4 collection bundle for portability. It is a subset mapping without terminology bindings, implementation-guide validation, or a FHIR server; document files are metadata only, and SMART authorization is not implemented.

## GastroAI

| Method | Path | Summary |
|---|---|---|
| `POST` | `/api/gastroai/chat` | Send Message |
| `GET` | `/api/gastroai/conversations` | List Conversations |
| `POST` | `/api/gastroai/conversations` | Create Conversation |
| `DELETE` | `/api/gastroai/conversations/{conversation_id}` | Delete Conversation |
| `GET` | `/api/gastroai/conversations/{conversation_id}` | Get Conversation |
| `POST` | `/api/gastroai/conversations/{conversation_id}/share-summary` | Share Summary |
| `GET` | `/api/gastroai/conversations/{conversation_id}/shares` | List Conversation Shares |
| `DELETE` | `/api/gastroai/conversations/{conversation_id}/shares/{share_id}` | Revoke Summary Share |
| `GET` | `/api/gastroai/shared-summaries` | List Shared Summaries |
| `GET` | `/api/gastroai/status` | Status |

## auth

| Method | Path | Summary |
|---|---|---|
| `POST` | `/api/auth/login` | Login |
| `POST` | `/api/auth/logout` | Logout |
| `POST` | `/api/auth/register` | Register |
| `GET` | `/api/me` | Me |
| `PATCH` | `/api/me` | Update Me |
| `POST` | `/api/me/consents` | Set Consent |
| `POST` | `/api/me/delete` | Deletion workflow: account disabled now; hard deletion by the retention job (app/retention.py) after a 7-day grace period. |
| `GET` | `/api/me/export` | Data portability: everything we hold about the account and its profiles, decrypted, as JSON. |
| `GET` | `/api/me/export/fhir` | Experimental patient-owned mapping for portability. This is a subset export, not a FHIR server, validated implementation guide, or conformance claim. |

## care-relationships

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/care-relationships` | List Patient Care Relationships |
| `POST` | `/api/care-relationships` | The patient authorizes only their own profile summary. The relationship remains pending and no summary or messaging access is available until the internally approved clinician accepts. |
| `GET` | `/api/care-relationships/clinicians` | List Care Relationship Clinicians |
| `POST` | `/api/care-relationships/{relationship_id}/respond` | Respond To Clinician Invitation |
| `POST` | `/api/care-relationships/{relationship_id}/revoke` | Revoke Care Relationship |
| `GET` | `/api/clinician/care-relationships` | List Clinician Care Relationships |
| `POST` | `/api/clinician/care-relationships/invite` | A clinician may invite a patient account by exact email. The response is the same whether the address is eligible or not; no profile is disclosed. The patient must accept before any profile summary or messaging access exists. |
| `GET` | `/api/clinician/care-relationships/requests` | List pending patient connection requests |
| `GET` | `/api/clinician/care-relationships/{relationship_id}/profile-summary` | Read Profile Summary |
| `POST` | `/api/clinician/care-relationships/{relationship_id}/respond` | Accept or decline a patient connection request |

## clinical-review

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/clinician/patients` | List patients with an active care relationship or an active report share. |
| `GET` | `/api/clinician/patients/{profile_id}/reports` | Return only reports explicitly shared with this clinician for the selected profile. |
| `GET` | `/api/clinicians` | List Clinicians |
| `GET` | `/api/review/queue` | Queue |
| `GET` | `/api/review/stats` | Stats |
| `POST` | `/api/review/{rid}` | Review |
| `POST` | `/api/review/{rid}/assistant` | Assist Clinician Review |
| `GET` | `/api/review/{rid}/history` | History |

## clinician-verification

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/admin/clinician-verifications` | List Verifications |
| `POST` | `/api/admin/clinician-verifications/{clinician_user_id}/review` | Review Verification |
| `POST` | `/api/clinician-verification/request` | Request an internal admin review. No documents or credential numbers are accepted. |
| `GET` | `/api/me/clinician-verification` | My Verification |

## consultations

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/consultations` | List Consultations |
| `POST` | `/api/consultations` | Start; optional `question_limit` is `10` or `16`, and `guided_report` enables the GastroAI guided-report flow. |
| `GET` | `/api/consultations/personas` | Personas |
| `DELETE` | `/api/consultations/{cid}` | Delete Consultation |
| `GET` | `/api/consultations/{cid}` | Get Consultation |
| `POST` | `/api/consultations/{cid}/acknowledge-safety` | Acknowledge |
| `POST` | `/api/consultations/{cid}/finish` | Finish |
| `POST` | `/api/consultations/{cid}/turn` | Turn |

## organizations

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/admin/organizations` | Admin-only metadata listing; names are user-submitted and not independently verified. |
| `POST` | `/api/admin/organizations/{organization_id}/review` | Performs internal administrative review only; approval is not external legal/entity verification and does not grant patient-data access. |
| `GET` | `/api/me/organizations` | Lists organizations for which the authenticated user is recorded as a member. |
| `POST` | `/api/organizations/request` | Creates a clinic or pharmacy request and records the requester as a member. Membership and internal review grant no patient-data permissions. |
| `POST` | `/api/organizations/{organization_id}/information-response` | Only the organization requester can respond while internal review is waiting for information. The response returns the request to pending internal review. |
| `GET` | `/api/organizations/{organization_id}/review-messages` | Visible only to the organization requester and administrators. |

## pharmacy

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/pharmacy/inventory` | List Inventory |
| `POST` | `/api/pharmacy/inventory` | Create Inventory Item |
| `POST` | `/api/pharmacy/inventory/{item_id}/adjust` | Adjust Inventory |
| `GET` | `/api/pharmacy/inventory/{item_id}/movements` | List Inventory Movements |

## prescriptions

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/clinician/prescriptions` | List Clinician Prescriptions |
| `GET` | `/api/pharmacies` | List Pharmacies |
| `GET` | `/api/pharmacy/prescriptions` | List Pharmacy Prescriptions |
| `POST` | `/api/pharmacy/prescriptions/{prescription_id}/accept` | Accept Prescription |
| `POST` | `/api/pharmacy/prescriptions/{prescription_id}/clarification` | Request Prescription Clarification |
| `POST` | `/api/pharmacy/prescriptions/{prescription_id}/dispense` | Dispense Prescription |
| `POST` | `/api/pharmacy/prescriptions/{prescription_id}/reject` | Reject Prescription |
| `GET` | `/api/prescriptions` | List Patient Prescriptions |
| `POST` | `/api/prescriptions` | Create Prescription |
| `GET` | `/api/prescriptions/{prescription_id}` | Get Prescription |
| `POST` | `/api/prescriptions/{prescription_id}/authorize` | Authorize Prescription |
| `POST` | `/api/prescriptions/{prescription_id}/cancel` | Cancel Prescription |
| `POST` | `/api/prescriptions/{prescription_id}/clarification` | Respond To Pharmacy Clarification |
| `GET` | `/api/prescriptions/{prescription_id}/messages` | List Prescription Messages |
| `POST` | `/api/prescriptions/{prescription_id}/messages` | Send Prescription Message |

## profiles

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/profiles` | List Profiles |
| `POST` | `/api/profiles` | Create Profile |
| `DELETE` | `/api/profiles/{profile_id}` | Delete Profile |
| `PATCH` | `/api/profiles/{profile_id}` | Update Profile |

## records

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/appointments` | List Appts |
| `POST` | `/api/appointments` | Add Appt |
| `DELETE` | `/api/appointments/{aid}` | Delete Appt |
| `PATCH` | `/api/appointments/{aid}` | Update Appt |
| `GET` | `/api/clinician/appointments` | List Clinician Appts |
| `GET` | `/api/documents` | List Documents |
| `POST` | `/api/documents` | Upload Document |
| `DELETE` | `/api/documents/{did}` | Delete Document |
| `GET` | `/api/documents/{did}` | Get Document |
| `GET` | `/api/documents/{did}/file` | Download Document |
| `GET` | `/api/insights` | Explainable observations: each insight lists the data points it is computed from. |
| `GET` | `/api/journal` | List Journal |
| `POST` | `/api/journal` | Add Journal |
| `DELETE` | `/api/journal/{jid}` | Delete Journal |
| `GET` | `/api/labs` | Lab History |
| `GET` | `/api/medications` | List Meds |
| `POST` | `/api/medications` | Add Med |
| `DELETE` | `/api/medications/{mid}` | Delete Med |
| `PATCH` | `/api/medications/{mid}` | Update Med |
| `POST` | `/api/medications/{mid}/log` | Log Med |
| `GET` | `/api/notifications` | Notifications |
| `POST` | `/api/notifications/read-all` | Read All |
| `GET` | `/api/timeline` | Timeline |
| `POST` | `/api/timeline` | Add Event |

## reports

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/reports` | List Reports |
| `POST` | `/api/reports` | Create From Consultation |
| `DELETE` | `/api/reports/{rid}` | Delete Report |
| `GET` | `/api/reports/{rid}` | Get Report |
| `GET` | `/api/reports/{rid}/pdf` | Report Pdf |
| `POST` | `/api/reports/{rid}/share` | Share |
| `POST` | `/api/reports/{rid}/shares/{gid}/revoke` | Revoke |

## secure-messaging

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/conversations` | List Conversations |
| `POST` | `/api/conversations` | Start Conversation |
| `GET` | `/api/conversations/{conversation_id}/messages` | Read Messages |
| `POST` | `/api/conversations/{conversation_id}/messages` | Send Message |

## system

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/admin/audit` | Admin Audit |
| `GET` | `/api/admin/metrics` | Admin Metrics |
| `GET` | `/api/admin/users` | Admin Users |
| `PATCH` | `/api/admin/users/{uid}` | Admin Update User |
| `GET` | `/api/emergency/resources` | Resources |
| `GET` | `/api/health` | Health |
| `GET` | `/api/knowledge/search` | Knowledge Search |
| `GET` | `/api/knowledge/sources` | Knowledge Sources |
| `POST` | `/api/safety/check` | Stateless red-flag check used by the emergency page and quick symptom entry. |
| `GET` | `/api/safety/rules` | Safety Rules |
| `GET` | `/api/system/status` | Status |
| `POST` | `/api/voice/speak` | Speak |
| `POST` | `/api/voice/transcribe` | Local speech-to-text. Audio is held in memory only for the request and never stored or logged. |
