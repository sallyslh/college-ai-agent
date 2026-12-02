"""
The main chat endpoint the frontend talks to. Receives a student message
plus a session_id, runs it through the real Agno agent (with all its
tools and its Postgres-backed memory), and returns the reply -- plus, if
the agent opened a registration form this turn, the data to pre-fill it
with.
"""

import ast
import re
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from openai import OpenAI
from pydantic import BaseModel

from app.agents.college_agent import build_agent
from app.agents.state import get_state, update_state
from app.config import settings
from app.database.repositories import conversations as conversations_repo
from app.services.branch_coordinates import get_branch_coordinates
from app.tools.course_tools import find_all_branches_named_in
from app.services.course_name_hint import (
    augment_with_course_name_fact,
    extract_established_course,
    extract_student_gender,
    find_named_course,
)
from app.services.escalation_guard import guarantee_escalation, needs_guaranteed_escalation
from app.services.language import is_arabic
from app.services.objection_guard import (
    guarantee_objection_followup,
    is_genuine_decision_hesitation,
    reply_asks_why,
)
from app.services.sales_funnel import augment_with_stage_context, infer_stage
from app.services.field_question_guard import (
    ask_for_slot,
    deliver_recommendation,
    extract_gender_from_reply,
    extract_relevant_field_buckets,
    first_missing_slot,
    gave_a_real_recommendation,
    gender_question,
    is_bare_recommendation_request,
    mark_slot_unspecified,
    mentions_a_field,
    mentions_a_goal,
    needs_gender_before_recommending,
    reply_answers_pending_slot,
    update_known_slots,
)

router = APIRouter()

_MARKDOWN_HEADING_RE = re.compile(r"(?m)^#{1,6}\s+(.*)$")


def _strip_markdown_headings(text: str) -> str:
    """
    The agent's instructions say never to use document-style headings, and
    that works most of the time -- but not always, and this app should
    never show a raw '###' to a student regardless of how well the model
    follows instructions on any given reply. Converts a heading line to
    plain bold text instead of stripping it silently.
    """
    return _MARKDOWN_HEADING_RE.sub(r"**\1**", text)


_MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def _strip_fake_links(text: str) -> str:
    """
    No tool in this codebase ever returns a URL -- open_registration_form
    hands back structured course/branch data for the frontend to render
    as a real inline form, never a link. So any markdown link syntax in a
    reply is, by construction, never backed by a real destination --
    confirmed real bug: the model reaching for '[here](#)' out of habit
    when a form opens, since nothing told it the form isn't a webpage
    (see agents/instructions.py's SALES_AND_REGISTRATION_RULES for the
    matching prompt-level fix). Unwraps to plain text ('here') rather
    than deleting -- same "rewrite to the plain equivalent, don't mangle
    the sentence" approach as _strip_markdown_headings, not the blind
    token-deletion that broke price sentences before.
    """
    return _MARKDOWN_LINK_RE.sub(r"\1", text)


_ARABIC_THEN_LATIN_RE = re.compile(r"([؀-ۿ])([A-Za-z0-9])")
_LATIN_THEN_ARABIC_RE = re.compile(r"([A-Za-z0-9])([؀-ۿ])")


def _fix_arabic_latin_spacing(text: str) -> str:
    """
    Guaranteed backstop: both agents/instructions.py's STYLE_RULES and
    services/course_reasoning.py's own reasoning prompt explicitly, and
    repeatedly, tell the model to always put a space between Arabic text
    and an adjacent English word/number ('و AutoCad 3D' not 'وAutoCad
    3D') -- confirmed via manual testing that compliance is still
    unreliable even with an explicit rule and worked examples: the exact
    same reply ('...HTML, CSS, JavaScript و responsive design...') comes
    back correctly spaced on one generation and glued ('...وresponsive
    design...') on another, for identical input. Unlike price-disclosure
    or headings, there's no ambiguity to preserve here -- Arabic text
    glued directly onto Latin text with no space is never intentional in
    real Arabic/Lebanese writing, so it's safe to fix unconditionally in
    code rather than keep hoping the next prompt tweak sticks. Only ever
    INSERTS a missing space at a direct adjacency; never touches a pair
    that already has one.
    """
    text = _ARABIC_THEN_LATIN_RE.sub(r"\1 \2", text)
    text = _LATIN_THEN_ARABIC_RE.sub(r"\1 \2", text)
    return text


