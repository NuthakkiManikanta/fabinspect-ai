"""Local bearer sessions and account administration."""
from collections import deque
from hashlib import sha256
import re
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, time
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from backend.database import Audit, Token, User

hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
dummy = hasher.hash(token_urlsafe(32))
bearer = HTTPBearer(auto_error=False)
ROLES = {"ADMIN", "OPERATOR", "VIEWER"}


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=256)


def add_user(session, username, password, role):
    username = username.lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,64}", username) or not 12 <= len(password) <= 256 or role not in ROLES:
        raise ValueError("Use a valid username, role and a password of at least 12 characters")
    user = User(id=str(uuid4()), username=username, password_hash=hasher.hash(password), role=role)
    session.add(user)
    session.flush()
    return user


def audit(session, request, user, action, resource, outcome="OK"):
    session.add(Audit(request=request.state.request_id, user=user, action=action,
                      resource=resource, outcome=outcome))


def digest(token):
    return sha256(token.encode()).hexdigest()


class LoginLimiter:
    def __init__(self, settings):
        self.times = deque()
        self.lock = Lock()
        self.settings = settings

    def consume(self):
        with self.lock:
            now = monotonic()
            while self.times and self.times[0] <= now - self.settings.login_window_seconds:
                self.times.popleft()
            if len(self.times) >= self.settings.login_attempts:
                raise HTTPException(429, "Login rate limit reached",
                                    headers={"Retry-After": str(self.settings.login_window_seconds)})
            self.times.append(now)


def login(request, credentials):
    app = request.app.state
    app.limiter.consume()
    with app.db.transaction() as session:
        user = session.scalar(select(User).where(User.username == credentials.username.lower()))
        try:
            valid = hasher.verify(user.password_hash if user else dummy, credentials.password)
        except (VerificationError, InvalidHashError):
            valid = False
        if valid and user and user.active:
            token = token_urlsafe(32)
            session.execute(delete(Token).where(Token.expires <= time()))
            session.add(Token(digest=digest(token), user_id=user.id, expires=time() + app.settings.session_seconds))
            audit(session, request, user.id, "login", "session")
            return {"access_token": token, "token_type": "bearer", "expires_in": app.settings.session_seconds}
        audit(session, request, user.id if user else None, "login", "session", "DENIED")
    raise HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Bearer"})


def current_user(request: Request, auth: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if auth and len(auth.credentials) <= 128:
        with request.app.state.db.sessions() as session:
            token = session.get(Token, digest(auth.credentials))
            user = session.get(User, token.user_id) if token and token.expires > time() else None
            if user and user.active:
                request.state.token_digest = token.digest
                return user
    raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})


def roles(*allowed):
    def require(user=Depends(current_user)):
        if user.role not in allowed:
            raise HTTPException(403, "Insufficient permissions")
        return user
    return require
