# Sales Funnel

Real 5-stage funnel extracted from the college's own Sales Funnel Plan
document. Do not invent a different/generic funnel.

1. Lead Generation
2. Lead Qualification
3. Proposal
4. Enrollment
5. Retention

Key rule: the funnel is a GUIDE, not a script. If a customer in "Lead
Generation" asks a factual question (price, location, content), answer it
directly -- never force them through qualification first. sales_stage and
current_intent are tracked separately; current_intent decides the immediate
response, sales_stage guides overall strategy.

Discount policy (authoritative, from Policy and Procedures document):
maximum 25% discount without approval. Above that requires a financial-aid
form. Must be enforced in code, not left to LLM judgment.

STATUS: built (services/sales_funnel.py), and wired into api/chat.py --
infer_stage() computes the real current stage from conversation state
every turn, and augment_with_stage_context() hands the agent that
stage's real objective/guidance from this document as background
context to reason over, never a scripted line it's forced to say (an
earlier version of this file existed but sat completely disconnected --
sales_stage was never updated and STAGE_INFO was never read by anything,
so none of this actually reached the agent; fixed 2026-08-19).

check_discount(), which enforces the 25% rule above in code, is still
unused -- there's no admin-side discount-approval flow wired up to it
yet, and the agent itself never calls it (discounts always go through
escalate_to_human instead, by design).
