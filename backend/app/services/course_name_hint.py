"""
A small, real, code-level fact-check: does a student's message name a
real course by its exact name? Many real course names double as everyday
topic words (e.g. "Nutrition", "Skin Care", "Accounting"), which made the
agent's own judgment unreliable at telling "a specific-course question"
apart from "a general topic/category browse" -- tested directly across
several prompt-wording attempts (general and specific), and even a
carefully-generalized instruction still failed 4/4 on a real reported
case ("Skin Care" reads too strongly as a topic on its own). Rather than
try to word a prompt instruction into being reliable at a judgment call,
this establishes the one real, checkable FACT in code -- whether the
exact text matches a real course's own name -- and hands that fact to
the agent as a plain statement. The agent still decides what to do with
it (which specific tool fits the actual question), since that part
genuinely needs contextual judgment; only the name-recognition itself,
which is fully deterministic against real data, is guaranteed here.

Restricted to MULTI-WORD course names on purpose: a single common word
("Marketing", "Nutrition") is likely enough to appear incidentally in
unrelated text (e.g. "I have marketing experience") that flagging it as
a real course match could wrongly inject an unsolicited course mention.
A real, exact multi-word course name appearing intact in the message is
a much stronger, safer signal, and covers the actual reported failure.
"""

import ast
import re
from typing import Optional

from app.database.repositories import courses as courses_repo
from app.services.field_question_guard import real_categories_in


def find_named_course(text: str) -> Optional[str]:
    """
    The real course name (2+ words) this text names -- checked against
    BOTH of the course's real names (name_en and name_ar), not just the
    English one. Real gap found via manual testing: a student asking
    about a course by its real Arabic name got no hint at all, since only
    name_en was ever checked -- the fix isn't "detect Arabic and
    translate," it's simply using the real Arabic name already sitting in
    the database, the same as the English one. Also whitespace-insensitive
    on the English side ("skincare" still matches "Skin Care"), the same
    real gap already fixed once for exact-name lookup elsewhere (see
    database/repositories/courses.py's get_course_by_name -- "Cybersecurity"
    vs. "Cyber Security"). English matching is checked against individual
    words, not the whole message with spaces stripped -- stripping ALL
    spaces would remove every real word boundary and risk a false match
    spanning unrelated neighboring words.

    This still isn't full paraphrase understanding in any language (a
    student describing a course without using either of its real names
    won't match here) -- it's deliberately scoped to "does the message
    contain one of this course's two real names," the same real,
    checkable fact this module has always been about.
    """
    lowered = text.lower()
    en_words = re.findall(r"[a-z0-9]+", lowered)
    for course, _category_name in courses_repo.list_all_active_courses():
        name = course.name_en
        if " " in name:
            if name.lower() in lowered:
                return name
            no_space = re.sub(r"\s+", "", name.lower())
            if no_space in en_words:
                return name
        if course.name_ar and " " in course.name_ar and course.name_ar in text:
            return name
    return None


def _established_course_category(established_course: str) -> Optional[str]:
    course = courses_repo.get_course_by_name(established_course)
    return courses_repo.get_category_name(course.category_id) if course else None


