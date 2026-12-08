# QA report

Date: 2026-12-08 · Build: development checkout on `feat/medverse-2027-foundation` · Tester: automated suites plus manual checks in the in-app browser.

## Summary

| Suite | Scope | Result |
|---|---|---|
| Backend unit + API (`pytest`) | Safety rules (FR/EN/AR/Derja phrasing, negation, halting), interview engine, RAG attribution, patient/clinician/pharmacy/admin permissions, pending clinician approval gates, report share/review/revoke, care relationships, clinician appointment handoff scoping, organization review and no-data-access boundaries, secure messaging, migrations, document parsing and encryption at rest, export/delete, retention purge, voice consent gate, WAV decoding, **real Whisper transcription of a French clip** | **94 / 94 pass (current)** |
| TypeScript (`npm run typecheck`) | Whole frontend, including clinician applicant registration/resubmission, admin clinician-review decisions, approval-gated routes, clinician and pharmacy dashboards, messaging, care-team filtering, and organization request/review UI | clean (current) |
| Production build (`next build`) | Current build; 25 static pages, including `/organizations`, `/doctor-portal`, `/pharmacy-portal`, and `/messages` | **Succeeds** |
| Browser e2e, dev server (`npx playwright test`) | Earlier full 31-test suite on the version before recent dashboard/messaging additions | **31 / 31 pass** |
| Browser e2e, production build with CSP (`E2E_PROD=1`) | Earlier full 31-test suite before recent dashboard/messaging additions | **31 / 31 pass**; current full production browser rerun not done |
| Focused routes, organizations, and messaging (`npx playwright test e2e/routes.spec.ts e2e/organizations.spec.ts e2e/messages.spec.ts`) | Earlier clinician cockpit/3D stage, pharmacy workspace, organization request/review, secure patient-clinician message exchange, consent notice and revocation | **10 / 10 pass** |
| Focused routes, organizations, and messaging, production build with CSP (`E2E_PROD=1`, `NEXT_DIST_DIR=.next-prod`) | Same focused browser flows against the standalone production build configured to proxy to the isolated E2E API | **10 / 10 pass** |
| Mobile route sweep (`npx playwright test e2e/mobile.spec.ts`) | 15 patient routes and 3 public pages on Pixel 7 emulation, including `/messages` and `/pharmacy-portal` | **3 / 3 pass** |
| Current role routes (`npx playwright test e2e/routes.spec.ts`) | Patient and clinician route access, pharmacy and clinician-applicant signup, admin review/approval/suspension, and applicant resubmission | **10 / 10 pass** |
| Current pharmacy/clinician focused browser selection | Patient denial, pharmacy registration, pending clinician redirect/lock, and mobile pharmacy layout | **4 / 4 pass** |
| Clinician review API (`pytest -q tests/test_api.py::test_clinician_verification_is_admin_managed_and_audited`) | Admin list exposes applicant name/email and current internal-review status | **1 / 1 pass** |
| Shell, accessibility/i18n and mobile routes (`npx playwright test e2e/a11y-i18n.spec.ts e2e/routes.spec.ts e2e/mobile.spec.ts`) | Dark role navigation, localized navigation, RTL, reduced motion, mobile route sweep and role-route regression | **19 / 19 pass** |
| Consent-scoped clinician directory (`npx playwright test e2e/care-team.spec.ts`) | Patient grant, clinician dashboard name/link, minimal summary, and immediate revocation | **1 / 1 pass** |
| Clinician appointments and role routes (`npx playwright test e2e/routes.spec.ts e2e/care-team.spec.ts`) | Admin/role routes plus patient-directed appointment display and summary-grant boundaries | **11 / 11 pass** |

Not run for the current phased changes: Docker build, PostgreSQL, Firefox/Safari, physical phones, a real microphone, screen readers (see [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)).

## What the browser suite covers (`frontend/e2e/`)

