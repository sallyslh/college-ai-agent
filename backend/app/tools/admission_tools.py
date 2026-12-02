"""
Admissions-process functions -- how to register, whether a specific course
can be taken online, and what a course's certificate actually means.
Different from course_tools.check_course_prerequisites(), which is about
whether a *student* is ready for a *course* -- these are about the
*admissions process* itself, from the real Admissions Procedures document.
"""

from typing import Optional

from app.database.repositories import courses as courses_repo
from app.database.models import DeliveryMode, CertificateType

# Real, verified contact info for CIS College -- confirmed by the college
# owner, not a placeholder. Kept as a real value behind a real tool so the
# agent looks it up instead of ever trying to recall or guess it.
COLLEGE_PHONE = "03039944"
COLLEGE_EMAIL = "cisCollege@gmail.com"


def get_college_contact_info() -> dict:
    """The real phone number and email for CIS College admissions --
    use this whenever a student asks how to reach the college directly."""
    return {
        "phone": COLLEGE_PHONE,
        "email": COLLEGE_EMAIL,
    }


def get_registration_requirements() -> dict:
    """
    What a STUDENT actually needs to bring/do to register -- the only part
    of the real admissions procedure that's appropriate to tell a student.

    "Fill out the form" alone doesn't tell a student what they'll actually
    be asked for when they get there. required_info mirrors the real
    physical Admission Application form's own field list, field for field
    (student personal info + course choice) -- everything a student can
    supply themselves, i.e. everything EXCEPT what staff fill in at the
    branch (course fees, discount code, lead source, certificate/payment
    tracking). Keeping this list in sync with that real form is
    deliberate: this is the same information application_tools.
    create_application already collects when a student registers online
    instead (mother_full_name, place_of_birth, birth_record_number, etc.)
    -- one real field set, not two different ideas of what registration
    requires depending on which path a student takes.
    """
    return {
        "steps": [
            "Fill out the official Admission Application form.",
            "Provide identification: a Lebanese ID or passport is preferred, "
            "since it shows exactly how to spell your name in a foreign "
            "alphabet, avoiding errors when the certificate is printed. "
            "Palestinian students should provide an ID copy stamped "
            "'certified true copy' and signed by administration. Other "
            "foreign (non-Palestinian) students should provide a "
            "non-expired residency copy, certified and signed the same way.",
        ],
        "required_info": [
            "Full name",
            "Mother's full name",
            "Nationality",
            "Place of birth (and record number, if you have it)",
            "Place of residence",
            "Mobile number",
            "Email address",
        ],
        "note": (
            "Everything above is information the form asks for -- bring it "
            "with you, or have it ready, so registering in person takes one "
            "visit. Course fee, any discount, and how you heard about us are "
            "filled in by staff at the branch, not something you need to "
            "prepare."
        ),
    }


# The rest of the real admissions procedure (file entry into the college's
# internal system, Ministry submission timing, certificate processing and
# delivery) is real internal college/Ministry workflow, not something a
# student needs or should be told. Deliberately NOT exposed as a tool --
# there's no data source here for the agent to accidentally pull this from,
# rather than just being told not to mention it. Kept here as a comment
# for institutional reference only:
#   - Student's file (with payments) entered into the college's system,
#     student placed in the required class.
#   - Name submitted to the Ministry file under the correct specialization/
#     branch within the required time window; non-Lebanese students need
#     additional documents submitted separately.
#   - Certificate sent to the Ministry for official certification once
#     ready, then given to the student after being contacted by phone/
#     WhatsApp.


def check_online_eligibility(course_name: str) -> Optional[dict]:
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None

    if course.delivery_mode in (DeliveryMode.ONLINE, DeliveryMode.ON_CAMPUS_ONLINE):
        return {
            "name": course.name_en,
            "available_online": True,
            "exception_needed": False,
        }

    # on_campus only -- normally a hands-on course, but a real documented
    # exception exists for students who can't attend in person.
    return {
        "name": course.name_en,
        "available_online": False,
        "exception_needed": True,
        "exception_note": (
            "This course is hands-on and normally only taught on campus. "
            "Students who are abroad or far from any branch, and who "
            "already have real experience in this field (or only need the "
            "certificate), can sometimes take it through a live practical "
            "exam online instead of in-person sessions. This has to be "
            "arranged directly with admissions -- it isn't part of the "
            "standard online registration path."
        ),
    }


def get_certificate_info(course_name: str) -> Optional[dict]:
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None

    if course.certificate_type == CertificateType.OFFICIAL_MINISTRY:
        explanation = (
            "This course leads to an official certificate recognized by "
            "the Ministry of Vocational and Technical Education."
        )
    else:
        explanation = (
            "This course leads to a CIS achievement certificate. It is not "
            "an official Ministry-recognized certificate."
        )

    return {
        "name": course.name_en,
        "certificate_type": course.certificate_type.value,
        "explanation": explanation,
    }


def get_certificate_policy_summary() -> dict:
    """
    For a GENERAL question ('are your certificates ministry approved?')
    that doesn't name a specific course. Never pass a placeholder like
    'all' or 'general' into get_certificate_info -- use this instead, and
    give the real counts, not a blanket claim about the whole college.
    """
    counts = courses_repo.get_certificate_type_counts()
    achievement_only = courses_repo.list_achievement_only_courses()
    return {
        "official_ministry_count": counts.get("official_ministry", 0),
        "achievement_count": counts.get("achievement", 0),
        "achievement_only_courses": [c.name_en for c in achievement_only],
    }
