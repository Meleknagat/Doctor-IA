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
        "- Patients only reach their own profiles. A patient may grant or revoke a clinician's fixed `profile_summary` relationship for the account owner's self profile only; dependent profiles are not supported. This grants no reports, transcripts, documents, medications, appointments, or journal access.",
        "- Clinicians may list only their active relationships and read the minimal summary while the grant is active. New grants require an active clinician account and `admin_approved` internal review. This internal administrative review is not external credential verification. Existing report sharing remains separate and unchanged.",
        "- Authenticated users may request a clinic or pharmacy organization; the requester is recorded as a member. Organization review is internal administrative review, not external legal/entity verification. Membership or approval grants no patient-data access; no pharmacist role or pharmacy workflow is added.",
        "- Patient-initiated secure messaging is available only through an active patient-granted relationship and internally approved clinician account. Revocation immediately blocks clinician access; the patient retains read-only history. Message text is encrypted at rest and omitted from audit metadata. It is not monitored for emergencies.",
        "- Admins see metadata and the audit log, never secure-message content.",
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
