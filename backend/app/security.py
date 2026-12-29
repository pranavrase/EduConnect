from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.config import settings
from app.models import User

ALGORITHM = "HS256"
RESET_MINUTES = 30
# Marks a password reset token. The login check refuses tokens that have an
# audience, and the reset check refuses those without it, so neither can be
# used in place of the other.
RESET_AUDIENCE = "password-reset"
password_hash = PasswordHash.recommended()  # Argon2

# Checked when the email is unknown, so that login takes about as long as it
# does for a real account and does not reveal which emails exist.
DUMMY_HASH = password_hash.hash("not-a-real-password")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def set_password(user: User, password: str) -> None:
    """Change the password and log the user out everywhere."""
    user.hashed_password = hash_password(password)
    user.token_version += 1


def create_access_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "ver": user.token_version,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def read_access_token(token: str) -> tuple[int, int] | None:
    """Return the user id and token version, or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "ver", "exp"]},
        )
        return int(payload["sub"]), payload["ver"]
    except (jwt.InvalidTokenError, ValueError):
        return None


def create_reset_token(user: User) -> str:
    """A token for the link in the password reset email.

    It carries the token version, which rises with every password change, so
    the link works only once.
    """
    payload = {
        "sub": str(user.id),
        "ver": user.token_version,
        "aud": RESET_AUDIENCE,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=RESET_MINUTES),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def read_reset_token(token: str) -> tuple[int, int] | None:
    """Return the user id and token version, or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            audience=RESET_AUDIENCE,
            options={"require": ["sub", "ver", "aud", "exp"]},
        )
        return int(payload["sub"]), payload["ver"]
    except (jwt.InvalidTokenError, ValueError):
        return None
