"""Persist private GastroAI conversations and encrypted messages.

Revision ID: 0010_gastroai_conversations
Revises: 0009_care_relationship_invitations
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0010_gastroai_conversations"
down_revision: Union[str, None] = "0009_care_relationship_invitations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gastroai_conversations",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("owner_user_id", sa.String(length=32), nullable=False),
        sa.Column("profile_id", sa.String(length=32), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gastroai_conversations_owner_user_id",
        "gastroai_conversations",
        ["owner_user_id"],
    )
    op.create_index(
        "ix_gastroai_conversations_profile_id",
        "gastroai_conversations",
        ["profile_id"],
    )
    op.create_table(
        "gastroai_messages",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("conversation_id", sa.String(length=32), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.CheckConstraint(
            "role IN ('user', 'assistant')",
            name="ck_gastroai_messages_role",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["gastroai_conversations.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "conversation_id",
            "seq",
            name="uq_gastroai_messages_conversation_seq",
        ),
    )
    op.create_index(
        "ix_gastroai_messages_conversation_id",
        "gastroai_messages",
        ["conversation_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_gastroai_messages_conversation_id",
        table_name="gastroai_messages",
    )
    op.drop_table("gastroai_messages")
    op.drop_index(
        "ix_gastroai_conversations_profile_id",
        table_name="gastroai_conversations",
    )
    op.drop_index(
        "ix_gastroai_conversations_owner_user_id",
        table_name="gastroai_conversations",
    )
    op.drop_table("gastroai_conversations")
