import os
import sys
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp(prefix="medverse-test-")
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp, 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(Path(_tmp, "storage"))
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["LLM_PROVIDER"] = "none"
os.environ["STT_PROVIDER"] = "none"
os.environ["STT_WARMUP"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(scope="session")
def app():
    from fastapi.testclient import TestClient

    from app.main import app as fastapi_app

    with TestClient(fastapi_app) as c:
        yield c


def make_client(app_client):
    from fastapi.testclient import TestClient

    return TestClient(app_client.app)


_counter = {"n": 0}


@pytest.fixture
def new_user(app):
    """Factory: registered + consented patient client."""

    def _make(role: str = "patient", locale: str = "fr"):
        from app.db import SessionLocal
        from app.models import User

        _counter["n"] += 1
        c = make_client(app)
        email = f"user{_counter['n']}@test.local"
        r = c.post("/api/auth/register", json={"email": email, "password": "Strong-Pass-123", "display_name": f"User {_counter['n']}", "locale": locale})
        assert r.status_code == 200, r.text
        c.post("/api/me/consents", json={"scope": "core", "granted": True})
        if role != "patient":
            with SessionLocal() as db:
                u = db.query(User).filter(User.email == email).one()
                u.role = role
                db.commit()
            c.post("/api/auth/login", json={"email": email, "password": "Strong-Pass-123"})
        me = c.get("/api/me").json()
        return c, me

    return _make
