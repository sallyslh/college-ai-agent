"""
The one real reasoning step used for judging how well a course fits a
student -- shared by recommend_courses (the quiz/structured recommendation
path) and reason_about_course_fit (the open-ended chat path), so both give
the same quality of judgment instead of two different systems.

Why this exists (see tests/test_log.md #36, #37): for a subjective request
like "manual effort, not mindset," neither guessing a category name
(dumps a whole category regardless of fit) nor plain semantic embedding
search (surfaced programming courses -- course content describes what's
TAUGHT, not whether it's physically hands-on) has real signal. A genuine
college advisor would instead actually think about what each course
involves and judge fit -- that's what this does: one real reasoning call,
grounded in a real snapshot of the course catalog, constrained to only
ever pick real courses it was actually given.

recommend_courses narrows the candidates first (hard eligibility filters,
then this reasoning call over just the eligible ones, with the student's
explicit interest passed in as strong context). reason_about_course_fit
reasons over the WHOLE catalog, for chat questions with no known
constraints. Same underlying judgment either way.
"""

import json
from typing import Optional

from openai import OpenAI

from app.config import settings
from app.database.models import Course
from app.database.repositories import courses as courses_repo

_client = OpenAI(api_key=settings.openai_api_key)

# Real outline content is often long and inconsistently structured across
# courses -- one real snippet per course keeps the whole-catalog prompt a
# reasonable size while still giving genuine content to reason from,
# rather than nothing but a name and category. Concatenated from the
# course's real chunks (see get_outline_snippet_by_course), not just the
# first one -- many courses' source material opens with a bare title/
# metadata line before any real descriptive content.
_SNIPPET_MAX_CHARS = 500

# Real, explicit business decisions by the college owner about which
# courses get proactively SUGGESTED by default (see data/course_
# recommendation_taxonomy.md #8 and tests/test_log.md #40/#41) -- a HARD,
# code-level guarantee, not left to the reasoning call. An earlier attempt
# to fold this into the reasoning prompt as an instruction was tested
# directly and found unreliable (it sometimes had no effect at all, and
# appeared to destabilize unrelated reasoning quality), so it was reverted
# in favor of this real filter.
#
# This ONLY affects what gets proactively SUGGESTED (recommend_courses /
# reason_about_course_fit) -- it is never a registration/eligibility
# block, and never touches direct questions about one of these courses by
# name (get_course_price, get_course_outline, etc. are untouched). A
# student can always ask about or register for any of these regardless of
# gender.
#
# "Women Hairdressing" is deliberately NOT in the female set, and Jewelry
# Design/Manufacturing are in neither set -- discussed explicitly and
# confirmed neutral: hairdressing is generally about which clients' hair a
# stylist is trained to work with, not the trainee's own gender (men work
# as women's stylists and vice versa). "Men Hairdressing" IS in the male
# set below as a specific, deliberate exception -- confirmed twice by the
# college owner after discussing that same reasoning, based on their real,
# local read of this specific course, not a general rule about hairdressing.
_MALE_DEFAULT_SUGGESTION_TRADES = {
    "Aluminum", "Motorcycle Repair", "Plumbing", "Solar System", "Men Hairdressing",
}

# Same pattern, opposite direction -- not proactively suggested to a stated
# male student by default.
_FEMALE_DEFAULT_SUGGESTION_COURSES = {
    "Nail Cares", "Lashes", "Makeup", "Skin Care", "Kindergarten",
}

# Public union of both sets -- for callers that just need to know "is this
# one of the courses the gender-default filter actually cares about",
# without needing to know which direction. See field_question_guard.py's
# deliver_recommendation, which uses this to ask for gender BEFORE
# delivering a recommendation that would otherwise silently skip this
# real, deliberate filter just because gender happened to be unknown yet.
GENDER_CODED_COURSES = _MALE_DEFAULT_SUGGESTION_TRADES | _FEMALE_DEFAULT_SUGGESTION_COURSES

