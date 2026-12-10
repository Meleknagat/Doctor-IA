"""Database schema. Sensitive free text uses EncryptedText / EncryptedJSON (encrypted at rest)."""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .crypto import EncryptedText
from .db import Base, JSONText


def uid() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    return datetime.now(timezone.utc)


class EncryptedJSON(TypeDecorator):
    impl = EncryptedText
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else json.dumps(value, ensure_ascii=False)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return None


TS = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(EncryptedText)
    role: Mapped[str] = mapped_column(String(16), default="patient")  # patient | clinician | pharmacy | admin
    locale: Mapped[str] = mapped_column(String(8), default="fr")
    region: Mapped[str] = mapped_column(String(8), default="TN")
    low_bandwidth: Mapped[bool] = mapped_column(Boolean, default=False)
    reduced_motion: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False)

    profiles: Mapped[list[Profile]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Profile(Base):
    """A person whose health data is managed. The account holder owns 'self' plus dependants."""

    __tablename__ = "profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    display_name: Mapped[str] = mapped_column(EncryptedText)
    relationship_to_owner: Mapped[str] = mapped_column(String(16), default="self")
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sex: Mapped[str] = mapped_column(String(16), default="unspecified")
    allergies: Mapped[list | None] = mapped_column(EncryptedJSON, default=list)
    conditions: Mapped[list | None] = mapped_column(EncryptedJSON, default=list)
    guardian_attested_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)

    owner: Mapped[User] = relationship(back_populates="profiles")


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scope: Mapped[str] = mapped_column(String(32))  # core | voice | browser_stt | sharing
    version: Mapped[str] = mapped_column(String(16))
    granted: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class Consultation(Base):
    __tablename__ = "consultations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    persona_id: Mapped[str] = mapped_column(String(32), default="nour")
    language: Mapped[str] = mapped_column(String(8), default="fr")
    mode: Mapped[str] = mapped_column(String(16), default="text")
    status: Mapped[str] = mapped_column(String(16), default="active")  # active|completed|escalated
    triage_level: Mapped[str | None] = mapped_column(String(16), nullable=True)
    frame: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    chief_complaint_label: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)
    completed_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)

    messages: Mapped[list[Message]] = relationship(
        back_populates="consultation", cascade="all, delete-orphan", order_by="Message.seq"
    )


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    consultation_id: Mapped[str] = mapped_column(ForeignKey("consultations.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))  # patient | assistant | safety
    content: Mapped[str] = mapped_column(EncryptedText)
    input_mode: Mapped[str] = mapped_column(String(16), default="text")
    meta: Mapped[dict | None] = mapped_column(JSONText, nullable=True)  # never PHI: slot ids, rule ids
    created_at: Mapped[datetime] = mapped_column(TS, default=now)

    consultation: Mapped[Consultation] = relationship(back_populates="messages")


class GastroAIConversation(Base):
    __tablename__ = "gastroai_conversations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    owner_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)

    messages: Mapped[list[GastroAIMessage]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="GastroAIMessage.seq",
    )
    shares: Mapped[list[GastroAIShare]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )


class GastroAIMessage(Base):
    __tablename__ = "gastroai_messages"
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_gastroai_messages_role",
        ),
        UniqueConstraint(
            "conversation_id",
            "seq",
            name="uq_gastroai_messages_conversation_seq",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("gastroai_conversations.id", ondelete="CASCADE"), index=True
    )
    seq: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)

    conversation: Mapped[GastroAIConversation] = relationship(
        back_populates="messages"
    )


class GastroAIShare(Base):
    __tablename__ = "gastroai_shares"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("gastroai_conversations.id", ondelete="CASCADE"), index=True
    )
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    clinician_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    summary: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    revoked_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)

    conversation: Mapped[GastroAIConversation] = relationship(back_populates="shares")


