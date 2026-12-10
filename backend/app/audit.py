from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from .models import AuditLog, User
from .safety.rules import RULES

log = logging.getLogger("medverse.audit")

# Audit metadata is limited to short identifiers, known enums, counts, and rule IDs.
_ALLOWED_META = {
    "level", "rule_ids", "status", "decision", "scope", "granted", "role", "count",
    "provider", "persona", "language", "mode", "doc_type", "grantee", "kind", "version",
    "reason",
}
_AUDIT_ACTION = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")
_AUDIT_OBJECT_TYPE = re.compile(r"[a-z][a-z0-9_]{0,31}\Z")
_AUDIT_OBJECT_ID = re.compile(r"[a-f0-9]{32}\Z")
_RULE_IDS = {rule.id for rule in RULES}
_META_ENUMS = {
    "level": {"routine", "soon", "urgent", "emergency"},
    "scope": {"core", "voice", "browser_stt", "sharing", "profile_summary", "secure_messaging"},
    "role": {"patient", "pharmacy", "clinician", "admin"},
    "persona": {"nour", "adam", "lina"},
    "language": {"fr", "en", "ar", "tn"},
    "mode": {"text", "voice"},
    "status": {
        "pending", "pending_review", "admin_approved", "admin_rejected",
        "needs_information", "suspended", "accepted", "rejected", "active",
        "disabled", "draft", "shared", "processed", "ocr_required",
        "extraction_failed", "planned", "done", "cancelled", "approved",
    },
    "decision": {
        "approve", "reject", "request_changes", "request_information",
        "information_response", "suspend", "patient_initiated", "accept",
    },
    "provider": {"none", "ollama", "openai_compat", "medgemma", "gemini"},
    "doc_type": {"lab", "other"},
    "version": {"2026.12-v1", "2026.12-messaging-v1"},
    "reason": {"opening_balance", "delivery", "correction"},
    "kind": {
        "self", "child", "parent", "partner", "other",
        "clinic", "pharmacy", "symptom", "note", "followup",
    },
}


def _safe_meta_value(key: str, value: object) -> bool:
    if key == "granted":
        return isinstance(value, bool)
    if key == "count":
        return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 1_000_000_000
    if key == "grantee":
        return isinstance(value, str) and _AUDIT_OBJECT_ID.fullmatch(value) is not None
    if key == "rule_ids":
        return (
            isinstance(value, list)
            and len(value) <= 64
            and all(isinstance(item, str) and item in _RULE_IDS for item in value)
        )
    if key in _META_ENUMS:
        return isinstance(value, str) and value in _META_ENUMS[key]
    return False


def audit(
    db: Session,
    action: str,
    actor: User | None = None,
    object_type: str | None = None,
    object_id: str | None = None,
    commit: bool = True,
    **meta,
) -> None:
    if not _AUDIT_ACTION.fullmatch(action):
        raise ValueError("invalid_audit_action")
    if object_type is not None and not _AUDIT_OBJECT_TYPE.fullmatch(object_type):
        raise ValueError("invalid_audit_object_type")
    if object_id is not None and not _AUDIT_OBJECT_ID.fullmatch(object_id):
        raise ValueError("invalid_audit_object_id")

    safe_meta = {
        key: value
        for key, value in meta.items()
        if key in _ALLOWED_META and _safe_meta_value(key, value)
    }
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
