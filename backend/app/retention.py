"""Retention job: completes account deletions after the grace period.

Runs once at API start-up and can be scheduled daily:  python -m app.retention
· Patient accounts: hard-deleted. Profiles and everything under them (consultations, messages, reports,
  documents, labs, medications, journal, timeline, shares) cascade; encrypted files are removed from storage.
· Accounts that signed clinical reviews: anonymised instead of deleted, so the review trail of reports
  that belong to other patients keeps its integrity (no name, no e-mail, no way to sign in).
The audit log records the purge with the account id only.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .audit import audit
from .config import get_settings
from .models import Appointment, Document, Profile, ReportReview, User

GRACE_DAYS = 7


def _aware(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def purge_deleted_accounts(db: Session, now: datetime | None = None, grace_days: int = GRACE_DAYS) -> dict:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=grace_days)
    storage = get_settings().storage_dir
    done = {"deleted": 0, "anonymised": 0, "files": 0}
    for u in db.scalars(select(User).where(User.deletion_requested_at.is_not(None))).all():
        if _aware(u.deletion_requested_at) > cutoff:
            continue
        uid = u.id
        profile_ids = [p for p in db.scalars(select(Profile.id).where(Profile.owner_user_id == uid))]
        for d in db.scalars(select(Document).where(Document.profile_id.in_(profile_ids))).all() if profile_ids else []:
            path = storage / d.storage_key
            if path.exists():
                path.unlink()
                done["files"] += 1
        db.execute(update(Appointment).where(Appointment.handoff_clinician_id == uid).values(handoff_clinician_id=None))
        if db.scalar(select(ReportReview.id).where(ReportReview.reviewer_user_id == uid).limit(1)):
            for p in db.scalars(select(Profile).where(Profile.owner_user_id == uid)).all():
                db.delete(p)
            u.email = f"deleted-{uid}@invalid"
            u.display_name = "Deleted account"
            u.password_hash = "!" + secrets.token_hex(16)  # not a valid hash: sign-in is impossible
            u.disabled = True
            u.deletion_requested_at = None
            action = "account.anonymised"
            done["anonymised"] += 1
        else:
            db.delete(u)
            action = "account.purged"
            done["deleted"] += 1
        db.flush()
        audit(db, action, None, "user", uid, commit=False)
    db.commit()
    return done


def main() -> None:
    from .db import SessionLocal

    with SessionLocal() as db:
        print("retention:", purge_deleted_accounts(db))


if __name__ == "__main__":
    main()
