# MEDVERSE AI — Product Research

_Research pass: 2026-12-07. Sources are listed inline. A statement marked **[unverified]** comes from prior knowledge that was not re-checked in this pass._

## 1. Starting point (repository audit)

- The working folder `IA-VF` was **empty** at the start (no git repo, no code). Nothing existed to preserve or migrate.
- Local machine: Windows 11, Node 24.20, npm 11.19, Python 3.13.15 (also 3.14), Git 2.55, Docker 29.9 (**daemon not running**), NVIDIA RTX 2050 **4 GB VRAM**, 15 GB RAM, Ryzen 5 7535HS.
- Not installed: Ollama, PostgreSQL, ffmpeg, Tesseract.

Consequences for the build:
1. Development must run **without Docker**: the backend uses SQLite in dev, and PostgreSQL + pgvector through Docker Compose in production.
2. A 4 GB GPU limits local models: small LLMs (≤ 4B parameters, quantised) through Ollama, and Whisper `small`/`base` on CPU through onnxruntime (onnx-asr), or faster-whisper (int8) where its CTranslate2 library is allowed to load. Large models are out of scope locally.
3. Every AI capability needs a **deterministic fallback**, so the product keeps working with no model installed.

## 2. Problem and opportunity

- Symptom checkers have **variable, often low** triage and diagnostic accuracy. A 2022 systematic review in npj Digital Medicine reported triage accuracy of 48.8–90.1% and called the tools a patient-safety risk "if utilised in isolation" ([Nature npj Digit Med 2022](https://www.nature.com/articles/s41746-022-00667-w)). A 2023 JMIR review found suboptimal triage accuracy in 9 of 13 studies ([PubMed 37266983](https://pubmed.ncbi.nlm.nih.gov/37266983/)).
- **Product implication:** MEDVERSE must not sell itself as a diagnosis engine. Its value is in:
  1. A **structured, well-documented intake**: better information reaches a human clinician sooner.
  2. **Conservative, rule-based red-flag escalation** that is independent of any LLM.
  3. **Patient-held records** (reports, documents, timeline) that the patient controls and chooses to share.
  4. A **humane, accessible experience** (voice, multilingual, avatar) that lowers the barrier to describing symptoms.

## 3. Personas

| Persona | Context | Needs | Risks to design for |
|---|---|---|---|
| **Amel, 34, Tunis** — parent of two | Mixes Tunisian Derja, French and Arabic; mobile-first; patchy bandwidth | Fast advice for a child's fever at night; a report to show the paediatrician | Under-triage of a child; dialect ASR errors; low-end phone |
| **Marc, 61, Lyon** — hypertension, on 4 medications | Desktop; low digital confidence; prefers voice | Track medications and lab results; prepare GP visits | Chest-pain red flags; polypharmacy; small text |
| **Dr. Sana B., GP** — reviewing shared cases | Clinic workstation | Concise, structured, traceable summaries; correct or reject AI drafts | Automation bias; unclear provenance |
| **Yassine, 22, student** | Mobile, privacy-conscious | Discreet symptom questions, including mental health | Crisis signals (self-harm) need an immediate, human route |
| **Admin / DPO** | Operations | Audit trails, retention, data export and deletion, provider configuration | Data leaving the jurisdiction; logs containing PHI |

## 4. Core user journeys

1. **First visit:** landing (3D reception) → account → **explicit consent** (AI ≠ doctor, data use, optional voice) → onboarding (profile, allergies, medications) → dashboard.
2. **Consultation:** choose a digital clinician persona → voice or text → adaptive interview (with optional body map) → **safety engine checks every turn** → structured summary → report draft.
3. **Emergency path:** a red flag is detected on any turn, from any input (voice, text, body map, questionnaire) → the conversation stops → full-screen safety guidance with **locale-verified numbers** → audit event. The patient can return only after acknowledging the guidance.
4. **Records:** upload a lab PDF → text extraction → lab values with units and ranges → history chart → appears on the timeline.
5. **Handoff:** the patient shares a report with a clinician (explicit, revocable) → the clinician reviews, corrects, approves or rejects → the patient sees the validation status.

## 5. Positioning principles

- **"Digital clinic, human medicine."** The AI is always labelled as an AI assistant. Personas are *fictional AI guides*: they have names and voices but **no medical titles or claimed specialisms**.
- **Provenance everywhere:** each fact carries a source tag: `patient_reported`, `extracted`, `model_hypothesis`, `unknown` or `clinician_validated`.
- **Safety first, LLM second:** red flags come from deterministic rules. The LLM can only *add* caution; it can never remove a rule-based escalation.
- **Local-first AI:** Ollama, local Whisper (onnxruntime) and local TTS are the defaults. External APIs are opt-in, and the backend blocks them for real patient data unless a contractual or legal basis is configured.

## 6. Regulatory landscape (summary; see SECURITY_AND_PRIVACY.md)

- **EU MDR:** symptom-assessment software is typically a regulated medical device. Ada's enterprise product is CE-marked Class IIa ([Ada press release](https://about.ada.com/?p=10932)). MEDVERSE in this repository is a **non-certified prototype**. Do not deploy it to patients as a triage device without a conformity assessment.
- **Tunisia:** Organic Law 2004-63 and the INPDP authority apply today. A GDPR-style replacement bill was before parliament in 2025–2026, and its final status is unconfirmed ([DLA Piper](https://www.dlapiperdataprotection.com/?t=law&c=TN), [AllAfrica, Jul 2025](https://fr.allafrica.com/stories/202507210438.html)).
- **France / EU:** GDPR Art. 9 (health data is a special category). France requires HDS-certified hosting for health data **[unverified detail: current HDS v2 scope]**.

## 7. What this research changed in the plan

| Finding | Decision |
|---|---|
| Ready Player Me shut down its public service on 31 Jan 2026 ([Wikipedia](https://en.wikipedia.org/wiki/Ready_Player_Me), [FrameVR](https://learn.framevr.io/blog/rpm-closure)) | Do not build on RPM. Use **Microsoft Rocketbox** (MIT) medical avatars with facial blendshapes |
| Gemini free tier: Google may use prompts to improve its products ([Gemini API terms](https://ai.google.dev/gemini-api/terms)) | Gemini adapter is **disabled for real patient data** by a hard guard. Allowed only in synthetic/demo mode |
| Piper moved to GPL-3.0 (piper1-gpl) ([GitHub](https://github.com/OHF-Voice/piper1-gpl/releases)) | Piper is supported only as an **out-of-process** optional service. Kokoro-82M (Apache-2.0 weights) is preferred, plus browser on-device voices as a fallback |
| Whisper large models perform poorly on Tunisian Derja (WER 50–100%+) ([LinTO paper](https://arxiv.org/pdf/2504.02604)) | Derja is a **development target**: pluggable STT model ID, an Apache-2.0 Derja fine-tune option, and a lexicon-level Derja red-flag layer that does not depend on ASR quality alone |
| MedlinePlus health-topic summaries are public domain, with attribution requested ([MedlinePlus copyright FAQ](https://medlineplus.gov/faq/copyrightfaq.html)); drug monographs are **not** reusable | RAG seed is limited to MedlinePlus health-topic summaries, with attribution. No ASHP drug monographs |
| NHS content is under OGL v3 with mandatory attribution; adaptation may void clinical approval ([NHS T&Cs](https://www.nhs.uk/our-policies/terms-and-conditions/)) | NHS connector is planned (needs an API key) with verbatim storage and attribution |
| Tunisia SAMU 190 / Police 197 / Protection civile 198 (verified across [France Diplomatie](https://www.diplomatie.gouv.fr/fr/information-par-pays/tunisie/conseils-aux-voyageurs-contacts-utiles) and others) | Locale-specific emergency config with source URLs and a verification date |
