"""Passwords, sign in tokens, role checks and the sign in rate limit."""

from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Candidate, Company, User

ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


# ------------------------------------------------------------------ passwords
def hash_password(password: str, rounds: int = 12) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds)).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


# --------------------------------------------------------------------- tokens
def create_token(user: User, minutes: int | None = None) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=minutes or settings.token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def _unauthorized(detail: str = "sign in required") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, headers={"WWW-Authenticate": "Bearer"})


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise _unauthorized()
    try:
        payload = jwt.decode(credentials.credentials, get_settings().secret_key, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as err:
        raise _unauthorized("session expired or invalid, please sign in again") from err
    user = db.get(User, user_id)
    if user is None:
        raise _unauthorized("account not found")
    if user.suspended:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "this account is suspended")
    return user


def require_role(*roles: str) -> Callable[..., User]:
    """Dependency that lets only the given roles through."""

    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "your role cannot use this endpoint")
        return user

    return checker


require_seeker = require_role("seeker")
require_company = require_role("company")
require_admin = require_role("admin")
require_signed_in = current_user


def seeker_profile(user: User = Depends(require_seeker), db: Session = Depends(get_db)) -> Candidate:
    candidate = db.query(Candidate).filter(Candidate.user_id == user.id).one_or_none()
    if candidate is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "seeker profile not found")
    return candidate


def company_profile(user: User = Depends(require_company), db: Session = Depends(get_db)) -> Company:
    company = db.query(Company).filter(Company.user_id == user.id).one_or_none()
    if company is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "company profile not found")
    return company


# --------------------------------------------------------- anonymous seeker ids
def anonymous_id(company_id: int, candidate_id: int) -> str:
    """Stable per company id for a seeker in Suggested candidates.

    An HMAC keyed by the server secret: two companies get different ids for
    the same seeker, and nobody can reverse an id without the key.
    """
    key = get_settings().secret_key.encode("utf-8")
    digest = hmac.new(key, f"{company_id}:{candidate_id}".encode(), hashlib.sha256).hexdigest()
    return "S-" + digest[:8].upper()


# ------------------------------------------------------------ rate limiting
class LoginLimiter:
    """Sliding one minute window of failed sign ins per email."""

    def __init__(self) -> None:
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _window(self, email: str, now: float) -> deque[float]:
        q = self._failures.setdefault(email, deque())
        while q and now - q[0] > 60:
            q.popleft()
        return q

    def check(self, email: str) -> None:
        limit = get_settings().login_attempts_per_minute
        with self._lock:
            if len(self._window(email, time.monotonic())) >= limit:
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "too many failed attempts, try again in a minute")

    def fail(self, email: str) -> None:
        with self._lock:
            self._window(email, time.monotonic()).append(time.monotonic())

    def clear(self, email: str) -> None:
        with self._lock:
            self._failures.pop(email, None)


def get_limiter(request: Request) -> LoginLimiter:
    return request.app.state.login_limiter
