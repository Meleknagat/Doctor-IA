"""Add encrypted messages for organization internal-review requests and responses.

Revision ID: 0007_organization_review_messages
Revises: 0006_pharmacy_inventory
Create Date: 2026-12-09
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_organization_review_messages"
down_revision: Union[str, None] = "0006_pharmacy_inventory"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "organization_review_messages",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("organization_id", sa.String(length=32), nullable=False),
        sa.Column("author_user_id", sa.String(length=32), nullable=False),
        sa.Column("author_role", sa.String(length=8), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "author_role IN ('admin', 'owner')",
            name="ck_organization_review_messages_author_role",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["author_user_id"], ["users.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_organization_review_messages_organization_id"),
        "organization_review_messages",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organization_review_messages_author_user_id"),
        "organization_review_messages",
        ["author_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_organization_review_messages_organization_created",
        "organization_review_messages",
        ["organization_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    raise RuntimeError(
        "Organization review messages are retained; this migration is intentionally irreversible."
    )
