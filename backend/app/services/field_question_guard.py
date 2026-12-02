"""
A guaranteed backstop that checks, EVERY time the assistant is about to
recommend a course, whether the 2 things that actually change which
courses fit are known yet: field/interest and goal. (Delivery preference
was tracked here too originally, but the college owner doesn't consider
it worth gating on -- dropped rather than left as an unused, half-built
option.) Whichever isn't known -- from this message or any earlier one in
the conversation -- gets asked about, one at a time, with a real, fixed
question naming actual real options. Only once both are known does a real
recommendation go through. Fully deterministic where it can be -- built
from real tool-call data and simple keyword matching, not an extra model
call -- the same "guarantee in code beats guarantee in prompt" pattern as
escalation_guard.py.

Two earlier, narrower attempts at just the field piece failed and were
reverted (see test_log.md): teaching the same prompt that ranks courses
to also judge "is this broad enough to ask first" measurably degraded
unrelated results and was unreliable on its own target case; a follow-up
attempt to detect breadth from how many different real categories the
reasoning tool returned also failed empirically -- the model doesn't
diversify its own output even when given room to. A later attempt to let
the agent fold a field ANSWER back into the original request (even when
pre-merged into one message ourselves) also failed -- naming a real
category triggers the agent's existing "just list that category" rule
too strongly to compete with anything else in the same message. All of
this pushed the actual guarantee into code: this module tracks known
slots in real session state (agents/state.py) and calls the reasoning
tools directly for the final answer, never leaving the merge to the
agent's own judgment.

Only wraps the /chat endpoint -- the quiz's own /recommend endpoint
always collects all of this explicitly through its own questions first,
so it's never affected by this.
"""

import ast
import json
import re
from typing import Optional

from openai import OpenAI

from app.agents.state import ConversationState
from app.config import settings
from app.database.repositories import courses as courses_repo
from app.services.course_reasoning import GENDER_CODED_COURSES, build_course_foundation, reason_and_rank

_client = OpenAI(api_key=settings.openai_api_key)

# A sentinel meaning "we asked, the student gave a real but non-specific
# answer (e.g. 'either works', 'not sure', 'anything')" -- distinct from
# None/empty, which means "never asked or answered at all." Deliberately
# doesn't match any real category/goal keyword, so it flows through
# real_categories_in / deliver_recommendation as "no constraint," which
# is exactly the right behavior for a genuinely open-ended answer.
UNSPECIFIED = "unspecified"

# Real DB category names, keyed by the same keywords/synonyms a student
# might actually type instead of the exact label.
#
# Arabic/Lebanese keywords added alongside the English ones -- without
# them, an Arabic field answer ("بدي كورس تصميم") always fell through to
# the classifier fallback below, while the identical English answer
# ("I want a design course") got matched here for free and instantly.
# Same class of gap as objection_guard.py's hesitation regex and
# chat.py's price-intent regex (see those fixes) -- English-only trigger
# text, not incorrect on Arabic (the classifier fallback still catches
# it), just needlessly slower/costlier for it.
_CATEGORY_KEYWORDS: dict[str, str] = {
    "administrative": "Administrative", "admin": "Administrative", "business": "Administrative",
    "اداري": "Administrative", "إداري": "Administrative", "ادارة": "Administrative",
    "إدارة": "Administrative", "محاسبة": "Administrative", "بزنس": "Administrative",
    "beauty": "Beauty", "تجميل": "Beauty", "جمال": "Beauty", "مكياج": "Beauty",
    "car electronics": "Car Electronics", "trade": "Car Electronics", "trades": "Car Electronics",
    "mechanic": "Car Electronics", "mechanical": "Car Electronics", "plumbing": "Car Electronics",
    "solar": "Car Electronics",
    "ميكانيك": "Car Electronics", "كهرباء سيارات": "Car Electronics", "سباكة": "Car Electronics",
    "طاقة شمسية": "Car Electronics",
    "computer": "Computer/IT", "technology": "Computer/IT", "tech": "Computer/IT",
    "programming": "Computer/IT", "cybersecurity": "Computer/IT", "software": "Computer/IT",
    "coding": "Computer/IT",
    "كمبيوتر": "Computer/IT", "حاسوب": "Computer/IT", "تكنولوجيا": "Computer/IT",
    "برمجة": "Computer/IT", "سايبر": "Computer/IT", "أمن سيبراني": "Computer/IT",
    "cooking": "Cooking", "culinary": "Cooking", "baking": "Cooking", "food": "Cooking",
    "طبخ": "Cooking", "حلويات": "Cooking", "طهي": "Cooking",
    "design": "Design", "graphic": "Design", "interior": "Design",
    "تصميم": "Design", "ديزاين": "Design", "غرافيك": "Design", "ديكور": "Design",
    "fashion": "Fashion", "tailoring": "Fashion", "موضة": "Fashion", "أزياء": "Fashion", "خياطة": "Fashion",
    "health": "Health & Sports", "fitness": "Health & Sports", "sports": "Health & Sports",
    "nutrition": "Health & Sports",
    "صحة": "Health & Sports", "رياضة": "Health & Sports", "تغذية": "Health & Sports", "لياقة": "Health & Sports",
    "jewelry": "Jewelry", "مجوهرات": "Jewelry", "صياغة": "Jewelry",
    "language": "Languages", "لغات": "Languages", "لغة": "Languages",
    "photography": "Photography", "photo": "Photography", "تصوير": "Photography",
}

