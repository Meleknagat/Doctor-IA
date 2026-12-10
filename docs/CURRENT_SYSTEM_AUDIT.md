# MEDVERSE current-system audit

**Snapshot:** 2026-12-10
**Scope:** Current repository documentation, API/schema references, observed local development setup, and the focused voice test run in this session. This is a product/architecture audit, not a penetration test, clinical validation, or regulatory assessment.

## Executive summary

MEDVERSE is an implemented patient-facing prototype, not an empty starter project. It combines a Next.js application, a FastAPI modular monolith, a relational data model, an optional LLM adapter, local speech recognition, deterministic safety rules, and a 3D consultation experience. The core patient workflow is substantially present: consent and account setup, symptom interview, safety escalation, patient-owned records, report creation, and revocable report sharing for clinician review.

The main gap is not another AI model. The product lacks externally verified professional and organizational identities needed for a real provider ecosystem. Clinician accounts still rely on internal administrative review, not external credential verification. Patient-consented summary relationships and explicit report sharing remain separate; the clinician directory lists only patients with one of those permissions. An approved clinician can create an order for a patient with an accepted relationship, but the pharmacy sees it only after that patient authorizes the specific order. Pharmacy-role members can process it against manually entered stock, record dispensing, create a sourced patient medication record, and use an encrypted prescription-scoped message thread. This is a prototype, not regulated e-prescribing: it does not verify pharmacy staff, dosage safety, physical stock or handover. Patient-clinician messaging remains text-only with no attachments, response SLA, or emergency monitoring. Organization review remains internal and lacks attachments. The clinician dashboard is not a full longitudinal clinical workspace, and appointments remain a personal planner rather than a booking integration. An experimental patient-owned FHIR R4 subset export now supports portability; conformance validation, SMART authorization, continuous voice transport, and legally governed clinical operations remain unimplemented. An optional text-only MedGemma adapter exists, but no model/runtime is configured or inference tested. Alembic migrations now include patient-authorized prescriptions (head `0012_prescriptions`); PostgreSQL/Docker execution has not been verified.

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

- Pharmacy applicants can self-register and receive membership in an available pharmacy organization. Rejected or suspended organizations are blocked.
- Pharmacy-role members can add explicit stock quantities, thresholds and expiry dates, adjust quantities and review stock movements. After patient authorization, they can accept, clarify, reject or dispense a prescription routed to their organization.
- Patient profile APIs reject the pharmacy role. Organization status is not external identity, legal-entity or pharmacist-license verification. Stock is manually entered, not synchronized or independently verified.

## Data model and security boundaries

The documented schema includes users, patient profiles, consents, consultations/messages, reports/reviews, share grants, documents/lab results, medications/logs, appointments, journal entries, timeline events, notifications, organizations/memberships, pharmacy inventory items/movements, knowledge sources/chunks, safety events, and audit entries.

Important current constraints:

- Patient profiles are owner-scoped. A clinician receives report access through an explicit, revocable share grant rather than general access to the patient's record.
- Pharmacy inventory operations are scoped to an organization membership and do not prove availability. A pharmacy can access only orders explicitly routed to it after patient authorization; this does not grant access to unrelated patient records. Clinician credentials and organization status are not externally verified. Prescriptions and dispensing are prototypes without regulated e-prescribing, dosage validation, or physical-handover confirmation. Prescription threads reuse encrypted secure messaging; ordinary clinician threads remain separately consent-scoped.
- Local development and tests create missing tables at startup. Production uses explicit Alembic revisions; the fresh SQLite upgrade and existing-schema stamp/upgrade paths pass tests, but PostgreSQL/Docker execution remains unverified.
- The privacy guard restricts external LLM use with real-mode data unless explicitly configured; the product guidance remains synthetic-only until legal, security, and clinical governance requirements are met.
- Audit entries omit message content. This does not constitute a tamper-evident audit system.

## Design and 3D assessment

