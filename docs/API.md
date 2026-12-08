# MEDVERSE API reference

Generated from the FastAPI OpenAPI schema by `backend/scripts/gen_docs.py`; do not edit by hand.
The interactive version is served by the API at `/docs` (Swagger UI) and `/openapi.json` in development.

**Conventions**
- Base path `/api`. The web app proxies `/api/*` to the API, so the browser only talks to one origin.
- Auth: an `HttpOnly`, `SameSite=Lax` session cookie (`mv_session`) set by `/api/auth/login` or `/api/auth/register`.
- Errors: `{"detail": "<code>"}` or `{"detail": {"code": ..., ...}}`. Common codes: 401 signed out, 403 role/consent, 404 not found *or not yours* (resources owned by others are never acknowledged), 409 consultation halted by safety, 413 too large, 415 unsupported file, 422 validation, 429 rate limited, 501 optional provider not configured.
- Patients only reach their own profiles. A patient may grant or revoke a clinician's fixed `profile_summary` relationship for the account owner's self profile only; dependent profiles are not supported. This grants no reports, transcripts, documents, medications, appointments, or journal access.
- Clinicians may list only their active relationships and read the minimal summary while the grant is active. New grants require an active clinician account and `admin_approved` internal review. This internal administrative review is not external credential verification. Existing report sharing remains separate and unchanged.
- Authenticated users may request a clinic or pharmacy organization; the requester is recorded as a member. Organization review is internal administrative review, not external legal/entity verification. Membership or approval grants no patient-data access; no pharmacist role or pharmacy workflow is added.
- Patient-initiated secure messaging is available only through an active patient-granted relationship and internally approved clinician account. Revocation immediately blocks clinician access; the patient retains read-only history. Message text is encrypted at rest and omitted from audit metadata. It is not monitored for emergencies.
- Admins see metadata and the audit log, never secure-message content.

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

## care-relationships

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/care-relationships` | List Patient Care Relationships |
| `POST` | `/api/care-relationships` | Grant Care Relationship |
| `GET` | `/api/care-relationships/clinicians` | List Care Relationship Clinicians |
| `POST` | `/api/care-relationships/{relationship_id}/revoke` | Revoke Care Relationship |
| `GET` | `/api/clinician/care-relationships` | List active patient-granted profile-summary relationships for the internally approved clinician; returns grant metadata and the profile display name only. |
| `GET` | `/api/clinician/care-relationships/{relationship_id}/profile-summary` | Read Profile Summary |
| `GET` | `/api/clinician/appointments` | List only planned appointments explicitly handed off by an active patient account to the internally approved clinician; returns limited scheduling metadata. |

## clinical-review

| Method | Path | Summary |
|---|---|---|
| `GET` | `/api/clinicians` | List Clinicians |
| `GET` | `/api/review/queue` | Queue |
| `GET` | `/api/review/stats` | Stats |
| `POST` | `/api/review/{rid}` | Review |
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
| `POST` | `/api/consultations` | Start |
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
