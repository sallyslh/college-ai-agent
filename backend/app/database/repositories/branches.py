"""
Query functions for branches. tools/course_tools.py's find_course_locations()
calls list_branches() -- see the note in courses.py about why this can't be
filtered by course yet.
"""

from typing import List, Optional

from app.database.session import get_cursor
from app.database.models import Branch


def list_branches(region: Optional[str] = None) -> List[Branch]:
    with get_cursor() as cur:
        if region:
            cur.execute(
                "SELECT * FROM branches WHERE lower(region) = lower(%s) ORDER BY name",
                (region,),
            )
        else:
            cur.execute("SELECT * FROM branches ORDER BY region, name")
        return [Branch(**row) for row in cur.fetchall()]


def get_branch_by_name(name: str) -> Optional[Branch]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM branches WHERE lower(name) = lower(%s)", (name,))
        row = cur.fetchone()
        return Branch(**row) if row else None


def get_branch_by_id(branch_id: int) -> Optional[Branch]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM branches WHERE id = %s", (branch_id,))
        row = cur.fetchone()
        return Branch(**row) if row else None
