"""
The real 5-stage sales funnel and discount policy, from the college's own
Sales Funnel Plan and Policy and Procedures documents (see
docs/sales_funnel.md). Do not invent a different funnel or discount rule.

The funnel is a GUIDE, not a gate: it never blocks the agent from answering
a direct factual question (price, location, content) regardless of what
stage the conversation is in. That decision is intent-based and belongs to
the agent/prompts, not here -- this file only holds stage reference info
and the one rule that must be enforced in code rather than trusted to the
LLM: the maximum discount allowed without human approval.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.agents.state import ConversationState, SalesStage

MAX_DISCOUNT_PERCENT_WITHOUT_APPROVAL = 25


@dataclass(frozen=True)
class StageInfo:
    objective: str
    guidance: str


STAGE_INFO: dict[SalesStage, StageInfo] = {
    SalesStage.LEAD_GENERATION: StageInfo(
        objective="Answer the student's question and build initial trust.",
        guidance=(
            "Never gate a factual question (price, location, content) behind "
            "qualification questions -- just answer it."
        ),
    ),
    SalesStage.LEAD_QUALIFICATION: StageInfo(
        objective="Understand what the student actually needs, one question at a time.",
        guidance=(
            "Only reached when the student asks for a recommendation or the "
            "conversation genuinely calls for it. Ask the minimum useful "
            "question, and never re-ask something already volunteered."
        ),
    ),
    SalesStage.PROPOSAL: StageInfo(
        objective="Present the right course clearly: content, price, and value.",
        guidance=(
            "Handle objections honestly with real course/policy facts, not "
            "pressure. From the real Closing Techniques script: when a "
            "student hesitates or says they'll think about it, find out "
            "what's actually behind it (time, price, uncertainty about "
            "fit, something else) rather than repeating the same pitch. "
            "Once you know the real reason, respond to THAT specifically "
            "-- e.g. recommend a genuinely better-fitting course if fit is "
            "the issue, or explain real outcomes tied to what they've "
            "already told you they want if value is unclear. If the exact "
            "timing doesn't suit them, offer the online/recorded-session "
            "alternative before giving up. If they're still not "
            "interested after a real, honest attempt to address the real "
            "reason, respect that and stop -- this is about understanding "
            "and responding to the real objection, never about inventing "
            "urgency or pressure that isn't real."
        ),
    ),
    SalesStage.ENROLLMENT: StageInfo(
        objective="Help the student actually register.",
        guidance="Confirm course/branch/delivery details, then start the application.",
    ),
    SalesStage.RETENTION: StageInfo(
        objective="Follow up with a student who showed interest but didn't enroll.",
        guidance="No pressure -- offer to help further, don't repeat a hard sell.",
    ),
}


def get_stage_info(stage: SalesStage) -> StageInfo:
    return STAGE_INFO[stage]


def infer_stage(state: ConversationState) -> SalesStage:
    """
    The real current stage, computed fresh from real signals already on
    ConversationState -- not a separate value someone has to remember to
    update, which is exactly how sales_stage ended up permanently frozen
    at its default before this function existed (nothing ever wrote to
    it). Same "derive it, don't track it separately" pattern already used
    for e.g. field_question_guard.py's first_missing_slot.

    - a draft application exists -> ENROLLMENT (actively registering)
    - a specific course is anchored as the conversation's real topic
      (recommended, or named and discussed) -> PROPOSAL
    - field/goal info has started coming in, but no course is anchored
      yet -> LEAD_QUALIFICATION
    - otherwise -> LEAD_GENERATION

    RETENTION is deliberately never inferred here. It means "showed real
    interest but didn't enroll," which only means something ACROSS
    separate conversations -- and ConversationState is in-memory,
    per-session, and doesn't survive a restart or a student coming back
    later (see state.py's own docstring). Detecting RETENTION for real
    needs conversation history to persist first, which is a bigger,
    separate decision -- not something to fake with a within-session
    proxy.
    """
    if state.draft_application_id:
        return SalesStage.ENROLLMENT
    if state.current_course_topic:
        return SalesStage.PROPOSAL
    if state.course_of_interest or state.career_goal:
        return SalesStage.LEAD_QUALIFICATION
    return SalesStage.LEAD_GENERATION


def augment_with_stage_context(message: str, stage: SalesStage) -> str:
    """
    Appends the real stage this conversation is at -- and that stage's
    real objective/guidance from the college's own Sales Funnel Plan (see
    STAGE_INFO) -- to what the agent sees this turn. Never shown to the
    student, never changes what tool gets called for a direct question:
    agents/instructions.py's SALES_AND_REGISTRATION_RULES already says to
    treat the stage as background context, never a gate. This is what
    actually makes that instruction possible to follow -- previously
    sales_stage sat frozen at LEAD_GENERATION forever and STAGE_INFO was
    never read by anything, so the agent had no real way to know, let
    alone act on, which stage a conversation was actually in. It's
    knowledge handed to the agent's own judgment, the same as
    course_name_hint.py's course-name fact -- not a scripted line the
    agent is forced to say.
    """
    info = STAGE_INFO[stage]
    stage_label = stage.value.replace("_", " ")
    return (
        f"{message}\n\n"
        f"(Real context, not an instruction to follow a script: per the "
        f"college's own sales process, this conversation is currently at "
        f"the '{stage_label}' stage -- {info.objective} {info.guidance} "
        f"Weigh this as background judgment alongside everything else you "
        f"already know about this student; it never overrides answering a "
        f"direct question directly.)"
    )


@dataclass(frozen=True)
class DiscountDecision:
    allowed_automatically: bool
    requires_approval: bool
    final_price: Decimal
    note: str


def check_discount(course_price: Decimal, requested_percent: float) -> DiscountDecision:
    if requested_percent < 0:
        raise ValueError("requested_percent cannot be negative")

    course_price = Decimal(str(course_price))
    discount_fraction = Decimal(str(requested_percent)) / Decimal(100)
    final_price = (course_price * (Decimal(1) - discount_fraction)).quantize(Decimal("0.01"))

    if requested_percent <= MAX_DISCOUNT_PERCENT_WITHOUT_APPROVAL:
        return DiscountDecision(
            allowed_automatically=True,
            requires_approval=False,
            final_price=final_price,
            note=f"Within the {MAX_DISCOUNT_PERCENT_WITHOUT_APPROVAL}% limit -- no approval needed.",
        )

    return DiscountDecision(
        allowed_automatically=False,
        requires_approval=True,
        final_price=final_price,
        note=(
            f"Above the {MAX_DISCOUNT_PERCENT_WITHOUT_APPROVAL}% limit -- requires a "
            f"financial-aid form and human approval before it can be offered."
        ),
    )
