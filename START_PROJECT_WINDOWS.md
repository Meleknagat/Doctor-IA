# Run MEDVERSE on Windows

These commands use PowerShell and start the API and web app locally with synthetic demo data.

## Requirements

- Git
- Python 3.13
- Node.js 24.x with npm

The GitHub repository may require the owner to grant you access. A clone contains only commits already pushed to GitHub; local uncommitted changes on the owner's computer are not included.

## 1. Clone the project

Open PowerShell:

```powershell
git clone --branch feat/medverse-2027-foundation https://github.com/Meleknagat/Doctor-IA.git
Set-Location .\Doctor-IA
```

## 2. Install and start the API

In the first PowerShell window:

```powershell
Set-Location .\backend
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.seed
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Keep this window open while using the app.

## 3. Install and start the web app

Open a second PowerShell window in the cloned `Doctor-IA` folder:

```powershell
Set-Location .\frontend
npm ci
npm run dev
```

Keep this window open too. Open [http://localhost:3000](http://localhost:3000) in a browser. The API health check is at [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health).

Use the app's account registration or these local synthetic demo accounts:

| Role | Email | Password |
|---|---|---|
| Patient | `amel.demo@medverse.local` | `Demo-Patient-2026` |
| Patient | `nadia.demo@medverse.local` | `Demo-Nadia-2026` |
| Patient | `karim.demo@medverse.local` | `Demo-Karim-2026` |
| Clinician | `dr.sana.demo@medverse.local` | `Demo-Clinician-2026` |
| Clinician | `dr.leila.demo@medverse.local` | `Demo-Leila-2026` |
| Pharmacy | `pharmacie.demo@medverse.local` | `Demo-Pharmacy-2026` |

### GastroAI guided report

The free GastroAI chat uses the configured Ollama model. From GastroAI, choose **Start guided interview** to answer about 10 adaptive questions; safety checks can add questions, and MEDVERSE creates the structured report when the interview ends. The report includes recorded symptoms and rule-based triage. Disease hypotheses are omitted because the configured general-purpose Qwen model is not clinically validated for that task.

`OLLAMA_EXTERNAL_ENDPOINT` defaults to `true` because a loopback URL can be an SSH tunnel to a remote model. Set it to `false` only when Ollama runs locally. In `DATA_MODE=real`, external Ollama requests are blocked unless `EXTERNAL_LLM_PHI_ALLOWED=true` is explicitly configured.
| Admin | `admin.demo@medverse.local` | `Demo-Admin-2026` |

These accounts and their data are for local demonstration only, not real users.
The seed creates several fictional patient profiles, shared and unshared reports, an approved report with review history, consented clinician relationships, secure and GastroAI exchanges, lab PDFs, appointments, medications, pharmacy stock, and prescription states. The pharmacy demo includes orders for Amel, Nadia, and Karim from Dr Sana and Dr Leila, with inventory to exercise acceptance and dispensing. Run `python -m app.seed` again to add missing fixtures without resetting the database. Do **not** use `--reset` if you want to keep existing local data.

## Optional: use Groq for AI

The app starts without an AI provider. To configure Groq, create `backend\.env` and add:

```dotenv
APP_ENV=development
DATA_MODE=synthetic
LLM_PROVIDER=openai_compat
OPENAI_COMPAT_URL=https://api.groq.com/openai
OPENAI_COMPAT_KEY=PASTE_YOUR_GROQ_API_KEY_HERE
LLM_MODEL=PASTE_A_MODEL_ID_AVAILABLE_IN_YOUR_GROQ_ACCOUNT
```

Replace both placeholders with your own Groq API key and an account-enabled model compatible with the project's structured responses, then restart the API. Never commit or send `backend\.env`; do not use real patient information with an external AI provider.

## Optional: enable local speech recognition

From the first PowerShell window, stop the API with `Ctrl+C`, then run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-voice.txt
notepad .env
```

Add `STT_PROVIDER=onnx_whisper` and `STT_MODEL=whisper-base` to `backend\.env`, save it, then rerun the `uvicorn` command from step 2 in the first PowerShell window. Whisper model files are downloaded the first time they are needed.

## Stop the app

Press `Ctrl+C` in each PowerShell window. The local database and generated development secrets are stored under `backend\.data`.
