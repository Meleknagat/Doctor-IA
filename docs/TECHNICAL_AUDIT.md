# MEDVERSE technical audit

**Snapshot:** 2026-12-08  
**Branch:** `feat/medverse-2027-foundation`  
**Scope:** Code-grounded architecture and feature audit for the MEDVERSE 2027 brief. This is not a penetration test, clinical validation, regulatory assessment, or production-readiness approval.

## Executive summary

MEDVERSE is an existing synthetic-data healthcare prototype with a Next.js/TypeScript frontend and a FastAPI modular-monolith backend. It already has patient, clinician-applicant, and pharmacy-applicant registration; patient consent; a multilingual structured symptom interview; deterministic emergency rules; patient-owned records; report sharing/review; voice turns; RAG; and a 3D avatar scene. These features should be extended rather than replaced.

The supplied brief asks for a much wider platform than the current implementation provides. In particular, pharmacy is currently only an organization-request/status view; there is no inventory, prescription verification, or dispensing. Clinician applicants can self-register, but internal review is not external credential verification; the role has a limited report-review and consented-summary surface, not a full clinical workspace. MedGemma is not integrated: existing providers are deterministic `none`, Ollama, OpenAI-compatible (including Groq when configured), and Gemini. There is no specialized-agent orchestration, medical-image inference, or AI evaluation pipeline.

The brief's external reference image was not present in the supplied attachment. The design requirements can be implemented from its written direction (navy, blue/cyan, glass surfaces), but pixel-level comparison and image-derived design decisions remain blocked until that image is supplied. Continue to treat all patient data as synthetic. Do not equate internal admin review with external professional/entity verification.

## Architecture and evidence

| Area | Observed implementation | Evidence |
|---|---|---|
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS 4, React Three Fiber/Drei, Zustand; same-origin `/api` proxy | `frontend/package.json`, `frontend/next.config.ts`, `frontend/app/` |
| Backend | FastAPI modular monolith, SQLAlchemy, Pydantic settings, Alembic migrations; local SQLite and configured PostgreSQL path | `backend/app/main.py`, `backend/app/config.py`, `backend/migrations/` |
| Accounts | `patient`, `clinician`, `pharmacy`, `admin`; public patient, clinician-applicant, and pharmacy-applicant registration; clinician starts pending internal review; pharmacy registration creates a pending organization membership; login uses a session cookie; no documented email verification/password recovery/MFA | `backend/app/models.py` (`User`), `backend/app/routers/auth.py`, `frontend/app/auth/page.tsx` |
| Authorization | Backend role and clinician-approval dependencies, owner-scoped records, report share grants, explicit patient-granted summary relationship, clinician internal-review status | `backend/app/security.py`, `backend/app/routers/`, `backend/tests/` |
| Organization/pharmacy | Clinic or pharmacy organization request and internal admin review; pharmacy applicants can self-register; membership does not authorize patient-data access; pharmacy page shows request status only | `backend/app/routers/organizations.py`, `frontend/app/(app)/pharmacy-portal/page.tsx` |
| AI | Existing `none`, Ollama, OpenAI-compatible, and Gemini adapters; external-provider PHI guard; Groq can use the OpenAI-compatible adapter | `backend/app/llm/providers.py`, `backend/app/config.py` |
| Safety | Deterministic multilingual red-flag engine independent of the LLM; clinical protocol is an unvalidated draft | `backend/app/safety/`, `docs/CLINICAL_SAFETY.md` |
| Voice | Browser capture/VAD, utterance HTTP transcription through configured local Whisper or optional browser STT, and speech synthesis fallback; turn-based rather than full-duplex | `backend/app/voice/`, `frontend/lib/voice/` |
| 3D | Rocketbox avatar assets and procedural clinic scene; body-map/anatomy view with a lightweight fallback; not a comprehensive medical anatomy library | `frontend/components/three/`, `frontend/components/body/`, `docs/ASSET_LICENSES.md` |
| Persistence/privacy | Encrypted sensitive text/files, consent records, audit metadata, rate limits, retention/deletion workflow; PostgreSQL/Docker migrations not verified | `backend/app/models.py`, `backend/app/crypto.py`, `backend/app/retention.py`, `docs/QA_REPORT.md` |

## Feature gap assessment

### Present and worth preserving

- Patient sign-up/sign-in, explicit core and optional consent, profiles and dependents.
- Structured text/voice symptom interviews, deterministic safety escalation, attributed RAG, draft reports, PDF export, share/revoke and clinician review.
- Patient documents/lab extraction, medications, appointments, timeline/journal, settings and export/delete flow.
- Internal clinician review, scoped patient-approved summary grants, revocation-aware secure text messages, organization request/review metadata.
- A multilingual design foundation, RTL handling, reduced-motion support, accessible controls, 3D clinic scene and mobile 2D fallback.

### Missing or partial against the brief

- **Global design:** tokens have a blue/cyan direction, but the live interface remains predominantly light; role-specific premium layouts and full-application visual QA are incomplete. No reference image was attached.
- **Registration and roles:** patients, clinician applicants, and pharmacy applicants can self-register. Clinician applicants remain locked from clinical APIs until internal admin approval. No professional credential collection or external verification exists, and pharmacy staff profiles are not implemented. Pharmacy organizations remain pending internal review and have no operational functions.
- **Clinician workspace:** no full authorized patient directory, longitudinal patient workspace, clinician-authored notes, appointments, or professional profile. Internal review is not external credential verification.
- **Pharmacy workspace:** no pharmacist identity, verified pharmacy staff, catalog, stock movement, expiry controls, prescriptions, or fulfillment. No pharmacy route may access patient data today.
- **Administration:** existing user/audit/organization and internal-review views are partial and do not implement a complete verification/document-review/security-operations console.
- **MedGemma and agents:** neither MedGemma inference nor specialized agents are present. Existing provider adapters must not be relabeled as MedGemma.
- **3D anatomy and images:** current body interaction is limited; there is no verified comprehensive organ library or medical-image analysis workflow.
- **Account operations:** password recovery, email verification, and MFA are not documented as implemented.
- **Validation and deployment:** backend has a passing unit/API suite and frontend typecheck; focused browser coverage exists. Full PostgreSQL/Docker, physical microphone, production multi-role workflows, and regulatory readiness are unverified.

