from app.config import normalize_database_url


def test_plain_postgresql_urls_use_psycopg_three():
    assert normalize_database_url(
        "postgresql://user:pass@db.example.test:5432/medverse?sslmode=require"
    ) == (
        "postgresql+psycopg://user:pass@db.example.test:5432/medverse"
        "?sslmode=require"
    )
    assert normalize_database_url(
        "postgres://user:pass@db.example.test/medverse"
    ) == "postgresql+psycopg://user:pass@db.example.test/medverse"


def test_explicit_driver_and_sqlite_urls_are_unchanged():
    postgres_url = "postgresql+psycopg://user:pass@db.example.test/medverse"
    sqlite_url = "sqlite:///./.data/medverse.db"

    assert normalize_database_url(postgres_url) == postgres_url
    assert normalize_database_url(sqlite_url) == sqlite_url
