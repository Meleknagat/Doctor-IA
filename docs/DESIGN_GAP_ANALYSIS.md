# MEDVERSE design gap analysis

**Snapshot:** 2026-12-08  
**Target:** A connected, premium, role-specific healthcare product, while preserving the working prototype and its explicit synthetic-data/clinical-safety boundaries.

## Product and workflow gaps

| Priority | Gap | User impact | Design/engineering response |
|---|---|---|---|
| P0 | Clinician role is not credential-verified and no organization tenancy exists | A role label alone is insufficient to establish a professional relationship | Add verified practitioner and organization records, verification status/history, and backend-enforced organization membership |
| P0 | Access is report-share-centric, not a patient-authorized care relationship | Clinicians cannot safely work from a longitudinal, consented patient record | Add scoped, revocable relationship grants and test ownership, role, organization, consent and revocation at API level |
| P0 | No pharmacist/pharmacy domain | Patient requests, prescriptions and dispensing have no safe operational workflow | Define pharmacy verification, prescription review and manual status transitions before any inventory claims |
| P0 | Safety rules are an unvalidated draft | Users may over-trust the triage UI | Keep human-review disclaimers, provenance and deterministic emergency logic; require clinical governance before real-patient use |
| P1 | Doctor-facing review is narrower than a clinical workspace | Reviewers have no authorized longitudinal context or task management | Build a dedicated clinician information architecture around shared records, review queues, notes and follow-up tasks |
| P1 | Personal appointment planner is not a booking system | No provider availability, confirmations, or external scheduling | Label the current planner accurately; only add booking when there is an actual provider/availability source |
| P1 | Notifications are in-app only | Users may incorrectly expect urgent or time-sensitive delivery | Keep urgency boundaries visible; add delivery channels only with opt-in, delivery/audit semantics and operational monitoring |
| P2 | No external FHIR/SMART integration | Data cannot be exchanged with compatible EHRs | Add a versioned mapping/export adapter and conformance tests before claiming compatibility |
| P2 | No OCR or broad medication knowledge source | Scans and medication safety checks remain limited | Add local OCR with traceability; evaluate drug-data licensing and clinical governance before interaction alerts |

## Visual and interaction gaps

| Priority | Gap | Target direction |
|---|---|---|
| P1 | Current warm editorial palette does not match the requested premium blue identity | Establish accessible navy/blue/cyan tokens, restrained light surfaces, meaningful status colors, and contrast checks |
| P1 | Patient hub and professional tools share product branding but need more distinct information architecture | Create separate patient, clinician, pharmacy and admin shells; reuse components, not identical dashboards |
| P1 | Critical clinical states rely on the current consultation layout | Keep emergency, urgent, processing, consent and validation states explicit and readable; do not encode status with color alone |
| P1 | Mobile layouts are mostly patient-oriented | Design role-specific mobile tasks rather than shrinking desktop tables |
| P2 | 3D can dominate attention and performance | Make the avatar optional, keep core content accessible without WebGL, use reduced-motion, and profile low-end hardware |
| P2 | Avatar lip sync is approximate and available voices vary by OS | Treat captions as first-class; test real device voices and clearly expose mute/listen/error state |

## 3D, medical content and asset gaps

- Current Rocketbox assets are documented as MIT-licensed, but their realism does not meet the requested target. Replacement assets require direct license, attribution, redistribution and commercial-use checks before integration.
- BodyParts3D/Anatomography and Z-Anatomy are research candidates, not approved assets. BodyParts3D's published terms use CC BY-SA 2.1 Japan and require attribution; its own notice warns that missing concepts and anatomical errors may remain. The Z-Anatomy repository identifies model data under CC BY-SA 4.0. Inspect source data, attribution, derived meshes and share-alike obligations; do not assume one license covers every bundled asset.
- A comprehensive organ system viewer requires clinical labels, anatomical review, interaction design, GPU/transfer budgets, and a keyboard/2D fallback. It should not be represented as diagnostic imaging.
- No generated or decorative anatomy should be passed off as medically accurate.

The research sources and unresolved legal questions are recorded in [CURRENT_SYSTEM_AUDIT.md](CURRENT_SYSTEM_AUDIT.md). The INPDP website was unavailable in the research pass, so this audit makes no claim about current Tunisian authorization requirements.

## Recommended sequencing

1. Put verified identity, explicit scoped access, migration support and authorization tests before expanding clinician/pharmacy data access.
2. Implement role-specific workflows using real persisted records and empty states, never invented metrics or inventory.
3. Apply the visual system to existing routes in coherent slices and validate accessibility/mobile after each slice.
4. Add interoperability and optional external integrations only after the internal data/permission model is stable.
5. Upgrade 3D assets only after licensing and runtime performance are independently verified.

## Non-negotiable safeguards

- Synthetic data only until formal clinical, privacy, security, hosting and regulatory assessments are complete.
- AI can prepare information but cannot issue prescriptions or replace a clinician's signed decision.
- Preserve the original AI report; store clinician corrections and decisions as separately attributed records.
- Backend authorization is authoritative. Hiding a route or button is not access control.
- Do not claim real-time availability, provider verification, FHIR conformance, regulatory compliance, or clinical accuracy without evidence.
