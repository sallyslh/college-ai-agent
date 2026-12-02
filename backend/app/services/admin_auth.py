"""
Admin login: a single shared password (settings.admin_password), not a
per-admin account -- there's currently exactly one admin (the college
owner) and no stated need for multiple named admin identities. Same
opaque-bearer-token pattern as student auth (services/auth.py) -- a
random token stored server-side in admin_sessions, no JWT. If multiple
named admins are ever needed, this is the one file that would change
(an admin_users table + per-user check) -- the conversation tables
themselves don't assume anything about how admin auth works.
"""

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException

from app.config import settings
from app.database.session import get_cursor

SESSION_LIFETIME = timedelta(hours=12)


def login(password: str) -> str:
    if password != settings.admin_password:
        raise HTTPException(status_code=401, detail="Incorrect password.")

    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + SESSION_LIFETIME
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO admin_sessions (token, expires_at) VALUES (%s, %s)",
            (token, expires_at),
        )
    return token


def get_current_admin(authorization: str = Header(None)) -> None:
    """
    FastAPI dependency for admin-only routes. Expects
    'Authorization: Bearer <token>'. Raises 401 for anything that isn't a
    real, unexpired session. Returns nothing meaningful (there's only one
    admin identity) -- its presence as a dependency is the actual check.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not logged in.")

    token = authorization.removeprefix("Bearer ").strip()
    with get_cursor() as cur:
        cur.execute("SELECT expires_at FROM admin_sessions WHERE token = %s", (token,))
        session = cur.fetchone()

    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    expires_at = session["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        with get_cursor() as cur:
            cur.execute("DELETE FROM admin_sessions WHERE token = %s", (token,))
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
