# MEDVERSE current-system audit

**Snapshot:** 2026-12-08  
**Scope:** Current repository documentation, API/schema references, observed local development setup, and the focused voice test run in this session. This is a product/architecture audit, not a penetration test, clinical validation, or regulatory assessment.

## Executive summary

MEDVERSE is an implemented patient-facing prototype, not an empty starter project. It combines a Next.js application, a FastAPI modular monolith, a relational data model, an optional LLM adapter, local speech recognition, deterministic safety rules, and a 3D consultation experience. The core patient workflow is substantially present: consent and account setup, symptom interview, safety escalation, patient-owned records, report creation, and revocable report sharing for clinician review.

The main gap is not another AI model. The product lacks externally verified professional and organizational relationships needed to safely support a connected provider ecosystem. Clinicians can self-register, but their account begins in internal administrative review; that status is not external credential verification. Pending or suspended clinicians cannot use clinical review APIs or appear as report-share recipients. A narrow, patient-consented `profile_summary` relationship for an owner's self profile now exists, but it does not establish a general care relationship or expose clinical records. A bounded patient-initiated text-messaging flow is tied to that active consent and is revoked with it; it has no attachments, response SLA, or emergency monitoring. Pharmacy applicants can self-register and receive an account tied to a pharmacy organization request; the portal still shows internal-review status only. Organizations are not externally verified and no inventory, prescription, staff or fulfillment workflow exists. Pharmacy membership/approval grants no patient-data access. The clinician dashboard has an existing 3D clinic scene but is not a full longitudinal clinical workspace. Appointments remain a personal planner rather than a booking integration. FHIR export, continuous voice transport, and legally governed clinical operations are also not implemented. Alembic migrations cover the pre-verification baseline, clinician-review table, care relationships, organization requests, and secure messaging (head `0005_secure_messaging`); PostgreSQL/Docker execution has not been verified.

The existing application should be extended as a modular product. Replacing working patient, safety, and record flows before the new authorization model is in place would add risk without solving the foundational gaps.

## Current architecture

| Area | Current state |
|---|---|
| Web | Next.js App Router, React, TypeScript, Tailwind, React Three Fiber and Drei |
| API | FastAPI modular monolith; same-origin `/api` proxy from the web app |
| Persistence | SQLAlchemy; SQLite in local development; PostgreSQL/pgvector configured for Compose but not verified in the QA report |
| AI | Pluggable `none`, Ollama, OpenAI-compatible and Gemini adapters. Groq works through the OpenAI-compatible adapter when configured; it is a remote provider. |
| Safety | Deterministic, multilingual red-flag engine independent of the LLM; protocol marked not clinically reviewed |
| Voice | Browser capture/VAD, utterance-level HTTP transcription through local Whisper ONNX or opt-in browser STT, consultation turn API, and browser speech synthesis fallback |
| 3D | Procedural clinic scene, Microsoft Rocketbox GLB avatars, state machine, approximate viseme/lip-sync, and a body-map/anatomy experience with a lightweight fallback |
| Security | Session cookie, role and clinician-approval dependencies, consent records, encrypted fields/files, audit metadata, rate limits, report sharing and revocation |

## Existing workflows

### Patient

- Register or sign in; versioned core and optional consent flows.
- Create and manage a patient/family profile.
- Start a structured text or voice consultation.
- Apply deterministic safety checks and show an emergency takeover when a rule fires.
- Create a draft report, export it as PDF, and explicitly share it with a clinician.
- Revoke report access and see clinician review status.
- Upload supported documents, extract supported lab values, manage medications and appointments, create journal entries, and inspect timeline/insights.

### Clinician

- Clinician applicants can self-register into pending internal review. Their accounts have no patient profiles and cannot use review APIs while pending or suspended.
- An internally approved clinician can access a report explicitly shared with them, review it, add comments/corrections, approve or reject it, and produce an audit trail. They can also see a minimal owner-profile summary only after explicit patient consent; neither internal approval nor consent is external credential verification.
- This is a report-review workflow, not a complete longitudinal patient workspace or verified provider relationship.

### Administration

- Admin role and user management exist.
- The admin surface includes operational/audit and knowledge-related views.
- The current system has internal review workflows for clinicians and organizations, but no external professional credential or organization verification.

### Pharmacy applicant

- Pharmacy applicants can self-register; the account is linked to a pharmacy organization request and routed to a status-only workspace.
- Patient profile APIs reject the pharmacy role. Internal organization review is not external identity, legal-entity or pharmacist-license verification; no operational pharmacy capability is enabled.

## Data model and security boundaries

The documented schema includes users, patient profiles, consents, consultations/messages, reports/reviews, share grants, documents/lab results, medications/logs, appointments, journal entries, timeline events, notifications, knowledge sources/chunks, safety events, and audit entries.

Important current constraints:

- Patient profiles are owner-scoped. A clinician receives report access through an explicit, revocable share grant rather than general access to the patient's record.
- Organization request/member metadata and a pharmacy request-status view exist, but pharmacy operations, organization tenancy/authorization, clinician credentials, broader practitioner-patient relationships, prescriptions, and dispensing are absent. Secure text messaging exists only for an active patient-granted clinician relationship.
- Local development and tests create missing tables at startup. Production uses explicit Alembic revisions; the fresh SQLite upgrade and existing-schema stamp/upgrade paths pass tests, but PostgreSQL/Docker execution remains unverified.
- The privacy guard restricts external LLM use with real-mode data unless explicitly configured; the product guidance remains synthetic-only until legal, security, and clinical governance requirements are met.
- Audit entries omit message content. This does not constitute a tamper-evident audit system.

