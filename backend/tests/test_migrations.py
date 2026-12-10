from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, create_engine, inspect, select, text

from app.db import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
BASELINE = "0001_pre_verification"
HEAD = "0012_prescriptions"


def _migration_config(connection) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.attributes["connection"] = connection
    return config


def test_fresh_database_upgrade_creates_baseline_then_current_schema():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            config = _migration_config(connection)
            command.upgrade(config, BASELINE)

            names_at_baseline = set(inspect(connection).get_table_names())
            expected_baseline_tables = set(Base.metadata.tables) - {
                "clinician_verifications",
                "care_relationships",
                "organizations",
                "organization_memberships",
                "secure_conversations",
                "secure_messages",
                "pharmacy_inventory_items",
                "pharmacy_stock_movements",
                "organization_review_messages",
                "gastroai_conversations",
                "gastroai_messages",
                "gastroai_shares",
                "prescriptions",
            }
            assert names_at_baseline - {"alembic_version"} == expected_baseline_tables

            command.upgrade(config, "head")
            names_at_head = set(inspect(connection).get_table_names())
            assert names_at_head == set(Base.metadata.tables) | {"alembic_version"}
            indexes = inspect(connection).get_indexes("care_relationships")
            assert any(
                index["name"] == "uq_care_relationships_active_profile_clinician"
                and index["unique"]
                for index in indexes
            )
            care_constraints = inspect(connection).get_check_constraints(
                "care_relationships"
            )
            assert {item["name"] for item in care_constraints} == {
                "ck_care_relationships_scope",
                "ck_care_relationships_status",
                "ck_care_relationships_initiated_by",
            }
            organization_indexes = inspect(connection).get_indexes("organization_memberships")
            assert any(
                index["name"] == "uq_organization_memberships_organization_user"
                and index["unique"]
                for index in organization_indexes
            )
            conversation_indexes = inspect(connection).get_indexes("secure_conversations")
            assert any(
                index["name"] == "uq_secure_conversations_relationship"
                and index["unique"]
                for index in conversation_indexes
            )
            pharmacy_indexes = inspect(connection).get_indexes("pharmacy_inventory_items")
            assert any(
                index["name"] == "ix_pharmacy_inventory_organization_name"
                for index in pharmacy_indexes
            )
            inventory_constraints = inspect(connection).get_check_constraints(
                "pharmacy_inventory_items"
            )
            assert {item["name"] for item in inventory_constraints} == {
                "ck_pharmacy_inventory_quantity",
                "ck_pharmacy_inventory_threshold",
            }
            movement_constraints = inspect(connection).get_check_constraints(
                "pharmacy_stock_movements"
            )
            assert {item["name"] for item in movement_constraints} == {
                "ck_pharmacy_stock_movement_nonzero",
                "ck_pharmacy_stock_movement_reason",
                "ck_pharmacy_stock_movement_result_nonnegative",
            }
            review_message_constraints = inspect(connection).get_check_constraints(
                "organization_review_messages"
            )
            assert {item["name"] for item in review_message_constraints} == {
                "ck_organization_review_messages_author_role",
            }
            organization_constraints = inspect(connection).get_check_constraints("organizations")
            assert {item["name"] for item in organization_constraints} == {
                "ck_organizations_kind",
                "ck_organizations_review_state",
            }
            version_table = Table("alembic_version", MetaData(), autoload_with=connection)
            assert connection.execute(select(version_table.c.version_num)).scalar_one() == HEAD
            command.check(config)
    finally:
        engine.dispose()


def test_stamp_baseline_then_upgrade_preserves_existing_rows():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            legacy_metadata = MetaData()
            for table in Base.metadata.sorted_tables:
                if table.name not in {
                    "clinician_verifications",
                    "care_relationships",
                    "organizations",
                    "organization_memberships",
                    "secure_conversations",
                    "secure_messages",
                    "pharmacy_inventory_items",
                    "pharmacy_stock_movements",
                    "organization_review_messages",
                    "gastroai_conversations",
                    "gastroai_messages",
                    "gastroai_shares",
                    "prescriptions",
                }:
                    if table.name == "medications":
                        Table(
                            table.name,
                            legacy_metadata,
                            *[
                                column._copy()
                                for column in table.columns
                                if column.name != "source_prescription_id"
                            ],
                        )
                    else:
                        table.to_metadata(legacy_metadata)
            legacy_metadata.create_all(connection)

            users = legacy_metadata.tables["users"]
            connection.execute(
                users.insert().values(
                    id="existing-user",
                    email="existing@example.test",
                    password_hash="existing-hash",
                    display_name="encrypted-existing-display-name",
                    role="patient",
                    locale="fr",
                    region="TN",
                    low_bandwidth=False,
                    reduced_motion=False,
                    created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                    disabled=False,
                )
            )
            assert "alembic_version" not in inspect(connection).get_table_names()

            config = _migration_config(connection)
            command.stamp(config, BASELINE)
            command.upgrade(config, "head")

            saved_user = connection.execute(
                select(users.c.id, users.c.email).where(users.c.id == "existing-user")
            ).one()
            assert saved_user == ("existing-user", "existing@example.test")
            assert "clinician_verifications" in inspect(connection).get_table_names()
            assert "care_relationships" in inspect(connection).get_table_names()
            assert "organizations" in inspect(connection).get_table_names()
            assert "organization_memberships" in inspect(connection).get_table_names()
            assert "secure_conversations" in inspect(connection).get_table_names()
            assert "secure_messages" in inspect(connection).get_table_names()
            assert "organization_review_messages" in inspect(connection).get_table_names()
            assert "gastroai_conversations" in inspect(connection).get_table_names()
            assert "gastroai_messages" in inspect(connection).get_table_names()
            assert "gastroai_shares" in inspect(connection).get_table_names()
            version = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            assert version == HEAD
    finally:
        engine.dispose()


