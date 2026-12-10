"""MEDVERSE AI — FastAPI application."""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .db import Base, SessionLocal, engine
from .ratelimit import RateLimitMiddleware
from .routers import (
    auth,
    care_relationships,
    clinician_verification,
    consultations,
    gastroai,
    organizations,
    pharmacy,
    prescriptions,
    profiles,
    records,
    reports,
    review,
    secure_messages,
    system,
)

settings = get_settings()


class _NoBodiesFilter(logging.Filter):
    """Defence in depth: never let request bodies or transcripts reach application logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = str(record.getMessage())
        return "transcript" not in msg.lower() and "password" not in msg.lower()


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
for h in logging.getLogger().handlers:
    h.addFilter(_NoBodiesFilter())
log = logging.getLogger("medverse.http")

@asynccontextmanager
async def lifespan(_app):
    # Keep create_all for local development and tests. Production schema changes are
    # applied explicitly with Alembic before deployment, never as an API side effect.
    if settings.app_env != "production":
        Base.metadata.create_all(engine)
    else:
        log.info("production schema must be provisioned with Alembic before startup")
    from .models import KnowledgeSource
    from .rag.core import load_seed

    with SessionLocal() as db:
        if db.query(KnowledgeSource).count() == 0:
            load_seed(db)
        from .retention import purge_deleted_accounts

        purge_deleted_accounts(db)  # completes deletions whose grace period has passed
    if get_settings().stt_warmup:
        import threading

        from .voice.providers import get_stt

        def _warm():  # load STT weights in the background so the first utterance is not slow
            stt = get_stt()
            if stt.available() and hasattr(stt, "_load"):
                try:
                    stt._load()
                except Exception as e:  # noqa: BLE001
                    log.warning("stt warm-up failed: %s", type(e).__name__)

        threading.Thread(target=_warm, daemon=True).start()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="MEDVERSE AI API",
    version="0.1.0",
    description="AI healthcare assistant platform (prototype, synthetic data). The AI is not a doctor.",
)
app.add_middleware(RateLimitMiddleware, general_limit=settings.rate_limit_per_minute, auth_limit=settings.auth_rate_limit_per_minute)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    rid = uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Request-Id"] = rid
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        # JSON / file responses never need to run or embed anything
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; sandbox"
        if "Cache-Control" not in response.headers:
            response.headers["Cache-Control"] = "no-store"
    route = request.scope.get("route")
    log.info("rid=%s %s %s %s %.0fms", rid, request.method, getattr(route, "path", "?"), response.status_code, (time.perf_counter() - start) * 1000)
    return response


for r in (auth.router, profiles.router, consultations.router, reports.router, review.router, records.router,
          gastroai.router, clinician_verification.router, care_relationships.router, organizations.router, secure_messages.router,
          pharmacy.router, prescriptions.router, system.router):
    app.include_router(r)


