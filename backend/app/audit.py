from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from .models import AuditLog, User

log = logging.getLogger("medverse.audit")

# meta keys allowed in the audit log: identifiers and enums only, never free text
_ALLOWED_META = {
    "level", "rule_ids", "status", "decision", "scope", "granted", "role", "count", "provider",
    "persona", "language", "mode", "doc_type", "grantee", "kind", "version", "reason", "field",
}


def audit(
    db: Session,
    action: str,
    actor: User | None = None,
    object_type: str | None = None,
    object_id: str | None = None,
    commit: bool = True,
    **meta,
) -> None:
    safe_meta = {k: v for k, v in meta.items() if k in _ALLOWED_META}
    db.add(
        AuditLog(
            actor_user_id=actor.id if actor else None,
            actor_role=actor.role if actor else None,
            action=action,
            object_type=object_type,
            object_id=object_id,
            meta=safe_meta or None,
        )
    )
    if commit:
        db.commit()
    log.info("audit action=%s object=%s:%s", action, object_type, object_id)
