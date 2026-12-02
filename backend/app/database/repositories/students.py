"""
Query functions for student accounts and their login sessions. Same
get_cursor() raw-SQL pattern as every other repository -- no ORM, no new
auth framework. Sessions are opaque bearer tokens stored server-side
(logout = delete the row), not JWTs.
"""

from datetime import datetime
from typing import Optional

from app.database.session import get_cursor
from app.database.models import Student


def create_student(full_name: str, email: str, password_hash: str) -> Student:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO students (full_name, email, password_hash)
            VALUES (%s, %s, %s)
            RETURNING *
            """,
            (full_name, email, password_hash),
        )
        return Student.from_row(cur.fetchone())


def get_student_by_email(email: str) -> Optional[Student]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM students WHERE lower(email) = lower(%s)", (email,))
        row = cur.fetchone()
        return Student.from_row(row) if row else None


def get_student_by_id(student_id: int) -> Optional[Student]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM students WHERE id = %s", (student_id,))
        row = cur.fetchone()
        return Student.from_row(row) if row else None


def create_session(token: str, student_id: int, expires_at: datetime) -> None:
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO student_sessions (token, student_id, expires_at) VALUES (%s, %s, %s)",
            (token, student_id, expires_at),
        )


def get_session(token: str) -> Optional[dict]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT student_id, expires_at FROM student_sessions WHERE token = %s",
            (token,),
        )
        return cur.fetchone()


def delete_session(token: str) -> None:
    with get_cursor() as cur:
        cur.execute("DELETE FROM student_sessions WHERE token = %s", (token,))
