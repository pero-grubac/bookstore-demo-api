from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def token_lifetime(demo: bool) -> timedelta:
    minutes = (
        settings.DEMO_ACCESS_TOKEN_EXPIRE_MINUTES
        if demo
        else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return timedelta(minutes=minutes)


def create_access_token(subject: str, demo: bool = False) -> str:
    """A signed JWT. `demo` is informational for clients (the frontend shows a
    banner); the server always reads the account's demo flag from the
    database."""
    now = datetime.now(UTC)
    payload = {"sub": subject, "iat": now, "exp": now + token_lifetime(demo)}
    payload["demo"] = demo
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> str | None:
    """Return the token subject, or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
    except jwt.InvalidTokenError:
        return None
    return payload.get("sub")
