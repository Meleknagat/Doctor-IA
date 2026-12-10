# Security and Privacy

> MEDVERSE AI in this repository is a **prototype running on synthetic data**. It is **not** cleared for real patients. Before any real deployment you need: (1) clinical review of every safety rule, (2) a legal assessment (Tunisia: Organic Law 2004-63 / INPDP and the pending reform; EU: GDPR Art. 9, MDR; France: HDS hosting), (3) a penetration test, and (4) a DPIA.

## 1. Threat model (STRIDE summary)

| Threat | Example | Control in this codebase |
|---|---|---|
| Spoofing | Stolen session | Argon2id password hashing; short-lived JWT in **httpOnly, SameSite=Lax, Secure (prod)** cookie; login rate limit |
| Tampering | Editing another user's report | Ownership checks on every query (`profile.owner_id == user.id` or an active `share_grant`); reports carry a SHA-256 integrity hash |
| Repudiation | "I never approved this report" | Append-only `audit_log` with actor, action, object and timestamp; reviewer identity stored on each review |
| Information disclosure | PHI in logs; DB dump | No message content in logs (logging filter); **field-level encryption** (Fernet/AES-128-CBC+HMAC) for messages, journal text, document blobs and free-text notes; TLS in transit (reverse proxy) |
| Denial of service | Upload bombs, LLM flooding | Per-IP and per-user rate limits; 10 MB upload cap; MIME sniffing + extension allow-list; turn length cap |
| Elevation of privilege | Patient calling clinician APIs | Role-based dependencies (`require_role("clinician")`); clinicians see only explicitly shared reports or an active patient-granted `profile_summary` relationship |

## 2. Data handling rules

1. **Consent first.** Health data is not processed before the patient accepts the versioned consent (`consents` table: version, scope, timestamp). Voice processing has its own opt-in.
2. **Minimisation.** Region and age band, not exact address. Uploads are stored encrypted. Originals can be deleted by the patient.
3. **Provider boundary.** `app/llm/guard.py` blocks any external provider (Gemini, remote OpenAI-compatible endpoints) when `DATA_MODE=real` unless `EXTERNAL_LLM_PHI_ALLOWED=true`. That flag must only be set with a signed DPA and a lawful transfer basis. **The Gemini free tier must never receive real patient data:** Google may use unpaid-tier content to improve its products ([terms](https://ai.google.dev/gemini-api/terms)).
4. **Browser speech recognition** (Chrome Web Speech) sends audio to the browser vendor. It is off by default and needs an explicit toggle with a notice.
5. **Retention.** `RETENTION_DAYS` (default 365 in synthetic mode). An admin job purges expired consultations and messages. Audit entries are kept, but they hold no content.
6. **Patient rights.** `GET /api/me/export` returns all data (JSON); `GET /api/me/export/fhir` returns an experimental, patient-owned FHIR R4 subset bundle. Neither route shares data with a third party. `DELETE /api/me` runs the deletion workflow: soft-delete, a 7-day grace period, then hard delete. Share grants can be revoked at any time.
7. **Secrets.** Only through environment variables. `.env` is git-ignored. The frontend never holds model keys, because all AI calls go through the backend.
8. **Family profiles.** A guardian creates a dependent profile with a recorded relationship and consent attestation. Every query is scoped by the owner.
9. **Clinician relationship consent.** Only the patient account owner may grant or revoke access to their own `self` profile. The initial fixed scope returns only profile id, display name, birth year, and sex; it excludes reports, transcripts, documents, medications, appointments, and journal data. Dependent/minor access is not implemented. Revocation removes list and summary access immediately. Audit events record relationship identifiers and fixed scope only, never health-content metadata.
10. **Clinician review boundary.** A grant requires an active clinician account with the workflow's `admin_approved` state. This is internal administrative review, not external credential verification and not authorization to prescribe.
11. **Secure messaging.** Only a patient may initiate a text conversation, and only after an explicit first-message notice acceptance with an active `profile_summary` grant to an internally approved clinician. Message content is encrypted at rest and omitted from logs/audit metadata. Revocation immediately removes clinician access to listing, history, and replies; the patient can still read the archived history. No attachments, emergency monitoring, guaranteed response time, or external message delivery is provided.
12. **Prescription consent and access.** An internally approved clinician may create an order only for a patient with an accepted care relationship. The order is hidden from the pharmacy until the patient explicitly authorizes that specific order; the patient can cancel before pharmacy acceptance. Only that pharmacy's members, the patient, and prescribing clinician can access its order thread. Prescription text and order messages use encrypted database fields; inventory movement audit records quantities and order identifiers, not medication text. Dispensing checks recorded, non-expired stock and creates a patient medication record, but does not validate dosage/interactions, pharmacist credentials, physical stock, or handover. This is a prototype workflow, not a regulated e-prescribing service.

## 3. Logging policy
- Application logs: request id, route template, status, latency. **Never** bodies, transcripts or symptom text.
- Safety events: rule ids and levels, never the triggering text.
- The audit log is append-only by design. The API exposes no update or delete endpoints for it.

## 4. Jurisdictions
| Jurisdiction | Instrument | Status / action |
|---|---|---|
| Tunisia | Organic Law 2004-63; INPDP prior declaration/authorisation; health data needs authorisation **[verify]** | A GDPR-aligned bill was in parliament in 2025–2026; final status unconfirmed ([DLA Piper](https://www.dlapiperdataprotection.com/?t=law&c=TN), [Global Law Experts](https://globallawexperts.com/news/tunisia-moves-replace-its-twentyyearold-data)). **Get local counsel.** |
| EU | GDPR Art. 9; EU AI Act (likely high-risk if a medical device) **[verify]**; MDR | Required before EU deployment |
| France | HDS-certified hosting for health data **[verify current scope]** | Required for hosting |

## 5. Security checklist status
See `docs/QA_REPORT.md` for what was tested and what remains open.
