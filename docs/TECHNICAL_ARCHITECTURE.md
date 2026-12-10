# Technical Architecture

## 1. System overview

```
┌────────────────────────── Browser ──────────────────────────┐
│ Next.js 16 (App Router, React 19, TS, Tailwind 4)           │
│  ├─ Clinic canvas (R3F/three): reception, consult room,     │
│  │   Rocketbox clinician rig, anatomy/body map              │
│  ├─ AvatarController: IDLE→LISTENING→PROCESSING→SPEAKING    │
│  │   (+INTERRUPTED, ERROR) · viseme LipSync · gaze/blink    │
│  ├─ VoiceSession: getUserMedia → VAD → STT → turn → TTS     │
│  └─ Patient hub routes (dashboard, reports, documents…)     │
└──────────────┬──────────────────────────────────────────────┘
               │ same-origin /api/* (Next rewrite → :8000)
┌──────────────▼──────────── FastAPI ─────────────────────────┐
│ routers/  auth · consent · profiles · consultations · GastroAI│
│           reports · voice · clinician sharing · admin        │
│           reports · documents · timeline · medications      │
│           appointments · journal · insights · review · admin│
│ ┌───────────┐ ┌──────────────┐ ┌──────────┐ ┌────────────┐  │
│ │ SAFETY    │ │ INTERVIEW    │ │ RAG      │ │ VOICE      │  │
│ │ rules +   │ │ extractor +  │ │ chunks + │ │ STT / TTS  │  │
│ │ lexicons  │ │ planner +    │ │ embed +  │ │ providers  │  │
│ │ (no LLM)  │ │ LLM adapter  │ │ search   │ │            │  │
│ └───────────┘ └──────────────┘ └──────────┘ └────────────┘  │
│ reports (reportlab) · documents (pypdf, lab parser) · audit │
│ crypto (Fernet field encryption) · RBAC · rate limiting     │
└──────────────┬──────────────────────────────────────────────┘
               │ SQLAlchemy 2
      SQLite (dev)  |  PostgreSQL 16 + pgvector (compose)
      Optional: Ollama :11434 · Whisper (onnxruntime) · Kokoro/Piper
```

GastroAI is a separate Ollama-backed patient-chat path (`backend/app/llm/gastroai_service.py`), configured with `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and `OLLAMA_TIMEOUT`. Its Ollama request deliberately omits a system message so the model's existing Modelfile instructions are not replaced. The Next.js client talks only to FastAPI through the same-origin `/api` proxy. Conversations and summaries are stored in SQLite with field-level encryption. Context is opt-in per message; clinicians receive only a patient-edited summary explicitly shared with them while an accepted care relationship remains active.

## 2. Module boundaries

| Module | Path | Owns | Must never |
|---|---|---|---|
| Safety engine | `backend/app/safety` | Red-flag rules, lexicons (EN/FR/AR/Derja), negation, triage levels, emergency resources | Call an LLM; be overridden downward by any other module |
| Interview engine | `backend/app/interview` | Clinical frame schema, deterministic extraction, protocol-driven question planner, phrasing | Present hypotheses as diagnoses |
| LLM adapters | `backend/app/llm` | `LLMProvider` interface: `ollama`, `openai_compat`, `gemini`, `none` | Send PHI to an external provider unless `EXTERNAL_LLM_PHI_ALLOWED=true` **and** the data mode is synthetic |
| RAG | `backend/app/rag` | Ingestion, chunking, embeddings (`hashing`/`ollama`), hybrid search, attribution, versioning | Return text without its source |
| Voice | `backend/app/voice` + `frontend/src/lib/voice` | STT/TTS provider interfaces, VAD, barge-in | Hard-code a vendor |
| Avatar | `frontend/src/lib/avatar`, `frontend/src/components/clinic` | Rig loading, state machine, lip sync, gaze, blink, procedural motion | Depend on network for core states |
| Reports | `backend/app/reports` | Structured report, patient + professional views, PDF | Hide validation status |
| Documents | `backend/app/documents` | Upload validation, extraction, lab parsing, traceability | Store files unencrypted |
| Audit | `backend/app/audit.py` | Append-only events (who, what, when, object id) | Store message content |

## 3. Consultation turn pipeline

```
patient input (text | STT transcript | body-map selection | questionnaire answer)
   │
   ├─▶ 1. normalise (case, diacritics, Arabic letter forms, Arabizi digits 3/7/9)
   ├─▶ 2. SAFETY.evaluate(utterance, frame)       ── EMERGENCY ─▶ halt, escalate, audit
   ├─▶ 3. EXTRACT deterministic  (+ LLM JSON → Pydantic validate → provenance=extracted_model)
   ├─▶ 4. merge into ClinicalFrame (provenance per field)
   ├─▶ 5. SAFETY.evaluate(frame)  (multi-turn combinations, e.g. chest pain + diaphoresis)
   ├─▶ 6. PLANNER.next_slot(frame, protocol)  (red-flag screening first, then OPQRST, history)
   ├─▶ 7. PHRASE question in the patient's language (template; optional LLM rephrase, validated)
   └─▶ 8. respond {message, safety, frame, progress, visemes-ready text}
