from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..llm import gastroai_service
from ..llm.gastroai_service import GastroAIUnavailable
from ..models import (
    Consultation,
    CareRelationship,
    GastroAIConversation,
    GastroAIMessage,
    GastroAIShare,
    Profile,
    User,
)
from ..safety.engine import SafetyAssessment, detect
from ..safety.normalize import detect_language
from ..security import clinician_is_approved, owned_profile, require_approved_clinician, require_role
from ..safety import engine as safety_engine
from ..services import age_of, iso, notify

router = APIRouter(prefix="/api/gastroai", tags=["GastroAI"])
MAX_CONTEXT_MESSAGES = 20
MAX_SAFETY_MESSAGES = 30


class ConversationCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str = Field(min_length=1, max_length=32)


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(min_length=1, max_length=32)
    message: str = Field(min_length=1, max_length=4000)
    include_context: bool = False


class ShareSummaryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clinician_id: str = Field(min_length=1, max_length=32)
    summary: str = Field(min_length=10, max_length=2000)


def _message_out(message: GastroAIMessage) -> dict:
    return {
        "id": message.id,
        "seq": message.seq,
        "role": message.role,
        "content": message.content,
        "created_at": iso(message.created_at),
    }


def _conversation_out(
    conversation: GastroAIConversation, include_messages: bool = False
) -> dict:
    result = {
        "id": conversation.id,
        "profile_id": conversation.profile_id,
        "title": conversation.title,
        "status": conversation.status,
        "created_at": iso(conversation.created_at),
        "updated_at": iso(conversation.updated_at),
    }
    if include_messages:
        result["messages"] = [_message_out(message) for message in conversation.messages]
    return result


def _owned_conversation(
    db: Session, user: User, conversation_id: str
) -> tuple[GastroAIConversation, Profile]:
    conversation = db.scalar(
        select(GastroAIConversation).where(
            GastroAIConversation.id == conversation_id,
            GastroAIConversation.owner_user_id == user.id,
        )
    )
    if conversation is None:
        raise HTTPException(404, "conversation_not_found")
    profile = owned_profile(db, user, conversation.profile_id)
    return conversation, profile


def _patient_context(db: Session, profile: Profile) -> str:
    parts = ["Patient context explicitly requested for this message:"]
    age = age_of(profile)
    if age is not None:
        parts.append(f"Age: {age}")
    parts.append(f"Sex recorded in profile: {profile.sex}")
    if profile.conditions:
        parts.append("Health conditions recorded: " + "; ".join(profile.conditions[:8]))
    if profile.allergies:
        parts.append("Allergies recorded: " + "; ".join(profile.allergies[:8]))
    consultations = db.scalars(
        select(Consultation)
        .where(
            Consultation.profile_id == profile.id,
            Consultation.chief_complaint_label.is_not(None),
        )
        .order_by(Consultation.updated_at.desc())
        .limit(3)
    ).all()
    complaints = [
        consultation.chief_complaint_label
        for consultation in consultations
        if consultation.chief_complaint_label
    ]
    if complaints:
        parts.append("Recent reported symptoms: " + "; ".join(complaints))
    return "\n".join(parts)


def _assess_message_safety(
    conversation: GastroAIConversation, profile: Profile, user: User, message: str
) -> SafetyAssessment:
    recent = [item for item in conversation.messages if item.role == "user"][
        -MAX_SAFETY_MESSAGES:
    ]
    findings: dict[str, dict[str, bool]] = {}
    for text in (item.content for item in recent):
        for detection in detect(text):
            if not detection.negated:
                findings[detection.concept] = {"present": True}
            elif detection.concept not in findings:
                findings[detection.concept] = {"present": False}
    language = detect_language(message)
    if language not in {"en", "fr", "ar", "tn"}:
        language = user.locale
    frame = {"findings": findings, "fields": {}, "patient": {"age": age_of(profile), "sex": profile.sex}}
    return safety_engine.evaluate(
        frame,
        lang=language,
        region=user.region or "TN",
    )


def _safety_reply(assessment: SafetyAssessment) -> str:
    lines = [assessment.headline, *assessment.instructions]
    for resource in assessment.resources:
        lines.append(f"{resource['label']}: {resource['number']}")
    lines.append(
        "MEDVERSE's warning-sign rules are an engineering draft and are not clinically validated."
    )
    return "\n".join(lines)


