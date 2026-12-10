"""Allow patients to share an edited GastroAI summary with an authorized clinician.

Revision ID: 0011_gastroai_explicit_shares
Revises: 0010_gastroai_conversations
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011_gastroai_explicit_shares"
down_revision: Union[str, None] = "0010_gastroai_conversations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "gastroai_shares",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("conversation_id", sa.String(length=32), nullable=False),
        sa.Column("profile_id", sa.String(length=32), nullable=False),
        sa.Column("clinician_user_id", sa.String(length=32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["gastroai_conversations.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["clinician_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gastroai_shares_conversation_id",
        "gastroai_shares",
        ["conversation_id"],
    )
    op.create_index(
        "ix_gastroai_shares_profile_id",
        "gastroai_shares",
        ["profile_id"],
    )
    op.create_index(
        "ix_gastroai_shares_clinician_user_id",
        "gastroai_shares",
        ["clinician_user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_gastroai_shares_clinician_user_id",
        table_name="gastroai_shares",
    )
    op.drop_index("ix_gastroai_shares_profile_id", table_name="gastroai_shares")
    op.drop_index(
        "ix_gastroai_shares_conversation_id",
        table_name="gastroai_shares",
    )
    op.drop_table("gastroai_shares")
