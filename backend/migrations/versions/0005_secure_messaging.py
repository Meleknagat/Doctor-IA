"""Add patient-initiated secure messaging bound to care relationships.

Revision ID: 0005_secure_messaging
Revises: 0004_organizations
Create Date: 2026-12-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_secure_messaging"
down_revision: Union[str, None] = "0004_organizations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "secure_conversations",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("relationship_id", sa.String(length=32), nullable=False),
        sa.Column("profile_id", sa.String(length=32), nullable=False),
        sa.Column("patient_user_id", sa.String(length=32), nullable=False),
        sa.Column("clinician_user_id", sa.String(length=32), nullable=False),
        sa.Column("consent_version", sa.String(length=32), nullable=False),
        sa.Column("patient_consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["relationship_id"], ["care_relationships.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["patient_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["clinician_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_secure_conversations_relationship",
        "secure_conversations",
        ["relationship_id"],
        unique=True,
    )
    for column in ("relationship_id", "profile_id", "patient_user_id", "clinician_user_id"):
        op.create_index(
            op.f("ix_secure_conversations_" + column),
            "secure_conversations",
            [column],
            unique=False,
        )

    op.create_table(
        "secure_messages",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("conversation_id", sa.String(length=32), nullable=False),
        sa.Column("sender_user_id", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["secure_conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["sender_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_secure_messages_conversation_id"),
        "secure_messages",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_secure_messages_sender_user_id"),
        "secure_messages",
        ["sender_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_secure_messages_conversation_created",
        "secure_messages",
        ["conversation_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    raise RuntimeError(
        "Secure conversation content and consent records are retained; this migration is intentionally irreversible."
    )
