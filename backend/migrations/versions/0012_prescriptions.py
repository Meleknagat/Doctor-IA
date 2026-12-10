"""Add patient-authorized prescriptions and prescription-context messaging.

Revision ID: 0012_prescriptions
Revises: 0011_gastroai_explicit_shares
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0012_prescriptions"
down_revision: Union[str, None] = "0011_gastroai_explicit_shares"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if "prescriptions" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "prescriptions",
            sa.Column("id", sa.String(length=32), nullable=False),
            sa.Column("profile_id", sa.String(length=32), nullable=False),
            sa.Column("report_id", sa.String(length=32), nullable=True),
            sa.Column("relationship_id", sa.String(length=32), nullable=True),
            sa.Column("clinician_user_id", sa.String(length=32), nullable=True),
            sa.Column("organization_id", sa.String(length=32), nullable=True),
            sa.Column("items", sa.Text(), nullable=False),
            sa.Column("instructions", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("pharmacy_response", sa.Text(), nullable=True),
            sa.Column("dispensed_items", sa.Text(), nullable=True),
            sa.Column("patient_authorized_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("dispensed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "status IN ('awaiting_patient_authorization', 'sent', 'accepted', "
                "'clarification_requested', 'clarification_answered', 'rejected', "
                "'dispensed', 'cancelled')",
                name="ck_prescriptions_status",
            ),
            sa.ForeignKeyConstraint(["profile_id"], ["profiles.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["report_id"], ["reports.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(
                ["relationship_id"], ["care_relationships.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["clinician_user_id"], ["users.id"], ondelete="SET NULL"
            ),
            sa.ForeignKeyConstraint(
                ["organization_id"], ["organizations.id"], ondelete="SET NULL"
            ),
            sa.PrimaryKeyConstraint("id"),
        )

    for column in (
        "profile_id",
        "report_id",
        "relationship_id",
        "clinician_user_id",
        "organization_id",
    ):
        _ensure_index(
            "prescriptions",
            op.f("ix_prescriptions_" + column),
            [column],
        )
    _ensure_index(
        "prescriptions",
        "ix_prescriptions_profile_created",
        ["profile_id", "created_at"],
    )
    _ensure_index(
        "prescriptions",
        "ix_prescriptions_pharmacy_status",
        ["organization_id", "status"],
    )

    _ensure_nullable_reference(
        "medications",
        "source_prescription_id",
        "fk_medications_source_prescription",
    )
    _ensure_index(
        "medications",
        op.f("ix_medications_source_prescription_id"),
        ["source_prescription_id"],
    )
    _ensure_nullable_reference(
        "pharmacy_stock_movements",
        "prescription_id",
        "fk_pharmacy_stock_movements_prescription",
    )
    _ensure_index(
        "pharmacy_stock_movements",
        op.f("ix_pharmacy_stock_movements_prescription_id"),
        ["prescription_id"],
    )
    _ensure_nullable_reference(
        "secure_conversations",
        "prescription_id",
        "fk_secure_conversations_prescription",
    )
    _ensure_index(
        "secure_conversations",
        "ix_secure_conversations_prescription_id",
        ["prescription_id"],
    )

    if _index_exists("secure_conversations", "uq_secure_conversations_relationship"):
        if not _index_has_where(
            "secure_conversations",
            "uq_secure_conversations_relationship",
            "prescription_id IS NULL",
        ):
            op.drop_index(
                "uq_secure_conversations_relationship",
                table_name="secure_conversations",
            )
            _ensure_index(
                "secure_conversations",
                "uq_secure_conversations_relationship",
                ["relationship_id"],
                unique=True,
                sqlite_where=sa.text("prescription_id IS NULL"),
                postgresql_where=sa.text("prescription_id IS NULL"),
            )
    else:
        _ensure_index(
            "secure_conversations",
            "uq_secure_conversations_relationship",
            ["relationship_id"],
            unique=True,
            sqlite_where=sa.text("prescription_id IS NULL"),
            postgresql_where=sa.text("prescription_id IS NULL"),
        )
    _ensure_index(
        "secure_conversations",
        "uq_secure_conversations_prescription",
        ["prescription_id"],
        unique=True,
        sqlite_where=sa.text("prescription_id IS NOT NULL"),
        postgresql_where=sa.text("prescription_id IS NOT NULL"),
    )

    reason_check = next(
        (
            constraint
            for constraint in sa.inspect(op.get_bind()).get_check_constraints(
                "pharmacy_stock_movements"
            )
            if constraint["name"] == "ck_pharmacy_stock_movement_reason"
        ),
        None,
    )
    if reason_check is None or "dispensing" not in reason_check["sqltext"]:
        with op.batch_alter_table("pharmacy_stock_movements") as batch:
            if reason_check is not None:
                batch.drop_constraint(
                    "ck_pharmacy_stock_movement_reason",
                    type_="check",
                )
            batch.create_check_constraint(
                "ck_pharmacy_stock_movement_reason",
                "reason IN ('opening_balance', 'delivery', 'correction', 'dispensing')",
            )

    op.execute(
        "UPDATE organizations SET review_state = 'admin_approved', "
        "reviewed_at = COALESCE(reviewed_at, created_at) "
        "WHERE kind = 'pharmacy' AND review_state IN "
        "('pending_review', 'needs_information')"
    )


def _ensure_index(
    table: str,
    name: str,
    columns: list[str],
    *,
    unique: bool = False,
    sqlite_where=None,
    postgresql_where=None,
) -> None:
    if not _index_exists(table, name):
        op.create_index(
            name,
            table,
            columns,
            unique=unique,
            sqlite_where=sqlite_where,
            postgresql_where=postgresql_where,
        )


def _ensure_nullable_reference(table: str, column: str, constraint_name: str) -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {item["name"] for item in inspector.get_columns(table)}
    foreign_keys = {item.get("name") for item in inspector.get_foreign_keys(table)}
    needs_column = column not in columns
    needs_foreign_key = constraint_name not in foreign_keys
    if not needs_column and not needs_foreign_key:
        return
    with op.batch_alter_table(table) as batch:
        if needs_column:
            batch.add_column(sa.Column(column, sa.String(length=32), nullable=True))
        if needs_foreign_key:
            batch.create_foreign_key(
                constraint_name,
                "prescriptions",
                [column],
                ["id"],
                ondelete="CASCADE" if table == "secure_conversations" else "SET NULL",
            )


def _index_exists(table: str, name: str) -> bool:
    return any(
        index["name"] == name
        for index in sa.inspect(op.get_bind()).get_indexes(table)
    )


def _index_has_where(table: str, name: str, predicate: str) -> bool:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        sql = bind.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?",
            (name,),
        ).scalar()
        return bool(sql and predicate.casefold() in sql.casefold())
    index = next(
        (
            item
            for item in sa.inspect(bind).get_indexes(table)
            if item["name"] == name
        ),
        None,
    )
    if not index:
        return False
    options = index.get("dialect_options") or {}
    where = options.get(f"{bind.dialect.name}_where")
    return bool(where and predicate.casefold() in str(where).casefold())


def downgrade() -> None:
    raise RuntimeError(
        "Prescription and dispensing history is retained; "
        "this migration is intentionally irreversible."
    )
