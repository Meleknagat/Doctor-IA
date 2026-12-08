from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import MetaData, Table, create_engine, inspect, select

from app.db import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
BASELINE = "0001_pre_verification"
HEAD = "0005_secure_messaging"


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
                }:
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
            version = connection.exec_driver_sql(
                "SELECT version_num FROM alembic_version"
            ).scalar_one()
            assert version == HEAD
    finally:
        engine.dispose()
