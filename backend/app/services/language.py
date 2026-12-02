"""
Cheap, deterministic language detection -- for choosing which pre-written
version of a guaranteed-in-code reply to show (escalation_guard.py,
field_question_guard.py, objection_guard.py), NOT for anything that
needs real translation quality. Deliberately not a model call: guards
already chain enough sequential LLM round-trips on top of the main agent
call (see the performance report) without adding one just to pick
between two fixed strings.

Real bug this closes: every guaranteed/backstop reply in this codebase
was hardcoded English-only, silently breaking the "match the student's
language" style rule in exactly the places trying hardest to guarantee
correct behavior -- an entire Arabic conversation still got the English
escalation message verbatim.
"""

import re

_ARABIC_RE = re.compile(r"[؀-ۿ]")


def is_arabic(text: str) -> bool:
    return bool(_ARABIC_RE.search(text or ""))
