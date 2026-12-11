import secrets
import string
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models import AuditLog, User

ROLES = ("student", "teacher", "institution_admin")
LEVELS = ("middle_school", "high_school", "university")
LANGUAGES = ("ko", "vi", "en")

_bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt(rounds=12)).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def _token(sub: str, kind: str, ttl: timedelta) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": sub, "type": kind, "iat": now, "exp": now + ttl, "jti": secrets.token_hex(8)},
                      s.jwt_secret, algorithm=s.jwt_algorithm)


def create_tokens(user_id: str) -> dict:
    s = get_settings()
    return {"access_token": _token(user_id, "access", timedelta(minutes=s.access_token_minutes)),
            "refresh_token": _token(user_id, "refresh", timedelta(days=s.refresh_token_days)),
            "token_type": "bearer"}


def decode_token(token: str, kind: str) -> str:
    s = get_settings()
    try:
        data = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    if data.get("type") != kind:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong token type")
    return data["sub"]


def get_optional_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
                      db: Session = Depends(get_db)) -> User | None:
    if not creds:
        return None
    return db.get(User, decode_token(creds.credentials, "access"))


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    return user


def require_role(*roles: str):
    def dep(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient role")
        return user
    return dep


def join_code(n: int = 6) -> str:
    alphabet = string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789"
    return "".join(secrets.choice(alphabet) for _ in range(n))


def audit(db: Session, action: str, user: User | None = None, organization_id: str | None = None, **meta):
    db.add(AuditLog(action=action, user_id=user.id if user else None, organization_id=organization_id, metadata_json=meta))


class RateLimiter:
    """In-memory sliding-window limiter for AI endpoints (per user or client IP).
    Sufficient for a single-process MVP; replace with Redis for multi-instance."""

    def __init__(self):
        self.hits: dict[str, deque] = defaultdict(deque)

    def __call__(self, request: Request, user: User | None = Depends(get_optional_user)):
        limit = get_settings().ai_rate_limit_per_minute
        key = user.id if user else (request.client.host if request.client else "anon")
        q, now = self.hits[key], time.monotonic()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "AI rate limit reached. Try again in a minute.")
        q.append(now)


ai_rate_limit = RateLimiter()
