"""
For anything the agent should hand off to a human instead of resolving
itself: financial aid requests, discount inquiries, human requests,
complaints, exceptions. This actually records the request -- once called,
the agent has a real confirmed result and should stop asking whether to
do it again.
"""

from typing import Callable, Optional

from app.agents.state import get_state
from app.database.repositories import escalations as escalations_repo
from app.database.repositories import courses as courses_repo


def escalate_to_human(
    reason: str,
    student_name: Optional[str] = None,
    mobile_number: Optional[str] = None,
    course_name: Optional[str] = None,
    session_id: Optional[str] = None,
) -> dict:
    """
    reason: a short, specific description, e.g. 'Financial aid request for
    Social Media course' or 'Wants to speak to a human about a refund'.

    session_id is never something the model should be asked to supply --
    see build_session_bound_escalate_to_human below, which is what's
    actually registered as the agent's tool. This raw function stays
    directly callable (with session_id defaulting to None) for anything
    that isn't a live chat turn, e.g. tests.
    """
    course_id = None
    if course_name:
        course = courses_repo.get_course_by_name(course_name)
        course_id = course.id if course else None

    escalation = escalations_repo.create_escalation(
        reason=reason,
        student_name=student_name,
        mobile_number=mobile_number,
        course_id=course_id,
        session_id=session_id,
    )

    return {
        "escalation_id": escalation.id,
        "recorded": True,
        "note": "The admissions team has this and will follow up directly -- no need to ask again.",
    }


# A stable module-level reference to the real implementation, captured
# here (not looked up by name inside the factory below) because the
# factory's own nested function is ALSO named escalate_to_human -- once
# that nested `def` exists, plain `escalate_to_human` inside the factory
# would resolve to itself (infinite recursion), not to this function.
_escalate_to_human_impl = escalate_to_human

# Real bug found via manual testing: the model sometimes passes a generic
# placeholder word instead of leaving student_name empty (e.g. "Student")
# -- a truthy value, so `student_name or state.customer_name` never falls
# back to the real captured name, and a fake-but-non-null name silently
# wins over a real one. Same idea as the existing "never pass a
# placeholder like 'all'/'any'/'general'" rule for tool arguments
# elsewhere, enforced here in code rather than trusted to the model,
# since this is exactly the parameter the traceability fix depends on
# being real.
_GENERIC_NAME_PLACEHOLDERS = {
    "student", "the student", "customer", "the customer", "n/a", "na",
    "unknown", "not provided", "not given", "none", "user",
}


def _is_real_name(value: Optional[str]) -> bool:
    return bool(value) and value.strip().lower() not in _GENERIC_NAME_PLACEHOLDERS


def build_session_bound_escalate_to_human(session_id: str) -> Callable[..., dict]:
    """
    What actually gets registered as the agent's tool for a given
    conversation (see agents/college_agent.py). The model-visible
    signature is identical to escalate_to_human above -- session_id is
    never a parameter the model sees or has to remember to pass, because
    every escalation this session creates needs to be traceable back to
    this exact conversation regardless of whether the model thinks to
    mention it.

    Also falls back to the real name/mobile number already captured in
    this session's state (see agents/state.py) when the model doesn't
    supply them this turn -- e.g. a student who gave their name while
    filling in an application earlier in the conversation shouldn't
    become an anonymous, unreachable escalation just because this
    particular message didn't repeat it. Real, previously-established
    facts are used in preference to nothing; an explicit value the model
    passes THIS turn still wins if it disagrees (e.g. an application
    made under one name, but a different person now asking about a
    sibling's discount).

    Before this existed, escalate_to_human never received session_id at
    all, and student_name/mobile_number were optional LLM-supplied
    arguments the model essentially never filled in -- real production
    escalations in this database have every one of those three fields
    NULL. An escalation nobody can trace back to a conversation or a
    phone number isn't a real handoff to a human, whatever the reply to
    the student claims.
    """
    def escalate_to_human(
        reason: str,
        student_name: Optional[str] = None,
        mobile_number: Optional[str] = None,
        course_name: Optional[str] = None,
    ) -> dict:
        """
        reason: a short, specific description, e.g. 'Financial aid request for
        Social Media course' or 'Wants to speak to a human about a refund'.
        """
        state = get_state(session_id)
        real_name = student_name if _is_real_name(student_name) else state.customer_name
        return _escalate_to_human_impl(
            reason=reason,
            student_name=real_name,
            mobile_number=mobile_number or state.mobile_number,
            course_name=course_name,
            session_id=session_id,
        )

    return escalate_to_human