# Repeated, explicit feedback: price must NEVER appear unless the student's
# CURRENT message actually asks about it -- prompt instructions alone have
# proven unreliable for this specific thing (see test_log.md). This is the
# same guaranteed-in-code pattern as markdown headings: strip it server-side
# regardless of what the model produced, rather than hoping it complies.
#
# Real bug found via manual testing: "that sounds like a lot, let me think
# about it" (a direct reaction right after the price was just stated) has no
# literal price keyword in it, so this regex didn't match -- meaning a reply
# that correctly, deliberately offered real price-relief numbers (a cheaper
# course's price, a reduced price) got every dollar amount silently swapped
# for "(price available on request)", turning a real answer into nonsense.
# A false match here only means a price the model chose to mention doesn't
# get stripped -- low-risk compared to stripping a price the student is
# actively being offered, so these phrases are intentionally a bit broad.
#
# Real bug found via manual testing: "the most affordable option" and "the
# cheapest course" didn't match either -- \bafford\b and \bcheap\b require
# the EXACT bare word, and there's no word boundary between "afford" and
# "-able", or "cheap" and "-est"/"-er", so a direct, unambiguous price
# question (arguably the single most common real phrasing for it) was
# silently missed. \w* on these two stems catches every inflection
# (affordable, affording, cheaper, cheapest, cheaply, ...) instead of
# only the bare dictionary form.
_PRICE_INTENT_RE = re.compile(
    r"\b(price|prices|cost|costs|how much|fee|fees|afford\w*|expensive|cheap\w*|budget|"
    r"discount|(sounds|seems|that'?s) like a lot|too much|too pricey|pricey|steep|"
    # Arabic/Lebanese equivalents -- same English-only gap as
    # objection_guard.py's hesitation regex (see its own fix for why this
    # matters): an Arabic price question has no English keyword to match,
    # so without these it depends entirely on the LLM classifier fallback
    # below to ever be recognized as price-related at all.
    r"سعر|أسعار|الاسعار|تكلفة|كلفة|بكم|قديش|خصم|غالي|رخيص|كتير غالي)\b",
    re.IGNORECASE,
)
_PRICE_LINE_RE = re.compile(
    r"(?im)^[ \t]*[-*]?[ \t]*\**\s*(price|fee|cost)s?\s*\**\s*:.*\$[ \t]?\d[\d,]*(\.\d{1,2})?.*$\n?"
)
_INLINE_PRICE_RE = re.compile(r"\$[ \t]?\d[\d,]*(\.\d{1,2})?")

_price_client = OpenAI(api_key=settings.openai_api_key)
# Small, fast, cheap NON-reasoning model -- same as the other narrow
# bounded classifiers in this codebase (escalation_guard, objection_guard,
# field_question_guard's ANSWERED/UNRELATED check). Only ever called when
# there's actually a $ amount to decide about AND the cheap regex above
# already found nothing, so this adds no cost on the vast majority of
# turns (most replies never mention a price at all).
_PRICE_CLASSIFIER_MODEL = "gpt-4o-mini"
_PRICE_WARRANTED_PROMPT = """A student said: "{user_message}"

The assistant's draft reply mentions a real price. Would a real, sensible college advisor consider it natural and warranted to mention a price here -- because the student expressed ANY concern about cost, affordability, or budget (even indirectly or informally -- "that's a stretch for me", "I can't really swing that right now", "money's tight"), or is clearly continuing an active price conversation? Or is a price genuinely unprompted and unrelated to what they just said?

Reply with exactly one word: WARRANTED or UNPROMPTED."""


def _price_mention_warranted(user_message: str) -> bool:
    """
    Real bug found via manual testing: budget concern can't be fully
    enumerated as a keyword list -- "that's still a stretch for me" and
    similar informal phrasings kept slipping past _PRICE_INTENT_RE no
    matter how many specific phrases got added to it (a real, recurring
    whack-a-mole problem in this exact spot). Same "guarantee in code
    via a narrow bounded classifier" pattern already proven reliable
    elsewhere in this codebase, used here as a last resort only -- the
    cheap regex above still handles the common cases for free.
    """
    try:
        response = _price_client.chat.completions.create(
            model=_PRICE_CLASSIFIER_MODEL,
            messages=[{"role": "user", "content": _PRICE_WARRANTED_PROMPT.format(user_message=user_message)}],
            temperature=0,
            max_completion_tokens=10,
        )
    except Exception:
        return False  # fail safe -- strip rather than risk showing an unrequested price
    answer = (response.choices[0].message.content or "").strip().upper()
    return answer.startswith("WARRANTED")


def _strip_unrequested_price(
    response_text: str,
    user_message: str,
    registering_this_turn: bool = False,
    discount_applied_this_turn: bool = False,
) -> str:
    """
    registering_this_turn: True when open_registration_form or
    create_application/update_application actually succeeded THIS turn
    (see the real tool-call checks at the call site below) -- i.e. a
    real, code-verified registration action, not a guess about what the
    message "sounds like". Confirmed real bug: a completed application's
    own confirmation summary ("Course Fees: $175") was getting the price
    silently swapped for "(price available on request)" -- nonsensical
    in a message that is LITERALLY confirming what the student is about
    to pay -- because this only ever checked the current message's
    wording, with no concept of "we're mid-registration, price is
    expected here." A student asking to register never has to say
    "price" to make it correct to state one.

    discount_applied_this_turn: same idea, for apply_discount -- a real
    bug found via manual testing: a short confirmation like "yes" or
    "let's do that" agreeing to a price reduction offered the turn
    before has no price-shaped keyword in it at all, so a reply that
    correctly, deliberately states the real original/reduced price got
    every number silently swapped for "(price available on request)" --
    turning the actual discount into nonsense right when it's being
    granted. Whether apply_discount ran and succeeded THIS turn is real,
    code-verified evidence this reply is genuinely about price, the same
    "check the real tool call, don't guess from the message" pattern as
    registering_this_turn above -- more robust than trying to keep
    enumerating every possible confirmation phrase in _PRICE_INTENT_RE.
    """
    if registering_this_turn or discount_applied_this_turn or _PRICE_INTENT_RE.search(user_message):
        return response_text  # they actually asked, they're registering, or a discount was just applied -- leave it alone

    if not _INLINE_PRICE_RE.search(response_text):
        return response_text  # nothing to strip -- skip the classifier call entirely

    if _price_mention_warranted(user_message):
        return response_text

    text = _PRICE_LINE_RE.sub("", response_text)
    text = _INLINE_PRICE_RE.sub("(price available on request)", text)
    return text


