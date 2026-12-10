# MEDVERSE design gap analysis

**Snapshot:** 2026-12-08  
**Target:** A connected, premium, role-specific healthcare product, while preserving the working prototype and its explicit synthetic-data/clinical-safety boundaries.

## Product and workflow gaps

| Priority | Gap | User impact | Design/engineering response |
|---|---|---|---|
| P0 | Clinician role is not credential-verified and no organization tenancy exists | A role label alone is insufficient to establish a professional relationship | Add verified practitioner and organization records, verification status/history, and backend-enforced organization membership |
| P0 | Care relationships expose only a minimal profile summary; reports still require explicit shares | Clinicians do not have a general longitudinal patient record | Preserve scoped grants and report-share separation; expand only after clinical governance and tests for ownership, role, consent and revocation |
| P0 | Pharmacy identity is not externally verified; prescription lifecycle is a prototype | Users could mistake internal membership, recorded stock, or a status change for licensed fulfillment | Keep explicit patient authorization, pharmacy membership scoping and stock checks; require external verification and regulated workflow before real deployment |
| P0 | Safety rules are an unvalidated draft | Users may over-trust the triage UI | Keep human-review disclaimers, provenance and deterministic emergency logic; require clinical governance before real-patient use |
| P1 | Doctor-facing review is narrower than a clinical workspace | Reviewers have no authorized longitudinal context or task management | Build a dedicated clinician information architecture around shared records, review queues, notes and follow-up tasks |
| P1 | Personal appointment planner is not a booking system | No provider availability, confirmations, or external scheduling | Label the current planner accurately; only add booking when there is an actual provider/availability source |
| P1 | Notifications are in-app only | Users may incorrectly expect urgent or time-sensitive delivery | Keep urgency boundaries visible; add delivery channels only with opt-in, delivery/audit semantics and operational monitoring |
| P2 | FHIR conformance and SMART integration are absent | The experimental R4 portability export is not validated for a partner EHR | Select an implementation guide, add conformance checks, then design SMART authorization with a partner |
| P2 | No OCR or broad medication knowledge source | Scans and medication safety checks remain limited | Add local OCR with traceability; evaluate drug-data licensing and clinical governance before interaction alerts |

## Visual and interaction gaps

| Priority | Gap | Target direction |
|---|---|---|
| P1 | Patient and professional surfaces still need a full page-by-page visual hierarchy and contrast audit | Complete accessible navy/blue/cyan layouts, bright surfaces, meaningful status colors, and responsive role-specific priorities |
| P1 | Patient hub and professional tools share product branding but need more distinct information architecture | Create separate patient, clinician, pharmacy and admin shells; reuse components, not identical dashboards |
| P1 | Critical clinical states rely on the current consultation layout | Keep emergency, urgent, processing, consent and validation states explicit and readable; do not encode status with color alone |
| P1 | Mobile layouts are mostly patient-oriented | Design role-specific mobile tasks rather than shrinking desktop tables |
| P2 | 3D can dominate attention and performance | Make the avatar optional, keep core content accessible without WebGL, use reduced-motion, and profile low-end hardware |
| P2 | Avatar lip sync is approximate and available voices vary by OS | Treat captions as first-class; test real device voices and clearly expose mute/listen/error state |

## 3D, medical content and asset gaps

- The MIT Rocketbox personas remain clothed avatars, not anatomical models. A BodyParts3D 4.0 atlas derivative is now integrated with visible CC BY 4.0 attribution, a source manifest, and an accessible region picker; the 2D map remains available for low-bandwidth and non-WebGL use.
- The selected 600 BodyParts3D meshes provide skin, muscles, bones and major organs, but the source database warns that anatomical data may be incomplete or contain errors. The model has not undergone clinical review and must not be represented as diagnostic imaging. The archive license is CC BY 4.0; the separate legacy BodyParts3D/Anatomography site lists CC BY-SA 2.1 Japan. Z-Anatomy is not bundled.
- Clinical labeling and review, device-specific performance validation, and additional keyboard/2D usability testing remain necessary before making clinical-accuracy claims.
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