# "IT" (the Computer/IT category) checked separately, case-sensitively,
# as a whole word -- the lowercase word "it" is an ordinary pronoun and
# would false-positive on nearly every message if added to the general
# keyword set above.
_IT_ACRONYM_RE = re.compile(r"\bIT\b")

# Real bug found via manual testing: "I wanna open a small business" got
# its FIELD slot silently filled as "Administrative" (from the bare
# "business" keyword above) before the GOAL was ever asked about --
# because _GOAL_KEYWORDS' business-goal phrases only matched exact
# strings ("start a business", "open my own") and missed this extremely
# common phrasing ("open A business", "open A SMALL business"). With
# field wrongly already "known", deliver_recommendation later HARD-
# FILTERED the candidate pool to Administrative-only courses -- exactly
# backwards from what the student meant (their goal is to run a
# business someday; that says nothing about which FIELD the business
# should be in). This regex is checked by BOTH _goal_in (to actually
# catch the phrasing) and real_categories_in (to stop the bare
# "business" keyword from double-claiming the same word as a field
# signal when it's really the object of a goal, not a subject-matter
# interest) -- one shared structural check instead of two keyword lists
# quietly fighting over the same word.
_BUSINESS_GOAL_RE = re.compile(
    r"\b(start|open|run|launch|build|have)\b[\s\w]{0,20}\bbusiness\b|\bbusiness owner\b|"
    # Arabic/Lebanese equivalents -- same English-only gap as above.
    r"بدي افتح مشروع|بدي افتح شركة|بدي ابلش مشروع|صاحب مشروع|صاحب شغل|مشروعي الخاص|شركتي الخاصة",
    re.IGNORECASE,
)


def real_categories_in(text: str) -> list[str]:
    """Real DB category names this text names or clearly implies, in the
    order their keywords first appear -- deduplicated."""
    found = []
    if _IT_ACRONYM_RE.search(text):
        found.append("Computer/IT")
    business_is_goal_phrase = bool(_BUSINESS_GOAL_RE.search(text))
    lowered = f" {text.lower()} "
    for keyword, category in _CATEGORY_KEYWORDS.items():
        if keyword == "business" and business_is_goal_phrase:
            continue  # "start/open/run a business" describes a GOAL, not a field interest
        if keyword in lowered and category not in found:
            found.append(category)
    return found


def mentions_a_field(text: str) -> bool:
    return bool(real_categories_in(text))


# Same real 8 goal values used in the quiz (Quiz.tsx's GOAL_OPTIONS),
# keyed by common phrases a student might type in chat instead of
# clicking a button.
#
# Arabic/Lebanese phrases added alongside the English ones -- same
# "instant free match vs. always paying for the classifier fallback" gap
# as _CATEGORY_KEYWORDS above.
_GOAL_KEYWORDS: dict[str, str] = {
    "start a career": "start_new_career", "start my career": "start_new_career",
    "new career": "start_new_career", "find a job": "start_new_career", "get a job": "start_new_career",
    "بدي شغل جديد": "start_new_career", "بدي وظيفة": "start_new_career", "بدي لاقي شغل": "start_new_career",
    "بدي غير مهنتي": "start_new_career", "بدي بلش بمجال جديد": "start_new_career",
    "advance my career": "advance_current_career", "advance in my career": "advance_current_career",
    "career advancement": "advance_current_career", "get promoted": "advance_current_career",
    "promotion": "advance_current_career",
    "بدي طور نفسي بشغلي": "advance_current_career", "بدي تطور مهني": "advance_current_career",
    "ترقية": "advance_current_career",
    "income": "learn_income_generating_skill", "make money": "learn_income_generating_skill",
    "earn money": "learn_income_generating_skill", "side income": "learn_income_generating_skill",
    "بدي مصدر دخل": "learn_income_generating_skill", "بدي كسب مصاري": "learn_income_generating_skill",
    "دخل إضافي": "learn_income_generating_skill",
    "certificate": "get_certificate", "certification": "get_certificate", "certified": "get_certificate",
    "qualification": "get_certificate",
    "بدي شهادة": "get_certificate", "شهادة معتمدة": "get_certificate",
    "practical skill": "learn_practical_skill", "مهارة عملية": "learn_practical_skill",
    "hobby": "personal_interest", "for fun": "personal_interest", "personal interest": "personal_interest",
    "just curious": "personal_interest", "just interested": "personal_interest",
    "هواية": "personal_interest", "لمجرد الاهتمام": "personal_interest", "بس فضول": "personal_interest",
    "explore a career": "explore_career", "exploring a career": "explore_career",
    "exploring career": "explore_career", "exploring my options": "explore_career",
    "not sure what career": "explore_career",
    "بدي جرب مجال": "explore_career", "مش متأكد شو بدي اشتغل": "explore_career",
}