def _discount_applied(tool_calls) -> bool:
    """True when apply_discount actually ran this turn and came back
    within the agent's own authority (allowed_automatically) -- see
    _strip_unrequested_price's discount_applied_this_turn docstring."""
    for t in tool_calls or []:
        if t.tool_name != "apply_discount":
            continue
        try:
            parsed = ast.literal_eval(t.result)
        except (ValueError, SyntaxError):
            continue
        if isinstance(parsed, dict) and parsed.get("allowed_automatically"):
            return True
    return False


def _extract_branch_map(tool_calls, response_text: str) -> Optional[list[dict]]:
    """
    Real branches the FINAL REPLY TEXT actually names, paired with their
    approximate coordinates (see services/branch_coordinates.py), so the
    frontend can show an actual inline map next to the text answer, the
    same way open_registration_form's result becomes a real inline form.

    Real bug found via manual testing, round 1: keeping the FIRST
    matching tool call this turn instead of the LAST meant a broad,
    unscoped list_branches_by_region() call earlier in the model's own
    reasoning could win over a later, correctly-scoped call the actual
    text reply was based on.

    Round 2: "keep the LAST call" wasn't reliable either -- it depends on
    tool-call order, and a narrower real result should always win over a
    broader "every branch" dump regardless of when it ran, so this
    switched to preferring whichever call returned the FEWEST branches.

    Round 3, found via further regression testing: even "fewest wins"
    isn't enough when only ONE tool call happens and it's the broad one
    -- e.g. the model resolving an Arabic town name against its own
    knowledge (never passing it into the tool at all) and just naming
    the one right branch in the text reply, with list_branches_by_
    region() called unscoped alongside it. There's no narrower CANDIDATE
    to prefer in that case; the map is only as good as the tool call
    happened to be. The one signal that's ALWAYS correct, regardless of
    which tool ran, with what argument, or in what order: whatever real
    branch NAMES the final text reply itself actually mentions -- that's
    what the student is reading, so that's what the map should show.
    Checked first, using every real branch's name (not just whichever
    tool result survived); only falls back to the old tool-result-based
    logic on the rare reply that names no specific branch by name at all
    (e.g. a purely general "we have branches across Lebanon" summary).
    """
    named = find_all_branches_named_in(response_text)
    if named:
        pins = []
        for b in named:
            coords = get_branch_coordinates(b.name)
            if coords:
                pins.append({"name": b.name, "region": b.region, "lat": coords[0], "lng": coords[1]})
        if pins:
            return pins

    candidates: list[list[dict]] = []
    for t in tool_calls or []:
        if t.tool_name == "list_branches_by_region":
            try:
                parsed = ast.literal_eval(t.result)
            except (ValueError, SyntaxError):
                continue
            if isinstance(parsed, list) and parsed:
                candidates.append(parsed)
        elif t.tool_name == "find_course_locations":
            try:
                parsed = ast.literal_eval(t.result)
            except (ValueError, SyntaxError):
                continue
            if isinstance(parsed, dict) and parsed.get("branches"):
                candidates.append([{"name": n, "region": None} for n in parsed["branches"]])

    if not candidates:
        return None
    branch_dicts = min(candidates, key=len)

    pins = []
    for b in branch_dicts:
        coords = get_branch_coordinates(b["name"])
        if coords:
            pins.append({"name": b["name"], "region": b.get("region"), "lat": coords[0], "lng": coords[1]})
    return pins or None


