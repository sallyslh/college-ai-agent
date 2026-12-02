"""
Creating, updating, and checking on real applications. This is the one
tool that writes to the database (everything else only reads). By the
time create_application() is called, the agent should have already shown
the student a summary and gotten their confirmation -- this tool doesn't
ask for confirmation itself, it assumes that already happened in
conversation and submits for real.

create_application/update_application take individually named arguments,
not one generic bundle. That's deliberate: a bundled dict gives the LLM no
visible schema to fill in, so it has to guess field names -- and guessing
wrong looks like "a technical issue" to the student while the agent
silently retries. Named parameters become a real, visible form the model
can see and fill in correctly the first time.

Never records a payment -- see project_notes.md / the master spec: the
agent must never claim a payment succeeded, and there's no real payment
system wired up yet.
"""

from typing import Optional

from app.database.repositories import applications as applications_repo
from app.database.repositories import courses as courses_repo
from app.database.repositories import branches as branches_repo
from app.database.models import CourseTiming, DeliveryMode, LeadSource


def _application_summary(app) -> dict:
    course = courses_repo.get_course_by_id(app.course_id) if app.course_id else None
    branch = branches_repo.get_branch_by_id(app.branch_id) if app.branch_id else None
    return {
        "application_id": app.id,
        "student_name": app.student_full_name,
        "mobile_number": app.mobile_number,
        "course": course.name_en if course else None,
        "course_id": course.id if course else None,
        "branch": branch.name if branch else None,
        "course_fees": float(app.course_fees) if app.course_fees is not None else None,
        "course_fees_after_discount": (
            float(app.course_fees_after_discount)
            if app.course_fees_after_discount is not None
            else None
        ),
        "status": app.status.value,
    }


def create_application(
    student_full_name: str,
    mobile_number: str,
    course_name: str,
    mother_full_name: Optional[str] = None,
    nationality: Optional[str] = None,
    place_of_birth: Optional[str] = None,
    birth_record_number: Optional[str] = None,
    place_of_residence: Optional[str] = None,
    date_of_birth: Optional[str] = None,
    email: Optional[str] = None,
    branch_name: Optional[str] = None,
    course_timing: Optional[str] = None,
    course_type: Optional[str] = None,
    instructor_name: Optional[str] = None,
    lead_source: Optional[str] = None,
    lead_source_detail: Optional[str] = None,
    discount_code: Optional[str] = None,
    remarks: Optional[str] = None,
    student_id: Optional[int] = None,
) -> dict:
    """
    date_of_birth: 'YYYY-MM-DD', if known.
    course_timing: 'AM' or 'PM', if known.
    course_type: 'on_campus', 'online', or 'on_campus_online' -- the mode
    the student is actually registering under.
    lead_source: 'cis_lead', 'personal_lead', or 'referral_lead', if known.
    student_id: the logged-in account submitting this, if any -- set by
    the /register page's API call, never something to fill in from chat.
    """
    if not student_full_name or not mobile_number:
        return {"error": "student_full_name and mobile_number are both required."}
    if not course_name:
        return {"error": "A course must be specified to create an application."}

    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return {"error": f"Course '{course_name}' was not found."}

    branch_id = None
    if branch_name:
        branch = branches_repo.get_branch_by_name(branch_name)
        if not branch:
            return {"error": f"Branch '{branch_name}' was not found."}
        branch_id = branch.id

    if course_timing and course_timing not in CourseTiming._value2member_map_:
        return {"error": "course_timing must be 'AM' or 'PM'."}

    if course_type and course_type not in DeliveryMode._value2member_map_:
        return {"error": "course_type must be 'on_campus', 'online', or 'on_campus_online'."}

    if lead_source and lead_source not in LeadSource._value2member_map_:
        return {"error": "lead_source must be 'cis_lead', 'personal_lead', or 'referral_lead'."}

    fields = {
        "student_full_name": student_full_name,
        "mobile_number": mobile_number,
        "mother_full_name": mother_full_name,
        "nationality": nationality,
        "place_of_birth": place_of_birth,
        "birth_record_number": birth_record_number,
        "place_of_residence": place_of_residence,
        "date_of_birth": date_of_birth,
        "email": email,
        "course_id": course.id,
        # snapshotted now, so this application stays accurate even if the
        # course's price changes later
        "course_hours_snapshot": course.hours,
        "course_fees": course.price_usd,
        "course_timing": course_timing,
        "course_type": course_type,
        "branch_id": branch_id,
        "instructor_name": instructor_name,
        "lead_source": lead_source,
        "lead_source_detail": lead_source_detail,
        "discount_code": discount_code,
        "remarks": remarks,
        "status": "submitted",
        "student_id": student_id,
    }
    fields = {k: v for k, v in fields.items() if v is not None}

    app = applications_repo.create_application(fields)
    return _application_summary(app)


