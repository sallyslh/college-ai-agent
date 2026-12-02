"""
A guaranteed backstop for escalation. After the agent replies, a small,
fast, separate check judges whether the reply left a real question
unresolved without an actual escalation happening -- and if so, creates a
real escalation and replaces the reply with one consistent, honest
message. This exists because prompt instructions alone proved unreliable
(~50% across several attempts, see test_log.md #18) for this specific
behavior -- this guarantees the real OUTCOME regardless of what the main
agent said.

Deliberately NOT a keyword/regex check. Telling apart "genuinely no data
available" from "correctly declining an off-topic question", "a normal
step in an ongoing flow" (like the discount confirm-then-log pattern), or
"asking to confirm a mistyped course name" needs real judgment -- that
exact distinction is what kept causing false positives when this was
tried as a broader prompt-only rule.
"""

from openai import OpenAI

from app.agents.state import ConversationState
from app.config import settings
from app.services.language import is_arabic
from app.tools.escalation_tools import escalate_to_human

_client = OpenAI(api_key=settings.openai_api_key)

# A small, fast, cheap NON-reasoning model for this one-word
# classification -- separate from LLM_MODEL (the main conversational
# model), since this is a simple bounded YES/NO decision, not a
# user-facing choice that benefits from gpt-5-mini's heavier (slower,
# reasoning-token-costing) judgment. gpt-4o-mini supports temperature=0
# directly (real determinism for a classification task, not just a
# workaround) and has no hidden reasoning-token overhead to account for.
_CLASSIFIER_MODEL = "gpt-4o-mini"

_PROMPT_TEMPLATE = """You are reviewing one reply from CIS College's admissions chatbot.

Student's message: {user_message}
Assistant's reply: {assistant_reply}

Answer YES only if ALL of these are true:
- The student asked a real, in-scope question about CIS College (a course, price, policy, admissions, etc.) that has one real, checkable, CIS-College-specific answer -- not a general opinion, trend, or "which is better" judgment call (e.g. "which field has better job prospects", "which is more popular these days") that no one at the college can look up or "confirm" either -- those deserve an honest, naturally-hedged answer from the assistant itself, never an escalation, since there's nothing for a human to go check
- The reply indicates the assistant does NOT actually have an answer to what the student actually asked (uncertain, declining, "I don't have information", "I can't confirm", "unfortunately", etc.)
- The reply is NOT simply asking the student to confirm/clarify a course or branch name
- The reply is NOT a normal step in an ongoing flow, like asking for confirmation before logging a discount/financial-aid request, or asking for registration details
- The reply does NOT already state that something has been escalated, logged, recorded, or that the team will follow up
- The reply is NOT one where the assistant DID answer with real, substantive information (course details, hours, a description, etc.) and only mentioned that one specific narrower detail isn't on file (e.g. "there's no detailed module-by-module breakdown on file, but here's a description of what it covers") -- that's an honest, complete answer with a minor caveat, not an unresolved question

Answer NO if the assistant actually answered the question (even if it honestly noted one specific detail isn't on file, while still giving real information), is asking a normal clarifying question, is correctly declining an off-topic question, is being asked a general opinion/trend question with no real CIS-College-specific answer to escalate, or has already escalated.

Reply with exactly one word: YES or NO."""


def needs_guaranteed_escalation(user_message: str, assistant_reply: str) -> bool:
    prompt = _PROMPT_TEMPLATE.format(user_message=user_message, assistant_reply=assistant_reply)
    response = _client.chat.completions.create(
        model=_CLASSIFIER_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_completion_tokens=10,
    )
    answer = (response.choices[0].message.content or "").strip().upper()
    return answer.startswith("YES")


def guarantee_escalation(user_message: str, session_id: str, state: ConversationState) -> str:
    """
    Creates a real escalation and returns the consistent, honest message
    to show instead of whatever the main agent said. Passes session_id
    and whatever real name/mobile this session already has (see
    agents/state.py) -- this backstop bypasses the agent's own tool
    choice entirely, so it must supply the same traceability
    build_session_bound_escalate_to_human guarantees for the agent's own
    calls, or every escalation this specific path creates is anonymous
    and untraceable. This was the actual source of the escalation rows
    found with session_id/student_name/mobile_number all NULL -- this
    backstop, not the agent's own tool call, since a guaranteed
    escalation is exactly what fires when the agent had no real answer
    and therefore never called the tool (with real contact info or
    otherwise) itself.
    """
    escalate_to_human(
        reason=f"Unresolved question the agent couldn't answer: {user_message}",
        student_name=state.customer_name,
        mobile_number=state.mobile_number,
        session_id=session_id,
    )

    # Real bug found via manual testing: a whole Arabic conversation still
    # got this reply verbatim in English -- a guaranteed-in-code string
    # doesn't automatically inherit the "match the student's language"
    # style rule, since it never goes through the model at all. Checked
    # against the message that triggered this specific reply, cheaply and
    # deterministically (see services/language.py) -- not another model
    # call on top of the classifier this function already runs.
    if is_arabic(user_message):
        # Lebanese colloquial, not fus-ha -- a guaranteed-in-code string
        # never goes through the model, so it never picks up the
        # Lebanese-dialect style rule (agents/instructions.py) on its
        # own; this has to be written in-dialect directly, same reason
        # this string had to be translated into Arabic at all instead of
        # showing up in English (see this function's own docstring).
        return (
            "ما عندي تأكيد أكيد لهالشي هلق، بس رح احكي مع فريقنا وبرجعلك "
            "قريبًا بالجواب. في شي تاني فيني ساعدك فيه هلق؟"
        )
    return (
        "I don't have that confirmed right now, but I'll check with our team and get back "
        "to you soon to confirm. Is there anything else I can help with in the meantime?"
    )
