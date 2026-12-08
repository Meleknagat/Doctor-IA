"""Cross-cutting helpers: timeline, notifications, serialisation."""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy.orm import Session

from .models import Notification, Profile, TimelineEvent, User


def age_of(profile: Profile) -> int | None:
    return date.today().year - profile.birth_year if profile.birth_year else None


def add_timeline(db: Session, profile_id: str, kind: str, title: str, *, detail: str | None = None,
                 ref_type: str | None = None, ref_id: str | None = None, severity: int | None = None,
                 occurred_at: datetime | None = None) -> TimelineEvent:
    ev = TimelineEvent(profile_id=profile_id, kind=kind, title=title, detail=detail, ref_type=ref_type, ref_id=ref_id,
                       severity=severity, occurred_at=occurred_at or datetime.now(timezone.utc))
    db.add(ev)
    return ev


def notify(db: Session, user_id: str, kind: str, title: str, body: str | None = None, link: str | None = None) -> None:
    db.add(Notification(user_id=user_id, kind=kind, title=title, body=body, link=link))


def user_out(u: User) -> dict:
    return {
        "id": u.id, "email": u.email, "display_name": u.display_name, "role": u.role, "locale": u.locale,
        "region": u.region, "low_bandwidth": u.low_bandwidth, "reduced_motion": u.reduced_motion,
        "created_at": u.created_at.isoformat() if u.created_at else None,
        "deletion_requested_at": u.deletion_requested_at.isoformat() if u.deletion_requested_at else None,
    }


def profile_out(p: Profile) -> dict:
    return {
        "id": p.id, "display_name": p.display_name, "relationship": p.relationship_to_owner, "birth_year": p.birth_year,
        "age": age_of(p), "sex": p.sex, "allergies": p.allergies or [], "conditions": p.conditions or [],
        "is_minor": (age_of(p) or 99) < 18, "guardian_attested": p.guardian_attested_at is not None,
    }


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()