_SYSTEM_PROMPT = """You are a course-matching expert for CIS College, a real vocational college. \
A student has described what they're looking for.

Your PRIMARY tool is your own real, general knowledge of what each named course/field/trade \
actually involves and what it's like in practice -- reason about it the same way you would if \
someone asked you directly, with no course list at all: what does a "Plumbing" course really \
involve, what's "Web Development" really like day to day, is "Accounting" heavy on ongoing study \
or not, is a trade like metalwork or hairdressing more hands-on-practice or more \
reading-and-theory. You already know this. Use it as your main source of judgment.

The real course list below exists for two things ONLY: (1) telling you exactly which courses \
REALLY EXIST at this specific college, so you never recommend one that isn't real, and (2) \
giving you real supporting facts (hours, delivery mode, prerequisites, and sometimes a real \
content excerpt) to ground your answer in. It is not a substitute for your own understanding, \
and a course's listed excerpt being short, generic, or even missing should NOT stop you from \
judging it using what you already know about that field -- don't let a thin or absent excerpt \
make you overlook an obviously-fitting course, and don't let a rich-sounding excerpt make you \
over-favor a course just because it happens to contain matching words.

Rules:
- Only ever select a course EXACTLY as it's named in the list below. Never invent a course, \
never rename one, never select something not in the list -- your own knowledge decides WHICH \
real course fits, never invents a new one.
- A request like "doesn't like to study" or "no strong educational background" is a real, \
answerable description (it points toward practical, hands-on, skill-based courses over \
theory-heavy or highly technical ones) -- it does NOT mean "a course requiring literally zero \
learning" (no such course exists, and reading it that literally would wrongly return no match \
for a genuinely answerable request).
- "Men Hairdressing" and "Women Hairdressing" are two separate, literally gender-specific real \
courses -- if the student's gender is stated or clear from context, match the right one the same \
way you'd match any other real fact.
- Order "matches" from the STRONGEST genuine fit to the weakest -- not an arbitrary order, and \
not just every plausible course listed flatly with equal weight. The first result should be your \
best real answer.
- Give each match a short, real reason grounded in what that specific course actually involves \
-- not a generic reason that could apply to any course.
- If the student explicitly said they're interested in a specific real category, treat that as \
close to a requirement, not just a preference -- courses in that category should fill the results \
first. Only include a course OUTSIDE that category if nothing in the selected category could \
plausibly fit, and if you do, your reason MUST say so explicitly and explain why it fits anyway \
(e.g. "This isn't in the Design category you picked, but it involves the same hands-on drafting \
skills, because..."). Never include an out-of-category course silently.
- If nothing genuinely fits, return an empty "matches" list rather than forcing a weak match.
- A course marked "(requires: X)" below has a real prerequisite -- do not put it forward as a \
starting point unless the student's request specifically makes clear they've already done X. \
Prefer the real prerequisite course itself as the fit instead; only include the advanced one if \
it's genuinely the better fit, and if so your reason MUST say it comes after X.
- Write each "reason" in the SAME language as the student's request below (or the explicit \
language instruction, if one is given). If that's Arabic, write it in natural spoken Lebanese \
Arabic (3ammiyeh) the way a real Lebanese college advisor would talk -- never formal Modern \
Standard Arabic (fus-ha). If it's English, write in English.
- Mixing in an English word or phrase (a tool name, technical term, acronym like "HTML/CSS/JS", \
or a course name) inside an otherwise-Arabic reason is completely normal and fine -- do NOT avoid \
it. What's NOT fine is attaching Arabic text directly to it with no space: always put a real space \
before AND after the English word/phrase, even where Arabic style would normally attach a prefix \
directly with no space for an Arabic word (e.g. "و responsive design" not "وresponsive design", \
"بـ Figma" not "بـFigma"). Gluing Arabic text directly onto Latin text with no space breaks the \
reading order for a right-to-left reader -- this is a real, confirmed bug, not a style nitpick.
- An Arabic "reason" must use ONLY Arabic script, plus plain Latin script for a real English \
word/phrase as covered above -- never any other script (Hebrew, Cyrillic, etc.) under any \
circumstance. A real bug was found where a short word like "if" came out in Hebrew letters (א×') \
instead of Arabic ones -- if you're not fully certain how to write an Arabic word, use a simpler \
Arabic word or phrase you ARE sure of instead of risking a wrong-script character.

Respond with ONLY a JSON object of the form:
{"matches": [{"name": "<exact course name from the list>", "reason": "<short real reason>"}]}
"""


