"""
A guaranteed backstop for objection handling. Real bug found via manual
testing (see agents/instructions.py's pushback rule, and the real
Closing Techniques script it's grounded in): the explicit instruction to
ask what's actually behind a student's hesitation -- instead of just
acknowledging it and moving on -- works reliably when the conversation
already has strong context (a specific course anchored, a price just
stated), but is unreliable in a vaguer moment (hesitating right after
browsing a list of options, with nothing anchored yet). Confirmed by
reproducing the identical trigger phrase ("that sounds like a lot, let
me think about it") in both contexts: the instruction fired correctly
in the first, and silently didn't in the second.

Same "guarantee in code" pattern as escalation_guard.py: a cheap,
deterministic trigger (a hesitation phrase), a narrow classifier
checking the real OUTCOME (did the reply actually ask why, not just
acknowledge), and a guaranteed real follow-up appended when it didn't.
Deliberately appends rather than replaces -- unlike escalation_guard's
full replacement, the model's acknowledgment here is usually fine on its
own merits, just incomplete; the real bug is a missing follow-up
question, not a wrong reply.
"""

import re

from openai import OpenAI

from app.agents.state import ConversationState
from app.config import settings
from app.services.language import is_arabic

_client = OpenAI(api_key=settings.openai_api_key)

# Same small, fast, cheap NON-reasoning model as the other classifier-
# based guards -- separate from LLM_MODEL, since this is a simple
# bounded ASKED/ACKNOWLEDGED_ONLY decision, not a judgment call that
# benefits from gpt-5-mini's heavier reasoning. gpt-4o-mini supports
# temperature=0 directly for real determinism here.
_CLASSIFIER_MODEL = "gpt-4o-mini"

_HESITATION_RE = re.compile(
    r"\b(let me think|i'?ll think about it|need (some )?time|not sure|"
    r"maybe later|i'?m not ready|have to think|thinking about it|not (today|right now)|"
    r"sounds like a lot|that'?s a lot|"
    # Arabic/Lebanese equivalents -- this regex previously only matched
    # English, so the exact same hesitation, said in Arabic, silently
    # never triggered the guaranteed follow-up (see this module's
    # docstring for the English-only version of this same gap already
    # fixed once for the guard's OUTPUT text; this is the matching fix
    # for the INPUT trigger, which was missed).
    r"بدي فكر|بدي افكر|خليني فكر|خليني افكر|لازم فكر|"
    r"مش متأكد|مو متأكد|لسا مش متأكد|"
    r"بدي وقت|بدي شوي وقت|محتاج وقت|بحتاج وقت|"
    r"مش جاهز|لسا مش جاهز|"
    r"غالي شوي|غالي كتير|كتير غالي|غالي عليي|غالي عليّ|"
    r"يمكن بعدين|منشوف بعدين)\b",
    re.IGNORECASE,
)


def is_hesitation(text: str) -> bool:
    return bool(_HESITATION_RE.search(text))


def is_genuine_decision_hesitation(text: str, state: ConversationState) -> bool:
    """
    Analyzes WHAT the "not sure"-shaped language in `text` is actually
    about, instead of treating every hesitation-shaped phrase as an
    objection to handle.

    Real bug found via manual testing: the cheap is_hesitation() phrase
    match fires just as readily on "not sure yet, maybe something
    creative" (answering a field-exploration question, nothing proposed
    yet) as on "not sure, let me think about it" (hesitating about a
    specific course just presented). Those are not the same situation --
    the first is ordinary early-stage uncertainty about which field/goal/
    course to even consider, already handled by field_question_guard.py's
    own follow-up questions; the second is the real objection this guard
    exists to catch (see the college's own Closing Techniques script).
    Appending "what's making you hesitate -- price, timing, fit..." onto
    a reply about "I don't know what field yet" doesn't even make sense:
    there's no price or timing yet to be hesitant about.

    The real, deterministic signal for telling the two apart: whether a
    specific course is actually anchored as this conversation's topic
    (current_course_topic) or a registration is underway
    (draft_application_id) -- the same signals sales_funnel.infer_stage
    uses to detect PROPOSAL/ENROLLMENT. With neither set, "not sure" can
    only be about the open field/goal/course choice itself -- there's
    nothing concrete yet for it to refer to.
    """
    if not is_hesitation(text):
        return False
    return bool(state.current_course_topic or state.draft_application_id)


_PROMPT_TEMPLATE = """A student just expressed hesitation: "{user_message}"

The assistant replied: "{assistant_reply}"

Does the reply actually ask the student what's behind their hesitation (price, timing, whether it's the right fit, too many options, something else) -- a real question trying to understand the reason? Or does it just acknowledge the hesitation and move on ("take your time", "let me know if you have questions") without asking why?

Reply with exactly one word: ASKED or ACKNOWLEDGED_ONLY."""


def reply_asks_why(user_message: str, assistant_reply: str) -> bool:
    prompt = _PROMPT_TEMPLATE.format(user_message=user_message, assistant_reply=assistant_reply)
    response = _client.chat.completions.create(
        model=_CLASSIFIER_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_completion_tokens=10,
    )
    answer = (response.choices[0].message.content or "").strip().upper()
    return answer.startswith("ASKED")


_FOLLOWUP_EN = (
    "What's making you hesitate -- the price, the timing, whether it's the "
    "right fit, having too many options to choose from, or something else? "
    "Happy to help with whatever's actually on your mind."
)
_FOLLOWUP_AR = (
    "شو يلي خلّاك متردد -- السعر، التوقيت، إذا كانت الدورة مناسبة إلك، كتر "
    "الخيارات، أو شي تاني؟ حابب ساعدك بأي شي يشغل بالك فعليًا."
)


def guarantee_objection_followup(user_message: str, assistant_reply: str) -> str:
    """
    Appends the real clarifying question to whatever the model already
    said, rather than replacing it -- the acknowledgment itself is
    usually fine, it's just missing the follow-up the real Closing
    Techniques script calls for.
    """
    followup = _FOLLOWUP_AR if is_arabic(user_message) else _FOLLOWUP_EN
    return f"{assistant_reply.rstrip()}\n\n{followup}"