## Security and clinical constraints

1. Keep the synthetic-data-only banner and current deterministic emergency path. Model output must never replace it or claim a diagnosis.
2. Do not grant patient access based solely on a frontend role or an internally approved organization/clinician record.
3. Before adding pharmacy data, define tenant ownership and narrowly scoped prescription/order access; do not expose unrelated records.
4. Professional credentials and organization identity require an external verification process before presenting accounts as verified.
5. Keep AI outputs as attributable drafts with model/provider provenance, uncertainty, source context, and human review status. Do not auto-sign reports or prescribe/dispense.
6. Do not upload clinical data to external models unless consent, lawful basis, contractual safeguards and configuration permit it. Do not expose credentials in the client or commit environment secrets.
7. New 3D assets require provenance, redistribution/commercial-license review, scientific appropriateness and an accessible 2D alternative.
8. Never claim regulatory compliance, clinical validity, image-analysis ability, or live inventory without evidence and review.

## MedGemma capability check (official documentation)

The current official Google documentation describes MedGemma 2 E4B (multimodal text, image, and audio input; text output) and 26B MoE/A4B (text and vision input; text output). The 16-bit E4B deployment estimate is about 18 GB inference memory / 24 GB+ recommended hardware; 26B MoE is about 58 GB / 80 GB+; the 4-bit E4B LiteRT-LM build is about 4–5 GB / 12 GB+. These are upstream estimates, not measurements on this workstation.

The model card describes tool calling and grounding, but generated SQL/FHIR queries or code must be authorized, validated, and sandboxed by the application. Google says the models are not clinical-grade and need use-case-specific adaptation and evaluation. HAI-DEF terms apply to model weights and derivatives; source code in the Google sample repository has a separate Apache-2.0 license. No inference runtime, hardware capacity, terms acceptance, or hosting configuration is verified for this repository. Do not expose clinical records to a model or claim modality support until the actual selected serving path is tested.

Sources: [MedGemma overview](https://developers.google.com/health-ai-developer-foundations/medgemma), [MedGemma 2 model card](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card.md.txt), [getting started and deployment estimates](https://developers.google.com/health-ai-developer-foundations/medgemma/get-started.md.txt), [HAI-DEF terms](https://developers.google.com/health-ai-developer-foundations/terms.md.txt), [repository and code license](https://github.com/google-health/medgemma).

## Baseline verification

- Backend: `backend\.venv\Scripts\python.exe -m pytest -q` — **93 passed** on this audit branch.
- Frontend: `npm run typecheck` — **passed**.
- Focused browser routes/organizations/messaging against corrected standalone production build — **10 passed** (earlier run); role routes and both patient/pharmacy/clinician registration coverage — **9 passed** on this update.
- The full production browser suite was not rerun for the newest role/workspace requirements. Docker/PostgreSQL and clinical validation remain unverified.

## Recommended implementation order

1. Finish evidence-based audit and official research; maintain a single roadmap and mark unknowns clearly.
2. Define role/organization identity, verification evidence and tenant/access policies before adding role-specific data operations.
3. Evolve reusable design tokens and navigation while preserving patient safety, RTL, contrast, keyboard use and reduced motion.
4. Extend patient and clinician workflows around existing consent/share grants; avoid broad record access.
5. Introduce pharmacy inventory and prescription states only after pharmacy authorization and legal workflow review.
6. Verify MedGemma model cards, hosting, modalities, license and resource requirements before implementing an inference adapter; keep inference behind the backend and existing privacy guard.
7. Expand 3D only with verified assets and performance/accessibility fallbacks.
8. Add negative authorization tests and focused browser workflows with every backend capability; then verify PostgreSQL/deployment and perform dedicated security and clinical review.

## Implementation started on this branch

The first role-foundation slice adds pharmacy self-registration, creates its organization request and membership atomically with the account, routes pharmacy users to a role-gated status workspace, and rejects pharmacy-role access to patient profiles and profile-owned records. The status is still internal review only; it is not legal/entity or pharmacist-license verification. Inventory, prescriptions, staff, and patient data remain unavailable.

The clinician-registration slice creates a pending internal-review record at account creation, shows the applicant a limited status workspace, and denies pending or suspended accounts clinical review APIs. Report sharing and clinician discovery require internal approval, and suspension removes report access. This remains administrative review only; it does not collect or verify professional credentials.

## Related project evidence

- [Current-system audit](CURRENT_SYSTEM_AUDIT.md)
- [Existing feature inventory](EXISTING_FEATURES.md)
- [Implementation roadmap](IMPLEMENTATION_ROADMAP.md)
- [Proposed architecture](PROPOSED_ARCHITECTURE.md)
- [MCP research and decision](MCP_RESEARCH.md)
- [GitHub repository and MedGemma research](GITHUB_REPOSITORY_RESEARCH.md)
- [QA report](QA_REPORT.md)
- [Security and privacy](SECURITY_AND_PRIVACY.md)
- [Known limitations](KNOWN_LIMITATIONS.md)
