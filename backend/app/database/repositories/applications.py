"""
Raw SQL for the applications table -- the only place that writes to it.
tools/application_tools.py is the only caller, and it's responsible for
validation and looking up course/branch names before getting here.

INSERT/UPDATE build their column list dynamically from whatever fields are
given, but only from ALLOWED_FIELDS -- never from anything passed straight
through from outside -- so this can't be used to write to a column it
shouldn't.
"""

from typing import List, Optional

from app.database.session import get_cursor
from app.database.models import Application

ALLOWED_FIELDS = {
    "student_id_number", "student_full_name", "mother_full_name", "nationality",
    "place_of_birth", "birth_record_number", "place_of_residence", "date_of_birth",
    "mobile_number", "email", "id_document_path",
    "course_id", "course_hours_snapshot", "course_timing", "course_type",
    "instructor_name", "branch_id",
    "lead_source", "lead_source_detail",
    "course_fees", "discount_code", "course_fees_after_discount",
    "cis_certificate", "official_certificate", "certificate_stamp",
    "remarks", "status", "student_signature_date", "student_id",
}


def create_application(fields: dict) -> Application:
    columns = [c for c in fields if c in ALLOWED_FIELDS]
    values = [fields[c] for c in columns]
    placeholders = ", ".join(["%s"] * len(columns))
    column_list = ", ".join(columns)

    with get_cursor() as cur:
        cur.execute(
            f"INSERT INTO applications ({column_list}) VALUES ({placeholders}) RETURNING *",
            values,
        )
        return Application.from_row(cur.fetchone())


def update_application(application_id: int, fields: dict) -> Optional[Application]:
    columns = [c for c in fields if c in ALLOWED_FIELDS]
    if not columns:
        return get_application_by_id(application_id)

    set_clause = ", ".join(f"{c} = %s" for c in columns)
    values = [fields[c] for c in columns] + [application_id]

    with get_cursor() as cur:
        cur.execute(
            f"UPDATE applications SET {set_clause} WHERE id = %s RETURNING *",
            values,
        )
        row = cur.fetchone()
        return Application.from_row(row) if row else None


def get_application_by_id(application_id: int) -> Optional[Application]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM applications WHERE id = %s", (application_id,))
        row = cur.fetchone()
        return Application.from_row(row) if row else None


def get_applications_by_student(student_id: int) -> List[Application]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM applications WHERE student_id = %s ORDER BY created_at DESC",
            (student_id,),
        )
        return [Application.from_row(row) for row in cur.fetchall()]