def _goal_in(text: str) -> Optional[str]:
    if _BUSINESS_GOAL_RE.search(text):
        return "start_business"
    lowered = text.lower()
    for phrase, goal_id in _GOAL_KEYWORDS.items():
        if phrase in lowered:
            return goal_id
    return None


def mentions_a_goal(text: str) -> bool:
    return _goal_in(text) is not None


_REAL_CATEGORIES = [
    "Administrative", "Beauty", "Car Electronics", "Computer/IT", "Cooking",
    "Design", "Fashion", "Health & Sports", "Jewelry", "Languages",
    "Others", "Photography",
]
_REAL_GOALS = [
    "start_new_career", "advance_current_career", "start_business",
    "learn_income_generating_skill", "get_certificate", "learn_practical_skill",
    "personal_interest", "explore_career",
]

# Real bug found via manual testing: a student saying "I'm thinking of
# switching careers into HR" or "I want to advance my current career"
# set NEITHER slot -- "HR" was never added to _CATEGORY_KEYWORDS at all,
# and "advance my current career" doesn't literally contain the phrase
# "advance my career" _GOAL_KEYWORDS requires. Both are real, unambiguous
# signal a human would recognize instantly; the literal keyword/phrase
# lists just hadn't been told about these exact words. Adding "HR" and
# more goal phrases would only fix these two cases -- the same reactive,
# whack-a-mole pattern already proven not to scale here, since a
# student can phrase either slot in genuinely unlimited ways.
#
# This is NOT one of the two field-detection approaches already tried
# and reverted (see this module's own top docstring) -- those asked an
# LLM to make an open-ended JUDGMENT CALL (how broad is this? fold this
# answer back into a recommendation?) inside a prompt that was also
# doing something else, and both measurably degraded unrelated results.
# This is the same narrow, bounded, single-purpose classifier pattern
# already proven reliable elsewhere in this exact codebase (see
# reply_answers_pending_slot below, and escalation_guard.py's
# needs_guaranteed_escalation) -- output is verified against the real
# enumerated category/goal lists before being trusted, never free text.
#
# Only ever called as a FALLBACK, after the free keyword check above
# finds nothing, and only for whichever slot is still genuinely unknown
# -- so a message that's obviously about something else (price, hours,
# "thanks") costs nothing extra, and a slot that's already known never
# gets re-checked.
#
# Deliberately uses settings.llm_model (gpt-5-mini), NOT the lighter
# _CLASSIFIER_MODEL the other classifiers in this file use -- measured
# directly, side by side: gpt-4o-mini mapped "switching careers into HR"
# to "Others" instead of "Administrative", and missed "fixing cars and
# motorcycles" entirely (field=None instead of "Car Electronics").
# Unlike the other three classifiers in this codebase (ANSWERED/
# UNRELATED, YES/NO, ASKED/ACKNOWLEDGED_ONLY -- all held up fine on the
# lighter model), mapping open-ended real-world phrasing onto the
# correct one of 12 real categories needs broader inferential judgment
# ("HR" IS an administrative function; car/motorcycle repair IS the Car
# Electronics trade category) that the lighter model measurably got
# wrong. High accuracy on this specific task matters more than the
# latency difference.
_SLOT_CLASSIFIER_PROMPT = """A student said: "{text}"

Does this message express genuine interest in a specific FIELD, or a specific career GOAL, or neither? Only answer based on what's actually there -- don't guess if it's ambiguous or about something else entirely (e.g. a factual question about price or hours).

Real fields (pick at most one, exactly as written, or null): {categories}
Real goals (pick at most one, exactly as written, or null): {goals}

Reply with a JSON object: {{"field": "<one of the real fields above, or null>", "goal": "<one of the real goals above, or null>"}}"""


def _classify_field_and_goal(text: str) -> tuple[Optional[str], Optional[str]]:
    prompt = _SLOT_CLASSIFIER_PROMPT.format(
        text=text, categories=", ".join(_REAL_CATEGORIES), goals=", ".join(_REAL_GOALS)
    )
    try:
        response = _client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            # No temperature override -- gpt-5-mini only supports the
            # default (1), rejects temperature=0 outright with a 400.
            # 1000, not a smaller number: confirmed directly that 200
            # wasn't always enough at default reasoning effort -- one
            # real test case hit a hard 400 ("max_tokens or model output
            # limit was reached") entirely consumed by reasoning before
            # any visible JSON, which the try/except below would have
            # silently turned into "nothing detected" rather than a
            # visible failure. This fallback only fires when the free
            # keyword check already found nothing and a slot is still
            # genuinely unknown, so the extra headroom is bounded to
            # when it's actually needed.
            max_completion_tokens=1000,
        )
        parsed = json.loads(response.choices[0].message.content or "{}")
    except Exception:
        return None, None

    field = parsed.get("field")
    goal = parsed.get("goal")
    # Never trust the raw value -- only a real, exact match to the
    # enumerated list counts, same as every other guaranteed-in-code
    # check in this project never lets the model invent an option that
    # doesn't exist.
    field = field if field in _REAL_CATEGORIES else None
    goal = goal if goal in _REAL_GOALS else None
    return field, goal


