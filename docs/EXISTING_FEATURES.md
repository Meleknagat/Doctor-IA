# Existing MEDVERSE features

**Snapshot:** 2026-12-10. “Implemented” describes a feature present in this prototype; it does not imply clinical validation, production readiness, or regulatory approval.

For an article-ready project summary, feature boundaries, and a researched MedGemma 2 integration perspective, see [PROJECT_ARTICLE_BRIEF_FR.md](PROJECT_ARTICLE_BRIEF_FR.md).

## Patient and account features

| Capability | Current implementation | Maturity / boundary |
|---|---|---|
| Authentication | Patient, clinician-applicant, and pharmacy-applicant registration, login, role-based landing, session cookie, logout, account disable/deletion flow | Partial; clinician accounts start in internal review and cannot use clinical APIs until approved; approval is not external credential verification. Email verification, password recovery and MFA are not implemented |
| Consent | Versioned core consent plus optional voice, browser speech-recognition, and sharing consent | Implemented; optional consents are opt-in |
| Profiles | Patient-owned profiles and family/dependent profiles | Implemented; guardian attestation exists; legal suitability needs review |
| Dashboard and records | Dark, responsive patient dashboard with live consultation, appointment, medication, lab and insight summaries; body-map-initiated consultation; timeline, journal, medication logs, appointments, notifications and insights | Implemented in-app with synthetic data; not connected to external providers, pharmacies or calendars |
| GastroAI | Private, persistent Ollama chat using the configured `gastro-ai:latest` model; optional per-message limited profile context; deterministic warning-rule escalation; patient-edited summary sharing | Model and SSH tunnel tested locally; medical safety rules remain an engineering draft. Full chat is private; only an explicitly shared summary is visible to an approved clinician with an active accepted care relationship. |
| Documents and labs | Upload/download/delete, encrypted storage, PDF text extraction and pattern-based lab parsing | Partial; no OCR for scanned images, limited analytes/layouts, no unit conversion |
| Data rights | JSON and experimental FHIR R4 subset exports, account deletion workflow, per-report share revocation, and revocable owner-self `profile_summary` grants to internally admin-approved clinicians | Implemented in prototype; FHIR conformance is not validated; no dependent/minor grants; admin review is not external credential verification |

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
| Body interaction | Accessible 2D body map plus lazy-loaded BodyParts3D 4.0 atlas (600 meshes: skin, muscles, bones and major organs); rotatable model, system-layer filters, selectable regions, visible CC BY 4.0 attribution, and 2D fallback | Educational orientation aid only; no clinical review, comprehensive variant coverage or diagnostic use |

## Professional and platform features

| Capability | Current implementation | Maturity / boundary |
|---|---|---|
| Clinician access | Self-registration creates a pending internal-review record; approved clinicians can access explicitly shared reports, view a directory limited to accepted summary relationships or report shares, and create prescriptions for connected patients | Pending/suspended clinicians cannot use clinical review APIs or appear as share recipients. Admin approval is not external credential verification; this is not a full longitudinal clinical workspace |
| Admin | User status and patient/pharmacy/clinician/admin role controls, audit/knowledge views, clinician review, organization decisions, and encrypted text exchanges for information requests | Internal approval and exchanges do not establish professional credentials or external organization verification; attachments are not supported |
| Pharmacy | Pharmacy-role members can maintain organization-scoped stock and process patient-authorized prescriptions: accept, request clarification, reject, dispense, and record a stock movement | Inventory is manually entered and not independently verified. No external pharmacist/organization verification, staff management, supplier sync, or delivery confirmation |
| Secure messaging | Patient-initiated clinician thread plus a prescription-scoped thread shared with its patient, prescriber and pharmacy members after explicit patient authorization; encrypted at rest | No attachments, guaranteed response time, external delivery, or emergency monitoring |
| FHIR / SMART | Patient-owned experimental FHIR R4 collection export for portability, with Patient, AllergyIntolerance, Condition, Observation, MedicationStatement, MedicationRequest, Appointment, and DocumentReference resources | Subset mapping only; no conformance/implementation-guide validation, FHIR server, or SMART authorization. Uploaded document files are not embedded |
| Database evolution | Alembic revisions through `0012_prescriptions` add patient-authorized prescriptions, encrypted prescription messaging, medication provenance, and dispensing movements; SQLite local, PostgreSQL configured for Compose | Fresh SQLite migration and existing-schema stamp/upgrade paths pass; PostgreSQL/Docker rollout is unverified |

## Evidence and how to interpret it

- The current endpoint and schema inventories are [API.md](API.md) and [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).
- The existing test evidence and known unverified areas are in [QA_REPORT.md](QA_REPORT.md) and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).
- The safety/medical boundaries are in [CLINICAL_SAFETY.md](CLINICAL_SAFETY.md).
- Asset and content attribution is in [ASSET_LICENSES.md](ASSET_LICENSES.md).
