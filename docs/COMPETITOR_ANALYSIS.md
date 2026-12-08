# Competitor Analysis

_Pass: 2026-12-07. Facts with a link were checked in this pass. Facts marked **[unverified]** come from prior knowledge and should be re-checked before external use._

## Landscape

| Product | Model | Strengths | Weaknesses / gaps | Lesson for MEDVERSE |
|---|---|---|---|---|
| **Ada Health** (DE) | Symptom assessment app; enterprise "Ada Assess" | CE Class IIa under EU MDR ([Ada](https://about.ada.com/?p=10932)); strong adaptive questioning; many languages **[unverified count]** | Text-only, clinical-form UX; no voice and no human handoff in the consumer app **[unverified]** | Adaptive interview is table stakes. Regulatory certification is a moat and a cost |
| **Buoy Health** (US) | Symptom checker + care navigation for employers/payers | Navigation to the right care level | Little reliable 2026 news; workforce claims conflict ([Dealroom](https://dealroom.co/companies/buoy-health/)) | Care navigation (where to go) matters more than diagnosis |
| **K Health** (US) | AI-assisted virtual primary care | Health-system partnerships in 2026: Northwell, Penn Medicine, Hartford HealthCare, UVA, Atlantic Health ([Orrick](https://www.orrick.com/en/News/2026/08/K-Health-Launches-Access-to-Care-AI-Platform-with-Atlantic-Health), [HLTH](https://hlth.com/insights/news/k-health-and-hartford-healthcare-expand-partnership-to-add-endocrinology-services)) | US-only; subscription | **AI intake → human clinician** is the winning pattern. Our clinical-review portal follows it |
| **Isabel Healthcare** (UK) | Differential-diagnosis support for clinicians, plus a patient checker **[unverified current offer]** | Clinician-grade DDx lists | Dated UI | Professional-facing output needs a different register from patient output: we generate both |
| **Doctolib** (FR/DE/IT) | Booking, teleconsultation, practice software | AI phone assistant; ambient consultation-notes assistant with explicit patient consent, €79/month after trial ([JDN](https://www.journaldunet.com/intelligence-artificielle/1535811-les-dessous-de-l-assistant-ia-de-consultation-de-doctolib/), [Clubic](https://www.clubic.com/actualite-589885-fini-les-appels-sans-reponse-chez-le-medecin-grace-a-l-assistant-intelligent-de-doctolib.html)); patient-facing assistant announced for 2026 | Utilitarian UI | **Explicit consent before AI listens** is the market norm in France. Appointment prep is a natural bridge |
| **Medadom** (FR) | Teleconsultation app and kiosks | Volume (~200k teleconsultations/month claimed, undated AFP) ([Medadom blog](https://info.medadom.com/blog/comparatif-plateformes-teleconsultation)) | Kiosk economics under strain: competitor Tessan entered receivership in June 2026 ([Le Quotidien du Médecin](https://www.lequotidiendumedecin.fr/sante-societe/e-sante)) | Physical-presence metaphors ("cabine") work for trust. Our "virtual clinic" reuses that metaphor digitally |
| **HealthTap** (US) | Virtual primary care, doctor Q&A **[unverified current model]** | Large Q&A corpus | Generic UI | Q&A content must be sourced and attributed |

## Patterns worth adopting
1. **Adaptive questioning** driven by the complaint (Ada).
2. **Care-level outcome** instead of a diagnosis (Buoy/Ada): *emergency now / urgent today / see a doctor soon / self-care with monitoring*.
3. **Human-in-the-loop** clinical validation (K Health).
4. **Explicit consent screens** for AI listening (Doctolib).
5. **Report a patient can carry** to any clinician (PDF).

## Gaps no competitor fills well (our differentiation)
1. **Embodied, voice-first intake** with a believable avatar, for low-literacy and elderly users. It must work in **Tunisian Derja, Arabic, French and English**.
2. **Patient-held longitudinal record** combining consultations, lab PDFs, voice journal and medications in one timeline.
3. **Transparent provenance**: every statement labelled (reported / extracted / hypothesis / validated).
4. **Local-first AI**: it runs on-premise for a clinic or a sovereign host. That matters under Tunisian and EU data rules.

## Immersive web references (design study)
- Award-level WebGL storytelling uses **one continuous scene** with camera choreography instead of page reloads. It uses restrained palettes, typographic hierarchy and real lighting (env maps, soft shadows), not glows.
- What we take from it: one persistent canvas for the clinic (reception → consultation), cinematic camera transitions, editorial type, and a **reduced-motion and 2D fallback** at every step.
- What we avoid: scroll-jacking on medical tasks, decorative particles, unreadable contrast over 3D.
