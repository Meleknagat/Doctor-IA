# Deployment notes

The supported deployment is the Docker Compose stack at the repository root (`compose.yaml`):

| Service | Image | Exposed | Data |
|---|---|---|---|
| `web` | `frontend/Dockerfile` (Next.js standalone, Node 24) | `${WEB_PORT:-3000}` | none |
| `api` | `backend/Dockerfile` (FastAPI, Python 3.13) | internal `:8000` | volume `apidata` (encrypted uploads, model cache) |
| `db` | `pgvector/pgvector:pg17` | internal `:5432` | volume `pgdata` |
| `ollama` (profile `llm`) | `ollama/ollama` | internal `:11434` | volume `ollama` |

```sh
cp .env.example .env
# fill POSTGRES_PASSWORD, JWT_SECRET, FIELD_ENCRYPTION_KEY (commands are in the file)
docker compose build
docker compose up -d db
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d
# optional local LLM:  docker compose --profile llm up -d && docker compose exec ollama ollama pull qwen2.5:3b
#                      then set LLM_PROVIDER=ollama in .env and restart api
# optional local STT:  WITH_VOICE=true and STT_PROVIDER=onnx_whisper in .env, then rebuild api
```

The browser only ever talks to `web`. Next proxies `/api/*` to `api` over the internal network, so the session cookie is first-party and the API is never published.

## Schema migrations

Production schema changes are explicit deployment steps. The API does **not** create tables or run Alembic on production startup. Local development and tests retain the `Base.metadata.create_all` bootstrap.

For a **fresh database**, build the API image, start PostgreSQL, apply all revisions, and only then start the application:

```sh
docker compose build api
docker compose up -d db
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d api web
```

For an **existing database with no Alembic version table**, first take and verify a restorable database backup, stop the API and other writers, and confirm the schema exactly matches the pre-verification baseline represented by revision `0001_pre_verification`. That baseline reflects the schema produced by the pre-verification SQLAlchemy models; it does not create `clinician_verifications`. If the schema has drifted or that table already exists, stop and reconcile manually—do not blindly stamp or upgrade.

```sh
docker compose build api
docker compose up -d db
docker compose stop api
docker compose run --rm --no-deps api alembic stamp 0001_pre_verification
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d api web
```

`stamp` records the baseline revision only; it does not inspect, create, or repair tables. `upgrade head` then adds the clinician-verification table and its unique clinician index without changing existing rows. Review the migration SQL and run it against a restored backup/staging copy before production. Do not use `alembic downgrade`: these initial revisions intentionally refuse downgrade because dropping application tables or verification review records would lose data.

## Supabase PostgreSQL migration

Supabase can host the application's PostgreSQL database, but it does not host the FastAPI service or the uploaded document files. The migration script below copies database rows only; do not deploy file-upload/download features on an ephemeral filesystem until the encrypted files have also been moved to durable private object storage.

Before importing:

1. Create a Supabase project and take a separate backup of `backend/.data/medverse.db`. Stop the local API and any other process that can write to SQLite.
2. Keep the existing `FIELD_ENCRYPTION_KEY`. If it is not already set in `backend/.env`, the development key is in the ignored file `backend/.data/dev_field_key`. Never generate a replacement for this migration. Keep `JWT_SECRET` too if existing login sessions should remain valid.
3. In `backend/.env` (not the repository-root `.env`), set `DATABASE_URL` to the PostgreSQL connection string from Supabase. Use a connection method reachable from your machine, and include `?sslmode=require` (or stronger). Do not paste the URL into source code, commit it, or share it in chat.
4. From the `backend` directory, migrate the empty Supabase database to the current schema:

   ```powershell
   python -m alembic upgrade head
   ```

5. Before starting the API against Supabase, run the guarded import from the same directory:

   ```powershell
   python -m scripts.migrate_sqlite_to_postgres
   ```

The importer requires the source and target schemas to be at the repository's Alembic head, checks the existing encryption key against encrypted source fields, refuses a non-empty target, copies rows in a transaction, and synchronizes PostgreSQL integer sequences. It never changes the SQLite source. If validation or copying fails, fix the cause and use a fresh/empty target rather than attempting an overwrite. To import a different SQLite file, pass `--source C:\path\to\backup.db`.

After import, verify the row counts and application login before switching production traffic. Keep the database URL, `FIELD_ENCRYPTION_KEY`, and `JWT_SECRET` in deployment secrets. Run Alembic upgrades as a deployment step before starting the API.

**Still separate from this database migration:** encrypted uploads currently live under `STORAGE_DIR` (locally `backend/.data/storage`). The importer does not transfer them, and Supabase Storage is not yet wired into the API. Move them to private durable storage and update the API storage adapter before relying on existing document attachments or deploying the API on a filesystem that is not persistent. Supabase alone also does not deploy the frontend or FastAPI backend.

## Production checklist

1. **HTTPS.** Put a TLS reverse proxy (Caddy, Traefik, nginx) in front of `web`. Then set `COOKIE_SECURE=true` and `PUBLIC_URL=https://…`.
2. **Secrets.**
   - Generate `JWT_SECRET` and `FIELD_ENCRYPTION_KEY` once and keep them in a secret store.
   - **Losing `FIELD_ENCRYPTION_KEY` makes every encrypted field and upload unreadable.**
3. **Data mode.** `DATA_MODE=real` refuses demo seeding and blocks external LLM providers for health data unless `EXTERNAL_LLM_PHI_ALLOWED=true`. Set that only with a signed data-processing agreement.
4. **Retention.**
   - Schedule `docker compose exec api python -m app.retention` daily. It completes account deletions after the 7-day grace period; it also runs at every API start.
5. **Backups.** Back up `pgdata` and `apidata` together; uploads are encrypted with the same key as the database fields.
6. **pgvector.** After the first API start, run the following to add the vector column and HNSW index. They are not used by search yet; see `docs/KNOWN_LIMITATIONS.md`.
   ```sh
   docker compose exec db psql -U medverse -d medverse -f /docker-entrypoint-initdb.d/10-pgvector.sql
   ```
7. **Logs.**
   - Request logs carry the method, route template, status and timing only. Bodies, query strings and message content are never logged.
   - Ship them, and the `audit_logs` table, to your log store.

> Status: these files were written and reviewed but **not built or run** on the development machine (its Docker daemon was off). Run `docker compose up --build` once and report issues before relying on them.
