"""
Self-reported module completion (student_module_progress). Not
staff-verified -- see courses.py's get_outline_chunks(), which is the real
source of which sections exist for a course; this table only ever records
completed:true/false against a real section name.
"""

from typing import List

from app.database.session import get_cursor


def get_progress_rows(student_id: int, course_id: int) -> List[dict]:
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT section, completed, completed_at
            FROM student_module_progress
            WHERE student_id = %s AND course_id = %s
            """,
            (student_id, course_id),
        )
        return cur.fetchall()


def upsert_progress(student_id: int, course_id: int, section: str, completed: bool) -> None:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO student_module_progress (student_id, course_id, section, completed, completed_at)
            VALUES (%s, %s, %s, %s, CASE WHEN %s THEN now() ELSE NULL END)
            ON CONFLICT (student_id, course_id, section)
            DO UPDATE SET completed = EXCLUDED.completed, completed_at = EXCLUDED.completed_at
            """,
            (student_id, course_id, section, completed, completed),
        )