class SafetyEvent(Base):
    __tablename__ = "safety_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    consultation_id: Mapped[str | None] = mapped_column(
        ForeignKey("consultations.id", ondelete="CASCADE"), nullable=True
    )
    level: Mapped[str] = mapped_column(String(16))
    rule_ids: Mapped[list] = mapped_column(JSONText)
    protocol_version: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(16), default="consultation")
    acknowledged_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    consultation_id: Mapped[str | None] = mapped_column(
        ForeignKey("consultations.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), default="draft")
    # draft | shared | approved | rejected | changes_requested
    content: Mapped[dict] = mapped_column(EncryptedJSON)
    integrity_hash: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(8), default="fr")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)

    reviews: Mapped[list[ReportReview]] = relationship(
        back_populates="report", cascade="all, delete-orphan", order_by="ReportReview.created_at"
    )


class ReportReview(Base):
    __tablename__ = "report_reviews"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)
    reviewer_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(24))  # approve | reject | request_changes
    comments: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    corrections: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)

    report: Mapped[Report] = relationship(back_populates="reviews")


class ShareGrant(Base):
    __tablename__ = "share_grants"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    report_id: Mapped[str] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    grantee_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    granted_by_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    message: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    revoked_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(EncryptedText)
    mime: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(24), default="processing")
    doc_type: Mapped[str] = mapped_column(String(24), default="other")
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    collected_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class LabResult(Base):
    __tablename__ = "lab_results"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    analyte_code: Mapped[str] = mapped_column(String(32), index=True)
    analyte_label: Mapped[str] = mapped_column(String(128))
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(24), default="")
    ref_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    ref_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    flag: Mapped[str] = mapped_column(String(12), default="unknown")
    page: Mapped[int] = mapped_column(Integer, default=1)
    line_no: Mapped[int] = mapped_column(Integer, default=0)
    raw_line: Mapped[str] = mapped_column(EncryptedText)
    collected_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class Medication(Base):
    __tablename__ = "medications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(EncryptedText)
    strength: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    instructions: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    prescriber: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    source_prescription_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "prescriptions.id",
            ondelete="SET NULL",
            name="fk_medications_source_prescription",
        ),
        nullable=True,
        index=True,
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    reminder_times: Mapped[list] = mapped_column(JSONText, default=list)
    started_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    stopped_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class MedicationLog(Base):
    __tablename__ = "medication_logs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    medication_id: Mapped[str] = mapped_column(ForeignKey("medications.id", ondelete="CASCADE"), index=True)
    scheduled_for: Mapped[str] = mapped_column(String(16))  # YYYY-MM-DDTHH:MM local
    status: Mapped[str] = mapped_column(String(12))  # taken | skipped
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class Appointment(Base):
    __tablename__ = "appointments"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(EncryptedText)
    clinician_name: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    location: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    starts_at: Mapped[datetime] = mapped_column(TS)
    notes: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    prep_questions: Mapped[list | None] = mapped_column(EncryptedJSON, default=list)
    report_id: Mapped[str | None] = mapped_column(ForeignKey("reports.id", ondelete="SET NULL"), nullable=True)
    handoff_clinician_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="planned")
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    transcript: Mapped[str] = mapped_column(EncryptedText)
    mood: Mapped[int | None] = mapped_column(Integer, nullable=True)
    energy: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(12), default="text")
    duration_s: Mapped[float | None] = mapped_column(Float, nullable=True)
    tags: Mapped[list] = mapped_column(JSONText, default=list)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class TimelineEvent(Base):
    __tablename__ = "timeline_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(EncryptedText)
    detail: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    ref_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    ref_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    severity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(TS, default=now, index=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    title: Mapped[str] = mapped_column(EncryptedText)
    body: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    link: Mapped[str | None] = mapped_column(String(255), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    publisher: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(String(512))
    license: Mapped[str] = mapped_column(String(255))
    language: Mapped[str] = mapped_column(String(8), default="en")
    retrieved_on: Mapped[str] = mapped_column(String(10))
    content_hash: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(Integer, default=1)


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    source_id: Mapped[str] = mapped_column(ForeignKey("knowledge_sources.id", ondelete="CASCADE"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(JSONText)
    embedding_model: Mapped[str] = mapped_column(String(64))


class AuditLog(Base):
    """Append-only. No API updates or deletes rows. Never stores message content."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(TS, default=now, index=True)
    actor_user_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    actor_role: Mapped[str | None] = mapped_column(String(16), nullable=True)
    action: Mapped[str] = mapped_column(String(64), index=True)
    object_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    object_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSONText, nullable=True)


class ClinicianVerification(Base):
    """Internal admin review state only; it does not assert external credential verification."""

    __tablename__ = "clinician_verifications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    clinician_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="pending_review")
    requested_at: Mapped[datetime] = mapped_column(TS, default=now)
    reviewer_user_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)


class CareRelationship(Base):
    """Patient-authorized clinician access to the owner's self profile summary only."""

    __tablename__ = "care_relationships"
    __table_args__ = (
        CheckConstraint("scope = 'profile_summary'", name="ck_care_relationships_scope"),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')",
            name="ck_care_relationships_status",
        ),
        CheckConstraint(
            "initiated_by IN ('patient', 'clinician')",
            name="ck_care_relationships_initiated_by",
        ),
        Index(
            "uq_care_relationships_active_profile_clinician",
            "profile_id",
            "clinician_user_id",
            unique=True,
            sqlite_where=text(
                "revoked_at IS NULL AND status IN ('pending', 'accepted')"
            ),
            postgresql_where=text(
                "revoked_at IS NULL AND status IN ('pending', 'accepted')"
            ),
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    clinician_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    scope: Mapped[str] = mapped_column(String(32), default="profile_summary")
    status: Mapped[str] = mapped_column(
        String(16), default="accepted", server_default=text("'accepted'")
    )
    initiated_by: Mapped[str] = mapped_column(
        String(16), default="patient", server_default=text("'patient'")
    )
    granted_at: Mapped[datetime] = mapped_column(TS, default=now)
    revoked_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)


class Organization(Base):
    """Organization request with internal administrative review only."""

    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("kind IN ('clinic', 'pharmacy')", name="ck_organizations_kind"),
        CheckConstraint(
            "review_state IN ('pending_review', 'admin_approved', 'admin_rejected', "
            "'needs_information', 'suspended')",
            name="ck_organizations_review_state",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(16))
    review_state: Mapped[str] = mapped_column(String(24), default="pending_review")
    created_by_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    reviewer_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)
    reviewed_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)


class OrganizationMembership(Base):
    """Records the requester as a member; membership grants no patient-data access."""

    __tablename__ = "organization_memberships"
    __table_args__ = (
        Index(
            "uq_organization_memberships_organization_user",
            "organization_id",
            "user_id",
            unique=True,
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class OrganizationReviewMessage(Base):
    """Encrypted internal-review exchange; never copied to the audit log."""

    __tablename__ = "organization_review_messages"
    __table_args__ = (
        CheckConstraint(
            "author_role IN ('admin', 'owner')",
            name="ck_organization_review_messages_author_role",
        ),
        Index(
            "ix_organization_review_messages_organization_created",
            "organization_id",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    author_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    author_role: Mapped[str] = mapped_column(String(8))
    content: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class PharmacyInventoryItem(Base):
    """Organization-owned stock record entered and maintained by pharmacy staff."""

    __tablename__ = "pharmacy_inventory_items"
    __table_args__ = (
        CheckConstraint("quantity_on_hand >= 0", name="ck_pharmacy_inventory_quantity"),
        CheckConstraint("reorder_threshold >= 0", name="ck_pharmacy_inventory_threshold"),
        Index("ix_pharmacy_inventory_organization_name", "organization_id", "name"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    strength: Mapped[str | None] = mapped_column(String(80), nullable=True)
    quantity_on_hand: Mapped[int] = mapped_column(Integer, default=0)
    reorder_threshold: Mapped[int] = mapped_column(Integer, default=0)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_by_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)


class PharmacyStockMovement(Base):
    """Audit-friendly quantity change; dispensing movements link to the order."""

    __tablename__ = "pharmacy_stock_movements"
    __table_args__ = (
        CheckConstraint("quantity_change != 0", name="ck_pharmacy_stock_movement_nonzero"),
        CheckConstraint(
            "reason IN ('opening_balance', 'delivery', 'correction', 'dispensing')",
            name="ck_pharmacy_stock_movement_reason",
        ),
        CheckConstraint(
            "resulting_quantity >= 0", name="ck_pharmacy_stock_movement_result_nonnegative"
        ),
        Index("ix_pharmacy_stock_movements_item_created", "item_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    item_id: Mapped[str] = mapped_column(
        ForeignKey("pharmacy_inventory_items.id", ondelete="CASCADE"), index=True
    )
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    quantity_change: Mapped[int] = mapped_column(Integer)
    resulting_quantity: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(24))
    actor_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    prescription_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "prescriptions.id",
            ondelete="SET NULL",
            name="fk_pharmacy_stock_movements_prescription",
        ),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(TS, default=now)


class Prescription(Base):
    """Clinician-issued order routed to one pharmacy after patient authorization."""

    __tablename__ = "prescriptions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('awaiting_patient_authorization', 'sent', 'accepted', "
            "'clarification_requested', 'clarification_answered', 'rejected', "
            "'dispensed', 'cancelled')",
            name="ck_prescriptions_status",
        ),
        Index("ix_prescriptions_profile_created", "profile_id", "created_at"),
        Index("ix_prescriptions_pharmacy_status", "organization_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    report_id: Mapped[str | None] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL"), nullable=True, index=True
    )
    relationship_id: Mapped[str | None] = mapped_column(
        ForeignKey("care_relationships.id", ondelete="SET NULL"), nullable=True, index=True
    )
    clinician_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    items: Mapped[list] = mapped_column(EncryptedJSON)
    instructions: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="awaiting_patient_authorization")
    pharmacy_response: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    dispensed_items: Mapped[list | None] = mapped_column(EncryptedJSON, nullable=True)
    patient_authorized_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
    dispensed_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)


class SecureConversation(Base):
    """Patient-initiated message thread bound to one consented care relationship."""

    __tablename__ = "secure_conversations"
    __table_args__ = (
        Index(
            "uq_secure_conversations_relationship",
            "relationship_id",
            unique=True,
            sqlite_where=text("prescription_id IS NULL"),
            postgresql_where=text("prescription_id IS NULL"),
        ),
        Index(
            "uq_secure_conversations_prescription",
            "prescription_id",
            unique=True,
            sqlite_where=text("prescription_id IS NOT NULL"),
            postgresql_where=text("prescription_id IS NOT NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    relationship_id: Mapped[str] = mapped_column(
        ForeignKey("care_relationships.id", ondelete="CASCADE"), index=True
    )
    prescription_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "prescriptions.id",
            ondelete="CASCADE",
            name="fk_secure_conversations_prescription",
        ),
        nullable=True,
        index=True,
    )
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    patient_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    clinician_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    consent_version: Mapped[str] = mapped_column(String(32))
    patient_consented_at: Mapped[datetime] = mapped_column(TS, default=now)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    updated_at: Mapped[datetime] = mapped_column(TS, default=now, onupdate=now)


class SecureMessage(Base):
    """Encrypted, text-only message; no content is copied to the audit log."""

    __tablename__ = "secure_messages"
    __table_args__ = (
        Index("ix_secure_messages_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("secure_conversations.id", ondelete="CASCADE"), index=True
    )
    sender_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    content: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(TS, default=now)
    read_at: Mapped[datetime | None] = mapped_column(TS, nullable=True)
