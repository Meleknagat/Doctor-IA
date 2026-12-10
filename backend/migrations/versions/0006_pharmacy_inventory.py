"""Add organization-scoped pharmacy inventory and stock movement history.

Revision ID: 0006_pharmacy_inventory
Revises: 0005_secure_messaging
Create Date: 2026-12-08
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_pharmacy_inventory"
down_revision: Union[str, None] = "0005_secure_messaging"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pharmacy_inventory_items",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("organization_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("strength", sa.String(length=80), nullable=True),
        sa.Column("quantity_on_hand", sa.Integer(), nullable=False),
        sa.Column("reorder_threshold", sa.Integer(), nullable=False),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("created_by_user_id", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "quantity_on_hand >= 0", name="ck_pharmacy_inventory_quantity"
        ),
        sa.CheckConstraint(
            "reorder_threshold >= 0", name="ck_pharmacy_inventory_threshold"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_pharmacy_inventory_items_organization_id"),
        "pharmacy_inventory_items",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_pharmacy_inventory_items_created_by_user_id"),
        "pharmacy_inventory_items",
        ["created_by_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_pharmacy_inventory_organization_name",
        "pharmacy_inventory_items",
        ["organization_id", "name"],
        unique=False,
    )

    op.create_table(
        "pharmacy_stock_movements",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("item_id", sa.String(length=32), nullable=False),
        sa.Column("organization_id", sa.String(length=32), nullable=False),
        sa.Column("quantity_change", sa.Integer(), nullable=False),
        sa.Column("resulting_quantity", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=24), nullable=False),
        sa.Column("actor_user_id", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "quantity_change != 0", name="ck_pharmacy_stock_movement_nonzero"
        ),
        sa.CheckConstraint(
            "reason IN ('opening_balance', 'delivery', 'correction')",
            name="ck_pharmacy_stock_movement_reason",
        ),
        sa.CheckConstraint(
            "resulting_quantity >= 0",
            name="ck_pharmacy_stock_movement_result_nonnegative",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"], ["pharmacy_inventory_items.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("item_id", "organization_id", "actor_user_id"):
        op.create_index(
            op.f("ix_pharmacy_stock_movements_" + column),
            "pharmacy_stock_movements",
            [column],
            unique=False,
        )
    op.create_index(
        "ix_pharmacy_stock_movements_item_created",
        "pharmacy_stock_movements",
        ["item_id", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    raise RuntimeError(
        "Pharmacy stock movement and inventory history is retained; "
        "this migration is intentionally irreversible."
    )
