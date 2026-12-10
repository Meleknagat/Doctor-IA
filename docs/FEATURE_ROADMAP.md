# Feature Roadmap

Legend: ✅ built and tested in this iteration · 🟡 built, partially tested or needs an optional dependency · 🔜 planned (architecture ready)

The status column is updated at the end of the build; see the QA report for evidence.

## Phase map

| Phase | Scope | Status |
|---|---|---|
| 1 Research & audit | Six research docs, empty-repo audit | ✅ |
| 2 Product design | Personas, journeys, design system | ✅ (`DESIGN_SYSTEM.md`) |
| 3 Foundation | FastAPI, SQLAlchemy, auth, RBAC, consent, Next.js shell | see QA report |
| 4 Immersive | Clinic scene, Rocketbox clinician, state machine, body map, anatomy | see QA report |
| 5 Voice | Mic, VAD, STT/TTS providers, barge-in, fallbacks | see QA report |
| 6 Medical AI | Clinical frame, extraction, planner, safety rules, RAG | see QA report |
| 7 Patient hub | Reports/PDF, documents/labs, timeline, meds, appointments, insights, journal, family | see QA report |
| 8 Professional | Doctor portal, clinical review, handoff, audit | see QA report |
| 9 Quality | Pytest, Playwright, browser QA, a11y, responsive | see QA report |
| 10 Deployment | Docker Compose, env example, docs | see QA report |

The clinic/pharmacy request foundation is now present: users can request an organization and admins can record an internal review decision. This does not verify legal entities, add a pharmacist role, or grant patient-data access. Organization staff authorization and any pharmacy workflow remain future work.

The clinician dashboard now includes the existing 3D clinic scene and a count of active patient-authorized profile summaries. A pharmacy workspace displays a linked organization's internal review state only. Patient-initiated, consented text messaging with clinicians is also available; it is encrypted at rest and clinician access ends on consent revocation. These are bounded first slices, not a fully verified clinician/pharmacy network or emergency service.

## Next iterations (post-prototype)

1. **Clinical governance:** a clinician panel reviews and signs every rule in `safety/rules.py`, with versioned protocol releases and a vignette-based validation set (target: 100% sensitivity on emergency vignettes).
2. **LiveKit transport:** self-hosted LiveKit SFU plus an Agents worker reusing the same STT, interview and TTS providers. Streaming TTS with phoneme timestamps for exact visemes.
3. **Derja ASR:** evaluate Apache-2.0 Derja Whisper fine-tunes on a consented local test set; add Arabizi normalisation telemetry (counts only).
4. **NHS content connector** (OGL v3) and a MedlinePlus full XML import with nightly version diffing.
5. **FHIR conformance and interoperability:** validate the experimental patient-owned FHIR R4 collection export against an explicitly selected implementation guide; SMART-on-FHIR handoff remains future work.
6. **Neural talking head** behind the `AvatarRenderer` interface, using a commercially licensed model only.
7. **OCR** via Tesseract container; table-aware lab extraction.
8. **Push reminders** (Web Push with VAPID) instead of in-app only.
9. **Regulatory:** QMS (ISO 13485), IEC 62304 software lifecycle, ISO 14971 risk file, conformity assessment.