def update_known_slots(state: ConversationState, text: str) -> None:
    """Scans one message for either slot and records whatever it finds
    directly onto the given state object -- called on EVERY message, not
    just ones already recognized as recommendation-related, since a
    student can volunteer this before ever asking for a recommendation
    (and per existing prompt rules, that should never be asked for again
    once given).

    Free keyword check first (instant, zero cost, catches the common
    cases). Only falls back to the classifier (see _classify_field_and_
    goal above) for whichever slot the keyword check didn't resolve AND
    is still genuinely unknown -- keeps the common case free while
    closing the real gap for anything the keyword lists never
    anticipated.
    """
    categories = real_categories_in(text)
    if categories and not state.course_of_interest:
        state.course_of_interest = ", ".join(categories)

    goal = _goal_in(text)
    if goal and not state.career_goal:
        state.career_goal = goal

    need_field = not categories and not state.course_of_interest
    need_goal = not goal and not state.career_goal
    if need_field or need_goal:
        classified_field, classified_goal = _classify_field_and_goal(text)
        if need_field and classified_field and not state.course_of_interest:
            state.course_of_interest = classified_field
        if need_goal and classified_goal and not state.career_goal:
            state.career_goal = classified_goal


_SLOT_QUESTIONS: dict[str, str] = {
    "field": (
        "Before I suggest something specific, what field are you most drawn to -- "
        "technology, creative/design work, business & admin, beauty & fashion, "
        "food & culinary, hands-on trades, health & fitness, languages, or "
        "something else?"
    ),
    "goal": (
        "And what's your main goal with this -- starting a new career, advancing "
        "your current one, starting your own business, earning a certificate, "
        "or more for personal interest?"
    ),
}

# Real bug found via manual testing: this guard's questions are a
# guaranteed-in-code replacement for whatever the agent would have
# free-formed (see is_bare_recommendation_request's own docstring for
# why) -- but a guaranteed string doesn't go through the model, so it
# never automatically follows the "match the student's language" style
# rule either. Confirmed: an Arabic-language conversation still got this
# question in English.
#
# Category labels are now real Arabic words too, not left in English --
# real feedback: mixing English phrases into the middle of an Arabic
# sentence breaks the natural RTL reading order (the English fragments
# render LTR inside the RTL sentence, visibly scrambling word order for
# the reader). Kept in sync with _BUCKET_LABELS_AR below (translates the
# same _CATEGORY_TO_BUCKET keys) rather than a second, separately
# maintained list.
_SLOT_QUESTIONS_AR: dict[str, str] = {
    "field": (
        "قبل ما اقترحلك شي محدد، شو المجال يلي بيلفت نظرك أكتر -- "
        "تكنولوجيا، شغل إبداعي وتصميم، إدارة وأعمال، جمال وموضة، "
        "طبخ وأكل، حرف يدوية، صحة ولياقة، لغات، "
        "ولا في شي تاني؟"
    ),
    "goal": (
        "وشو هدفك الأساسي من هيدا -- بدك تبلش مسار مهني جديد، تطور مسارك "
        "الحالي، تبلش مشروعك الخاص، تاخد شهادة، ولا اهتمام شخصي أكتر؟"
    ),
}


def first_missing_slot(state: ConversationState) -> Optional[str]:
    """
    Field alone is enough to gate a recommendation on -- goal is
    deliberately NOT required here anymore. Product decision: once a
    student names a field (design, cooking, IT, ...), show real courses
    in that field right away rather than asking a further goal question
    first. state.career_goal is still recorded whenever a student
    volunteers it (see update_known_slots/deliver_recommendation below)
    and still enriches the recommendation's reasoning when it's known --
    it's just never REQUIRED before a recommendation goes through.
    """
    if not state.course_of_interest:
        return "field"
    return None


