"""Patient-initiated, text-only conversations bound to active care consent."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import (
    CareRelationship,
    ClinicianVerification,
    Profile,
    SecureConversation,
    SecureMessage,
    User,
)
from ..security import get_current_user, require_role
from ..services import notify, iso

router = APIRouter(prefix="/api", tags=["secure-messaging"])
PROFILE_SUMMARY_SCOPE = "profile_summary"
MESSAGING_CONSENT_VERSION = "2026.12-messaging-v1"
MAX_MESSAGES_PER_THREAD = 200


class ConversationStartIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    relationship_id: str
    content: str = Field(min_length=1, max_length=4000)
    accept_messaging_notice: Literal[True]


class MessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=4000)


def _participants(db: Session, relationship: CareRelationship):
    if (
        relationship.status != "accepted"
        or relationship.revoked_at is not None
        or relationship.scope != PROFILE_SUMMARY_SCOPE
    ):
        return None
    profile = db.get(Profile, relationship.profile_id)
    patient = db.get(User, profile.owner_user_id) if profile else None
    clinician = db.get(User, relationship.clinician_user_id)
    verification = db.scalar(
        select(ClinicianVerification).where(
            ClinicianVerification.clinician_user_id == relationship.clinician_user_id
        )
    )
    if (
        not profile
        or profile.relationship_to_owner != "self"
        or not patient
        or patient.role != "patient"
        or patient.disabled
        or not clinician
        or clinician.role != "clinician"
        or clinician.disabled
        or not verification
        or verification.status != "admin_approved"
    ):
        return None
    return profile, patient, clinician


def _authorized_conversation(
    db: Session,
    user: User,
    conversation_id: str,
) -> tuple[SecureConversation, CareRelationship, Profile, User, User]:
    conversation = db.get(SecureConversation, conversation_id)
    if (
        not conversation
        or user.id not in (conversation.patient_user_id, conversation.clinician_user_id)
    ):
        raise HTTPException(404, "not_found")
    relationship = db.get(CareRelationship, conversation.relationship_id)
    if not relationship:
        raise HTTPException(404, "not_found")
    profile = db.get(Profile, conversation.profile_id)
    patient = db.get(User, conversation.patient_user_id)
    clinician = db.get(User, conversation.clinician_user_id)
    if (
        not profile
        or profile.relationship_to_owner != "self"
        or not patient
        or patient.role != "patient"
        or patient.disabled
        or profile.owner_user_id != patient.id
        or not clinician
        or clinician.role != "clinician"
        or relationship.profile_id != profile.id
        or relationship.clinician_user_id != clinician.id
    ):
        raise HTTPException(404, "not_found")
    if user.id == clinician.id and not _participants(db, relationship):
        raise HTTPException(404, "not_found")
    if user.id != patient.id and user.id != clinician.id:
        raise HTTPException(404, "not_found")
    return conversation, relationship, profile, patient, clinician


def _message_out(message: SecureMessage) -> dict:
    return {
        "id": message.id,
        "sender_user_id": message.sender_user_id,
        "content": message.content,
        "created_at": iso(message.created_at),
        "read_at": iso(message.read_at),
    }


def _notify_recipient(db: Session, recipient: User) -> None:
    titles = {
        "en": "New secure message",
        "fr": "Nouveau message sécurisé",
        "ar": "رسالة آمنة جديدة",
    }
    notify(
        db,
        recipient.id,
        "secure_message",
        titles.get(recipient.locale, titles["en"]),
        link="/messages",
    )


@router.get("/conversations")
def list_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in ("patient", "clinician"):
        raise HTTPException(403, "forbidden")
    if user.role == "clinician":
        verification = db.scalar(
            select(ClinicianVerification).where(
                ClinicianVerification.clinician_user_id == user.id
            )
        )
        if not verification or verification.status != "admin_approved":
            raise HTTPException(403, "clinician_not_approved")

    statement = (
        select(SecureConversation)
        .join(CareRelationship, CareRelationship.id == SecureConversation.relationship_id)
        .where(SecureConversation.prescription_id.is_(None))
        .order_by(SecureConversation.updated_at.desc())
        .limit(100)
    )
    if user.role == "patient":
        statement = statement.where(SecureConversation.patient_user_id == user.id)
    else:
        statement = statement.where(
            SecureConversation.clinician_user_id == user.id,
            CareRelationship.status == "accepted",
            CareRelationship.revoked_at.is_(None),
        )

    conversations = db.scalars(statement).all()
    result = []
    for conversation in conversations:
        relationship = db.get(CareRelationship, conversation.relationship_id)
        if not relationship:
            continue
        profile = db.get(Profile, conversation.profile_id)
        patient = db.get(User, conversation.patient_user_id)
        clinician = db.get(User, conversation.clinician_user_id)
        if (
            not profile
            or profile.relationship_to_owner != "self"
            or not patient
            or patient.role != "patient"
            or patient.disabled
            or profile.owner_user_id != patient.id
            or not clinician
            or clinician.role != "clinician"
            or (user.role == "patient" and patient.id != user.id)
            or (user.role == "clinician" and clinician.id != user.id)
            or relationship.profile_id != profile.id
            or relationship.clinician_user_id != clinician.id
        ):
            continue
        active = _participants(db, relationship) is not None
        if user.role == "clinician" and (not active or clinician.id != user.id):
            continue
        recipient = clinician if user.id == patient.id else patient
        unread_count = db.scalar(
            select(func.count())
            .select_from(SecureMessage)
            .where(
                SecureMessage.conversation_id == conversation.id,
                SecureMessage.sender_user_id != user.id,
                SecureMessage.read_at.is_(None),
            )
        ) or 0
        latest_at = db.scalar(
            select(func.max(SecureMessage.created_at)).where(
                SecureMessage.conversation_id == conversation.id
            )
        )
        result.append({
            "id": conversation.id,
            "relationship_id": relationship.id,
            "profile_id": profile.id,
            "counterpart_name": recipient.display_name,
            "profile_display_name": profile.display_name,
            "unread_count": unread_count,
            "last_message_at": iso(latest_at),
            "created_at": iso(conversation.created_at),
            "can_send": active,
        })

    audit(db, "secure_message.list", user, "conversation", count=len(result), scope="secure_messaging")
    return result


@router.post("/conversations")
def start_conversation(
    body: ConversationStartIn,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    content = body.content.strip()
    if not content:
        raise HTTPException(422, "message_required")

    relationship = db.scalar(
        select(CareRelationship)
        .where(CareRelationship.id == body.relationship_id)
        .with_for_update()
    )
    context = _participants(db, relationship) if relationship else None
    if not context:
        raise HTTPException(404, "not_found")
    profile, patient, clinician = context
    if patient.id != user.id:
        raise HTTPException(404, "not_found")

    conversation = db.scalar(
        select(SecureConversation).where(
            SecureConversation.relationship_id == relationship.id
        )
    )
    if conversation is None:
        conversation = SecureConversation(
            relationship_id=relationship.id,
            profile_id=profile.id,
            patient_user_id=patient.id,
            clinician_user_id=clinician.id,
            consent_version=MESSAGING_CONSENT_VERSION,
            patient_consented_at=datetime.now(timezone.utc),
        )
        db.add(conversation)
        db.flush()
    elif (
        conversation.profile_id != profile.id
        or conversation.patient_user_id != patient.id
        or conversation.clinician_user_id != clinician.id
    ):
        raise HTTPException(404, "not_found")

    message = SecureMessage(
        conversation_id=conversation.id,
        sender_user_id=user.id,
        content=content,
    )
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    _notify_recipient(db, clinician)
    audit(
        db,
        "secure_message.start",
        user,
        "conversation",
        conversation.id,
        scope="secure_messaging",
        decision="patient_initiated",
        version=MESSAGING_CONSENT_VERSION,
    )
    return {
        "id": conversation.id,
        "relationship_id": relationship.id,
        "created_at": iso(conversation.created_at),
    }


@router.get("/conversations/{conversation_id}/messages")
def read_messages(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conversation, _, _, _, _ = _authorized_conversation(db, user, conversation_id)
    now = datetime.now(timezone.utc)
    unread = db.scalars(
        select(SecureMessage).where(
            SecureMessage.conversation_id == conversation.id,
            SecureMessage.sender_user_id != user.id,
            SecureMessage.read_at.is_(None),
        )
    ).all()
    for message in unread:
        message.read_at = now

    audit(
        db,
        "secure_message.read",
        user,
        "conversation",
        conversation.id,
        commit=True,
        scope="secure_messaging",
        count=len(unread),
    )
    messages = db.scalars(
        select(SecureMessage)
        .where(SecureMessage.conversation_id == conversation.id)
        .order_by(SecureMessage.created_at.desc(), SecureMessage.id.desc())
        .limit(MAX_MESSAGES_PER_THREAD)
    ).all()
    return [_message_out(message) for message in reversed(messages)]


@router.post("/conversations/{conversation_id}/messages")
def send_message(
    conversation_id: str,
    body: MessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = body.content.strip()
    if not content:
        raise HTTPException(422, "message_required")
    conversation, _, _, patient, clinician = _authorized_conversation(
        db, user, conversation_id
    )
    relationship = db.get(CareRelationship, conversation.relationship_id)
    if not relationship or not _participants(db, relationship):
        raise HTTPException(404, "not_found")
    message = SecureMessage(
        conversation_id=conversation.id,
        sender_user_id=user.id,
        content=content,
    )
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    recipient = clinician if user.id == patient.id else patient
    _notify_recipient(db, recipient)
    audit(
        db,
        "secure_message.send",
        user,
        "conversation",
        conversation.id,
        scope="secure_messaging",
    )
    return _message_out(message)