def augment_with_course_name_fact(message: str, established_course: Optional[str] = None) -> str:
    """
    Appends a plain, code-verified fact about a named real course to the
    message sent to the agent -- never changes what's shown to the
    student or used for any other check (price-intent, slot-detection,
    etc.), only what the agent itself sees when deciding which tool to
    call.

    established_course: the real course already anchoring this
    conversation (ConversationState.current_course_topic), used ONLY when
    this message doesn't name a course itself. Real bug found via manual
    testing: a follow-up question with no course name in it at all (e.g.
    "do I need to know how to code") relied entirely on the agent's own
    memory of which course was being discussed, and was observed to drift
    onto and then stay latched onto a real but wrong course across
    several turns (the student's own phrase "get me job ready" happened
    to textually resemble the real, unrelated "Job Readiness" course).
    Re-grounding with the actually-established course here removes that
    guesswork the same way find_named_course already does for a course
    named in the current message.

    Real bug found via manual testing, a second way this drifts: a
    student comparing two DIRECTIONS across several turns ("...business,
    or something in food since I love cooking") said 'let's go with the
    cooking direction then' -- a genuine, unambiguous topic switch, but
    not a real COURSE name (find_named_course only matches exact course
    titles, not fields), so it fell straight into the established_course
    branch below, which had drifted onto a business course from the
    conversation's own most recent tangent. The reinforcement fact then
    told the agent to keep treating a business course as "almost
    certainly" the topic -- actively wrong, and strong enough to override
    the model's own reading of "the cooking direction." Checking whether
    this message names a real CATEGORY (real_categories_in, the same
    check field_question_guard.py uses) that disagrees with the
    established course's own category catches this class of switch
    without needing an exact course name -- if the message is about a
    different real field, the "almost certainly still that course" fact
    would be false, so it's replaced with an honest flag instead of a
    misleading reassurance.
    """
    named_course = find_named_course(message)
    if named_course:
        return (
            f"{message}\n\n"
            f"(Real fact, not a guess: this message names the real course "
            f"'{named_course}' by its exact name -- treat this as a specific-"
            f"course question about THAT course, the same as you would for "
            f"any other named course, even though the name also happens to "
            f"read like a general topic.)"
        )
    if established_course:
        established_category = _established_course_category(established_course)
        mentioned_categories = real_categories_in(message)
        if (
            established_category
            and mentioned_categories
            and established_category not in mentioned_categories
        ):
            return (
                f"{message}\n\n"
                f"(Real fact, not a guess: the course previously established "
                f"as this conversation's topic was '{established_course}' "
                f"({established_category}), but this message names a "
                f"different real field ({', '.join(mentioned_categories)}) -- "
                f"this looks like the student switching topics, not a "
                f"follow-up about the old course. Don't keep answering about "
                f"'{established_course}'; work out what they actually mean "
                f"now, using a tool for the new subject if needed.)"
            )
        return (
            f"{message}\n\n"
            f"(Real fact, not a guess: the course already established as the "
            f"topic of this conversation is '{established_course}' -- this "
            f"message doesn't name a course itself, so if it's a follow-up "
            f"question (prerequisites, content, requirements, etc.), it's "
            f"almost certainly about THAT course. Only treat it as being "
            f"about a different course if the student's own wording clearly "
            f"says so.)"
        )
    return message


def _parse_tool_result(raw: Optional[str]) -> Optional[dict]:
    if not raw:
        return None
    try:
        parsed = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return None
    return parsed if isinstance(parsed, dict) else None


def extract_established_course(tool_calls) -> Optional[str]:
    """
    The top (strongest-fit) real course name from a recommend_courses or
    reason_about_course_fit call this turn, if either was called and
    returned real results -- used to update ConversationState.
    current_course_topic so later, course-name-less follow-ups can be
    re-grounded instead of left to the agent's own unreliable recall.
    """
    for t in tool_calls or []:
        if t.tool_name == "reason_about_course_fit":
            result = _parse_tool_result(t.result)
            matches = result.get("matches") if result else None
            if matches:
                return matches[0].get("name")
        elif t.tool_name == "recommend_courses":
            result = _parse_tool_result(t.result)
            candidates = result.get("candidates") if result else None
            if candidates:
                return candidates[0].get("name")
    return None


def extract_student_gender(tool_calls) -> Optional[str]:
    """
    'female' or 'male' if the agent's own call to recommend_courses or
    reason_about_course_fit this turn included student_gender -- its
    already-tested existing behavior (pass it whenever stated or clearly
    implied by context: pronouns, "my daughter/son", a name, etc., never
    a guess without real signal). Used to persist that real fact in
    ConversationState so field_question_guard.py's deliver_recommendation
    -- which calls the reasoning engine directly, bypassing the agent's
    own tool call -- can still honor the real, purely-subtractive
    gender-default filter instead of silently skipping it.
    """
    for t in tool_calls or []:
        if t.tool_name in ("reason_about_course_fit", "recommend_courses"):
            gender = (t.tool_args or {}).get("student_gender")
            if gender in ("female", "male"):
                return gender
    return None
