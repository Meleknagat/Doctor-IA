"""Copy the local SQLite application's rows into a freshly migrated PostgreSQL database."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from cryptography.fernet import InvalidToken
from sqlalchemy import (
    DateTime,
    Integer,
    Text,
    cast,
    create_engine,
    func,
    inspect,
    insert,
    select,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.pool import NullPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import DATA_DIR, get_settings, normalize_database_url  # noqa: E402
from app.crypto import EncryptedText, decrypt_bytes  # noqa: E402
from app.db import Base  # noqa: E402
from app.models import EncryptedJSON  # noqa: E402,F401
from app import models  # noqa: E402,F401

BATCH_SIZE = 500


def current_head() -> str:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    head = ScriptDirectory.from_config(config).get_current_head()
    if head is None:
        raise RuntimeError("No Alembic head revision is configured.")
    return head


def _revision(connection) -> str:
    if "alembic_version" not in inspect(connection).get_table_names():
        raise RuntimeError("Database has no Alembic version table; migrate it to head first.")
    revisions = connection.execute(
        text("SELECT version_num FROM alembic_version")
    ).scalars().all()
    if len(revisions) != 1:
        raise RuntimeError("Expected exactly one Alembic revision in the database.")
    return revisions[0]


def _require_schema(connection, expected_revision: str) -> None:
    revision = _revision(connection)
    if revision != expected_revision:
        raise RuntimeError(
            f"Database revision is {revision}, expected {expected_revision}; "
            "run Alembic upgrade head first."
        )
    existing_tables = set(inspect(connection).get_table_names())
    missing_tables = set(Base.metadata.tables) - existing_tables
    if missing_tables:
        raise RuntimeError(
            "Database schema is missing application tables; run Alembic upgrade head first."
        )


def _verify_encryption_key(connection) -> None:
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if not isinstance(column.type, (EncryptedText, EncryptedJSON)):
                continue
            result = connection.execute(select(cast(column, Text))).scalars()
            while True:
                batch = result.fetchmany(BATCH_SIZE)
                if not batch:
                    break
                for token in batch:
                    if token is None:
                        continue
                    try:
                        plaintext = decrypt_bytes(token.encode("ascii"))
                        if isinstance(column.type, EncryptedJSON):
                            json.loads(plaintext.decode("utf-8"))
                    except (InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as exc:
                        raise RuntimeError(
                            "FIELD_ENCRYPTION_KEY cannot decrypt all encrypted source fields; "
                            "no data was copied."
                        ) from exc


def _normalize_row(table, row: dict) -> dict:
    for column in table.columns:
        value = row[column.name]
        if (
            isinstance(column.type, DateTime)
            and column.type.timezone
            and isinstance(value, datetime)
            and value.tzinfo is None
        ):
            row[column.name] = value.replace(tzinfo=timezone.utc)
    return row


def _sync_postgres_sequences(connection) -> None:
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if (
                not column.primary_key
                or not isinstance(column.type, Integer)
                or column.autoincrement is False
            ):
                continue
            sequence_name = connection.scalar(
                select(func.pg_get_serial_sequence(table.fullname, column.name))
            )
            if sequence_name is None:
                continue
            max_value = connection.scalar(select(func.max(column)))
            if max_value is not None:
                connection.execute(
                    text(
                        "SELECT setval(CAST(:sequence_name AS regclass), "
                        ":max_value, true)"
                    ),
                    {"sequence_name": sequence_name, "max_value": max_value},
                )


def copy_rows(source_engine: Engine, target_engine: Engine) -> dict[str, int]:
    """Copy app rows, refusing non-head schemas, wrong keys, and non-empty targets."""
    expected_revision = current_head()
    with source_engine.connect() as source:
        _require_schema(source, expected_revision)
        _verify_encryption_key(source)
        with target_engine.begin() as target:
            _require_schema(target, expected_revision)
            for table in Base.metadata.sorted_tables:
                if target.scalar(select(func.count()).select_from(table)):
                    raise RuntimeError(
                        "Target database is not empty; refusing to overwrite application data."
                    )

            copied: dict[str, int] = {}
            for table in Base.metadata.sorted_tables:
                result = source.execute(select(table))
                count = 0
                while True:
                    batch = result.mappings().fetchmany(BATCH_SIZE)
                    if not batch:
                        break
                    rows = [_normalize_row(table, dict(row)) for row in batch]
                    target.execute(insert(table), rows)
                    count += len(rows)
                copied[table.name] = count

            if target.dialect.name == "postgresql":
                _sync_postgres_sequences(target)
            return copied


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source",
        type=Path,
        default=DATA_DIR / "medverse.db",
        help="SQLite source database (default: backend/.data/medverse.db)",
    )
    args = parser.parse_args()

    if not args.source.is_file():
        raise SystemExit(f"SQLite source database does not exist: {args.source}")

    settings = get_settings()
    target_url = normalize_database_url(settings.database_url)
    if not target_url.startswith("postgresql+psycopg://"):
        raise SystemExit("Set DATABASE_URL to the Supabase PostgreSQL connection string first.")

    from sqlalchemy.engine import make_url

    if make_url(target_url).query.get("sslmode") not in {
        "require",
        "verify-ca",
        "verify-full",
    }:
        raise SystemExit("Supabase DATABASE_URL must include sslmode=require (or stronger).")

    source_url = f"sqlite:///{args.source.resolve().as_posix()}"
    source_engine = create_engine(source_url)
    target_engine = create_engine(target_url, poolclass=NullPool, pool_pre_ping=True)
    try:
        copied = copy_rows(source_engine, target_engine)
    finally:
        source_engine.dispose()
        target_engine.dispose()

    print("Copied rows:")
    for table_name, count in copied.items():
        print(f"  {table_name}: {count}")
    print("SQLite source was not modified.")


if __name__ == "__main__":
    main()
