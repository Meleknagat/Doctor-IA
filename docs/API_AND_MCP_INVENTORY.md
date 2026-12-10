# API, Dependency and MCP Inventory

_Pass: 2026-12-07. "Verified" = license or terms checked against an official page in this pass._

## 1. MCP servers / integrations available in this build session

| Tool | Status here | Used? | Notes |
|---|---|---|---|
| Built-in browser (Claude desktop) | Available | **Yes**: route, form, responsive and avatar testing | Fills the Playwright MCP role for interactive QA |
| Playwright (npm `@playwright/test`) | Installed in the project | **Yes**: automated e2e smoke tests | Apache-2.0 |
| GitHub MCP | Needs OAuth (not authorised) | No | Folder is not a git repo. Init locally; push only when the owner asks |
| Figma MCP | Needs OAuth | No | Design system lives in code (`frontend/src/styles`) and `docs/DESIGN_SYSTEM.md` |
| Context7 MCP | Not installed | No | Used package docs and the three.js skills instead |
| LiveKit docs MCP | Not installed | No | Architecture documented; transport is pluggable |
| Database MCP | Not installed | No | SQLite in dev; schema in `docs/DATABASE_SCHEMA.md` |
| Filesystem | Native tools | Yes | |

No MCP server was installed for this build. None was needed enough to justify new credentials.

## 2. Runtime dependencies

| Dependency | Role | License | Free-tier / cost | Privacy | HW needs | Alternatives |
|---|---|---|---|---|---|---|
| **Next.js 16** | Web app | MIT | — | — | — | Remix, Vite SPA |
| **React 19** | UI | MIT | — | — | — | — |
| **three.js r187** | 3D | MIT | — | — | WebGL2 | Babylon.js |
| **@react-three/fiber 9 / drei 10** | React 3D | MIT | — | — | — | Raw three |
| **motion (Framer Motion) 15** | UI motion | MIT | — | — | — | CSS |
| **Tailwind CSS 4** | Styling | MIT | — | — | — | CSS modules |
| **FastAPI / Pydantic / SQLAlchemy** | API | MIT | — | — | — | Django |
| **PostgreSQL 16 + pgvector** | Data + vectors | PostgreSQL License | Self-host free | Local | — | Qdrant (Apache-2.0) |
| **SQLite** | Dev DB | Public domain | — | Local file | — | — |
| **Ollama** | Local LLM runtime | MIT **[unverified in this pass]** | Free | **Local: data stays on host** | 4 GB VRAM → ≤4B models (e.g. `qwen2.5:3b`, `llama3.2:3b`) | llama.cpp server, vLLM |
| **Gemini API** | Optional cloud LLM | Proprietary | Free tier exists, but **unpaid usage may be used to improve Google products**. Paid use is not ([terms](https://ai.google.dev/gemini-api/terms)) | ❌ Not for real PHI on free tier | — | Self-hosted LLM |
| **onnx-asr + onnxruntime** (Whisper ONNX) | STT (default) | MIT (onnx-asr 0.12, onnxruntime) | Free | Local | CPU; whisper-base ≈ 0.5 s for a 4 s French clip on this machine | faster-whisper |
| **faster-whisper** | STT (alternative) | MIT **[unverified in this pass]** | Free | Local | CPU ok for `base`/`small`; GPU int8 for `small`/`medium` | whisper.cpp |
| Whisper weights | STT model | MIT (OpenAI) **[unverified in this pass]** | — | — | — | — |
| Derja Whisper fine-tunes (`Arbi-Houssem/TunLangModel*`) | Tunisian STT | Apache-2.0 per model card ([HF](https://huggingface.co/Arbi-Houssem/TunLangModel1.0/blob/main/README.md)) | Free | Local | GPU recommended | FarukSTT (license unconfirmed: do not use until checked) |
| **Kokoro-82M** | TTS | Apache-2.0 weights ([HF](https://huggingface.co/hexgrad/Kokoro-82M)). espeak-ng phonemiser is GPL-3 | Free | Local | CPU ok | Browser `speechSynthesis` (on-device), Piper |
| **Piper (piper1-gpl)** | TTS | **GPL-3.0** ([GitHub](https://github.com/OHF-Voice/piper1-gpl/releases)). Voices are licensed one by one | Free | Local | CPU | Run as a separate process only |
| **Web Speech API (recognition)** | Fallback STT | Browser | Free | ⚠️ Chrome sends audio to Google servers | — | Server STT |
| **LiveKit server / Agents** | WebRTC transport | Apache-2.0. Turn-detector model under the LiveKit Model License ([docs](https://docs.livekit.io/deploy/admin/quotas-and-limits/)) | Cloud "Build" tier is free with a **hard cap** | Self-host keeps media on-prem | — | Plain WebSocket (current default) |
| **Microsoft Rocketbox avatars** | Digital clinicians | **MIT** ([repo README](https://github.com/microsoft/Microsoft-Rocketbox)) | Free | — | ~2 MB FBX + textures | — |
| **reportlab** | PDF reports | BSD **[unverified in this pass]** | — | Local | — | WeasyPrint |
| **pypdf** | PDF text | BSD **[unverified in this pass]** | — | Local | — | pdfminer.six |
| **Tesseract** | OCR (optional) | Apache-2.0 **[unverified in this pass]** | — | Local | — | PaddleOCR |
| **argon2-cffi / PyJWT / cryptography** | Security | MIT / MIT / Apache-2.0+BSD | — | — | — | — |

## 3. Knowledge sources

| Source | Reuse terms | Status |
|---|---|---|
| MedlinePlus health-topic summaries (NLM) | Public domain per NLM FAQ, attribution requested. **Drug monographs (ASHP) and images are copyrighted** and may not be ingested ([FAQ](https://medlineplus.gov/faq/copyrightfaq.html), [XML](https://medlineplus.gov/xml.html)) | **Used**: ingestion script + seed |
| NHS website content API | OGL v3, mandatory per-instance attribution and a prominent OGL statement. Adaptation may void clinical approval ([T&Cs](https://www.nhs.uk/our-policies/terms-and-conditions/)) | Planned connector (requires API key) |
| WHO publications | Mostly CC BY-NC-SA 3.0 IGO **[unverified: non-commercial]** | **Not ingested**: non-commercial clause conflicts with a commercial product |
| RxNorm / RxNav (NLM) | Free API **[unverified terms]** | Planned for medication normalisation |
| FHIR R4 subset | Experimental patient-owned collection export | `GET /api/me/export/fhir`; no conformance validation, FHIR server, or SMART authorization |

## 4. Emergency numbers (verified sources)

| Country | Numbers | Source |
|---|---|---|
| Tunisia | SAMU **190**, Police **197**, Protection civile **198**, Garde nationale **193** | [France Diplomatie](https://www.diplomatie.gouv.fr/fr/information-par-pays/tunisie/conseils-aux-voyageurs-contacts-utiles), [AllAfrica (Protection civile 198, Jul 2026)](https://fr.allafrica.com/stories/202607150573.html) |
| France | **15** SAMU, **17** police, **18** pompiers, **112** EU, **114** (SMS/app, deaf and hard of hearing), **3114** suicide prevention | [Service-Public.fr F33954](https://www.service-public.gouv.fr/particuliers/vosdroits/F33954) |
| EU fallback | **112** | Same |

All numbers sit in `backend/app/safety/emergency_resources.json` with `source_url` and `verified_on`. US and UK entries are deliberately **not** included until verified.