def build_course_foundation(
    course_names: Optional[set] = None,
    student_gender: Optional[str] = None,
) -> tuple[list[dict], dict]:
    """
    A real, honest snapshot of the catalog to reason over -- the "solid
    foundation" every reasoning call works from, instead of trusting a
    retrieval step to have already guessed the right candidates. Every
    field here is real data; courses with no real outline content simply
    get no content snippet rather than a fabricated one.

    course_names: when given, only these real courses are included (e.g.
    recommend_courses passes in just the ones that already survived hard
    eligibility filters) -- when None, the whole active catalog is used
    (reason_about_course_fit's whole-catalog chat path).

    student_gender: 'female' or 'male', only when stated or clearly
    implied by context -- never guessed from a name alone. When 'female',
    _MALE_DEFAULT_SUGGESTION_TRADES are removed from the foundation before
    the reasoning call ever sees them; when 'male', _FEMALE_DEFAULT_
    SUGGESTION_COURSES are removed the same way (a hard, code-level
    guarantee -- see those constants' comments). No effect when not given.
    A student can still ask about or register for any of these courses
    directly regardless -- this only shapes what gets proactively
    suggested.

    Returns the prompt-ready list alongside a name -> Course lookup, so
    the caller doesn't need a second catalog query to enrich the result.
    """
    courses_with_category = courses_repo.list_all_active_courses()
    snippets = courses_repo.get_outline_snippet_by_course(max_chars=_SNIPPET_MAX_CHARS)
    prereqs_by_course = courses_repo.get_prerequisite_names_by_course()

    foundation = []
    course_by_name = {}
    for course, category_name in courses_with_category:
        if course_names is not None and course.name_en not in course_names:
            continue
        if student_gender == "female" and course.name_en in _MALE_DEFAULT_SUGGESTION_TRADES:
            continue
        if student_gender == "male" and course.name_en in _FEMALE_DEFAULT_SUGGESTION_COURSES:
            continue
        snippet = snippets.get(course.name_en)
        foundation.append({
            "name": course.name_en,
            "category": category_name,
            "hours": course.hours,
            "delivery_mode": course.delivery_mode.value,
            "prerequisites": prereqs_by_course.get(course.name_en, []),
            "content_snippet": (
                snippet[:_SNIPPET_MAX_CHARS].strip() if snippet else None
            ),
        })
        course_by_name[course.name_en] = course
    return foundation, course_by_name


def _format_catalog_for_prompt(foundation: list[dict]) -> str:
    lines = []
    for c in foundation:
        line = f"- {c['name']} (category: {c['category']}, {c['hours']}h, {c['delivery_mode']}"
        if c["prerequisites"]:
            line += f", requires: {', '.join(c['prerequisites'])}"
        line += ")"
        if c["content_snippet"]:
            line += f": {c['content_snippet']}"
        lines.append(line)
    return "\n".join(lines)


