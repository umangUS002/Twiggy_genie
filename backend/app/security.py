"""Password hashing (stdlib scrypt), opaque bearer tokens, and FastAPI auth helpers."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Header, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import AuthToken, User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def hash_password(password: str) -> str:
    """Hash password with salted scrypt (no external bcrypt/passlib pitfalls)."""
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_hex, hash_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def hash_token(raw_token: str) -> str:
    """Store only SHA-256 hash of bearer tokens in Postgres."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_bearer_token(
    db: Session,
    user: User,
    label: str = "web-session",
    is_eval: bool = False,
    ttl_hours: int = 168,
) -> tuple[str, AuthToken]:
    raw_token = f"twg_{'eval_' if is_eval else ''}{secrets.token_urlsafe(32)}"
    token_row = AuthToken(
        id=f"tok_{secrets.token_hex(12)}",
        user_id=user.id,
        token_hash=hash_token(raw_token),
        label=label,
        is_eval=is_eval,
        expires_at=utcnow() + timedelta(hours=ttl_hours),
    )
    db.add(token_row)
    db.flush()
    return raw_token, token_row


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user_id: str
    email: str
    name: str
    city: str
    diet: str
    allergens: tuple[str, ...]
    default_budget: float
    is_eval_user: bool
    token_id: str


def authenticate_bearer_token(db: Session, raw_token: str) -> AuthenticatedPrincipal | None:
    if not raw_token or len(raw_token) < 10:
        return None
    digest = hash_token(raw_token.strip())
    stmt = (
        select(AuthToken, User)
        .join(User, User.id == AuthToken.user_id)
        .where(AuthToken.token_hash == digest)
    )
    row = db.execute(stmt).first()
    if not row:
        return None
    token_row, user = row
    if token_row.revoked_at is not None:
        return None
    if ensure_aware(token_row.expires_at) <= utcnow():
        return None
    return AuthenticatedPrincipal(
        user_id=user.id,
        email=user.email,
        name=user.name,
        city=user.city,
        diet=user.diet,
        allergens=tuple(user.allergens or []),
        default_budget=float(user.default_budget or 500.0),
        is_eval_user=bool(user.is_eval_user),
        token_id=token_row.id,
    )


def extract_bearer_from_header(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    raw = extract_bearer_from_header(authorization)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "MISSING_TOKEN", "message": "Authorization: Bearer <token> header is required."},
        )
    digest = hash_token(raw.strip())
    stmt = (
        select(AuthToken, User)
        .join(User, User.id == AuthToken.user_id)
        .where(AuthToken.token_hash == digest)
    )
    row = db.execute(stmt).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Bearer token is invalid, expired, or revoked."},
        )
    token_row, user = row
    if token_row.revoked_at is not None or ensure_aware(token_row.expires_at) <= utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Bearer token is invalid, expired, or revoked."},
        )
    return user
