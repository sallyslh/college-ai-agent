"""
The agent's real discount authority: the college's own sales policy grants
up to 25% off without human approval (MAX_DISCOUNT_PERCENT_WITHOUT_APPROVAL
in services/sales_funnel.py) -- previously that math existed in code but no
agent tool ever called it, so agents/instructions.py instead forced every
discount question into an escalate_to_human deferral regardless of amount.
Real bug found via manual testing: a student asking for a discount after
already engaging with a priced course got "I don't have that confirmed
right now, I'll check with our team" -- even though the college's real
policy already allows granting one, right there, with no one else needing
to sign off.

escalate_to_human (tools/escalation_tools.py) still handles anything ABOVE
this tool's authority -- a bigger ask, or this tool itself reporting
requires_human_approval=True.
"""

from typing import Optional

from app.database.repositories import courses as courses_repo
from app.services.sales_funnel import check_discount


def apply_discount(course_name: str, discount_percent: float) -> Optional[dict]:
    """
    Whether a discount is within the agent's own real authority, and the
    real resulting price if so -- for when a student has shown genuine
    buying interest and price is what's actually holding them back, not
    for offering a discount to everyone by default.

    discount_percent: the percent you're actually considering offering
    (e.g. 10, 25) -- your own judgment call based on the conversation, not
    a fixed number. Up to 25% comes back allowed_automatically=True: state
    that price directly and confidently, no need to check with anyone.
    Above 25% comes back requires_human_approval=True with the real
    financial-aid-form note -- that's exactly what escalate_to_human is
    for, only once the student confirms they want it logged.
    """
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None
    decision = check_discount(course.price_usd, discount_percent)
    return {
        "course_name": course.name_en,
        "original_price_usd": float(course.price_usd),
        "requested_percent": discount_percent,
        "final_price_usd": float(decision.final_price),
        "allowed_automatically": decision.allowed_automatically,
        "requires_human_approval": decision.requires_approval,
        "note": decision.note,
    }
