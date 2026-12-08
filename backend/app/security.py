"""Authentication (Argon2id + JWT in httpOnly cookie) and role-based access control."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import ClinicianVerification, Profile, User

COOKIE_NAME = "mv_session"
_ph = PasswordHasher()
settings = get_settings()


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def password_problems(password: str) -> list[str]:
    problems = []
    if len(password) < 10:
        problems.append("min_length_10")
    if password.lower() == password or password.upper() == password:
        problems.append("mixed_case")
    if not any(c.isdigit() for c in password):
        problems.append("digit")
    return problems


def create_token(user: User) -> str:
    payload = {
        "sub": user.id,
        "role": user.role,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_ttl_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.jwt_ttl_minutes * 60,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:]
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not_authenticated")
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_session")
    user = db.get(User, payload.get("sub"))
    if not user or user.disabled:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_session")
    request.state.user_id = user.id
    return user


def require_role(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "forbidden")
        return user

    return dep


def clinician_is_approved(db: Session, clinician_id: str) -> bool:
    verification = db.query(ClinicianVerification).filter(
        ClinicianVerification.clinician_user_id == clinician_id
    ).first()
    return bool(verification and verification.status == "admin_approved")


def require_approved_clinician():
    def dep(
        user: User = Depends(require_role("clinician")),
        db: Session = Depends(get_db),
    ) -> User:
        if not clinician_is_approved(db, user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "clinician_not_approved")
        return user

    return dep


def owned_profile(db: Session, user: User, profile_id: str) -> Profile:
    """Strict ownership check: patients (and guardians) only reach profiles they own."""
    if user.role != "patient":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="patient_role_required")
    profile = db.get(Profile, profile_id)
    if not profile or profile.owner_user_id != user.id:
        # 404, not 403: do not reveal that another user's profile exists
        raise HTTPException(status.HTTP_404_NOT_FOUND, "profile_not_found")
    return profile