def test_upgrade_completes_tables_precreated_by_development_create_all():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            config = _migration_config(connection)
            command.upgrade(config, "0011_gastroai_explicit_shares")

            # The dev API calls create_all; it can create new tables but cannot
            # add columns to tables already made by an older migration.
            Base.metadata.create_all(connection)
            inspector = inspect(connection)
            assert "prescriptions" in inspector.get_table_names()
            assert "source_prescription_id" not in {
                column["name"] for column in inspector.get_columns("medications")
            }

            command.upgrade(config, "head")

            inspector = inspect(connection)
            assert "source_prescription_id" in {
                column["name"] for column in inspector.get_columns("medications")
            }
            assert "prescription_id" in {
                column["name"]
                for column in inspector.get_columns("pharmacy_stock_movements")
            }
            assert "prescription_id" in {
                column["name"] for column in inspector.get_columns("secure_conversations")
            }
            version = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            assert version == HEAD
    finally:
        engine.dispose()


def test_existing_care_relationships_remain_accepted_after_upgrade():
    engine = create_engine("sqlite://")
    try:
        with engine.begin() as connection:
            config = _migration_config(connection)
            command.upgrade(config, "0007_organization_review_messages")

            metadata = MetaData()
            users = Table("users", metadata, autoload_with=connection)
            profiles = Table("profiles", metadata, autoload_with=connection)
            organizations = Table("organizations", metadata, autoload_with=connection)
            relationships = Table(
                "care_relationships", metadata, autoload_with=connection
            )
            created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
            for user_id, role in (("patient", "patient"), ("clinician", "clinician")):
                connection.execute(
                    users.insert().values(
                        id=user_id,
                        email=f"{user_id}@example.test",
                        password_hash="existing-hash",
                        display_name=f"encrypted-{user_id}",
                        role=role,
                        locale="en",
                        region="TN",
                        low_bandwidth=False,
                        reduced_motion=False,
                        created_at=created_at,
                        disabled=False,
                    )
                )
            connection.execute(
                profiles.insert().values(
                    id="patient-profile",
                    owner_user_id="patient",
                    display_name="encrypted-patient",
                    relationship_to_owner="self",
                    birth_year=None,
                    sex="unspecified",
                    allergies=None,
                    conditions=None,
                    guardian_attested_at=None,
                    created_at=created_at,
                )
            )
            connection.execute(
                organizations.insert().values(
                    id="existing-pharmacy",
                    name="Existing pharmacy",
                    kind="pharmacy",
                    review_state="pending_review",
                    created_by_user_id="patient",
                    reviewer_user_id=None,
                    created_at=created_at,
                    updated_at=created_at,
                    reviewed_at=None,
                )
            )
            connection.execute(
                relationships.insert().values(
                    id="existing-relationship",
                    profile_id="patient-profile",
                    clinician_user_id="clinician",
                    scope="profile_summary",
                    granted_at=created_at,
                    revoked_at=None,
                )
            )

            command.upgrade(config, "head")
            status = connection.execute(
                text(
                    "SELECT status FROM care_relationships "
                    "WHERE id = 'existing-relationship'"
                )
            ).scalar_one()
            assert status == "accepted"
            initiated_by = connection.execute(
                text(
                    "SELECT initiated_by FROM care_relationships "
                    "WHERE id = 'existing-relationship'"
                )
            ).scalar_one()
            assert initiated_by == "patient"
            pharmacy_state = connection.execute(
                text(
                    "SELECT review_state FROM organizations "
                    "WHERE id = 'existing-pharmacy'"
                )
            ).scalar_one()
            assert pharmacy_state == "admin_approved"
    finally:
        engine.dispose()