@router.get("/status")
def status(user: User = Depends(require_role("patient"))):
    return {
        "available": gastroai_service.available(),
        "model": "GastroAI",
    }


@router.get("/conversations")
def list_conversations(
    profile_id: str = Query(min_length=1, max_length=32),
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    owned_profile(db, user, profile_id)
    conversations = db.scalars(
        select(GastroAIConversation)
        .where(
            GastroAIConversation.owner_user_id == user.id,
            GastroAIConversation.profile_id == profile_id,
        )
        .order_by(GastroAIConversation.updated_at.desc())
    ).all()
    return [_conversation_out(conversation) for conversation in conversations]


@router.post("/conversations")
def create_conversation(
    body: ConversationCreateIn,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    profile = owned_profile(db, user, body.profile_id)
    conversation = GastroAIConversation(
        owner_user_id=user.id,
        profile_id=profile.id,
    )
    db.add(conversation)
    db.flush()
    audit(db, "gastroai.conversation.create", user, "gastroai_conversation", conversation.id)
    db.refresh(conversation)
    return _conversation_out(conversation, include_messages=True)


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    conversation, _ = _owned_conversation(db, user, conversation_id)
    return _conversation_out(conversation, include_messages=True)


@router.get("/conversations/{conversation_id}/shares")
def list_conversation_shares(
    conversation_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    conversation, _ = _owned_conversation(db, user, conversation_id)
    rows = db.execute(
        select(GastroAIShare, User.display_name)
        .join(User, GastroAIShare.clinician_user_id == User.id)
        .where(GastroAIShare.conversation_id == conversation.id)
        .order_by(GastroAIShare.created_at.desc())
    ).all()
    return [
        {
            "id": share.id,
            "clinician_name": clinician_name,
            "created_at": iso(share.created_at),
            "revoked_at": iso(share.revoked_at),
        }
        for share, clinician_name in rows
    ]


@router.post("/conversations/{conversation_id}/share-summary")
def share_summary(
    conversation_id: str,
    body: ShareSummaryIn,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    conversation, profile = _owned_conversation(db, user, conversation_id)
    if profile.relationship_to_owner != "self":
        raise HTTPException(403, "self_profile_required")
    if not any(message.role == "user" for message in conversation.messages):
        raise HTTPException(409, "conversation_has_no_patient_messages")
    clinician = db.get(User, body.clinician_id)
    if (
        not clinician
        or clinician.role != "clinician"
        or clinician.disabled
        or not clinician_is_approved(db, clinician.id)
    ):
        raise HTTPException(404, "clinician_not_found")
    relationship = db.scalar(
        select(CareRelationship).where(
            CareRelationship.profile_id == profile.id,
            CareRelationship.clinician_user_id == clinician.id,
            CareRelationship.scope == "profile_summary",
            CareRelationship.status == "accepted",
            CareRelationship.revoked_at.is_(None),
        )
    )
    if relationship is None:
        raise HTTPException(403, "active_care_relationship_required")
    summary = body.summary.strip()
    if len(summary) < 10:
        raise HTTPException(422, "summary_too_short")

    share = GastroAIShare(
        conversation_id=conversation.id,
        profile_id=profile.id,
        clinician_user_id=clinician.id,
        summary=summary,
    )
    db.add(share)
    notify(
        db,
        clinician.id,
        "gastroai_summary",
        "A patient shared a GastroAI symptom summary",
        link="/doctor-portal",
    )
    audit(
        db,
        "gastroai.summary_share",
        user,
        "gastroai_share",
        share.id,
        commit=False,
        grantee=clinician.id,
    )
    db.commit()
    db.refresh(share)
    return {
        "id": share.id,
        "clinician_name": clinician.display_name,
        "created_at": iso(share.created_at),
    }


@router.delete("/conversations/{conversation_id}/shares/{share_id}")
def revoke_summary_share(
    conversation_id: str,
    share_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    conversation, _ = _owned_conversation(db, user, conversation_id)
    share = db.scalar(
        select(GastroAIShare).where(
            GastroAIShare.id == share_id,
            GastroAIShare.conversation_id == conversation.id,
        )
    )
    if share is None:
        raise HTTPException(404, "share_not_found")
    if share.revoked_at is None:
        share.revoked_at = datetime.now(timezone.utc)
        audit(
            db,
            "gastroai.summary_share_revoke",
            user,
            "gastroai_share",
            share.id,
            commit=False,
        )
        db.commit()
    return {"ok": True}


@router.get("/shared-summaries")
def list_shared_summaries(
    user: User = Depends(require_approved_clinician()),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(GastroAIShare, Profile)
        .join(Profile, GastroAIShare.profile_id == Profile.id)
        .join(
            CareRelationship,
            and_(
                CareRelationship.profile_id == GastroAIShare.profile_id,
                CareRelationship.clinician_user_id == user.id,
                CareRelationship.scope == "profile_summary",
                CareRelationship.status == "accepted",
                CareRelationship.revoked_at.is_(None),
            ),
        )
        .where(
            GastroAIShare.clinician_user_id == user.id,
            GastroAIShare.revoked_at.is_(None),
        )
        .order_by(GastroAIShare.created_at.desc())
    ).all()
    audit(
        db,
        "gastroai.shared_summaries_list",
        user,
        "gastroai_share",
        count=len(rows),
    )
    return [
        {
            "id": share.id,
            "conversation_id": share.conversation_id,
            "profile_id": profile.id,
            "patient_name": profile.display_name,
            "summary": share.summary,
            "created_at": iso(share.created_at),
        }
        for share, profile in rows
    ]


@router.post("/chat")
def send_message(
    body: ChatIn,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    conversation, profile = _owned_conversation(db, user, body.conversation_id)
    if conversation.status != "active":
        raise HTTPException(409, "conversation_escalated")
    message_text = body.message.strip()
    if not message_text:
        raise HTTPException(422, "message_required")

    previous_max = db.scalar(
        select(GastroAIMessage.seq)
        .where(GastroAIMessage.conversation_id == conversation.id)
        .order_by(GastroAIMessage.seq.desc())
        .limit(1)
    ) or 0
    user_message = GastroAIMessage(
        conversation_id=conversation.id,
        seq=previous_max + 1,
        role="user",
        content=message_text,
    )
    conversation.title = conversation.title or message_text[:120]
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    assessment = _assess_message_safety(
        conversation, profile, user, message_text
    )
    if assessment.level in {"urgent", "emergency"}:
        reply = _safety_reply(assessment)
        if assessment.level == "emergency":
            conversation.status = "escalated"
        assistant_message = GastroAIMessage(
            conversation_id=conversation.id,
            seq=previous_max + 2,
            role="assistant",
            content=reply,
        )
        db.add(assistant_message)
        conversation.updated_at = datetime.now(timezone.utc)
        audit(
            db,
            "gastroai.safety_escalation",
            user,
            "gastroai_conversation",
            conversation.id,
            commit=False,
            level=assessment.level,
            rule_ids=[item.rule_id for item in assessment.triggered],
        )
        db.commit()
        db.refresh(assistant_message)
        return {
            "conversation": _conversation_out(conversation),
            "messages": [_message_out(user_message), _message_out(assistant_message)],
            "safety": assessment.to_dict(),
        }

    history = db.scalars(
        select(GastroAIMessage)
        .where(GastroAIMessage.conversation_id == conversation.id)
        .order_by(GastroAIMessage.seq.desc())
        .limit(MAX_CONTEXT_MESSAGES)
    ).all()
    history.reverse()
    model_messages = [
        {"role": item.role, "content": item.content} for item in history
    ]
    if body.include_context:
        model_messages[-1]["content"] = (
            f"{message_text}\n\n{_patient_context(db, profile)}"
        )
    try:
        answer = gastroai_service.chat(model_messages)
    except GastroAIUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc

    assistant_message = GastroAIMessage(
        conversation_id=conversation.id,
        seq=previous_max + 2,
        role="assistant",
        content=answer,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(assistant_message)
    audit(
        db,
        "gastroai.message",
        user,
        "gastroai_conversation",
        conversation.id,
        commit=False,
    )
    db.commit()
    db.refresh(assistant_message)
    return {
        "conversation": _conversation_out(conversation),
        "messages": [_message_out(user_message), _message_out(assistant_message)],
        "safety": assessment.to_dict(),
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    conversation, _ = _owned_conversation(db, user, conversation_id)
    db.delete(conversation)
    audit(
        db,
        "gastroai.conversation.delete",
        user,
        "gastroai_conversation",
        conversation_id,
    )
    return {"ok": True}