# Real bug found via manual testing: the fixed field question always
# listed all 8 options, even when the student's own trait description
# already ruled several out (e.g. "manual effort, not mindset" clearly
# excludes technology/business & admin, but both still appeared as
# choices). Rather than a new judgment call guessing which options to
# drop from free text (the same class of thing that's proven unreliable
# all through this project), this reuses the REAL categories the
# reasoning call already found THIS TURN for the student's actual
# description -- see extract_relevant_field_buckets below -- so the
# options shown are grounded in a real reasoning result, not a fresh guess.
_CATEGORY_TO_BUCKET: dict[str, str] = {
    "Administrative": "business & admin",
    "Beauty": "beauty & fashion",
    "Car Electronics": "hands-on trades",
    "Computer/IT": "technology",
    "Cooking": "food & culinary",
    "Design": "creative/design work",
    "Fashion": "beauty & fashion",
    "Health & Sports": "health & fitness",
    "Jewelry": "hands-on trades",
    "Languages": "languages",
    "Photography": "creative/design work",
    # "Others" deliberately unmapped -- too mixed (crypto, kindergarten,
    # mobile repair, social media) to represent with one clean label.
}

# Arabic version of the same bucket labels, for ask_for_slot's Arabic
# branch below -- real feedback: mixing English phrases into an Arabic
# sentence breaks natural RTL reading order, so these are now real
# Arabic words, not the English _CATEGORY_TO_BUCKET values left as-is.
_BUCKET_LABELS_AR: dict[str, str] = {
    "business & admin": "إدارة وأعمال",
    "beauty & fashion": "جمال وموضة",
    "hands-on trades": "حرف يدوية",
    "technology": "تكنولوجيا",
    "food & culinary": "طبخ وأكل",
    "creative/design work": "شغل إبداعي وتصميم",
    "health & fitness": "صحة ولياقة",
    "languages": "لغات",
}


def extract_relevant_field_buckets(tool_calls) -> list[str]:
    """Real category labels (deduplicated, in first-seen order) from
    whichever recommend_courses/reason_about_course_fit call already ran
    this turn -- used to tailor the field question to what the student
    actually described, instead of always listing every option."""
    buckets: list[str] = []
    for t in tool_calls or []:
        if t.tool_name not in ("reason_about_course_fit", "recommend_courses"):
            continue
        result = _parse_tool_result(t.result)
        if not result:
            continue
        items = result.get("matches") or result.get("candidates") or []
        for item in items:
            category = item.get("category")
            bucket = _CATEGORY_TO_BUCKET.get(category)
            if bucket and bucket not in buckets:
                buckets.append(bucket)
    return buckets


def ask_for_slot(slot: str, field_options: Optional[list[str]] = None, arabic: bool = False) -> str:
    if slot == "field" and field_options:
        if arabic:
            arabic_options = [_BUCKET_LABELS_AR.get(o, o) for o in field_options]
            return (
                f"قبل ما اقترحلك شي محدد، شو المجال يلي بيلفت نظرك أكتر -- "
                f"{'، '.join(arabic_options)}، ولا في شي تاني؟"
            )
        return (
            f"Before I suggest something specific, what field are you most drawn to -- "
            f"{', '.join(field_options)}, or something else?"
        )
    return (_SLOT_QUESTIONS_AR if arabic else _SLOT_QUESTIONS)[slot]


# Real bug found via manual testing: keyword matching alone (mentions_a_
# field / mentions_a_goal above) can't cover every real way a student
# might answer -- e.g. "either works" answering a goal question doesn't
# match any goal keyword. When that happened, the message fell through
# to the general agent, which has no idea a recommendation was mid-flow
# and produced a confusing, unrelated reply (it latched onto stale
# context from much earlier in the conversation). This one small,
# narrow classifier call -- same proven pattern as escalation_guard.py --
# only decides ANSWERED vs UNRELATED, nothing about which courses fit,
# so it's not competing with the reasoning prompt's own judgment the way
# the earlier, reverted attempts did.
# A small, fast, cheap NON-reasoning model -- these are simple bounded
# classifications (ANSWERED/UNRELATED, or matching one of a fixed
# enumerated list), not judgment calls that benefit from gpt-5-mini's
# heavier (slower, reasoning-token-costing) reasoning. gpt-4o-mini
# supports temperature=0 directly for real determinism here.
_CLASSIFIER_MODEL = "gpt-4o-mini"

_CLARIFY_PROMPT = """A student was just asked: "{question}"

Their reply: "{reply}"

Is their reply trying to answer this question -- even vaguely or non-specifically (e.g. "either works", "not sure", "anything", "doesn't matter")? Or is their reply about something else entirely, unconnected to this question (e.g. a different question about price, registration, a specific course, etc.)?

Reply with EXACTLY one word:
ANSWERED -- if they're clearly trying to respond to this question, even vaguely
UNRELATED -- if their reply is about something else entirely"""


def reply_answers_pending_slot(slot: str, reply: str) -> bool:
    """True when the student's reply is a real (if vague/non-specific)
    attempt to answer the given slot's question, per the narrow
    classifier above -- False when it's unrelated and should fall
    through to normal handling instead."""
    prompt = _CLARIFY_PROMPT.format(question=_SLOT_QUESTIONS[slot], reply=reply)
    response = _client.chat.completions.create(
        model=_CLASSIFIER_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_completion_tokens=10,
    )
    answer = (response.choices[0].message.content or "").strip().upper()
    return answer.startswith("ANSWERED")