Each test fails on any uncaught page error, console error, or failed request (4xx/5xx other than the expected 401 before sign-in). Route sweeps also fail on any visible control without an accessible name.

| Area | Test | Checks |
|---|---|---|
| Routes | `routes.spec` | Public pages signed out (`/`, `/auth`, `/emergency`); signed-out redirect to sign-in; patient routes; clinician routes including the 3D cockpit and patient-authorized summary panel; pending clinician is routed to a limited status workspace and refused clinical APIs; pharmacy and clinician-applicant registration; admin console with each of its 6 tabs and clinician approval/suspension; suspended clinician resubmits and remains locked pending review; patient-to-clinical route denial; patient registration with consent onboarding |
| Landing avatar | `consultation.spec` | 3D clinic renders; "Écouter Nour" drives the avatar to SPEAKING with non-zero viseme weights |
| Consultation | `consultation.spec` | Persona + language → cinematic transition → spoken opener with the not-a-doctor disclosure → text turns → PROCESSING/SPEAKING states → finish → assessment with MedlinePlus attribution → report → PDF download → share with the demo clinician → clinician must comment before approving → approval visible to patient → revoke removes clinician access (404) |
| Safety | `consultation.spec` | French red-flag sentence → full-screen takeover; Escape does not dismiss; `tel:190`; acknowledgement; consultation halted; report still possible |
| Symptom checker / body map | `consultation.spec` | Questionnaire opens a compact interview showing the patient's complaint; 2D region → consultation about it; 3D anatomy viewer renders |
| Records | `records.spec` | Medication with allergy-class warning, dose logged, stop/resume, delete with confirmation; appointment planned and shown on dashboard; timeline entry; lab PDF upload → values extracted with page:line provenance, localised names, "below range" flag, download, delete; journal entry; family profile requires guardian attestation; JSON export; account deletion requires typing DELETE and signs out |
| Accessibility / i18n | `a11y-i18n.spec` | Arabic: `dir=rtl`, `lang=ar`, sidebar mirrored, Arabic consultation; shell language switch to English; low-bandwidth → 2D voice presence instead of WebGL and consultation still works; reduced-motion setting; keyboard-operable body map |
| Mobile (Pixel 7 emulation) | `mobile.spec` | No horizontal scroll on 15 patient routes (including messages and pharmacy portal) plus 3 public pages; drawer navigation; consultation stage above conversation |
| Voice (fake microphone) | `voice.spec` | Voice mode shows the local engine; mic opens after the opener; French speech → AudioWorklet → VAD → WAV → `/api/voice/transcribe` (Whisper on onnxruntime) → patient turn marked as voice → spoken reply; LISTENING/PROCESSING/SPEAKING states; mic toggles off |
| Care team | `care-team.spec` | Patient grants/revokes summary-only access; dependents cannot reuse the owner's grant; clinician portal lists only consenting patients, links to the minimal summary, and displays only explicitly handed-off appointment metadata; appointment notes and unshared reports remain hidden; revocation removes access |
| Organizations / pharmacy workspace | `organizations.spec` | Patient requests a clinic; requester sees pending state; admin performs internal approval; requester sees updated status. A pharmacy requester sees only their own internal-review status in `/pharmacy-portal`; no patient data, prescriptions, or inventory are exposed. |
| Secure messaging | `messages.spec` | Patient grants clinician profile-summary consent and explicitly accepts the first-message notice; patient sends and clinician replies; read status updates; revoked relationship leaves patient read-only history and removes clinician access. |

## Defects found during QA and fixed