## Design and 3D assessment

- The existing design system is an intentional warm-paper/editorial clinic (navy, bone, clay), not the requested premium blue/cyan identity. It already has typography, tokens, components, RTL patterns, reduced-motion support, and accessible control conventions that should be retained while evolving the palette and role-specific layouts.
- Three Rocketbox characters are shipped and licensed under the documented terms. They are rigged digital characters, but the current asset family does not meet the requested high-realism standard; no replacement should be integrated until redistribution/commercial rights and runtime suitability are verified.
- The current anatomy/body-map work is not a full, medically comprehensive multi-system explorer. Replacing it requires a legally cleared dataset, clinical labeling review, performance budgets, and a tested 2D fallback.
- Lip sync is estimated from speech text/browser boundaries or audio energy for a server TTS path; it is not phoneme-aligned clinical-grade capture.

## Verification evidence and limitations

- The repository QA report dated 2026-12-08 documents an earlier baseline of 80 backend tests and 29 browser tests. The latest full backend suite passes with 93 tests; the focused role-route Playwright suite passes 9 tests; and frontend TypeScript checking passes. The previous 31-test development and production/CSP browser suites predate the latest role/dashboard changes. PostgreSQL and Docker remain unverified.
- During the immediately preceding voice task, the focused Playwright voice test passed **1/1** using its fake microphone and a synthetic French WAV. This verifies the browser-to-Whisper-to-consultation path under test conditions, not a user's physical microphone, device permissions, room acoustics, or speech accuracy.
- The local API status reported the Groq-compatible LLM adapter available and the local ONNX Whisper provider available. The Groq structured-output request was also verified separately.
- Docker/PostgreSQL, physical mobile devices, real microphones, clinical rule sensitivity, and real provider operations remain unverified in the existing QA documentation.

## Highest-priority gaps

1. Establish externally verified professional and organization identities, then expand explicit, scoped, revocable patient-provider access only through API-enforced grants.
2. Extend the new migration foundation with tenant/relationship authorization tests before expanding clinical data access.
3. Give clinicians a distinct workspace built from real shared/authorized patient data; preserve original AI reports and authorship.
4. Define a pharmacy domain and explicit prescription/order/dispense transitions; do not imply live stock or allow AI to issue prescriptions.
5. Evolve the visual system and navigation by role without degrading accessibility, mobile usability, or the working patient flows.
6. Treat FHIR as a versioned interoperability adapter with conformance tests, not as a claim about the existing internal schema.
7. Keep the product synthetic-only until clinical governance, privacy/legal review, hosting, security testing, and operational processes are complete.

## Research findings and confidence

- **FHIR:** The HL7 page identifies FHIR R5 (5.0.0) as the current published release; the specification is dedicated to the public domain under CC0, while HL7/FHIR names and marks remain protected. SMART App Launch 2.2.0 is published against FHIR R4. Integrations must choose a release and partner implementation guide explicitly; do not mix wire-format versions implicitly.
- **EU medical-device regulation:** The European Commission identifies software apps among examples of medical devices. Its MDCG guidance page says the guidance is non-binding and points to MDR/IVDR and current borderline/classification materials. Neither that overview nor this audit classifies MEDVERSE; intended purpose and actual functionality need a formal assessment before EU deployment.
- **WHO digital health:** WHO's current digital-health page lists the Global Strategy on Digital Health 2020–2027 and emphasizes interoperability, country needs and equitable access. This informs product planning, not clinical or regulatory approval.
- **Anatomy datasets:** BodyParts3D/Anatomography publishes content under CC BY-SA 2.1 Japan with required attribution; its own information page warns that data may omit concepts and contain errors even for anatomical education. The Z-Anatomy repository LICENSE identifies model content under CC BY-SA 4.0. Both require asset-by-asset provenance and share-alike review before distribution in this product.
- **Tunisia privacy law:** The INPDP site could not be reached in the research pass. Current obligations, authorization requirements, and any legislative changes remain unverified and require qualified local counsel and direct regulator confirmation.

## Evidence references

- [Technical architecture](TECHNICAL_ARCHITECTURE.md)
- [Database schema](DATABASE_SCHEMA.md)
- [API reference](API.md)
- [QA report](QA_REPORT.md)
- [Known limitations](KNOWN_LIMITATIONS.md)
- [Security and privacy](SECURITY_AND_PRIVACY.md)
- [Third-party assets](ASSET_LICENSES.md)
- [HL7 FHIR R5 summary](https://hl7.org/fhir/summary.html)
- [HL7 FHIR license](https://hl7.org/fhir/license.html)
- [SMART App Launch 2.2.0](https://hl7.org/fhir/smart-app-launch/)
- [European Commission medical-device overview](https://health.ec.europa.eu/medical-devices-sector/overview_en)
- [European Commission MDCG guidance index](https://health.ec.europa.eu/medical-devices-sector/new-regulations/guidance-mdcg-endorsed-documents-and-other-guidance_en)
- [WHO digital health strategy page](https://www.who.int/health-topics/digital-health)
- [BodyParts3D licensing](https://lifesciencedb.jp/bp3d/info/license/index.html)
- [Z-Anatomy repository and license](https://github.com/LluisV/Z-Anatomy)
