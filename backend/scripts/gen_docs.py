"""Regenerate docs/API.md (from the OpenAPI schema) and docs/DATABASE_SCHEMA.md (from the SQLAlchemy models).

Usage: python scripts/gen_docs.py   (from backend/)
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import CheckConstraint

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("STT_PROVIDER", "none")
os.environ.setdefault("STT_WARMUP", "false")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402

DOCS = Path(__file__).resolve().parents[2] / "docs"

AUTH_NOTE = {
    "public": "no", "user": "session", "clinician": "clinician", "admin": "admin",
}


def api_md() -> str:
    spec = app.openapi()
    groups: dict[str, list] = defaultdict(list)
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            tag = (op.get("tags") or ["other"])[0]
            groups[tag].append((path, method.upper(), op))
    out = [
        "# MEDVERSE API reference",
        "",
        "Generated from the FastAPI OpenAPI schema by `backend/scripts/gen_docs.py`; do not edit by hand.",
        "The interactive version is served by the API at `/docs` (Swagger UI) and `/openapi.json` in development.",
        "",
        "**Conventions**",
        "- Base path `/api`. The web app proxies `/api/*` to the API, so the browser only talks to one origin.",
        "- Auth: an `HttpOnly`, `SameSite=Lax` session cookie (`mv_session`) set by `/api/auth/login` or `/api/auth/register`.",
        "- Errors: `{\"detail\": \"<code>\"}` or `{\"detail\": {\"code\": ..., ...}}`. Common codes: 401 signed out, 403 role/consent, "
        "404 not found *or not yours* (resources owned by others are never acknowledged), 409 consultation halted by safety, "
        "413 too large, 415 unsupported file, 422 validation, 429 rate limited, 501 optional provider not configured.",
        "- Patients only reach their own profiles. They may request a connection with an internally approved clinician, or accept/decline an email invitation initiated by one. A clinician invitation response does not disclose whether an address is eligible; no profile is disclosed until the patient accepts. Either direction grants only the account owner's self-profile summary after the required acceptance; dependants are not supported. This grants no reports, transcripts, documents, medications, appointments, or journal access.",
        "- Clinicians may accept or decline patient-initiated connection requests and may invite a patient by exact email. A clinician-initiated request remains pending until the patient accepts; only then can the clinician read the minimal profile summary. Clinicians must have `admin_approved` internal review; this is not external credential verification. Report sharing remains a distinct patient-controlled permission.",
        "- `POST /api/review/{rid}/assistant` is available only to an internally approved clinician with an active share grant for that report. It sends only the structured report assessment, professional summary, and report-attributed educational sources to the configured LLM; the existing privacy guard blocks external providers for real-data mode unless explicitly enabled. Output is not stored and is review support only, not a diagnosis, prescription, or change to rule-based triage.",
        "- Clinic organizations require internal administrative review. Pharmacy-role users can manage manually entered stock and prescription orders only for pharmacy organizations where they are members; rejected or suspended organizations are blocked. Organization names and status are not external legal/entity or pharmacist verification.",
        "- A prescription is created by an internally approved clinician with an accepted patient relationship. The pharmacy cannot see or process it until the patient explicitly authorizes it. Dispensing checks non-expired organization stock, records stock movements, and adds a sourced medication record for the patient. Pharmacy inventory is manually entered and is not independently verified or synchronized with suppliers.",
        "- Prescription messages reuse the encrypted secure-message store and are available only to the patient, prescribing clinician, and members of the selected pharmacy after patient authorization. Message content is omitted from audit metadata; the workflow is not an emergency service.",
        "- Organization review messages are encrypted at rest and visible only to the requesting user and administrators; do not send patient data, identity numbers, or confidential documents. Messages do not support attachments.",
        "- Patient-initiated secure messaging is available only through an active patient-granted relationship and internally approved clinician account. Revocation immediately blocks clinician access; the patient retains read-only history. Message text is encrypted at rest and omitted from audit metadata. It is not monitored for emergencies.",
        "- Admins see metadata and the audit log, never secure-message content.",
        "- `GET /api/me/export/fhir` returns an experimental, patient-owned FHIR R4 collection bundle for portability. It is a subset mapping without terminology bindings, implementation-guide validation, or a FHIR server; document files are metadata only, and SMART authorization is not implemented.",
        "",
    ]
    for tag in sorted(groups):
        out += [f"## {tag}", "", "| Method | Path | Summary |", "|---|---|---|"]
        for path, method, op in sorted(groups[tag], key=lambda x: (x[0], x[1])):
            summary = (op.get("description") or op.get("summary") or "").strip().splitlines()[0] if (op.get("description") or op.get("summary")) else ""
            out.append(f"| `{method}` | `{path}` | {summary.replace('|', '/')} |")
        out.append("")
    return "\n".join(out)


def schema_md() -> str:
    out = [
        "# MEDVERSE database schema",
        "",
        "Generated from the SQLAlchemy models (`backend/app/models.py`) by `backend/scripts/gen_docs.py`; do not edit by hand.",
        "Local development and tests bootstrap tables with `Base.metadata.create_all`; production schema is provisioned explicitly with Alembic. "
        "SQLite in development, PostgreSQL 17 + pgvector in Docker.",
        "Production deployments must run `alembic upgrade head` before starting the API. For existing unversioned databases, see the backup and baseline-stamp procedure in [`infra/README.md`](../infra/README.md).",
        "",
        "**Encryption at rest.** Columns typed `EncryptedText` / `EncryptedJSON` hold Fernet ciphertext (key: `FIELD_ENCRYPTION_KEY`). "
        "Uploaded files are encrypted before they reach `STORAGE_DIR`. The audit log never stores message content.",
        "",
    ]
    for t in Base.metadata.sorted_tables:
        out += [f"## `{t.name}`", "", "| Column | Type | Null | Key / reference |", "|---|---|---|---|"]
        for c in t.columns:
            keys = []
            if c.primary_key:
                keys.append("PK")
            for fk in c.foreign_keys:
                keys.append(f"→ `{fk.target_fullname}`" + (f" ({fk.ondelete.lower()})" if fk.ondelete else ""))
            if c.index:
                keys.append("indexed")
            if c.unique:
                keys.append("unique")
            typ = type(c.type).__name__
            if hasattr(c.type, "length") and getattr(c.type, "length", None):
                typ += f"({c.type.length})"
            out.append(f"| `{c.name}` | {typ} | {'yes' if c.nullable else 'no'} | {' '.join(keys)} |")
        out.append("")
        checks = [constraint for constraint in t.constraints if isinstance(constraint, CheckConstraint)]
        if checks:
            out += ["**Checks**", ""]
            out.extend(f"- `{constraint.name}`: `{constraint.sqltext}`" for constraint in checks)
            out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    (DOCS / "API.md").write_text(api_md(), encoding="utf-8", newline="\n")
    (DOCS / "DATABASE_SCHEMA.md").write_text(schema_md(), encoding="utf-8", newline="\n")
    print("wrote", DOCS / "API.md", DOCS / "DATABASE_SCHEMA.md")