| # | Defect | Fix |
|---|---|---|
| 1 | Admin → Knowledge sources tab crashed (`version.slice is not a function`) | Render the version safely; type widened |
| 2 | Patients could open `/doctor-portal`, `/clinical-review`, `/admin` (API refused, page showed errors) | Role gate in the app shell sends users to their own home |
| 3 | Every page requested a missing favicon (404) | Added `app/icon.svg` from the logo mark |
| 4 | Symptom checker did not show the patient's own opening complaint | Shown as the first patient message |
| 5 | Lab analytes, table headers and flags in English on French/Arabic pages | Localised (20 analytes, headers, flags, OCR notice) |
| 6 | Allergy warning showed an internal code ("class:penicillin") | Human wording ("same drug family") |
| 7 | Mobile menu not exposed as a dialog, no Escape | `role="dialog"`, label, Escape, focus on close |
| 8 | Voice transcription had no server-side consent check and ran inference on the event loop | 403 without voice consent; inference in a worker thread; 415 for non-WAV |
| 9 | faster-whisper cannot load on Windows with Smart App Control | New `onnx_whisper` provider (Whisper on onnxruntime), with warm-up at start |
| 10 | STT engine label hard-coded to "faster-whisper" | Shows the configured provider |
| 11 | API doc promised a retention job that did not exist | `app/retention.py` purge (hard delete patients, anonymise reviewers, remove files), runs at start-up, tested |
| 12 | No Content-Security-Policy | Strict CSP on API responses; production CSP for the web app |
| 13 | Production CSP blocked the glTF decoder's WebAssembly (found by the production e2e run) | `'wasm-unsafe-eval'` (WebAssembly only, not JS eval) |
| 14 | Microphone AudioWorklet loaded from a `blob:` URL (blocked by a strict CSP) | Served as a static same-origin module |
| 15 | Onboarding pre-ticked the optional voice and sharing consents (not valid consent under GDPR) | All optional consents start unticked; e2e asserts they stay off unless chosen |
| 16 | Selecting a dependent could display the account owner's self-profile grants in that context | Filtered relationship rows to the selected profile; dependent warning and disabled grants remain, with a focused Playwright regression check |
| 17 | Clinician report history could remain available after its share was revoked | History access now requires an active share grant; a backend regression assertion covers revocation |
| 18 | Production browser tests used `next start` despite `output: standalone`, and the standalone bundle lacked copied static/public assets | Launch the generated standalone server and stage the assets; the earlier full CSP suite passed 31/31, and the current focused production suite passes 10/10 |
| 19 | Tab controls inside registration forms defaulted to submit, creating failed account-registration requests | Set tab buttons to `type="button"`; pharmacy registration E2E now passes |
| 20 | A pending clinician applicant could use clinician-role API routes without approval checks | Require internal approval for clinical review APIs and report access; filter unapproved clinicians from discovery/sharing; pending/suspended access tests pass |

Earlier in development (before this QA pass), manual testing in the in-app browser found and fixed:
- the 3D stage rendering at zero height;
- a React setState-during-render warning from the loader;
- native `confirm()` dialogs;
- lab range formatting;
- the consultation input staying blocked while the assistant spoke.

## Manual verification (in-app browser, dev stack)

- Landing hero with the textured, blinking, lip-syncing avatar; "Écouter Nour" speaks with a French system voice.
- Demo patient sign-in → dashboard (appointments, medications today, lab tiles, observations).
- Consultation: camera dolly from reception to the consultation room, opener spoken with captions, red-flag question asked, triage badge, progress counter.
- Settings consent checkboxes save to the API.
- API on :8000 reports `stt: onnx_whisper, available: true`. The French clip is transcribed through the web proxy in 0.42 s.

## How to reproduce

```sh
cd backend && .venv/Scripts/python -m pytest -q
cd frontend && npx tsc --noEmit && npx playwright test
cd frontend && NEXT_DIST_DIR=.next-prod BACKEND_URL=http://127.0.0.1:8100 npx next build
cd frontend && NEXT_DIST_DIR=.next-prod BACKEND_URL=http://127.0.0.1:8100 E2E_PROD=1 npx playwright test
```

The production Playwright configuration prepares standalone static assets before starting the server. The HTML report is written to `frontend/e2e-report/`, and traces and screenshots of failures to `frontend/e2e-results/`.
