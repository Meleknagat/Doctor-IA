from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Column, MetaData, String, Table, create_engine, func, select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Profile, User
from scripts.migrate_sqlite_to_postgres import copy_rows

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _head_revision() -> str:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return ScriptDirectory.from_config(config).get_current_head()


def _create_migrated_test_database(engine) -> None:
    Base.metadata.create_all(engine)
    version_table = Table(
        "alembic_version",
        MetaData(),
        Column("version_num", String(32), primary_key=True),
    )
    version_table.create(engine)
    with engine.begin() as connection:
        connection.execute(
            version_table.insert().values(version_num=_head_revision())
        )


def test_copy_preserves_encrypted_fields_and_refuses_a_second_import(tmp_path):
    source_engine = create_engine(f"sqlite:///{(tmp_path / 'source.db').as_posix()}")
    target_engine = create_engine(f"sqlite:///{(tmp_path / 'target.db').as_posix()}")
    try:
        _create_migrated_test_database(source_engine)
        _create_migrated_test_database(target_engine)
        with Session(source_engine) as session:
            user = User(
                id="patient-1",
                email="patient@example.test",
                password_hash="hashed-password",
                display_name="Patient Name",
            )
            profile = Profile(
                id="profile-1",
                owner=user,
                display_name="Patient Profile",
                allergies=["pollen"],
            )
            session.add_all([user, profile])
            session.commit()

        copied = copy_rows(source_engine, target_engine)

        with Session(target_engine) as session:
            saved_user = session.get(User, "patient-1")
            saved_profile = session.get(Profile, "profile-1")
            assert saved_user.display_name == "Patient Name"
            assert saved_profile.display_name == "Patient Profile"
            assert saved_profile.allergies == ["pollen"]
        assert copied["users"] == 1
        assert copied["profiles"] == 1

        with pytest.raises(RuntimeError, match="not empty"):
            copy_rows(source_engine, target_engine)

        with target_engine.connect() as connection:
            assert connection.scalar(select(func.count()).select_from(User.__table__)) == 1
    finally:
        source_engine.dispose()
        target_engine.dispose()


def test_copy_rejects_an_encryption_key_mismatch_before_writing(
    tmp_path, monkeypatch
):
    from cryptography.fernet import Fernet

    from app import crypto

    source_engine = create_engine(f"sqlite:///{(tmp_path / 'source.db').as_posix()}")
    target_engine = create_engine(f"sqlite:///{(tmp_path / 'target.db').as_posix()}")
    try:
        _create_migrated_test_database(source_engine)
        _create_migrated_test_database(target_engine)
        with Session(source_engine) as session:
            session.add(
                User(
                    id="patient-1",
                    email="patient@example.test",
                    password_hash="hashed-password",
                    display_name="Patient Name",
                )
            )
            session.commit()

        monkeypatch.setattr(crypto, "_fernet", Fernet(Fernet.generate_key()))
        with pytest.raises(RuntimeError, match="FIELD_ENCRYPTION_KEY"):
            copy_rows(source_engine, target_engine)

        with target_engine.connect() as connection:
            assert connection.scalar(select(func.count()).select_from(User.__table__)) == 0
    finally:
        source_engine.dispose()
        target_engine.dispose()