def update_application(
    application_id: int,
    student_full_name: Optional[str] = None,
    mobile_number: Optional[str] = None,
    course_name: Optional[str] = None,
    mother_full_name: Optional[str] = None,
    nationality: Optional[str] = None,
    place_of_birth: Optional[str] = None,
    birth_record_number: Optional[str] = None,
    place_of_residence: Optional[str] = None,
    date_of_birth: Optional[str] = None,
    email: Optional[str] = None,
    branch_name: Optional[str] = None,
    course_timing: Optional[str] = None,
    course_type: Optional[str] = None,
    instructor_name: Optional[str] = None,
    discount_code: Optional[str] = None,
    remarks: Optional[str] = None,
) -> dict:
    """Only pass the fields that actually need to change -- anything left
    as None is left untouched on the existing application."""
    existing = applications_repo.get_application_by_id(application_id)
    if not existing:
        return {"error": f"No application found with id {application_id}."}

    fields = {
        "student_full_name": student_full_name,
        "mobile_number": mobile_number,
        "mother_full_name": mother_full_name,
        "nationality": nationality,
        "place_of_birth": place_of_birth,
        "birth_record_number": birth_record_number,
        "place_of_residence": place_of_residence,
        "date_of_birth": date_of_birth,
        "email": email,
        "course_timing": course_timing,
        "course_type": course_type,
        "instructor_name": instructor_name,
        "discount_code": discount_code,
        "remarks": remarks,
    }
    fields = {k: v for k, v in fields.items() if v is not None}

    if course_name:
        course = courses_repo.get_course_by_name(course_name)
        if not course:
            return {"error": f"Course '{course_name}' was not found."}
        fields["course_id"] = course.id
        fields["course_hours_snapshot"] = course.hours
        fields["course_fees"] = course.price_usd

    if branch_name:
        branch = branches_repo.get_branch_by_name(branch_name)
        if not branch:
            return {"error": f"Branch '{branch_name}' was not found."}
        fields["branch_id"] = branch.id

    app = applications_repo.update_application(application_id, fields)
    return _application_summary(app)


def check_application_status(application_id: int) -> Optional[dict]:
    app = applications_repo.get_application_by_id(application_id)
    if not app:
        return None
    return _application_summary(app)


def list_applications_for_student(student_id: int) -> list[dict]:
    """Every real application submitted under this account -- for the
    /account page. Not an agent tool (the chat agent has no login
    concept); called directly by api/account.py."""
    apps = applications_repo.get_applications_by_student(student_id)
    return [_application_summary(app) for app in apps]


def open_registration_form(
    course_name: Optional[str] = None,
    course_type: Optional[str] = None,
    branch_name: Optional[str] = None,
) -> dict:
    """
    Call this once the student is ready to register. Saves nothing --
    validates whatever's already known (if anything) and hands it back
    so the app can show a real registration form, pre-filled with
    whatever's confirmed. The form submits directly to the backend, not
    through you.

    course_name is optional -- the form itself has a real course picker
    built in, so you don't need to already have the exact course pinned
    down before opening it (a real bug found via manual testing: forcing
    that requirement first meant the form only ever opened once the
    conversation had fully nailed down one exact course, when the
    student could just as easily pick it in the form itself). Pass the
    real course name when you already know it -- it's a genuine
    shortcut, the form opens pre-filled instead of blank -- but leave it
    unset rather than guessing if you don't. An unrecognized name is
    treated the same as none given, never an error: the student can
    still pick the right one in the form.
    """
    course = courses_repo.get_course_by_name(course_name) if course_name else None

    resolved_branch = None
    if branch_name:
        branch = branches_repo.get_branch_by_name(branch_name)
        resolved_branch = branch.name if branch else None

    return {
        "course_name": course.name_en if course else None,
        "price_usd": float(course.price_usd) if course else None,
        "hours": course.hours if course else None,
        "course_type": course_type,
        "branch_name": resolved_branch,
    }
