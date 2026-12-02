"""
Conversation memory -- what we already know about the student in THIS
conversation, so the agent never re-asks something already said.

In-memory only, keyed by session_id. Not persisted to the database -- there
is no `conversations`/`messages` table yet (see the file manifest / gap
list from project_notes.md). This is deliberately scoped to "don't repeat
questions within one conversation," not permanent record-keeping -- if the
process restarts, this memory is gone.

SIDE NOTE for later: once a real `conversations` table exists, this is the
natural place to add a save-to-database step (e.g. on every update_state()
call, or when a session ends) so conversation history survives a restart
and a student can be recognized across separate visits. Not needed yet --
nothing currently depends on conversations surviving a restart, since a
finished application is already safe in PostgreSQL via application_tools.py.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class SalesStage(str, Enum):
    """The real 5 stages from docs/sales_funnel.md -- do not invent others."""
    LEAD_GENERATION = "lead_generation"
    LEAD_QUALIFICATION = "lead_qualification"
    PROPOSAL = "proposal"
    ENROLLMENT = "enrollment"
    RETENTION = "retention"


@dataclass
class ConversationState:
    session_id: str

    customer_name: Optional[str] = None
    mobile_number: Optional[str] = None
    course_of_interest: Optional[str] = None
    experience_level: Optional[str] = None
    career_goal: Optional[str] = None
    preferred_delivery_mode: Optional[str] = None
    preferred_branch: Optional[str] = None

    sales_stage: SalesStage = SalesStage.LEAD_GENERATION
    current_intent: Optional[str] = None

    # Set to the student's original request text whenever a recommendation
    # was asked for but one of the 3 required slots (course_of_interest /
    # career_goal / preferred_delivery_mode, right above) was still
    # missing -- lets chat.py recognize a later message as progress toward
    # answering and combine everything itself, rather than relying on the
    # agent to remember and correctly merge multi-turn context (tested
    # unreliable -- see field_question_guard.py). Survives unrelated
    # messages in between on purpose (a student asking something else
    # first shouldn't make the assistant forget what they originally
    # wanted) -- only cleared once every slot is actually filled and the
    # real recommendation has been given. Which slot is still missing is
    # always recomputed fresh from the 3 fields above, not stored
    # separately, since it can change from anything the student says.
    pending_recommendation_context: Optional[str] = None

    # The real course name currently anchoring the conversation, once one
    # is clearly established (the agent's own recommend_courses/reason_
    # about_course_fit tool call named a real course, or the student named
    # one directly). Real bug found via manual testing: a follow-up
    # question with no course name in it at all (e.g. "do I need to know
    # how to code") relies entirely on the agent's own memory of which
    # course is being discussed -- confirmed unreliable, and observed to
    # drift onto and then STAY latched onto a real but wrong course
    # (specifically when a student's own phrase happens to textually
    # resemble a different real course's name, e.g. "get me job ready"
    # vs. the real "Job Readiness" course). This field lets every later
    # message get re-grounded with the real, established course name
    # instead of trusting the agent's own recall -- see
    # services/course_name_hint.py.
    current_course_topic: Optional[str] = None

    # 'female' or 'male', captured opportunistically from the agent's OWN
    # tool calls whenever it correctly extracts this from context (its
    # existing, already-tested behavior -- see
    # test_agent.py::agent_passes_stated_gender_to_reasoning_tool) and
    # calls recommend_courses/reason_about_course_fit with student_gender
    # set. Real bug found via manual testing: field_question_guard.py's
    # own deliver_recommendation() calls the reasoning engine directly,
    # bypassing the agent's tool choice entirely (by design, see that
    # module) -- which meant it never received this signal at all, so the
    # real, purely-subtractive gender-default filter (course_reasoning.py)
    # was silently skipped for every recommendation delivered through the
    # field/goal slot-filling flow. This field closes that gap by
    # persisting the real fact once the agent has established it, so
    # later code-level delivery can honor the same guarantee.
    student_gender: Optional[str] = None

    draft_application_id: Optional[int] = None

    # Anything volunteered that doesn't have its own field above (email,
    # nationality, etc.) -- so it still doesn't get asked for twice later.
    extra: dict = field(default_factory=dict)


_sessions: dict[str, ConversationState] = {}


def get_state(session_id: str) -> ConversationState:
    """Returns the existing state for this conversation, or creates a
    fresh one on first use."""
    if session_id not in _sessions:
        _sessions[session_id] = ConversationState(session_id=session_id)
    return _sessions[session_id]


def update_state(session_id: str, **changes) -> ConversationState:
    """Sets one or more fields on a conversation's state. Anything that
    isn't a named field falls into `extra` instead of being dropped."""
    state = get_state(session_id)
    for key, value in changes.items():
        if key != "session_id" and hasattr(state, key):
            setattr(state, key, value)
        else:
            state.extra[key] = value
    return state


def clear_state(session_id: str) -> None:
    """Forgets a conversation entirely -- e.g. once it's ended."""
    _sessions.pop(session_id, None)
