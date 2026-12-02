"""
Raw SQL for the escalations table -- financial aid/discount requests,
human requests, complaints. Explicit named arguments, not a generic dict --
the whole point of this table existing is to be reliable, not something
the LLM has to guess the shape of.
"""

from typing import Optional

from app.database.session import get_cursor
from app.database.models import Escalation


def create_escalation(
    reason: str,
    student_name: Optional[str] = None,
    mobile_number: Optional[str] = None,
    course_id: Optional[int] = None,
    session_id: Optional[str] = None,
) -> Escalation:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO escalations (reason, student_name, mobile_number, course_id, session_id)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING *
            """,
            (reason, student_name, mobile_number, course_id, session_id),
        )
        return Escalation.from_row(cur.fetchone())
