"""Add internal clinician verification review state.

Revision ID: 0002_clinician_verifications
Revises: 0001_pre_verification
Create Date: 2026-12-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_clinician_verifications"
down_revision: Union[str, None] = "0001_pre_verification"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "clinician_verifications",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("clinician_user_id", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewer_user_id", sa.String(length=32), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["clinician_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_clinician_verifications_clinician_user_id",
        "clinician_verifications",
        ["clinician_user_id"],
        unique=True,
    )


def downgrade() -> None:
    raise RuntimeError(
        "Clinician verification rows may contain review history; this migration is intentionally irreversible."
    )
