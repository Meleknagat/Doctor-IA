# Known limitations

What MEDVERSE does **not** do yet, or what has not been verified. Read this before demoing it or building on it.
Where something was tested, the QA report ([QA_REPORT.md](QA_REPORT.md)) says how.

## Medical and regulatory

- **Not a medical device.** It has not been assessed under the EU MDR, by the FDA or under Tunisian regulation. Do not use it with real patients. Leave `DATA_MODE=synthetic` (the default).
- **The safety rule set is a draft.**
  - Protocol `2026.12-draft.1` has 33 deterministic rules (19 emergency, 12 urgent, 2 soon) and is flagged `clinically_reviewed: false` in the API and the UI.
  - The rules were written from public triage guidance. No clinician has validated them, measured their sensitivity, or tested them on real presentations.
  - Plan for clinical sign-off and a test set of case vignettes before any pilot.
- **Hypotheses are not diagnoses.** The interview lists "possibilities a clinician may consider", always labelled as such. Their ranking is rule-based, not a validated differential-diagnosis model.
- **Emergency numbers.**
  - Only two directories are verified: Tunisia (190, 198, 197, 193) and France (15, 112, 114, 3114, 18), both checked on 2026-12-07 with source links.
  - Every other region falls back to 112, which is not valid everywhere.
- **Medical content.** The knowledge base holds 40 MedlinePlus health-topic summaries in English, which are public domain and attributed. There is no French or Arabic patient-education corpus yet. French and Arabic answers link to these English sources.
- **Clinician accounts** get their role from an admin. The clinician verification workflow records an internal admin review only; it is **not external credential verification**.
- **Clinician relationships** are a narrow, patient-consented slice: the account owner may grant an active clinician whose account has internal admin approval access to a minimal summary of the owner's self profile. That approval is not external credential verification. Only the fixed `profile_summary` scope exists. The `/care-team` frontend supports patient grants/revocation and lets clinicians view active grants through the existing profile-summary response. The clinician grant-list endpoint returns the granted profile's display name and grant metadata only. Dependent/minor profiles are excluded until guardian authorization is designed. This grant does not expose reports, transcripts, documents, medications, appointments, or journal data; existing per-report sharing remains separate and unchanged. The care-team flow has focused Playwright coverage.
- **Clinician dashboard** has a 3D clinic/avatar visual, a patient directory limited to accepted summary relationships or explicitly shared reports, a report review workflow, and prescription creation for patients with an active care relationship. It is not a full longitudinal EHR; clinical notes and follow-up tasks are not implemented.
- **Appointment handoffs** are patient-entered plans, not provider availability, accepted appointments, or bookings. An internally approved clinician can see only the limited title/date/name for a planned appointment explicitly handed off by an active patient account to that clinician. Notes and reports are not included in this listing; a report still requires its separate explicit share. Dependent-profile appointments are not exposed through clinician handoffs.
- **Secure messaging** is text-only and asynchronous between a patient and a clinician with active patient-granted care consent. The patient must explicitly accept the first-message notice. Revocation blocks clinician listing, reading and sending immediately; the patient can retain and read the conversation history. There are no attachments, external notifications, delivery-time guarantees, or continuous monitoring; it is not an emergency service. No dedicated privacy/retention policy for health messages has yet been legally assessed.
- **Clinic/pharmacy organizations** are user-requested; clinic organizations use internal review, while pharmacy access is available to pharmacy-role members unless the organization is rejected or suspended. Names, organization state, and pharmacy staff are not externally verified. Pharmacy members can manage manually entered stock and process prescriptions only after the patient explicitly authorizes an order from an approved clinician with an active care relationship. Dispensing checks recorded non-expired stock, decrements inventory, records a movement, and creates a medication record; this is not a verified supply chain or proof of physical availability. Secure prescription messages are text-only, encrypted at rest, and limited to the patient, prescriber, and pharmacy members. There is no external pharmacist verification, staff management, delivery workflow, emergency monitoring, or guaranteed response time.
- **Prescriptions are not e-prescriptions.** The workflow is a prototype: it does not integrate with regulated e-prescribing networks, validate drug interactions or dosage safety, establish pharmacist licensure, or confirm physical handover to the patient. Clinical review remains the prescribing clinician's responsibility.

## Voice and avatar

- **Speech-to-text.**
  - The default local engine is Whisper `base` (ONNX, run by onnx-asr on onnxruntime, on CPU). It was verified on French speech: a synthetic Windows voice, end to end through a fake microphone.
  - Accuracy on English and Arabic, on real voices and in noisy rooms has not been measured.
  - **Tunisian Derja** is decoded with Whisper's Arabic token. Derja recognition is expected to be weak; a Derja fine-tune can be plugged in through `STT_MODEL`.
  - The assistant answers Derja in Modern Standard Arabic.
- **faster-whisper does not load on the development machine.** Windows Smart App Control blocks its CTranslate2 DLL (WinError 4551). That is why `onnx_whisper` is the default. The faster-whisper adapter is kept for GPU hosts and is untested here.
- **Browser speech recognition (Web Speech API)** is opt-in through its own consent, because the browser vendor may process the audio. It was not tested: the development browser pane blocks the microphone, and the e2e suite tests the server path.
- **No real microphone was tested.** Voice input was verified with Chromium's fake audio device fed a WAV file. VAD thresholds and barge-in have not been tuned on real hardware or with speakers (echo).
- **Text-to-speech.**
  - No server TTS is configured. The Kokoro and Piper HTTP adapters exist but were not run.
  - The avatar speaks with the operating system's voices through `speechSynthesis`. On the development machine only French voices exist, so English and Arabic replies fall back to **silent lip sync with captions**.
  - Install Windows English and Arabic speech packs, or configure a TTS server, for audible EN/AR replies.
