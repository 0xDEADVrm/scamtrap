"""Accounts, sign-in and who may do what.

An officer works on their own cases and may take on live chats nobody has yet.
A supervisor can read every case and stop any chat, but cannot run one.
"""
import hashlib
import hmac
import re
import secrets
import threading
import time

from fastapi import HTTPException, Request
from sqlalchemy import delete, func, select

from . import config, evidence
from .db import AccessLog, Case, Login, Session, User

ROLES = ("officer", "supervisor")
UNASSIGNED = "Unassigned"
COOKIE = "scamtrap_session"
IDLE, LONGEST = 3600, 12 * 3600  # seconds
TRIES, LOCK = 5, 300
OPEN_PATHS = {"/api/login", "/api/session"}
_N, _R, _P = 2**15, 8, 3
_hashing = threading.Semaphore(2)  # each hash needs about 32 MB
_guard = threading.Lock()
_failures: dict[str, list[float]] = {}


def hash_password(password: str, salt: str = "") -> str:
    salt = salt or secrets.token_hex(16)
    with _hashing:
        h = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=_N, r=_R, p=_P, maxmem=2**27)
    return f"{salt}${h.hex()}"


_DUMMY = hash_password(secrets.token_hex(8))


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---- accounts, managed from the command line (app/users.py)

def save_user(db, username: str, name: str, role: str, password: str) -> User:
    username, name = username.strip().lower(), name.strip()
    if not re.fullmatch(r"[a-z0-9._-]{2,40}", username):
        raise ValueError("Use 2 to 40 letters, digits, dots, dashes or underscores for the username")
    if not name or len(name) > 80 or name.lower() == UNASSIGNED.lower():
        raise ValueError("Enter the person's name, up to 80 characters")
    if role not in ROLES:
        raise ValueError("The role must be officer or supervisor")
    if db.scalar(select(User).where(User.username == username)):
        raise ValueError(f"{username} already exists. Use the password command to change its password")
    user = User(username=username, name=name, role=role, password=_checked(password), active=True)
    db.add(user)
    db.flush()
    record(db, username, "account_created")
    return user


def _checked(password: str) -> str:
    if not 12 <= len(password) <= 200:
        raise ValueError("Use a password of at least 12 characters")
    return hash_password(password)


def find(db, username: str) -> User:
    user = db.scalar(select(User).where(User.username == username.strip().lower()))
    if not user:
        raise ValueError(f"No account named {username}")
    return user


def set_password(db, username: str, password: str) -> None:
    user = find(db, username)
    user.password = _checked(password)
    db.execute(delete(Login).where(Login.user_id == user.id))
    record(db, user.username, "password_changed")


def set_active(db, username: str, active: bool) -> None:
    user = find(db, username)
    user.active = active
    db.execute(delete(Login).where(Login.user_id == user.id))
    record(db, user.username, "account_enabled" if active else "account_disabled")


def record(db, username: str, event: str) -> None:
    db.add(AccessLog(ts=evidence.now(), username=username[:40], event=event))


# ---- signing in

def sign_in(username: str, password: str) -> tuple[str, dict]:
    username, now = username.strip().lower(), time.time()
    with _guard:
        for k in [k for k, v in _failures.items() if v[-1] < now - LOCK]:
            del _failures[k]
        recent = _failures.setdefault(username, [])
        if len(recent) >= TRIES:
            raise HTTPException(429, "Too many failed attempts. Try again in 5 minutes")
        # Counted before checking, so parallel guesses cannot slip past the limit.
        recent.append(now)
    with Session() as db:
        user = db.scalar(select(User).where(User.username == username))
        stored = user.password if user else _DUMMY
        right = hmac.compare_digest(stored, hash_password(password, stored.split("$")[0]))
        if not (user and right and user.active):
            # An unknown name is not kept: people sometimes type a password there.
            record(db, user.username if user else "(unknown)", "sign_in_failed")
            db.commit()
            raise HTTPException(401, "Wrong username or password")
        with _guard:
            _failures.pop(username, None)
        db.execute(delete(Login).where((Login.last_used < now - IDLE) | (Login.created < now - LONGEST)))
        token = secrets.token_urlsafe(32)
        db.add(Login(token_hash=_token_hash(token), user_id=user.id, created=now, last_used=now))
        record(db, username, "signed_in")
        db.commit()
        return token, public(user)


def sign_out(token: str | None) -> None:
    if not token:
        return
    with Session() as db:
        row = db.get(Login, _token_hash(token))
        if row:
            record(db, db.get(User, row.user_id).username, "signed_out")
            db.delete(row)
            db.commit()


def current(token: str | None, active: bool = True) -> User | None:
    """The signed-in user. active=False is a background refresh, which must not keep
    an unattended screen signed in."""
    if not token:
        return None
    now = time.time()
    with Session() as db:
        row = db.get(Login, _token_hash(token))
        if not row or row.last_used < now - IDLE or row.created < now - LONGEST:
            return None
        user = db.get(User, row.user_id)
        if not user or not user.active:
            return None
        if active and row.last_used < now - 30:
            row.last_used = now
            db.commit()
        return user


def public(user: User | None) -> dict | None:
    return {"username": user.username, "name": user.name, "role": user.role} if user else None


def any_accounts() -> bool:
    with Session() as db:
        return bool(db.scalar(select(func.count()).select_from(User)))


def guard(request: Request) -> None:
    """Runs before every API route. Only the sign-in paths are open."""
    if request.url.path in OPEN_PATHS:
        return
    user = current(request.cookies.get(COOKIE), request.headers.get("x-background") != "1")
    if not user:
        raise HTTPException(401, "Sign in to continue")
    request.state.user = user


# ---- permissions

def sees(user: User, case: Case) -> bool:
    return user.role == "supervisor" or case.owner_id == user.id or case.officer == UNASSIGNED


def runs(user: User, case: Case) -> bool:
    return user.role == "officer" and case.owner_id == user.id


def actor(user: User) -> dict:
    return {"officer": user.name, "username": user.username}


def need(ok: bool, message: str) -> None:
    if not ok:
        raise HTTPException(403, message)


def cookie_options() -> dict:
    return {"httponly": True, "samesite": "strict", "secure": config.HTTPS, "path": "/"}