def mark_slot_unspecified(state: ConversationState, slot: str, raw_text: str = "") -> None:
    """
    Called when neither the keyword check nor the classifier fallback
    could map the reply to one specific real category/goal, but the
    reply is still a real attempt to answer -- records it as UNSPECIFIED
    so the student is never asked the same question again, and the hard
    category FILTER in deliver_recommendation treats it as "no
    constraint" rather than blocking anything.

    Real bug found via manual testing: "I think something creative" is
    genuinely ambiguous across several real categories (Design, Fashion,
    Photography, Jewelry are all "creative") -- correctly not force-
    matched to just one of them. But the raw text itself is real,
    meaningful signal a human advisor would obviously still use, and it
    was being silently discarded the moment the slot got marked
    UNSPECIFIED, with nothing preserving it. deliver_recommendation was
    then reasoning over pending_recommendation_context alone -- the
    ORIGINAL bare trigger message ("which course would you recommend
    for me?"), itself content-free by definition -- so a real answer
    like "something creative" never reached the reasoning engine at
    all, and the result was generic, safe, no-signal courses (Job
    Readiness, Administrative Assistant) with no connection to what the
    student actually said. Stored in state.extra (the existing catch-all
    for "volunteered info with no dedicated field") so
    deliver_recommendation can weave the real, un-categorized text back
    into what it reasons over instead of losing it.
    """
    if slot == "field" and not state.course_of_interest:
        state.course_of_interest = UNSPECIFIED
        if raw_text:
            state.extra["field_raw_text"] = raw_text
    elif slot == "goal" and not state.career_goal:
        state.career_goal = UNSPECIFIED
        if raw_text:
            state.extra["goal_raw_text"] = raw_text


# Common, real ways a student asks for a recommendation with nothing else
# said yet -- not a trait to reason over, just "pick for me." One of
# these already exists as a named trigger phrase in prompts.py's own
# instructions ("or when they explicitly ask 'which course is right for
# me'"), so this makes that existing, recognized trigger a real guarantee
# instead of leaving the agent to free-form a reply on its own (which
# produced a vague, ungrounded "tell me your interests and goals" instead
# of a real, answerable question).
_BARE_RECOMMENDATION_RE = re.compile(
    r"\b("
    r"which course (should|do) i|what course (should|do) i|"
    r"which course is right for me|what course is right for me|"
    r"help me (choose|pick|find) a course|help me (choose|pick) which course|"
    r"which course (to|should i) choose|which course i (have|need) to choose|"
    r"recommend (a|me a|me the) course|suggest (a|me a) course|"
    r"what should i (study|take|learn)|"
    r"i (don'?t|dont) know (what|which) course|"
    r"which one should i choose|best course for me|"
    # Real bug found via manual testing: "Which course would you
    # recommend for me?" -- about as plain a recommendation request as
    # a student can phrase -- didn't match any pattern above (all of
    # them require "course" to appear right after "recommend"/"suggest",
    # but here it comes before, in "would you recommend"). That meant
    # this exact gate was skipped, the agent free-formed its own
    # judgment for the whole rest of the exchange with no field/goal
    # guarantee at all, and it went on to arbitrarily narrow a set of
    # 3 equally-valid options down to 1 with a confident-sounding pitch
    # instead of asking a real clarifying question first.
    r"(which|what) course would you recommend|what would you recommend|"
    r"recommend (something|anything|one) (for|to) me|any recommendations?|"
    r"what do you suggest|do you have (a|any) recommendation|"
    # Real bug found via manual testing: "not sure what to learn" /
    # "no idea what to take" -- extremely common ways to say the exact
    # same thing as "I don't know which course" -- never matched here,
    # so the message skipped this deterministic gate entirely and went
    # straight to the agent's own tool-selection judgment. For a message
    # like "I wanna start my own business one day but not sure what to
    # learn", the agent then independently called search_courses_by_
    # category("Administrative") on its own initiative -- the same
    # goal-vs-field conflation _BUSINESS_GOAL_RE exists to prevent
    # elsewhere, but that fix only ever protected THIS module's own
    # keyword matching, not the agent's independent reasoning on a
    # message that never reached this gate at all.
    r"(not sure|no idea|don'?t know) (what|which) (course )?(to (learn|take|study|choose)|i (should|could) (learn|take|study))|"
    # Arabic/Lebanese equivalents -- unlike the field/goal keyword lists
    # above, this one has NO classifier fallback (chat.py checks it
    # directly, before the agent even runs), so without these an Arabic
    # bare-recommendation request skipped this whole guaranteed slot-
    # filling gate entirely and went straight to the agent's own
    # judgment -- the exact failure mode this gate exists to prevent.
    r"شو الكورس (يلي|إلي) لازم اخده|أي كورس تنصحني فيه|شو بتنصحني اخد|"
    r"ما بعرف شو كورس اختار|مش عارف شو كورس اخد|ما عندي فكرة شو كورس اخد|"
    r"اقترح علي كورس|اقترحلي كورس|ساعدني اختار كورس|ساعدني بلاقي كورس|"
    r"شو (أفضل|انسب|أنسب) كورس (الي|إلي)|شو بتقترح|ايش بتنصحني|"
    r"ما عندي فكرة شو اتعلم|مش عارف شو اتعلم|شو لازم اتعلم"
    r")\b",
    re.IGNORECASE,
)


