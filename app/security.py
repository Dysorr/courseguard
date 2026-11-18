import hashlib
import hmac
import math
import secrets
import time
from collections import deque
from dataclasses import dataclass
from threading import Lock

from fastapi import HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthSession, LoginChallenge, User
from app.audit import add_event


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class LoginLimiter:
    """Single-process limiter; fixed memory cap fails closed, never evicts live keys."""

    def __init__(self):
        self.lock = Lock()
        self.attempts = {}
        self.window = 300

    def check(self, ip, username):
        now = time.monotonic()
        keys = [(f"ip:{ip}", 20), (f"account:{digest(username)}", 5)]
        with self.lock:
            for key in list(self.attempts):
                queue = self.attempts[key]
                while queue and queue[0] <= now - self.window:
                    queue.popleft()
                if not queue:
                    del self.attempts[key]
            waits = [
                self.attempts[key][0] + self.window - now
                for key, limit in keys if len(self.attempts.get(key, ())) >= limit
            ]
            if waits or len(self.attempts) >= 10000:
                raise HTTPException(429, "Too many login attempts. Try again later.",
                                    headers={"Retry-After": str(max(1, math.ceil(max(waits, default=300))))})
            for key, _ in keys:
                self.attempts.setdefault(key, deque()).append(now)


@dataclass(frozen=True)
class Identity:
    id: int
    username: str
    display_name: str
    role: str
    token_hash: str
    csrf_hash: str


class Security:
    def __init__(self, engine, settings, clock=time.time):
        self.engine, self.settings, self.clock = engine, settings, clock
        self.limiter = LoginLimiter()

    def transport_allowed(self, request):
        if self.settings.local_http and request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise HTTPException(400, "Local HTTP mode is restricted to localhost.")

    def identity(self, request):
        token = request.cookies.get(self.settings.cookie("session"), "")
        if not token or len(token) > 128:
            return None
        with Session(self.engine) as db:
            row = db.get(AuthSession, digest(token))
            if not row or row.revoked_at is not None or row.expires_at <= int(self.clock()):
                return None
            user = db.get(User, row.user_id)
            if not user or user.role not in {"student", "instructor"}:
                return None
            return Identity(user.id, user.username, user.display_name, user.role,
                            row.token_hash, row.csrf_hash)

    def set_cookie(self, response, suffix, token, seconds):
        response.set_cookie(self.settings.cookie(suffix), token, max_age=seconds,
                            httponly=True, secure=self.settings.secure, samesite="lax", path="/")

    def clear_cookie(self, response, suffix):
        response.delete_cookie(self.settings.cookie(suffix), path="/",
                               secure=self.settings.secure, httponly=True, samesite="lax")

    def csrf_token(self, request):
        value = request.cookies.get(self.settings.cookie("csrf"), "")
        identity = request.state.identity
        if identity:
            if not value or not hmac.compare_digest(digest(value), identity.csrf_hash):
                raise HTTPException(403, "CSRF validation failed. Sign in again.")
        return value

    def challenge(self, request, response, *, login=False):
        self.transport_allowed(request)
        if request.state.identity and not login:
            return self.csrf_token(request)
        token = request.cookies.get(self.settings.cookie("preauth"), "")
        now = int(self.clock())
        with Session(self.engine) as db, db.begin():
            challenge = db.get(LoginChallenge, digest(token)) if token and len(token) <= 128 else None
            if challenge and challenge.expires_at > now:
                return token
            db.execute(delete(LoginChallenge).where(LoginChallenge.expires_at <= now))
            token = secrets.token_urlsafe(32)
            db.add(LoginChallenge(token_hash=digest(token), expires_at=now + self.settings.csrf_seconds))
        self.set_cookie(response, "preauth", token, self.settings.csrf_seconds)
        return token

    def check_csrf(self, request, token, *, login=False):
        self.transport_allowed(request)
        if request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(403, "CSRF validation failed.")
        if not isinstance(token, str) or not token or len(token) > 128:
            raise HTTPException(403, "CSRF validation failed.")
        if login:
            cookie = request.cookies.get(self.settings.cookie("preauth"), "")
            if not hmac.compare_digest(cookie, token):
                raise HTTPException(403, "CSRF validation failed.")
            with Session(self.engine) as db:
                row = db.get(LoginChallenge, digest(token))
                if not row or row.expires_at <= int(self.clock()):
                    raise HTTPException(403, "CSRF validation failed.")
        else:
            identity = request.state.identity
            if not identity or not hmac.compare_digest(digest(token), identity.csrf_hash):
                raise HTTPException(403, "CSRF validation failed.")

    def new_session(self, user_id, old_identity, challenge_token, request_id):
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        now = int(self.clock())
        with Session(self.engine) as db, db.begin():
            # Consume the challenge atomically: a replay cannot open another session.
            result = db.execute(delete(LoginChallenge).where(
                LoginChallenge.token_hash == digest(challenge_token),
                LoginChallenge.expires_at > now,
            ))
            if result.rowcount != 1:
                raise HTTPException(403, "CSRF validation failed.")
            if old_identity:
                old = db.get(AuthSession, old_identity.token_hash)
                if old:
                    old.revoked_at = now
            db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
            db.add(AuthSession(token_hash=digest(token), user_id=user_id, csrf_hash=digest(csrf),
                               expires_at=now + self.settings.session_seconds))
            add_event(db, actor_id=user_id, action="login.success",
                      resource_type="session", resource_id=None,
                      outcome="success", request_id=request_id)
        return token, csrf


def require_identity(request: Request):
    identity = request.state.identity
    if identity is None:
        raise HTTPException(401, "Authentication required.")
    return identity


def require_role(identity, role):
    if identity.role != role:
        raise HTTPException(403, "Forbidden action.")


def get_db(request: Request):
    with Session(request.app.state.engine) as db:
        db.info["request_id"] = request.state.request_id
        yield db
