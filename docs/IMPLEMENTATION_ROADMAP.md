# MEDVERSE implementation roadmap

**Status:** MEDVERSE 2027 master brief tracked on `feat/medverse-2027-foundation`; phase 1 is complete and role-authentication foundations are advancing.
**Operating rule:** Keep the working synthetic patient workflow available throughout. Each phase has a testable exit condition; unsafe clinical or legal actions remain blocked pending the required human and regulatory approvals. Do not push, merge, or deploy this feature branch without explicit user approval.

| Phase | Work | Current status | Exit criteria |
|---|---|---|---|
| 1. Audit and research | Audit repository, MCP options, GitHub resources, official MedGemma capability/model requirements and existing risk boundaries | Complete | Code-grounded technical audit, cited research, feature inventory and prioritized roadmap; all unverified assumptions labeled |
| 2. Design system | Apply reusable navy/blue/cyan/glass visual language, role-specific information architecture, accessible controls and motion foundation | Partial foundation exists; broad redesign remains | All role routes are coherent and responsive; contrast, keyboard use, RTL, reduced motion and existing safety states pass |
| 3. Role authentication | Patient, clinician, pharmacy and admin identity, profiles, registration, verification, session protections and backend permissions | Patient, clinician-applicant, and pharmacy-applicant entry points exist; internal clinician approval gates clinical APIs; external verification is absent | Independent role onboarding and redirect; externally verified professional workflow; negative API tests prove tenant and role boundaries |
| 4. Patient workspace | Complete consent-aware records, appointments, documents, reports, notifications and AI consultation | Existing prototype features; external scheduling and some document abilities absent | Patient workflows work end-to-end with synthetic data, accurate empty/error states, and no autonomous diagnosis/prescribing |
| 5. Clinician workspace | Authorized patient directory, reviewable notes/reports, preparation, follow-up, appointments and profile | 3D cockpit, share review, and narrow summary grants only | Verified clinician sees only active consented records; authorship/provenance and revocation are tested |
| 6. Pharmacy workspace | Pharmacy profiles/staff, catalog, stock movements/expiry and authorized prescription/order lifecycle | Pharmacy self-registration and pending organization status only | Tenant-scoped inventory and state transitions; pharmacist review required; no false stock or AI dispensing claims |
| 7. Administration | User/organization oversight, verification evidence review, audit and security operations | Partial user/audit/internal-review console | Only authorized admins can perform actions; credential/entity status is accurately distinguished from external verification |
| 8. MedGemma and AI | Verify official model capabilities, central backend inference/orchestration, specialized tasks, provenance and evaluation | No MedGemma integration or agents; generic provider adapters exist | Real selected model is configured and capability-tested; privacy guard, safety tests, human review and evaluation documented |
| 9. 3D medical experience | Accessible body/organ exploration and consultation scene using licensed, appropriate assets | Avatar scene and limited body/anatomy view exist | Asset rights and provenance checked; responsive lazy loading, performance budget, captions and 2D alternative tested |
| 10. Testing | Backend/API role and workflow coverage, Playwright, mobile, accessibility and visual/regression coverage | 93 backend tests, typecheck, and focused role-route E2E pass | Every implemented workflow has repeatable tests; PostgreSQL/Docker and production-path checks documented |
| 11. Optimization and readiness | Performance, privacy/security review, accessibility, migration/deployment runbooks, retention and monitoring | Not complete | No critical regression; deployment checklist, operational limitations and required clinical/legal approvals explicit |

## Priority decisions

1. **Phase 1 is complete:** preserve the current evidence and use it to guide role-auth and design work.
2. **Current focus:** complete role-specific onboarding and enforce authorization in APIs before adding clinical or pharmacy data operations.
3. **Do not activate:** real-patient use, AI diagnosis/prescribing, unverified clinician/pharmacy claims, live inventory, or legal signatures.
4. **Defer until governance and a partner exist:** SMART-on-FHIR launch, live appointment booking, pharmacy inventory feeds, delivery, and provider messaging integrations.
5. **Require explicit asset and service review:** new avatar/anatomy datasets, hosted voice, paid services, or external model hosting.
6. **Reference image:** no image was included with the attached prompt. Use the written visual direction provisionally; perform reference-specific comparison only after the image is supplied.

## Progress record

- **Phase 1 — Audit and research:** complete. `CURRENT_SYSTEM_AUDIT.md`, `EXISTING_FEATURES.md`, `DESIGN_GAP_ANALYSIS.md`, `PROPOSED_ARCHITECTURE.md`, `TECHNICAL_AUDIT.md`, `MCP_RESEARCH.md`, and `GITHUB_REPOSITORY_RESEARCH.md` document evidence, official sources, integration fit, and unknowns.
- **Phase 2 — Design system:** partial foundation exists (navy/blue/cyan tokens, controls, shell styling, landing avatar surface); full role-specific redesign and visual/accessibility audit remain.
- **Phase 3 — Role authentication:** patient, clinician-applicant, and pharmacy-applicant entry points exist. Pharmacy applicants receive a status-only workspace. Clinician applicants receive a pending internal-review record, can view their status, and can resubmit after rejection, information request, or suspension; pending/suspended accounts cannot use clinical review APIs or be selected for report sharing. Internal approval is not external identity or credential verification. Pharmacy operations and external verification remain absent.
- **Phase 4 — Patient workspace:** existing consent-aware patient workflows remain available. Secure messaging is text-only and requires an active patient-granted clinician relationship; no attachments, response SLA, external delivery, or emergency monitoring.
- **Phase 5 — Clinician workspace:** `/doctor-portal` embeds the 3D clinic/avatar scene and displays active patient-authorized summary grants only after internal approval. Explicitly shared report review and narrow summary grants exist; a longitudinal workspace, clinical notes, appointment workflow, and follow-up tasks remain future work.
- **Phase 6 — Pharmacy workspace:** `/pharmacy-portal` lists only linked organizations and internal review state. It exposes no patient, prescription, order, or inventory data; there is no pharmacist staff model or operational pharmacy function.
- **Phase 7 — Administration:** the admin console can list clinician applicants and approve, reject, request information, or suspend them; applicant names and emails are shown for internal review. User, audit, and organization review surfaces remain partial. This workflow is not external credential/entity verification; security operations remain future work.
- **Phase 8 — MedGemma and AI:** no MedGemma model/runtime or specialized-agent orchestration is configured. Existing provider adapters remain distinct from MedGemma.
- **Phase 9 — 3D medical experience:** avatar scene and limited body/anatomy view exist; comprehensive, clinically reviewed anatomy assets and image-analysis workflow are absent.
- **Phase 10 — Testing:** the last full backend run had **93 passed**; the current clinician-review API regression passed, frontend typecheck passed, and the current role-route Playwright suite has **10 passed** (including admin decision, suspension, and applicant resubmission). Earlier production/CSP test results predate the latest role changes; PostgreSQL/Docker remains unverified.
- **Phase 11 — Optimization and readiness:** incomplete. Keep synthetic-only; no clinical, regulatory, PostgreSQL deployment, or production-readiness claim is made.
- Officially sourced limitations and outstanding legal questions are tracked in [CURRENT_SYSTEM_AUDIT.md](CURRENT_SYSTEM_AUDIT.md); no regulatory compliance is claimed.