- The shared design tokens, public landing, patient and GastroAI dashboards, admin workspace, pharmacy surfaces, and 3D clinic/anatomy views now use bright blue/cyan surfaces. The role-by-role visual hierarchy, comprehensive contrast, RTL, reduced-motion, and physical-device performance audits remain incomplete.
- Three Rocketbox characters are shipped and licensed under the documented terms. They are rigged digital characters, but the current asset family does not meet the requested high-realism standard; no replacement should be integrated until redistribution/commercial rights and runtime suitability are verified.
- A lazy-loaded BodyParts3D 4.0 derivative now provides 600 meshes across skin, muscles, bones and major organs, with selectable layers and an accessible 2D fallback. It is an educational orientation aid, not clinically reviewed or a comprehensive atlas.
- Lip sync is estimated from speech text/browser boundaries or audio energy for a server TTS path; it is not phoneme-aligned clinical-grade capture.

## Verification evidence and limitations

- Current verification for this snapshot: the backend suite passes **123/123**, the focused authenticated Settings JSON/FHIR download check passes **1/1**, the previously run full desktop Playwright suite passes **37/37**, and frontend typechecking is clean. The production Next.js build previously succeeded. PostgreSQL/Docker, physical devices, real microphones, and clinical/legal readiness remain unverified.
- During the immediately preceding voice task, the focused Playwright voice test passed **1/1** using its fake microphone and a synthetic French WAV. This verifies the browser-to-Whisper-to-consultation path under test conditions, not a user's physical microphone, device permissions, room acoustics, or speech accuracy.
- The local API status reported the Groq-compatible LLM adapter available and the local ONNX Whisper provider available. The Groq structured-output request was also verified separately.
- Docker/PostgreSQL, physical mobile devices, real microphones, clinical rule sensitivity, and real provider operations remain unverified in the existing QA documentation.

## Highest-priority gaps

1. Establish externally verified professional and organization identities, then expand explicit, scoped, revocable patient-provider access only through API-enforced grants.
2. Extend the new migration foundation with tenant/relationship authorization tests before expanding clinical data access.
3. Give clinicians a distinct workspace built from real shared/authorized patient data; preserve original AI reports and authorship.
4. Establish external pharmacy verification and legally governed e-prescribing before treating prototype order/dispense states as clinical fulfillment; the manual stock ledger is not live availability.
5. Evolve the visual system and navigation by role without degrading accessibility, mobile usability, or the working patient flows.
6. Validate the experimental FHIR R4 subset export against a selected implementation guide; treat it as a versioned adapter, not a claim that the internal schema is FHIR-conformant.
7. Keep the product synthetic-only until clinical governance, privacy/legal review, hosting, security testing, and operational processes are complete.

## Research findings and confidence

- **FHIR:** The HL7 page identifies FHIR R5 (5.0.0) as the current published release; the specification is dedicated to the public domain under CC0, while HL7/FHIR names and marks remain protected. SMART App Launch 2.2.0 is published against FHIR R4. Integrations must choose a release and partner implementation guide explicitly; do not mix wire-format versions implicitly.
- **EU medical-device regulation:** The European Commission identifies software apps among examples of medical devices. Its MDCG guidance page says the guidance is non-binding and points to MDR/IVDR and current borderline/classification materials. Neither that overview nor this audit classifies MEDVERSE; intended purpose and actual functionality need a formal assessment before EU deployment.
- **WHO digital health:** WHO's current digital-health page lists the Global Strategy on Digital Health 2020–2027 and emphasizes interoperability, country needs and equitable access. This informs product planning, not clinical or regulatory approval.
- **Anatomy datasets:** The BodyParts3D 4.0 archive license page (last updated 2025-02-27) licenses that database under CC BY 4.0 and requires the credit “BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International”. A reduced 600-mesh derivative is integrated at `frontend/public/body-map/bodyparts3d-atlas.glb`; its manifest and converter record provenance and transformations. This visual aid is not clinically validated. The separate legacy BodyParts3D/Anatomography site lists CC BY-SA 2.1 Japan for its own published content; those terms must not be conflated with the archive dataset. Z-Anatomy is not bundled.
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
- [BodyParts3D 4.0 archive license](https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html)
- [Legacy BodyParts3D/Anatomography site terms](https://lifesciencedb.jp/bp3d/info/license/index.html)
- [Z-Anatomy repository and license](https://github.com/LluisV/Z-Anatomy)
