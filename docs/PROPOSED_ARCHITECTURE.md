# Proposed MEDVERSE architecture

**Status:** Proposed target architecture; not yet implemented.  
**Design principle:** Keep the existing modular monolith until domain boundaries and operational load justify splitting services. Introduce verified identities and authorization before broadening data access.

## 1. Logical domains

1. **Identity and consent:** users, authentication sessions, versioned consents, data export/deletion, and auditable access revocation.
2. **People and organizations:** patient profiles, verified practitioners, pharmacies, healthcare organizations, locations, staff membership and verification evidence metadata.
3. **Relationships and authorization:** explicit patient-practitioner relationships, patient-pharmacy order grants, care-team membership, scope, expiry and revocation.
4. **Patient record:** encounters/consultations, observations, documents, reports, medication statements, appointments, care plans and timeline.
5. **Clinical workflow:** AI drafts, clinician notes, review decisions, follow-up tasks, referrals and human-authored clinical documents.
6. **Pharmacy workflow:** product catalog, inventory observations, prescription verification, order states and actual dispense events.
7. **Communication:** patient/provider conversations, attachments, delivery/read state, linked record context, notification outbox and audit history.
8. **AI and knowledge:** deterministic safety, interview/extraction, RAG, provider adapters and provenance; AI-generated artifacts remain separate from clinician-authored facts.
9. **Interoperability:** versioned FHIR mapping/export and SMART integration adapters; no FHIR claim without conformance tests.

## 2. Authorization model

Every API read/write must resolve an authenticated actor, active organization context where applicable, target patient/profile, and the exact permitted relationship. Suggested policy:

- A patient may access their own profiles and grant/revoke scoped access.
- A clinician may access only records covered by a verified practitioner role and an active patient relationship/share grant.
- A pharmacy may access only the prescription/order details needed to fulfil an explicitly submitted request; it must not receive the patient's unrelated history.
- An administrator may verify identities and manage platform metadata, but should not gain message/clinical-content access by default.
- Revocation and expiry take effect on subsequent requests and are audited.

Frontend role gates are navigation aids only. Enforce all rules in backend dependencies/service methods and add negative authorization tests for every resource family.

## 3. Data and persistence

- Use SQLAlchemy domain models with explicit foreign keys, uniqueness and check constraints for state transitions.
- Introduce Alembic before changing deployed schemas; keep startup from silently treating `create_all` as a migration strategy.
- Continue SQLite for fast local tests; add PostgreSQL integration tests before relying on production-only behavior.
- Keep tenant/organization IDs in relevant records and index common scoped lookups.
- Encrypt sensitive free text and files, minimize PHI in logs, and retain append-only attribution for clinical decisions.
- Use a transactional outbox for notifications/integration events so DB commits and notifications cannot diverge.

## 4. Clinical artifact lifecycle

An AI report is an immutable-attribution draft with source/provenance and model/provider metadata. A clinician's corrections, review decisions, signature/authorization evidence, and later amendments are separate, versioned events. The user interface must make draft, reviewed, rejected, approved, and amended states explicit. Only verified, authorized professionals may create legally regulated clinical actions; prescriptions require a separately governed workflow.

## 5. Pharmacy order lifecycle

Proposed state machine (subject to pharmacist and legal review):

`submitted → under_review → confirmed | clarification_requested | rejected → ready_for_collection | delivery_pending → dispensed | cancelled`

Inventory availability is an observation with source and timestamp. Do not promise stock or permit substitution unless a pharmacist explicitly records the authorized decision. The system must prevent illegal transitions and audit the actor and reason.

## 6. Interoperability boundary

Keep the internal domain model independent of FHIR release-specific wire formats. Place mappings and validators in a versioned adapter:

| Internal concept | Candidate FHIR resource |
|---|---|
| Patient profile | Patient |
| Verified professional and role | Practitioner, PractitionerRole |
| Organization / pharmacy / clinic | Organization, Location, HealthcareService |
| Appointment / consultation | Appointment, Encounter |
| Patient-reported clinical fact / lab | Condition, Observation, DiagnosticReport |
| Report/document | DocumentReference, Composition where appropriate |
| Medication intent, self-reported use, dispensing | MedicationRequest, MedicationStatement, MedicationDispense |
| Follow-up / care plan | CarePlan, Task |
| Care-team membership | CareTeam |
| Secure communication | Communication |
| Consent and provenance/audit | Consent, Provenance, AuditEvent |

Resource choice, profiles, terminology bindings, version and jurisdiction must be decided per integration. Validate generated bundles/resources against the selected published FHIR release and partner implementation guide. SMART App Launch is a later OAuth-based authorization integration, not a substitute for MEDVERSE's own API authorization.

## 7. Voice and AI transport

Retain the provider interfaces for local STT, browser speech, LLM and TTS. The current utterance-based HTTP round trip can remain the offline-friendly baseline. A future low-latency transport may add WebRTC/LiveKit behind a `VoiceTransport` adapter, but must preserve consent, interrupt/stop behavior, transcript provenance, safety evaluation on every turn, and a text/caption fallback. Never stream PHI to a cloud voice provider without separate disclosure, lawful basis and contractual review.

## 8. UI architecture

- Use distinct patient, clinician, pharmacy and administration shells.
- Share low-level tokens, accessible controls, status components and record primitives.
- Represent authored-by, validation state, consent, source and timestamps in common data components.
- Keep 3D consultation as an optional presentation layer, not a required route to core health information.
- Keep the requested navy/blue visual identity subject to WCAG contrast and reduced-motion review.

## 9. Research references and unresolved questions

- [FHIR R5 published specification](https://hl7.org/fhir/summary.html) identifies R5 as the current published version, and [FHIR's license page](https://hl7.org/fhir/license.html) dedicates the specification to the public domain under CC0; HL7/FHIR marks remain protected. [SMART App Launch 2.2.0](https://hl7.org/fhir/smart-app-launch/) is based on FHIR R4. Select and test a version per integration.
- The [European Commission medical-device overview](https://health.ec.europa.eu/medical-devices-sector/overview_en) includes software apps among device examples. Its [MDCG guidance index](https://health.ec.europa.eu/medical-devices-sector/new-regulations/guidance-mdcg-endorsed-documents-and-other-guidance_en) labels guidance as non-binding and links current borderline/classification materials. Neither determines MEDVERSE's classification; intended-purpose/legal assessment is still required.
- [WHO digital health strategy page](https://www.who.int/health-topics/digital-health) describes the 2020–2027 strategy and its interoperability, equity and country-needs objectives.
- Candidate anatomy sources: [BodyParts3D license](https://lifesciencedb.jp/bp3d/info/license/index.html) (CC BY-SA 2.1 Japan, attribution required; dataset page warns of missing/error-prone anatomy) and [Z-Anatomy repository](https://github.com/LluisV/Z-Anatomy) (model content identified as CC BY-SA 4.0). These are not approved product assets; check every component, attribution and share-alike effect before integration.
- The [INPDP site](https://www.inpdp.tn/) was not reachable during this research pass. Tunisian legal duties and regulator procedures remain explicitly unresolved; consult local counsel and confirm directly with the regulator before processing real health data.