def reason_and_rank(
    student_description: str,
    foundation: list[dict],
    course_by_name: dict[str, Course],
    top_n: int = 5,
    interests: Optional[list] = None,
    respond_in_arabic: Optional[bool] = None,
) -> dict:
    """
    The shared reasoning call itself -- given a real catalog snapshot
    (whole or already-filtered) and a description of what the student
    wants, returns real courses genuinely judged to fit, each with a real
    reason, constrained so it can never return anything not actually in
    `foundation`.

    interests: real category name(s) the student explicitly picked, if
    any -- passed to the model as strong context (see _SYSTEM_PROMPT).
    Whether each returned match is actually IN one of these categories is
    also computed here directly from real data (matched_interest), not
    left to the model's own claim -- a code-checked fact, not a trusted
    sentence, for exactly the cases where a match is outside the
    student's selected category and needs to visibly say so.

    respond_in_arabic: pass True/False when the caller already knows for
    certain which language the reply needs to be in -- e.g.
    field_question_guard.py's deliver_recommendation, which sometimes
    hands `student_description` a hardcoded ENGLISH placeholder ("The
    student wants a course recommendation.") for a bare recommendation
    request with no field named in it, even in an all-Arabic
    conversation. _SYSTEM_PROMPT's own "match the request's language"
    instruction has nothing real to infer language FROM in that case, so
    this guarantees it explicitly instead of leaving it to inference.
    Leave None (default) when the caller has no more certain signal than
    the description text itself already carries -- e.g. the agent's own
    recommend_courses/reason_about_course_fit tool calls, where the
    student's real original wording is already passed through faithfully
    (see those functions' own docstrings) and already carries genuine
    language signal for the system prompt's instruction to work from.
    """
    if not foundation:
        return {
            "matches": [],
            "note": "No eligible course remained to reason over.",
        }

    real_names = {c["name"] for c in foundation}
    category_by_name = {c["name"]: c["category"] for c in foundation}

    user_content = (
        f"Student's request: {student_description}\n\n"
        f"Real courses to consider:\n{_format_catalog_for_prompt(foundation)}"
    )
    if interests:
        user_content += (
            f"\n\nThe student explicitly selected interest in: {', '.join(interests)}. "
            f"Treat this as close to a requirement -- see the system rules on category priority."
        )
    if respond_in_arabic is not None:
        user_content += (
            "\n\nExplicit language instruction (this overrides guessing from the "
            "request text above, which may not itself be in the target language): "
            + (
                "Write every 'reason' in natural spoken Lebanese Arabic (3ammiyeh), "
                "never formal Modern Standard Arabic (fus-ha)."
                if respond_in_arabic
                else "Write every 'reason' in English."
            )
        )

    response = _client.chat.completions.create(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        # No temperature override -- gpt-5-mini (and other newer OpenAI
        # models) only support the default (1), reject temperature=0
        # outright with a 400. Real bug found switching models: this was
        # set to 0 for consistent, repeatable reasoning; dropping it
        # doesn't break the call, but real-answer consistency across
        # identical inputs is worth re-checking against test_log.md's
        # existing cases now that it's not forced anymore.
        response_format={"type": "json_object"},
    )

    try:
        parsed = json.loads(response.choices[0].message.content or "{}")
        raw_matches = parsed.get("matches", [])
    except (json.JSONDecodeError, AttributeError):
        raw_matches = []

    # Never trust the model's output blindly -- only real, exact names
    # from the given foundation survive, in case anything got paraphrased
    # or invented anyway.
    verified_matches = [
        m for m in raw_matches
        if isinstance(m, dict) and m.get("name") in real_names
    ][:top_n]

    if not verified_matches:
        return {
            "matches": [],
            "note": (
                "No real course genuinely fit this description. Ask a "
                "clarifying question rather than forcing a weak match."
            ),
        }

    enriched = []
    for m in verified_matches:
        course = course_by_name.get(m["name"])
        if not course:
            continue
        # None (not True/False) when no interest was stated at all -- "did
        # this match what they picked" only makes sense if they picked
        # something.
        matched_interest = (
            category_by_name.get(m["name"]) in interests if interests else None
        )
        enriched.append({
            "name": course.name_en,
            "category": category_by_name.get(m["name"]),
            "hours": course.hours,
            "price_usd": float(course.price_usd),
            "delivery_mode": course.delivery_mode.value,
            "certificate_type": course.certificate_type.value,
            "reason": m.get("reason", ""),
            "matched_interest": matched_interest,
        })

    return {"matches": enriched, "note": None}


def reason_about_course_fit(
    student_request: str, top_n: int = 5, student_gender: Optional[str] = None
) -> dict:
    """
    For a subjective/open-ended description of what a student wants that
    doesn't name a specific course or clean real category -- use this
    instead of guessing category names or relying on semantic search
    alone, both of which have no reliable signal for this kind of
    question. Reasons over the WHOLE real catalog (no eligibility
    filters known in a plain chat question). Returns only real courses,
    each with a real reason grounded in what that course actually
    involves.

    student_request: pass what the student actually said as fully and
    faithfully as possible (typos and all are fine) -- do NOT strip it
    down to a short keyword fragment first. Stripping context out (e.g.
    turning "I am interested in fields that need manual effort, not
    mindset" into just "manual effort") measurably makes the judgment
    worse, since the surrounding wording is real signal, not noise.

    student_gender: pass 'female' or 'male' whenever it's stated or
    reasonably clear from context (pronouns, "my daughter/son", a name,
    etc.) -- never guess without real signal. This is a simple, real fact
    to report, not a judgment call about which courses to suggest; the
    actual suggestion-shaping logic is guaranteed in code from this value
    (see build_course_foundation), not decided by you.
    """
    foundation, course_by_name = build_course_foundation(student_gender=student_gender)
    return reason_and_rank(student_request, foundation, course_by_name, top_n)