def is_bare_recommendation_request(text: str) -> bool:
    return bool(_BARE_RECOMMENDATION_RE.search(text))


def _parse_tool_result(raw: Optional[str]) -> Optional[dict]:
    """Agno stringifies tool results for the model (e.g. "{'matches': ...}"),
    so this isn't a live dict -- ast.literal_eval parses Python's dict
    syntax safely, same approach chat.py already uses for the
    registration-form tool result."""
    if not raw:
        return None
    try:
        parsed = ast.literal_eval(raw)
    except (ValueError, SyntaxError):
        return None
    return parsed if isinstance(parsed, dict) else None


def gave_a_real_recommendation(tool_calls) -> bool:
    """True when the agent actually called a recommendation tool this
    turn and it returned real matches -- checked from the real tool call
    and result, not from re-reading the reply text."""
    for t in tool_calls or []:
        if t.tool_name == "reason_about_course_fit":
            result = _parse_tool_result(t.result)
            if result and result.get("matches"):
                return True
        elif t.tool_name == "recommend_courses":
            result = _parse_tool_result(t.result)
            if result and result.get("candidates"):
                return True
    return False


_GENDER_QUESTION_EN = "Quick one before I show you these -- are you male or female? A couple of these options fit differently depending on that."
_GENDER_QUESTION_AR = "سؤال سريع قبل ما أعرضلك الخيارات -- إنت صبي ولا بنت؟ بعض الخيارات بتناسب حسب هيدا."

_GENDER_KEYWORDS: dict[str, str] = {
    # Arabic
    "بنت": "female", "صبية": "female", "أنثى": "female", "انثى": "female",
    "امرأة": "female", "بنت انا": "female",
    "صبي": "male", "ولد": "male", "ذكر": "male", "رجل": "male",
    # English
    "female": "female", "girl": "female", "woman": "female",
    "male": "male", "boy": "male", "man": "male",
}


def extract_gender_from_reply(text: str) -> Optional[str]:
    """A real bug found via manual testing: recommend_courses' own
    real, deliberate gender-default filter (see course_reasoning.py's
    GENDER_CODED_COURSES) only ever applies when gender is already
    known -- with it unset, a student got Aluminum/Plumbing suggested
    right alongside Tailoring with no way to tell which actually fits.
    This is the bounded keyword extractor for the one-off gender
    question deliver_recommendation asks in that exact situation below
    -- deliberately simple (a fixed real yes/no-shaped question, not
    open text), so a keyword match is reliable here the same way it is
    for _goal_in's fixed-question answers."""
    lowered = f" {text.lower()} "
    for keyword, gender in _GENDER_KEYWORDS.items():
        if keyword in lowered:
            return gender
    return None


def needs_gender_before_recommending(tool_calls, state: ConversationState) -> bool:
    """
    True when a recommend_courses/reason_about_course_fit call THIS TURN
    -- whether called by deliver_recommendation or, more often, by the
    agent's own tool-selection judgment -- surfaced a real match from
    GENDER_CODED_COURSES while gender is still unknown.

    Real bug found via manual testing: deliver_recommendation's own
    gender check (see its docstring) only covers turns where ITS
    reasoning call runs -- the field/goal slot-filling backstop's own
    bypass path. Most real recommendations actually go through the
    agent calling recommend_courses/reason_about_course_fit directly on
    its own initiative (both slots already known, no backstop needed),
    which never touches deliver_recommendation at all -- confirmed
    directly: a student with unknown gender got Aluminum, Plumbing, AND
    Motorcycle Repair suggested together with no gender question ever
    asked, because that recommendation came from the agent's own tool
    call, not deliver_recommendation's. This is the same check, reusable
    from chat.py for that second, more common path too.
    """
    if state.student_gender:
        return False
    for t in tool_calls or []:
        if t.tool_name not in ("recommend_courses", "reason_about_course_fit"):
            continue
        result = _parse_tool_result(t.result)
        if not result:
            continue
        items = result.get("matches") or result.get("candidates") or []
        if any(item.get("name") in GENDER_CODED_COURSES for item in items):
            return True
    return False


def gender_question(arabic: bool = False) -> str:
    return _GENDER_QUESTION_AR if arabic else _GENDER_QUESTION_EN