```

The final assessment combines the **triage level** (rules only), the **drivers** that explain it (which findings triggered which rules), **general information** with sources (RAG), and **model hypotheses** (only when an LLM is configured, clearly labelled, never shown alone).

## 4. Avatar engine

- **Asset:** Microsoft Rocketbox `Medical_*_facial.fbx` (MIT) carries facial blendshapes (15 visemes + 48 FACS + ARKit set). A build script (`frontend/scripts/prepare-avatars.mjs`) parses the FBX with three's `FBXLoader` in Node. It keeps the hi-poly LOD, renames morph targets and exports **GLB** with GLTFExporter. Textures go TGA → WebP/JPEG (Pillow script).
- **Runtime:** `useDoctorRig()` loads the GLB and finds morph-target dictionaries on the head mesh. It maps the viseme set (`sil, PP, FF, TH, DD, kk, CH, SS, nn, RR, aa, E, ih, oh, ou`) to blendshape names.
- **State machine** (`AvatarController`): a pure reducer with timed transitions and blend weights. Each state sets layered procedural targets: breathing, head nod or tilt, gaze target, brow raise and blink rate.
- **Lip sync**, two drivers:
  1. **Text-timed visemes**: grapheme→viseme conversion with language rules (EN/FR/AR). The timeline is re-anchored on `SpeechSynthesis` `boundary` events.
  2. **Audio-driven**: Web Audio `AnalyserNode` energy and spectral bands → jaw/lip weights (used for server TTS audio).
- **Interruption:** VAD detects patient speech during SPEAKING → cancel audio → `INTERRUPTED` (300 ms recover pose) → `LISTENING`.
- **Future neural talking head:** the `AvatarRenderer` interface (`setState`, `setVisemes`, `attachAudio`) lets a video-based renderer replace the 3D rig without touching the voice pipeline.

## 5. Voice pipeline

The default transport is HTTP + WebSocket, testable without extra infrastructure:
```
mic → MediaStream → AudioWorklet/Analyser VAD → segment (webm/opus)
    → POST /api/voice/transcribe  (provider: onnx_whisper | faster_whisper | none→501; requires the voice consent → else 403)
      └ fallback: Web Speech API (opt-in; privacy notice: audio sent to browser vendor)
    → POST /api/consultations/{id}/turn
    → TTS: POST /api/voice/speak (provider: kokoro|piper|none)
      └ fallback: speechSynthesis (on-device voices)
    → AudioBufferSource + Analyser → lip sync
```
LiveKit is the **planned scale-out transport**. The `VoiceTransport` interface (`connect`, `sendAudio`, `onTranscript`, `onAudio`) keeps it swappable. See FEATURE_ROADMAP.md.

## 6. Data model (summary; full schema in DATABASE_SCHEMA.md)

`users` (role: patient | clinician | pharmacy | admin) · `profiles` (family members; guardian consent) · `consents` · `consultations` · `messages` (encrypted consultation content) · `secure_conversations` (bound to patient-granted care relationship) · `secure_messages` (encrypted text, per-message read status) · `clinical_frames` (JSON + provenance) · `safety_events` · `reports` (status: draft → shared → approved/rejected) · `report_reviews` · `share_grants` · `documents` (encrypted blob path, sha256) · `lab_results` (analyte, value, unit, range, doc/page/line) · `medications` · `med_reminders` · `appointments` · `journal_entries` · `timeline_events` · `organizations` and `organization_memberships` · `pharmacy_inventory_items` and `pharmacy_stock_movements` (organization-scoped, manually entered, no patient linkage) · `knowledge_sources` · `knowledge_chunks` (embedding) · `audit_log`.

## 7. Configuration

All settings are environment variables (`.env.example`). The main switches are:
`DATA_MODE=synthetic|real` · `LLM_PROVIDER=none|ollama|openai_compat|gemini|medgemma` · `STT_PROVIDER=none|onnx_whisper|faster_whisper` · `TTS_PROVIDER=none|kokoro|piper` · `EMBEDDINGS=hashing|ollama` · `DEFAULT_REGION=TN|FR` · `FIELD_ENCRYPTION_KEY` · `JWT_SECRET`.

## 8. Deployment topology

`docker compose up` starts `db` (pgvector/pgvector:pg16), `api` and `web`. Optional profiles add `ollama` (`--profile ai`) and `livekit` (`--profile rtc`, planned). TLS is terminated at a reverse proxy (Caddy/Traefik); see `infra/README.md`.