- **Lip sync** is timed from the text: visemes are estimated from letters and re-anchored on `speechSynthesis` word-boundary events. With server TTS audio it is amplitude-driven. It is not phoneme-aligned audio analysis, so expect approximate mouth shapes.
- **Avatar animation** is procedural: breathing, sway, gaze, saccades, blinks, nods, a few gestures and expression blends. There is no motion capture and no finger articulation. The three personas share one rig family (Microsoft Rocketbox).

## Platform

- **Docker files are written but not built or run here.** The Docker daemon was not running on the development machine, and pulling base images is left to the operator. `compose.yaml`, both Dockerfiles and `.env.example` still need a first `docker compose up --build`.
- **PostgreSQL is untested.**
  - All automated tests run on SQLite. The Postgres driver and pgvector image are configured, but no test has run against Postgres.
  - Knowledge search ranks chunks in-process (cosine + BM25 over all rows), which suits a few hundred chunks.
  - `backend/scripts/pgvector.sql` prepares a `vector(512)` column and an HNSW index, but the SQL-side query is not wired in.
- **Database migration rollout is not production-verified.** Alembic revisions add clinician review, care relationships, organization requests, secure messaging, pharmacy inventory, encrypted review messages, GastroAI conversations and shares, and patient-authorized prescriptions (head `0012_prescriptions`). Local SQLite migration tests pass. PostgreSQL/Docker execution remains untested; an existing unversioned database must be backed up and its schema checked before stamping the baseline. Only local development and tests use startup `create_all`.
- **The optional LLM phrasing layer** was tested only with `LLM_PROVIDER=none`, the deterministic templates used in every test. The Ollama, OpenAI-compatible and Gemini adapters are untested against live servers.
- **GastroAI** was exercised with a synthetic prompt against the local Ollama model and SSH tunnel on 2026-12-10. The tunnel must remain open for local use. A deployed backend cannot use the developer's `localhost` tunnel; configure a private/TLS-protected model route before deployment. In real-data mode, remote model hosts are blocked unless `EXTERNAL_LLM_PHI_ALLOWED=true`.
- **GastroAI medical boundaries.** The interface warns that it is not a clinician. Deterministic warning rules can stop the model on urgent/emergency findings, but the project's safety protocol is a draft and has not been clinically reviewed. Do not treat this feature as diagnostic or treatment advice.
- **MedGemma** has an optional text-only adapter for an OpenAI-compatible serving endpoint such as LiteRT-LM. Its weights are gated by HAI-DEF terms, are not downloaded or configured here, and require a compatible local runtime. This computer has an RTX 2050 with about 4 GB reported VRAM; Google lists 24 GB+ GPU memory for E4B at 16-bit and 12 GB+ device memory for its 4-bit LiteRT build. No local inference was run. Model capability support in upstream documentation is not clinical validation; images/audio, agent tool execution, and production use remain disabled/unverified.
  - External providers are blocked for real data unless `EXTERNAL_LLM_PHI_ALLOWED=true`.
- **There is no OCR.** Scanned PDFs and photos are stored encrypted and marked `ocr_required`; their text is not extracted.
  - Lab extraction is pattern-based. It covers 20 common analytes in French and English report layouts.
  - It does not convert units (for example g/L to mmol/L) across reports.
- **Reminders and appointments are in-app only.**
  - Medication reminders and notifications are not sent by push, e-mail or SMS.
  - Appointments are a personal planner, with no booking or calendar sync.
- **Account deletion.** Accounts are disabled immediately and hard-deleted after a 7-day grace period by `app/retention.py`.
  - The purge runs when the API starts, or as `python -m app.retention`. Compose has no daily scheduler, so add a cron job in production.
  - Clinicians who signed reviews are anonymised rather than deleted.

## Security

- Technical HTTP logs record request IDs, route templates, methods, status codes and timings; a regression test confirms consultation text is not logged. Audit metadata is restricted to enumerated values, counts and identifiers, with a regression test for free-text and medical-token rejection. These tests cover the exercised API and audit paths; they are not a formal review of every dependency or deployment log sink.
- There is no multi-factor authentication or password reset by e-mail.
- Rate limiting is in-memory per API process, so it resets on restart and is not shared between replicas. Use Redis or a gateway for multi-instance deployments.
- The audit log is append-only at the API level but not tamper-evident: it has no hash chain or external sink. Reports do carry a SHA-256 integrity hash.
- The web app's Content-Security-Policy allows `'unsafe-inline'` scripts and styles, which Next's bootstrap needs without nonces. It applies to production builds only.
- The session cookie is `Secure` only when `COOKIE_SECURE=true`. Set it behind HTTPS.

## Quality and coverage

- **Browsers.** End-to-end tests run on Chromium (Microsoft Edge). Firefox and Safari are untested, and Safari's `speechSynthesis` and AudioWorklet behaviour differs.
- **Mobile** was tested by emulation (Pixel 7 viewport and user agent), not on physical phones. 3D performance on low-end phones was not measured. The automatic quality tier and the 2D voice-presence fallback exist for that case.
- **Translations.** The Arabic and French UI strings were written without review by native-speaker medical translators.
- **Accessibility** was checked automatically (named controls, keyboard body map, RTL, reduced motion, dialogs). There has been no audit with screen-reader users.