def deliver_recommendation(original_request: str, state: ConversationState, arabic: bool = False) -> str:
    """
    Called once both slots are known -- combines them and calls the real
    reasoning tools directly, bypassing the agent's own tool choice for
    this turn. Tested directly: even handing the agent one single,
    already-combined message ("technology, continuing my earlier request:
    no physical effort") still made it drop the original trait and dump
    the whole named category, because naming a real category triggers
    its existing "just list that category" rule too strongly to compete
    with. Calling the tools ourselves removes that judgment call entirely.

    Field is applied as a genuine hard filter on the real candidate pool
    BEFORE reasoning -- recommend_courses's own `interests` argument
    turned out to only be a soft prompt-level nudge the model could still
    deviate from (tested: passing interests=["Computer/IT"] still
    sometimes surfaced Administrative courses instead), so this restricts
    the actual candidate list directly instead, the same "guarantee in
    code" pattern already used for age/delivery elsewhere in
    recommend_courses.

    Also passes state.student_gender into build_course_foundation, so the
    real, purely-subtractive gender-default filter still applies here --
    real bug found via manual testing: calling the reasoning engine
    directly (see above) means the agent's OWN tool call, which is what
    normally carries student_gender, never happens for this path, so
    without this the filter was silently skipped for every recommendation
    delivered through the field/goal slot-filling flow.
    """
    categories = real_categories_in(state.course_of_interest or "")

    all_courses = courses_repo.list_all_active_courses()
    course_names = {
        course.name_en
        for course, category_name in all_courses
        if not categories or category_name in categories
    }

    # A bare "which course should I take" has no real preference in it to
    # judge fit against -- reason_and_rank correctly (per its own rule)
    # returns no matches when asked to judge "fit" against a description
    # that doesn't actually describe anything. Swap in a plain, honest
    # description of what's actually known instead of reusing content-free
    # original text as if it were a real trait.
    if is_bare_recommendation_request(original_request) and not mentions_a_field(original_request):
        description = "The student wants a course recommendation."
    else:
        description = original_request

    # Real, un-categorized signal from a field/goal answer that didn't
    # map to one specific real category/goal -- see mark_slot_
    # unspecified's own docstring for the real bug this closes ("I think
    # something creative" was being silently discarded entirely, and
    # description above stayed stuck on the ORIGINAL bare trigger
    # message -- itself content-free by definition -- so the reasoning
    # engine never saw the real answer at all). Woven in here instead of
    # lost, whether or not a specific category/goal also got captured.
    if state.extra.get("field_raw_text"):
        description += f" About what field/subject draws them: {state.extra['field_raw_text']}"
    if state.extra.get("goal_raw_text"):
        description += f" About their goal: {state.extra['goal_raw_text']}"

    if state.career_goal and state.career_goal != UNSPECIFIED:
        description += f" Their goal is: {state.career_goal.replace('_', ' ')}."

    foundation, course_by_name = build_course_foundation(
        course_names=course_names, student_gender=state.student_gender
    )
    matches = reason_and_rank(
        description, foundation, course_by_name, top_n=3, respond_in_arabic=arabic
    )["matches"]

    if not matches:
        return (
            "لسا ما لقيت شي بيناسب فعلاً وصفك -- تحب أشوف مجال تاني، أو نوسّع الخيارات شوي؟"
            if arabic else
            "I looked, but nothing genuinely fits what you've described so far -- "
            "want me to check a different field instead, or would a broader match be okay?"
        )

    # Real bug found via manual testing: the gender-default filter above
    # (build_course_foundation's student_gender) is purely subtractive --
    # with gender unset it excludes nothing, so a student with no stated
    # gender got Aluminum and Plumbing suggested right alongside Tailoring
    # with no way to know which actually fit them. Asking here, once,
    # only when a real match actually needs it -- not for every
    # recommendation -- then retrying with the answer applied, the same
    # "ask before answering, don't guess" pattern as the field/goal slots
    # above, reusing the SAME pending_recommendation_context mechanism
    # (see chat.py) so the retry happens automatically on the next turn.
    if not state.student_gender and any(m["name"] in GENDER_CODED_COURSES for m in matches):
        state.extra["pending_gender_request"] = original_request
        return _GENDER_QUESTION_AR if arabic else _GENDER_QUESTION_EN

    # Establishes the topic for later, course-name-less follow-ups (e.g.
    # "do I need to know how to code") to be re-grounded against instead
    # of left to the agent's own recall -- see course_name_hint.py.
    state.current_course_topic = matches[0]["name"]

    lines = [
        ("هيدا يلي بيناسبك حسب يلي حكيتيه:" if arabic else "Based on what you told me, here's what fits well:"),
        "",
    ]
    for m in matches:
        # Real name_en stays the internal identifier throughout (state,
        # lookups, tool calls) -- only the DISPLAY text shown to an
        # Arabic-speaking student swaps to the real Arabic name, and only
        # when that name is actually unique to this one course (see
        # get_unique_arabic_display_name's own docstring for why a shared,
        # generic Arabic label would be worse than the English name).
        display_name = courses_repo.get_unique_arabic_display_name(m["name"]) if arabic else m["name"]
        lines.append(f"- **{display_name}** -- {m['reason']}")
    return "\n".join(lines)
