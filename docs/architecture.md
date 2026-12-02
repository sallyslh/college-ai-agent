# Architecture

```
CUSTOMER -> FRONTEND (React) -> FASTAPI -> AGNO AGENT
                                               |
              +---------------+---------------+---------------+---------------+
              |               |               |               |               |
            TOOLS            RAG      CONVERSATION STATE   GUARDS/SERVICES   PROMPT
              |               |               |          (run in api/chat.py    |
        PostgreSQL      course_chunks    agents/state.py   around the agent,   agents/prompts.py
   (courses, branches,  (571 real chunks,  (in-memory per    not inside it)    + instructions.py
    applications,        embedded,          session_id --                    (identity + grouped
    prerequisites --     searchable by      resets on                        behavioral rules)
    all live and tested) meaning -- tested) process restart)
```

Everything in this diagram is built and wired up -- see the per-area status
below and in `docs/project_notes.md`.

## The guard layer (why it exists)

Several behaviors that were tried as prompt instructions only turned out to
be unreliable in testing (see `tests/test_log.md`) -- notably: escalating
when the agent genuinely has no answer, gating a recommendation until
field+goal are known, and never mentioning an unrequested price. For those
specific behaviors, `api/chat.py` runs a small deterministic (or narrowly-
scoped classifier) check on every turn, in code, as a backstop:

- `services/escalation_guard.py` -- guarantees a real escalation happens
  when the agent's reply leaves a genuine question unresolved.
- `services/field_question_guard.py` -- guarantees the agent asks for
  field/goal one at a time before recommending, and delivers the
  recommendation itself (calling the reasoning tools directly) once both
  are known, rather than trusting the agent to merge multi-turn context.
- `services/course_name_hint.py` -- injects a fact-checked "this message
  names a real course" signal so the agent doesn't have to judge topic vs.
  specific-course itself.
- `_strip_unrequested_price` / `_strip_markdown_headings` in `api/chat.py`
  -- regex-level backstops for the two style rules most often violated.

None of this replaces the prompt (`agents/prompts.py` +
`agents/instructions.py`) -- the prompt is still what handles everything
that genuinely needs judgment. The guard layer only exists for the small
number of behaviors where testing showed prompt instructions alone weren't
enough.

## Sales funnel context (knowledge, not a script)

`services/sales_funnel.py` is wired into `api/chat.py`, but not as a guard
-- it doesn't rewrite or gate the agent's reply the way the guards above
do. Every turn, `infer_stage(state)` computes the conversation's real
current stage from real signals already on `ConversationState` (a draft
application -> Enrollment, an anchored course -> Proposal, field/goal
known -> Qualification, otherwise Lead Generation), and
`augment_with_stage_context()` hands the agent that stage's real
objective/guidance from the college's own Sales Funnel Plan as background
context in the same turn's input -- the agent still decides what to do
with it, same as `agents/instructions.py`'s
`SALES_AND_REGISTRATION_RULES` already says ("background context... never
a gate"). Before this was wired up, `sales_stage` sat frozen at its
default forever and `STAGE_INFO` was never read by anything, so that
prompt rule had nothing real behind it. RETENTION is not inferred here --
see `infer_stage`'s own docstring for why (it needs conversation history
to persist across sessions first, which it currently doesn't).

## Prompt structure

- `agents/prompts.py` -- agent identity (`AGENT_DESCRIPTION`) and the
  highest-priority rules (`SCOPE_AND_PRIORITY_RULES`).
- `agents/instructions.py` -- the detailed, narrower rules, grouped by
  concern: `TRUTHFULNESS_RULES`, `TOOL_SELECTION_RULES`,
  `RECOMMENDATION_RULES`, `PRICING_RULES`,
  `DISCOUNT_AND_ESCALATION_RULES`, `SALES_AND_REGISTRATION_RULES`,
  `STYLE_RULES`.
- `agents/college_agent.py` concatenates all of the above, in that order,
  into the `instructions` list handed to the Agno agent.

See `docs/project_notes.md` for the full status and history of every piece.