def _find_registration_form(tool_calls) -> Optional[dict]:
    """
    Agno stringifies tool results for the model (e.g. "{'course_name': ...}"),
    so this isn't a live dict -- ast.literal_eval parses Python's dict
    syntax safely (handles single quotes and None, unlike json.loads).
    """
    for t in tool_calls or []:
        if t.tool_name != "open_registration_form":
            continue
        try:
            parsed = ast.literal_eval(t.result)
        except (ValueError, SyntaxError):
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def _extract_application_identity(tool_calls) -> Optional[dict]:
    """
    Real name/mobile/application id from a create_application or
    update_application call that actually succeeded this turn (both
    return _application_summary(), which always includes student_name,
    mobile_number, and application_id -- see application_tools.py).

    Before this existed, ConversationState.customer_name/mobile_number
    were declared fields nothing ever wrote to -- always None, forever,
    even after a student gave their real name and number while filling
    in an application in chat. That silently broke two things
    downstream: the admin panel's session list (conversations_repo.
    update_session_identity, called every turn in _respond() below, had
    nothing real to write), and any later escalate_to_human call in the
    same session (see build_session_bound_escalate_to_human), which
    could only fall back to a name/number that was always empty. Same
    story for draft_application_id, which sales_funnel.infer_stage
    depends on to ever detect the real Enrollment stage.
    """
    for t in tool_calls or []:
        if t.tool_name not in ("create_application", "update_application"):
            continue
        try:
            parsed = ast.literal_eval(t.result)
        except (ValueError, SyntaxError):
            continue
        if not isinstance(parsed, dict) or parsed.get("error"):
            continue
        return {
            "customer_name": parsed.get("student_name"),
            "mobile_number": parsed.get("mobile_number"),
            "draft_application_id": parsed.get("application_id"),
        }
    return None


_WORD_RE = re.compile(r"[a-zA-Z]{4,}")
_STOP_WORDS = {
    "this", "that", "with", "from", "into", "your", "course", "covers",
    "topics", "include", "includes", "including", "work", "for",
}


def _find_course_description_fallback(tool_calls) -> Optional[str]:
    """
    The real 'description' field from a get_course_outline call this
    turn, if present -- only ever set when 'modules' came back genuinely
    empty (see tools/course_tools.py). Used to guarantee the reply
    actually reflects it -- see _ensure_description_is_faithful below.
    """
    for t in tool_calls or []:
        if t.tool_name != "get_course_outline":
            continue
        try:
            parsed = ast.literal_eval(t.result)
        except (ValueError, SyntaxError):
            continue
        if isinstance(parsed, dict) and parsed.get("description"):
            return parsed["description"]
    return None


def _extract_looked_up_price(tool_calls) -> Optional[tuple]:
    """
    The real (course_name, price_usd) from a get_course_price call that
    actually succeeded this turn, if any -- see get_course_price in
    tools/course_tools.py for the real {'name', 'price_usd'} shape.
    """
    for t in tool_calls or []:
        if t.tool_name != "get_course_price":
            continue
        try:
            parsed = ast.literal_eval(t.result)
        except (ValueError, SyntaxError):
            continue
        if isinstance(parsed, dict) and parsed.get("price_usd") is not None:
            return parsed.get("name"), parsed["price_usd"]
    return None


def _price_number_in_text(text: str, price: float) -> bool:
    as_written = f"{price:g}"  # 385.0 -> "385", 219.5 -> "219.5"
    return as_written in text or re.sub(r"\.0$", "", as_written) in text.replace(",", "")


def _ensure_price_is_stated(response_text: str, user_message: str, tool_calls, arabic: bool = False) -> str:
    """
    Guaranteed backstop for the mirror-image problem to
    _strip_unrequested_price above: real bug found via manual testing --
    a direct price question (English or Arabic) occasionally gets a
    reply that describes the course in detail but never actually states
    the number, even though get_course_price was called this same turn
    and returned a real price. Reproduced directly against the agent
    (identical input, same code path) and it answered correctly on every
    repeat try -- this isn't a broken filter silently eating the price
    (there'd be a consistent trigger for that), it's plain LLM sampling
    variance on an otherwise-correct turn (the model isn't pinned to
    temperature 0). Same "check what actually happened, guarantee it
    reaches the student" pattern as _ensure_description_is_faithful:
    trust the model's reply as-is whenever it already states the real
    number itself; only append the real price when the student directly
    asked for it, the tool proves a real price was actually looked up,
    and the model's own text never mentions it.
    """
    if not _PRICE_INTENT_RE.search(user_message):
        return response_text
    looked_up = _extract_looked_up_price(tool_calls)
    if not looked_up:
        return response_text
    course_name, price = looked_up
    if _price_number_in_text(response_text, price):
        return response_text
    price_str = f"{price:g}"
    lead_in = f"سعر {course_name} هو {price_str} USD." if arabic else f"The price for {course_name} is {price_str} USD."
    return f"{response_text.rstrip()}\n\n{lead_in}"


