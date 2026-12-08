# Existing MEDVERSE features

**Snapshot:** 2026-12-08. “Implemented” describes a feature present in this prototype; it does not imply clinical validation, production readiness, or regulatory approval.

## Patient and account features

| Capability | Current implementation | Maturity / boundary |
|---|---|---|
| Authentication | Patient, clinician-applicant, and pharmacy-applicant registration, login, role-based landing, session cookie, logout, account disable/deletion flow | Partial; clinician accounts start in internal review and cannot use clinical APIs until approved; approval is not external credential verification. Email verification, password recovery and MFA are not implemented |
| Consent | Versioned core consent plus optional voice, browser speech-recognition, and sharing consent | Implemented; optional consents are opt-in |
| Profiles | Patient-owned profiles and family/dependent profiles | Implemented; guardian attestation exists; legal suitability needs review |
| Dashboard and records | Patient dashboard, timeline, journal, medications, medication logs, appointments, notifications and insights | Implemented in-app; not connected to external providers, pharmacies or calendars |
| Documents and labs | Upload/download/delete, encrypted storage, PDF text extraction and pattern-based lab parsing | Partial; no OCR for scanned images, limited analytes/layouts, no unit conversion |
| Data rights | JSON export, account deletion workflow, per-report share revocation, and revocable owner-self `profile_summary` grants to internally admin-approved clinicians | Implemented in prototype; no dependent/minor grants; admin review is not external credential verification |

## Consultation and AI

| Capability | Current implementation | Maturity / boundary |
|---|---|---|
| Interview | Adaptive symptom interview, structured frame, extracted-field provenance, multilingual phrasing | Implemented; not a diagnosis |
| AI provider adapters | Deterministic `none`, Ollama, OpenAI-compatible API and Gemini adapters | Modular; hosted adapters require privacy review. Groq is accessed through OpenAI compatibility. |
| RAG | Bundled MedlinePlus health-topic summaries, attribution and hybrid search | Limited English corpus; not a complete medical reference |
| Safety | Deterministic red-flag rules, localized resources, emergency takeover and audit metadata | Safety protocol is explicitly a draft and has not been clinically reviewed |
| Reports | Draft report, PDF generation, source/provenance information, clinician review history | Report workflow exists; no legal signature or medical certificate functionality |

## Voice, avatar and anatomy

| Capability | Current implementation | Maturity / boundary |
|---|---|---|
| Speech input | Browser microphone capture, VAD and utterance segmentation; local ONNX Whisper endpoint; optional browser STT with separate consent | Focused synthetic voice e2e passes. Real devices, noise, and broad language accuracy are unverified. |
| Speech output | Browser `speechSynthesis`; optional HTTP TTS adapters | No server TTS configured in the documented local setup; audible voices depend on the OS/browser |
| Oral exchange | The assistant can listen for an utterance, transcribe it, send a consultation turn, and speak the response | Turn-based rather than a continuous full-duplex call; no LiveKit/WebRTC deployment |
| Digital clinician | Three documented Rocketbox personas, procedural idle/listening/speaking states and approximate lip sync | Licensed current assets; visual realism and distinct rigs are below the new target |
| Body interaction | Body-map and anatomy experience with a non-WebGL fallback | Not the requested complete male/female multi-system anatomy library |

## Professional and platform features

| Capability | Current implementation | Maturity / boundary |
|---|---|---|
| Clinician access | Self-registration creates a pending internal-review record; approved clinicians can access explicitly shared reports and narrow owner-self summaries after patient grant; the portal lists names only for active summary grants | Pending/suspended clinicians cannot use clinical review APIs or appear as share recipients. Admin approval is not external credential verification; there is no general patient directory or comprehensive clinical workspace |
| Admin | User/role administration and audit/knowledge operational views | Does not establish professional credentials or organization verification |
| Pharmacy | Pharmacy applicants can self-register; `/pharmacy-portal` shows their linked organization's internal review status | No external pharmacist/organization verification, staff, catalog, inventory, prescription verification, order lifecycle, or dispensing module; no patient-data access |
| Secure messaging | Patient-initiated, text-only thread with active patient-authorized clinician relationship; encrypted at rest, read status, and immediate clinician access revocation | No attachments, guaranteed response time, external delivery, group/pharmacy messaging, or emergency monitoring |
| FHIR / SMART | Resources are documented as future direction | No FHIR server/export or SMART authorization integration is claimed |
| Database evolution | Alembic revisions for the pre-verification baseline, internal clinician review, patient-consented care relationships, organization requests, and secure messaging; SQLite local, PostgreSQL configured for Compose | Fresh SQLite migration and existing-schema stamp/upgrade paths pass; PostgreSQL/Docker rollout is unverified |

## Evidence and how to interpret it

- The current endpoint and schema inventories are [API.md](API.md) and [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).
- The existing test evidence and known unverified areas are in [QA_REPORT.md](QA_REPORT.md) and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- The safety/medical boundaries are in [CLINICAL_SAFETY.md](CLINICAL_SAFETY.md).
- Asset and content attribution is in [ASSET_LICENSES.md](ASSET_LICENSES.md).
