# MEDVERSE implementation roadmap

**Status:** Phased plan derived from the product brief and current-system audit.  
**Operating rule:** Keep the working synthetic patient workflow available throughout. Each phase has a testable exit condition; unsafe clinical or legal actions remain blocked pending the required human and regulatory approvals.

| Phase | Work | Exit criteria |
|---|---|---|
| 1. Audit and evidence | Map current routes, models, APIs, tests, safety boundaries, assets and unverified assumptions; verify primary standards sources | Audit, feature inventory, gap analysis, architecture and roadmap documents agree with the code and label uncertainties |
| 2. Data foundation | Add schema migrations, organizations, professional verification metadata, patient-provider relationship grants and authorization policies | Tested upgrade paths and a non-destructive rollback strategy; role/tenant/ownership/revocation negative tests; no route grants access from frontend checks alone |
| 3. Design system | Evolve tokens toward premium navy/blue/cyan; define patient, clinician and pharmacy layout patterns; preserve readable safety states | Responsive snapshots and automated accessibility/contrast checks; existing patient routes remain functional |
| 4. Clinician workspace | Build real patient directory from authorized relationships, clinical workspace, report review history, notes and follow-up tasks | End-to-end test of a verified clinician reviewing only a consented/shared patient record; attribution and original AI report preserved |
| 5. Patient care coordination | Connect appointments, reports, documents and follow-up to authorized care relationships; improve patient timeline and communication status | Patient can grant/revoke access; clinician and patient see correctly scoped, attributed records; no fabricated statistics |
| 6. Pharmacy foundation | Verify pharmacy organizations/staff; define prescription review and order lifecycle; start with manual availability/status only | State-transition and access-control tests; AI cannot create an authorized prescription; no false inventory claims |
| 7. Secure communication | Add patient/provider/pharmacy conversations, attachment permissions, read/delivery status and notification outbox | Tenant/relationship tests, revocation tests, audit coverage, and explicit non-emergency response expectations |
| 8. AI governance and interoperability | Preserve deterministic safety; version AI outputs/providers; map selected data to a chosen FHIR release; implement SMART only for a real partner | Safety regression suite; resource validation/conformance tests; privacy disclosure and human review status visible |
| 9. 3D, anatomy and voice quality | License-check candidate assets, replace only with verified models; improve anatomy layers and oral transport; retain 2D/caption fallbacks | Asset provenance documented; device/performance and real-microphone tests; voice consent and stop/interruption paths tested |
| 10. Quality and deployment | PostgreSQL integration, security review, accessibility/mobile QA, observability, backups/retention, deployment docs | Production-readiness checklist completed; external integrations and regulatory status described accurately |

## Priority decisions

1. **Do first:** migrations and verified professional/organization access boundaries. This enables future clinician and pharmacy work without creating cross-patient exposure.
2. **Do in parallel after the foundation:** role-specific navigation and visual system, using existing design components and test coverage.
3. **Do not activate yet:** real-patient use, AI diagnosis/prescribing, unverified clinician/pharmacy claims, live inventory, or legal signatures.
4. **Defer until a partner exists:** SMART-on-FHIR launch, live appointment booking, pharmacy inventory feeds, delivery, and provider messaging integrations.
5. **Require explicit asset approval:** any new avatar/anatomy dataset, hosted voice provider, or paid service.

## Progress record

- Phase 1 documents created in this iteration: `CURRENT_SYSTEM_AUDIT.md`, `EXISTING_FEATURES.md`, `DESIGN_GAP_ANALYSIS.md`, `PROPOSED_ARCHITECTURE.md`, and this roadmap.
- Phase 2 is in progress: clinician self-status, resubmission, admin review and suspension endpoints record workflow metadata. This is not external credential verification and does not authorize prescribing. Alembic revisions cover the pre-verification baseline, clinician-review table, care relationships, clinic/pharmacy request metadata, and patient-initiated secure messaging (head `0005_secure_messaging`). The patient/clinician care-team UI supports a narrow, revocable, summary-only grant for the owner's self profile. Clinic/pharmacy organization requests now have requester and admin-review UI; review is internal only, and membership/approval grants no patient-data access. The API has an information-request status, but the UI does not offer that transition until a requester response workflow exists. External organization verification, staff authorization and broader relationship policies remain future work.
- Phase 3 is in progress: shared navy/blue/cyan tokens, controls, application-shell styling and the landing-page avatar surface were updated while preserving emergency/triage colors. TypeScript and focused mobile/accessibility/i18n Playwright checks passed.
- Phase 4 has its first clinician-dashboard slice: `/doctor-portal` now embeds the existing 3D clinic/avatar scene, displays the real count of active patient-authorized profile-summary grants only after internal clinician approval, and links to the existing care-team and report-review flows. It does not yet provide a patient directory, longitudinal workspace, clinical notes, or follow-up tasks; those remain phase work.
- Phase 6 has its first pharmacy UI slice: `/pharmacy-portal` lists only pharmacy organizations linked to the signed-in user and their internal review state. It is not a pharmacist role or staff authorization system and exposes no patient, prescription, order, or inventory data.
- Phase 7 has its first secure messaging slice: patient starts a text thread only after explicit notice acceptance, limited to an active care relationship and approved clinician. Messages are encrypted at rest; read/unread status is visible; clinician access ends immediately on consent revocation, with patient history retained read-only. There are no attachments, external channels, delivery guarantees, or emergency monitoring.
- Backend regression suite passed with 91 tests, including secure-message participant, encryption, consent, revocation and migration-path checks. `alembic heads` reports `0005_secure_messaging`; offline SQL generation succeeds, while PostgreSQL/Docker migration execution remains unverified.
- The production frontend build succeeded with 25 static pages after clinician, pharmacy and messaging updates. Earlier full standalone production/CSP Playwright suites passed with 31 tests before these UI additions; current route, organization and messaging flows passed 10/10 in both development and a corrected standalone production build configured for the isolated E2E API. The updated mobile route sweep passed 3/3. Frontend TypeScript checking passed. The production runner stages standalone static assets and starts the standalone server.
- Report-history access now requires an active share grant; a regression assertion confirms revocation removes that access.
- A focused synthetic voice end-to-end test previously passed 1/1. This is not a physical-microphone verification.
- External research sources and unverified legal questions are tracked in [CURRENT_SYSTEM_AUDIT.md](CURRENT_SYSTEM_AUDIT.md); no regulatory compliance is claimed.