def _ensure_description_is_faithful(response_text: str, description: str, arabic: bool = False) -> str:
    """
    Real bug found via manual testing: even with an explicit instruction
    -- including a specific counter-example ("don't name 'color theory'
    when the real description only mentions space planning and
    materials") -- the model kept paraphrasing this one real fact into
    its own generic summary instead of relaying it: inventing plausible-
    sounding but unconfirmed topics (literally 'color theory', not in
    the source) while dropping real specifics that were (architectural
    blueprints, project management). Same "explicit rule, unreliable
    compliance" pattern already seen for escalation, field/goal gating,
    and objection handling -- guaranteed in code instead of hoped for in
    the prompt.

    Cheap word-overlap check, not another model call: if the reply
    already contains most of the description's own distinctive words,
    trust it (the model relayed it faithfully, maybe reworded a little,
    that's fine). If not, append the real text verbatim so the actual
    fact is guaranteed to reach the student regardless of what the model
    said around it.

    Real bug found via manual testing (a second way this guaranteed
    string bypassed the model's own good habits): it was hardcoded
    English regardless of conversation language (an all-Arabic reply
    got this tacked on in English), AND it said "the real description on
    file" -- exactly the source-citation phrasing STYLE_RULES forbids
    everywhere else, except a guaranteed-in-code string never goes
    through the model, so that prompt rule never had a chance to apply
    to it. Fixed both the same way ask_for_slot/deliver_recommendation
    already were: a real bilingual version, phrased as a plain
    continuation of the answer, not a citation of its source.
    """
    description_words = {w.lower() for w in _WORD_RE.findall(description)} - _STOP_WORDS
    if not description_words:
        return response_text
    reply_words = {w.lower() for w in _WORD_RE.findall(response_text)}
    overlap = len(description_words & reply_words) / len(description_words)
    if overlap >= 0.5:
        return response_text
    lead_in = "بالإضافة لهيك:" if arabic else "To add a bit more:"
    return f"{response_text.rstrip()}\n\n{lead_in} {description}"


class ChatRequest(BaseModel):
    session_id: str
    message: str


class RegistrationForm(BaseModel):
    # course_name (and the fields derived from it) are optional now -- the
    # form itself has its own course picker, so the agent no longer has to
    # have already pinned down the exact course in conversation before
    # opening it. Still pre-filled straight through when the agent DOES
    # already know the real course (a nice shortcut, not a requirement).
    course_name: Optional[str] = None
    price_usd: Optional[float] = None
    hours: Optional[int] = None
    course_type: Optional[str] = None
    branch_name: Optional[str] = None


class BranchMapPin(BaseModel):
    name: str
    region: Optional[str] = None
    lat: float
    lng: float


class ChatResponse(BaseModel):
    session_id: str
    response: str
    registration_form: Optional[RegistrationForm] = None
    branch_map: Optional[List[BranchMapPin]] = None
    human_takeover: bool = False
    # The transcript row id for this reply -- lets the frontend know where
    # its own polling (GET /chat/{id}/poll?after_id=) should start once a
    # session later enters takeover mode, so a message already shown
    # synchronously here is never re-delivered and duplicated by polling.
    message_id: Optional[int] = None


