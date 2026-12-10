"""Export the current Alembic schema as PostgreSQL SQL without opening a DB connection."""
from __future__ import annotations

import argparse
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import DATA_DIR, get_settings, normalize_database_url  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DATA_DIR / "supabase_schema.sql",
        help="Output SQL file (default: backend/.data/supabase_schema.sql)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the output file if it already exists",
    )
    args = parser.parse_args()

    target_url = normalize_database_url(get_settings().database_url)
    if not target_url.startswith("postgresql+psycopg://"):
        raise SystemExit("Set DATABASE_URL to the Supabase PostgreSQL connection string first.")
    if make_url(target_url).query.get("sslmode") not in {
        "require",
        "verify-ca",
        "verify-full",
    }:
        raise SystemExit("Supabase DATABASE_URL must include sslmode=require (or stronger).")

    output_path = args.output.resolve()
    if output_path.exists() and not args.force:
        raise SystemExit(
            f"Output file already exists: {output_path}. Use --force to replace it."
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    os.environ["ALEMBIC_DATABASE_URL"] = target_url
    os.environ["DATABASE_URL"] = "sqlite://"
    get_settings.cache_clear()

    from alembic import command
    from alembic.config import Config

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    with output_path.open("w", encoding="utf-8", newline="\n") as output:
        output.write("-- Generated from the current Alembic revisions; contains schema only.\n")
        with redirect_stdout(output):
            command.upgrade(config, "head", sql=True)

    print(f"Generated PostgreSQL schema SQL: {output_path}")
    print("No database connection was opened; no data was copied.")


if __name__ == "__main__":
    main()
