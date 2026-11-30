import hashlib
import hmac
import secrets
import threading
import time
from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config, models

_csrf_secret = (config.SECRET_KEY.encode("utf-8") if config.SECRET_KEY else secrets.token_bytes(32))
_rate_lock = threading.Lock()
_rate_buckets: dict[str, tuple[float, int]] = {}


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def csrf_for_session(session_token: str) -> str:
    return hmac.new(_csrf_secret, session_token.encode("utf-8"), hashlib.sha256).hexdigest()


def get_live_session(db: Session, session_token: str | None) -> models.UserSession | None:
    if not session_token:
        return None
    session = db.get(models.UserSession, sha256(session_token))
    if not session:
        return None
    now = models.utcnow()
    idle_limit = timedelta(minutes=config.SESSION_IDLE_TIMEOUT_MINUTES)
    if session.expires_at <= now or session.last_seen_at + idle_limit <= now:
        db.delete(session)
        db.commit()
        return None
    return session


def create_session(db: Session, response: Response, user_id: str | None = None) -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    csrf_token = csrf_for_session(token)
    now = models.utcnow()
    session = models.UserSession(
        id=sha256(token),
        csrf_hash=sha256(csrf_token),
        user_id=user_id,
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(hours=config.SESSION_MAX_AGE_HOURS),
    )
    db.add(session)
    db.commit()
    response.set_cookie(
        config.SESSION_COOKIE_NAME,
        token,
        max_age=config.SESSION_MAX_AGE_HOURS * 3600,
        httponly=True,
        secure=config.SESSION_COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return token, csrf_token


def rotate_session(db: Session, request: Request, response: Response, user_id: str) -> None:
    old = get_live_session(db, request.cookies.get(config.SESSION_COOKIE_NAME))
    if old:
        db.delete(old)
        db.commit()
    create_session(db, response, user_id)


def clear_session(db: Session, request: Request, response: Response) -> None:
    current = get_live_session(db, request.cookies.get(config.SESSION_COOKIE_NAME))
    if current:
        db.delete(current)
        db.commit()
    response.delete_cookie(
        config.SESSION_COOKIE_NAME,
        path="/",
        secure=config.SESSION_COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )


def require_session(request: Request, db: Session) -> models.UserSession:
    session = get_live_session(db, request.cookies.get(config.SESSION_COOKIE_NAME))
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue.")
    session.last_seen_at = models.utcnow()
    db.commit()
    return session


def verify_csrf_request(request: Request, db: Session) -> None:
    session_token = request.cookies.get(config.SESSION_COOKIE_NAME)
    session = get_live_session(db, session_token)
    if not session or not session_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Sign in again.")
    presented = request.headers.get("X-CSRF-Token", "")
    expected = csrf_for_session(session_token)
    if not hmac.compare_digest(presented, expected) or not hmac.compare_digest(session.csrf_hash, sha256(expected)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed.")
    session.last_seen_at = models.utcnow()
    db.commit()


def check_rate_limit(request: Request, key: str, limit: int, window_seconds: int = 60) -> None:
    now = time.monotonic()
    bucket_key = f"{key}:{request.client.host if request.client else 'unknown'}"
    with _rate_lock:
        started, count = _rate_buckets.get(bucket_key, (now, 0))
        if now - started >= window_seconds:
            started, count = now, 0
        if count >= limit:
            retry_after = max(1, int(window_seconds - (now - started)))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        _rate_buckets[bucket_key] = (started, count + 1)


def record_security_event(
    db: Session,
    user_id: str | None,
    title: str,
    description: str,
    severity: str,
    event_type: str,
) -> None:
    db.add(models.SecurityEvent(
        user_id=user_id,
        title=title[:255],
        description=description[:2000],
        severity=severity,
        type=event_type[:80],
    ))


def require_user(request: Request, db: Session) -> models.User:
    session = require_session(request, db)
    if not session.user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to continue.")
    user = db.get(models.User, session.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is no longer valid.")
    return user


def rate_limit_snapshot() -> dict[str, Any]:
    with _rate_lock:
        return {"active_buckets": len(_rate_buckets)}