def _respond(
    session_id: str,
    response_text: str,
    registration_form: Optional[dict] = None,
    branch_map: Optional[list[dict]] = None,
    state=None,
) -> ChatResponse:
    """
    Every real reply -- whichever of the 5 return points in chat() it
    comes from -- goes through here, so the app-owned transcript
    (conversation_messages) always gets the assistant's side written,
    not just the student's. Separate from Agno's own internal session
    memory (untouched, still purely for the AI's own context window) --
    this is the source of truth for anything a human needs to read: the
    admin's live conversation list and viewer.

    _fix_arabic_latin_spacing runs here rather than only on the main
    agent's own reply text -- deliver_recommendation's guard path (see
    field_question_guard.py) builds its reply from course_reasoning.py's
    own separate LLM call, which has exactly the same Arabic/Latin
    spacing gap. Running it once here, on every real return point, beats
    duplicating the same fix at each of the 5 individual call sites.
    """
    response_text = _fix_arabic_latin_spacing(response_text)
    message = conversations_repo.add_message(session_id, "assistant", response_text)
    if state is not None:
        conversations_repo.update_session_identity(session_id, state.customer_name, state.mobile_number)
    return ChatResponse(
        session_id=session_id,
        response=response_text,
        registration_form=RegistrationForm(**registration_form) if registration_form else None,
        branch_map=[BranchMapPin(**p) for p in branch_map] if branch_map else None,
        message_id=message.id,
    )


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    conversations_repo.ensure_session(request.session_id)
    conversations_repo.add_message(request.session_id, "student", request.message)

    # A human admin is handling this session now -- never call the AI
    # agent. No synchronous reply here; the frontend is expected to poll
    # GET /chat/{session_id}/poll for whatever the admin actually sends.
    convo = conversations_repo.get_session(request.session_id)
    if convo and convo.human_takeover_active:
        return ChatResponse(session_id=request.session_id, response="", human_takeover=True)

    state = get_state(request.session_id)
    # Captured before anything this turn can mutate it -- see the
    # recommendation-guard skip condition below, which needs to know
    # whether a course was ALREADY the established topic walking into
    # this turn, not whether one just got set by this same turn's own
    # recommendation call.
    course_topic_before_this_turn = state.current_course_topic

    # Recomputed every turn from real signals on state (see
    # sales_funnel.infer_stage) -- never a value that has to be
    # separately remembered and kept in sync, which is exactly how this
    # field previously sat permanently frozen at its default and went
    # unused. Updated here regardless of which path this turn takes
    # below (agent vs. guard shortcuts), so it stays accurate even on
    # turns the agent itself never runs.
    current_stage = infer_stage(state)
    if current_stage != state.sales_stage:
        update_state(request.session_id, sales_stage=current_stage)

    # Captured BEFORE update_known_slots runs -- see the real bug this
    # closes at the "made progress" check below: whichever slot was
    # actually still missing coming INTO this turn is the one this
    # message is a real candidate answer for, regardless of what
    # update_known_slots is about to do with it.
    pending_slot_before_update = first_missing_slot(state) if state.pending_recommendation_context else None

    # Always record whatever this message reveals about field/goal --
    # even if it's not itself a recommendation request, so volunteering
    # it early means it's never asked for again later (matches the
    # existing "don't re-ask something already said" rule).
    update_known_slots(state, request.message)

    # deliver_recommendation asked a one-off gender question last turn
    # (see its own docstring -- a real match needed the real, deliberate
    # gender-default filter but gender wasn't known yet). If this
    # message actually answers it, apply the real gender and retry the
    # SAME original request now that the filter can actually run;
    # otherwise (a detour, an unrelated question) just drop the pending
    # request rather than force an answer -- same "don't block on it"
    # spirit as the mobile-number-before-escalating rule.
    pending_gender_request = state.extra.pop("pending_gender_request", None)
    if pending_gender_request:
        gender = extract_gender_from_reply(request.message)
        if gender:
            update_state(request.session_id, student_gender=gender)
            return _respond(
                request.session_id,
                deliver_recommendation(pending_gender_request, state, arabic=is_arabic(request.message)),
                state=state,
            )

    # If a recommendation is already pending (asked for earlier, but a
    # slot was missing), check whether this message made progress toward
    # either slot. If it did, either ask for whichever is still missing
    # or, once both are known, deliver the real recommendation -- calling
    # the reasoning tools directly ourselves rather than leaving the
    # multi-turn merge to the agent's own judgment (tested unreliable,
    # see field_question_guard.py). If this message is unrelated (a
    # detour -- a different question entirely), the pending request stays
    # remembered and this just falls through to normal handling below for
    # THIS message.
    if state.pending_recommendation_context:
        # The slot that was ACTUALLY still missing when this message
        # arrived -- i.e. whichever question was really asked last turn
        # -- not first_missing_slot(state) recomputed now. Real bug found
        # via manual testing: update_known_slots (above) already runs
        # unconditionally on every message, so a plain, unambiguous field
        # answer ("I'm interested in the design field") already resolves
        # course_of_interest for free before this line ever runs. Using
        # first_missing_slot(state) here then sees "goal" as the only
        # thing left missing and wrongly treats THIS message -- which
        # never mentioned a goal at all -- as a candidate answer to the
        # GOAL question, including feeding it to the classifier fallback
        # below. That classifier isn't just cautious about it either: the
        # word "interested" in "interested in the design field" reads as
        # a real, if weak, match for the "personal_interest" GOAL option
        # (see _GOAL_KEYWORDS' own "just interested" phrase for that same
        # goal) -- confirmed directly, 3/3 calls, the classifier says
        # ANSWERED for exactly this input, minting career_goal as
        # UNSPECIFIED and skipping straight to a recommendation instead
        # of ever asking what the student's actual goal is. Anchoring on
        # the PRE-update slot fixes this at the source: the field keyword
        # match alone already counts as real progress on the question
        # that was truly pending, so neither the classifier nor any
        # lexical coincidence in its prompt ever gets a chance to
        # misfire on it.
        pending_slot = pending_slot_before_update

        # Real bug found via manual testing: "starting a business" (a
        # goal answer) contains the word "business", which matches the
        # FIELD keyword list (business -> Administrative) -- checking
        # field-or-goal as one blanket OR meant this counted as
        # "progress" through the wrong dimension while goal (the
        # actually-pending slot) stayed unanswered, and the same goal
        # question got asked again with no chance for the classifier
        # fallback below to even run. Only the PENDING slot's own
        # detector decides progress here -- update_known_slots (already
        # run for every message, above) still captures info for OTHER
        # slots from the same message regardless.
        made_progress = (
            mentions_a_field(request.message) if pending_slot == "field"
            else mentions_a_goal(request.message) if pending_slot == "goal"
            else False
        )

        # Real bug found via manual testing: keyword matching can't cover
        # every real phrasing (e.g. "either works" answering a goal
        # question). Without this check, that message fell through to the
        # general agent, which had no idea a recommendation was mid-flow
        # and produced a confusing reply built from stale, unrelated
        # earlier context. One narrow classifier call decides whether this
        # was a real (if vague) attempt to answer before giving up on it.
        if not made_progress and pending_slot and reply_answers_pending_slot(pending_slot, request.message):
            mark_slot_unspecified(state, pending_slot, raw_text=request.message)
            made_progress = True

        if made_progress:
            missing = first_missing_slot(state)
            if missing is None:
                pending = state.pending_recommendation_context
                update_state(request.session_id, pending_recommendation_context=None)
                return _respond(
                    request.session_id,
                    deliver_recommendation(pending, state, arabic=is_arabic(request.message)),
                    state=state,
                )
            return _respond(request.session_id, ask_for_slot(missing, arabic=is_arabic(request.message)), state=state)

    # Guaranteed backstop, front-gate version: a bare "which course should
    # I take" request was previously left to the agent to free-form a
    # clarifying question on its own -- which produced a vague,
    # ungrounded "tell me your interests and goals" instead of a real,
    # answerable question. Skips the agent entirely for this turn.
    if is_bare_recommendation_request(request.message) and not state.pending_recommendation_context:
        missing = first_missing_slot(state)
        if missing:
            update_state(request.session_id, pending_recommendation_context=request.message)
            return _respond(request.session_id, ask_for_slot(missing, arabic=is_arabic(request.message)), state=state)
        return _respond(
            request.session_id,
            deliver_recommendation(request.message, state, arabic=is_arabic(request.message)),
            state=state,
        )

    agent = build_agent(request.session_id)
    # Only the agent's own input gets the added facts -- everything else
    # below (price-intent stripping, escalation check, etc.) still uses
    # the student's real, unmodified message. Stage context goes on last
    # so it reads as background framing around the (possibly
    # course-name-augmented) message, not the other way around.
    agent_input = augment_with_course_name_fact(request.message, state.current_course_topic)
    agent_input = augment_with_stage_context(agent_input, current_stage)
    result = agent.run(agent_input)

    # A real course named directly in this message always refreshes the
    # established topic; otherwise, if the agent's own tool call this turn
    # clearly recommended one, that becomes the new anchor for later,
    # course-name-less follow-ups (see course_name_hint.py).
    named_course = find_named_course(request.message) or extract_established_course(result.tools)
    if named_course and named_course != state.current_course_topic:
        update_state(request.session_id, current_course_topic=named_course)

    # Persists the agent's own real gender extraction (already reliable,
    # see test_agent.py) so a LATER recommendation delivered through
    # deliver_recommendation -- which calls the reasoning engine directly,
    # bypassing the agent's own tool call -- still honors the real,
    # purely-subtractive gender-default filter instead of silently
    # skipping it. Never overwrites an already-known gender with None.
    student_gender = extract_student_gender(result.tools)
    if student_gender and student_gender != state.student_gender:
        update_state(request.session_id, student_gender=student_gender)

    # Real name/mobile/application id from a create_application or
    # update_application call that actually succeeded this turn -- see
    # _extract_application_identity's own docstring for why this closes
    # a real gap (escalation contact info, the admin panel's session
    # identity, and sales_funnel.infer_stage's Enrollment detection all
    # silently depended on fields nothing was writing to before this).
    # Never overwrites an already-known value with None.
    identity = _extract_application_identity(result.tools)
    if identity:
        changes = {k: v for k, v in identity.items() if v is not None and getattr(state, k) != v}
        if changes:
            update_state(request.session_id, **changes)

    form_data = _find_registration_form(result.tools)

    response_text = _strip_markdown_headings(result.content)
    response_text = _strip_fake_links(response_text)
    response_text = _strip_unrequested_price(
        response_text,
        request.message,
        registering_this_turn=bool(form_data or identity),
        discount_applied_this_turn=_discount_applied(result.tools),
    )

    # Guaranteed backstop: see _ensure_price_is_stated's own docstring --
    # the mirror-image problem to the strip above. Runs after stripping so
    # it never fights it: stripping only ever touches an UNrequested price,
    # so a real one just appended here for a message that DID ask is never
    # at risk of being immediately stripped back out.
    response_text = _ensure_price_is_stated(
        response_text, request.message, result.tools, arabic=is_arabic(request.message)
    )

    # Guaranteed backstop: see _ensure_description_is_faithful's own
    # docstring -- the model kept paraphrasing a course's real fallback
    # description into its own generic summary (inventing topics like
    # "color theory" that were never in the source) rather than relaying
    # it, despite an explicit instruction with that exact counter-example.
    description_fallback = _find_course_description_fallback(result.tools)
    if description_fallback:
        response_text = _ensure_description_is_faithful(
            response_text, description_fallback, arabic=is_arabic(request.message)
        )

    # Guaranteed backstop: instructions alone proved unreliable (~50%) at
    # actually escalating when the agent has no real answer -- see
    # test_log.md #18. Only runs the extra check when the agent didn't
    # already escalate itself this turn, so a real escalation never fires
    # twice for the same reply.
    already_escalated = any(
        t.tool_name == "escalate_to_human" for t in (result.tools or [])
    )
    response_replaced_by_backstop = False
    if not already_escalated and needs_guaranteed_escalation(request.message, response_text):
        response_text = guarantee_escalation(request.message, request.session_id, state)
        response_replaced_by_backstop = True

    # Guaranteed backstop: the agent recommending real courses without
    # both slots known is checked here from the real tool call, not left
    # to the agent to remember to ask first -- see field_question_guard.py.
    # Skipped when the escalation backstop already fired above, since
    # that already replaced the reply.
    #
    # Real bug found via manual testing: a student who already had a
    # specific course established (Web Development Full Stack) said "way
    # more than I can afford" -- the agent reasonably tried to find a
    # cheaper alternative by calling recommend_courses, which made this
    # guard fire and REPLACE that whole price-objection reply with a
    # generic "what's your main goal" question, completely ignoring the
    # course already on the table. This guard exists to make sure field/
    # goal are known before the FIRST recommendation in a conversation --
    # once a course is already established, a later recommendation call
    # is by definition a secondary action (finding an alternative), not
    # the primary "help me pick" flow this guard is for. Gated on the
    # topic captured at the START of this turn (course_topic_before_
    # this_turn), not the current value -- extract_established_course
    # (see above) may have JUST set current_course_topic from this exact
    # same tool call, which would otherwise make this check always skip
    # after the very first recommendation a session ever makes.
    elif gave_a_real_recommendation(result.tools) and not course_topic_before_this_turn:
        missing = first_missing_slot(state)

        # Real bug found via manual testing: a message like "I think
        # something creative" is exactly why the agent called the
        # recommendation tool this turn -- it's a genuine attempt to
        # answer the field question -- but doesn't map to one specific
        # real category, so update_known_slots (run earlier this turn)
        # left it unset and `missing` still comes back "field" here. Only
        # re-asking the SAME question this same turn ignores what the
        # student just said. reply_answers_pending_slot/mark_slot_
        # unspecified already solve exactly this -- previously only
        # reachable via a FOLLOW-UP turn (state.pending_recommendation_
        # context already tracked from an earlier bare-recommendation
        # ask). Running the same check here too means the very first
        # turn a slot comes back missing gets the same fair "did they
        # actually try to answer" treatment, not only later turns.
        resolved_this_turn = False
        if missing and reply_answers_pending_slot(missing, request.message):
            mark_slot_unspecified(state, missing, raw_text=request.message)
            missing = first_missing_slot(state)
            resolved_this_turn = True

        if missing:
            field_options = extract_relevant_field_buckets(result.tools) if missing == "field" else None
            response_text = ask_for_slot(missing, field_options=field_options, arabic=is_arabic(request.message))
            update_state(request.session_id, pending_recommendation_context=request.message)
            response_replaced_by_backstop = True
        elif resolved_this_turn:
            # The slot that just got resolved to UNSPECIFIED was the last
            # one needed -- the agent's own reply above was generated
            # BEFORE that raw text was captured, so it's built on an
            # incomplete picture. Deliver the real recommendation
            # ourselves, the same way the follow-up path already does.
            response_text = deliver_recommendation(request.message, state, arabic=is_arabic(request.message))
            response_replaced_by_backstop = True
        elif needs_gender_before_recommending(result.tools, state):
            # Both slots were already known, so the agent called
            # recommend_courses/reason_about_course_fit directly on its
            # own -- deliver_recommendation's own gender check (see its
            # docstring) never runs on this path at all. Same check,
            # applied here too -- see needs_gender_before_recommending's
            # own docstring for the real bug this closes.
            state.extra["pending_gender_request"] = request.message
            response_text = gender_question(arabic=is_arabic(request.message))
            response_replaced_by_backstop = True

    # Guaranteed backstop: real bug found via manual testing -- the
    # instruction to ask what's actually behind a student's hesitation
    # (see agents/instructions.py's pushback rule) works reliably with
    # strong context (a specific course, a price just stated) but not in
    # a vaguer moment (hesitating after browsing a list, nothing
    # anchored yet) -- confirmed by reproducing the identical trigger
    # phrase in both. Skipped whenever a backstop above already replaced
    # the reply with something unrelated (an escalation message, a
    # field/goal question) -- appending a hesitation follow-up onto
    # either would be a non sequitur. is_genuine_decision_hesitation
    # (not the bare regex) is the real trigger -- see its own docstring:
    # "not sure" during early field/goal exploration (no course anchored
    # yet) isn't the same thing as hesitating about a course actually on
    # the table, and only the latter is a real objection to analyze.
    if (
        not response_replaced_by_backstop
        and is_genuine_decision_hesitation(request.message, state)
        and not reply_asks_why(request.message, response_text)
    ):
        response_text = guarantee_objection_followup(request.message, response_text)

    branch_map = _extract_branch_map(result.tools, response_text)
    return _respond(
        request.session_id, response_text, registration_form=form_data, branch_map=branch_map, state=state
    )


class PollMessage(BaseModel):
    id: int
    sender: str
    content: str


class PollResponse(BaseModel):
    human_takeover_active: bool
    messages: List[PollMessage]


@router.get("/chat/{session_id}/poll", response_model=PollResponse)
def poll(session_id: str, after_id: int = 0) -> PollResponse:
    """
    Unauthenticated, keyed only by session_id -- same anonymous-session
    model students already use for /chat, no new auth surface introduced.
    The frontend calls this once it learns (from a /chat response's
    human_takeover=True) that a human has taken over, to pick up whatever
    the admin actually sends -- a human's reply doesn't arrive
    synchronously the way agent.run() does.
    """
    session = conversations_repo.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="No conversation with that session id.")
    messages = [
        m for m in conversations_repo.get_messages(session_id, after_id=after_id)
        if m.sender.value != "student"
    ]
    return PollResponse(
        human_takeover_active=session.human_takeover_active,
        messages=[PollMessage(id=m.id, sender=m.sender.value, content=m.content) for m in messages],
    )
