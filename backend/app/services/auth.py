"""
Password hashing, session tokens, and the get_current_student dependency
that protected routes use. Deliberately simple: bcrypt for passwords, a
random opaque token stored in student_sessions for login state -- no JWT,
no external auth framework, consistent with the rest of this project
(just Postgres). No email verification or password reset in v1; there's
no email-sending capability anywhere in this project yet.
"""

import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Header, HTTPException

from app.database.models import Student
from app.database.repositories import students as students_repo

SESSION_LIFETIME = timedelta(days=30)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_session_for(student: Student) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + SESSION_LIFETIME
    students_repo.create_session(token, student.id, expires_at)
    return token


def get_current_student(authorization: str = Header(None)) -> Student:
    """
    FastAPI dependency for routes that require a logged-in student.
    Expects 'Authorization: Bearer <token>'. Raises 401 for anything
    that isn't a real, unexpired session -- missing header, malformed
    header, unknown token, or an expired one.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not logged in.")

    token = authorization.removeprefix("Bearer ").strip()
    session = students_repo.get_session(token)
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    expires_at = session["expires_at"]
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        students_repo.delete_session(token)
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    student = students_repo.get_student_by_id(session["student_id"])
    if not student:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    return student
